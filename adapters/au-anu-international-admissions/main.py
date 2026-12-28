"""Collect an ANU refresh before the Action obtains publication credentials."""

from datetime import datetime, timezone
import gzip
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

from common import data_source, timing
from common.http_access import Client, USER_AGENT
from common.robots import Blocked
from get_data import get_data, SOURCE, URL
from publish import format_records, publish

ARTIFACT = SOURCE + "-timing"
WORKFLOW = 421927589


class AnuClient(Client):
    """Keep ANU pacing floors and inspect error bodies before retrying."""

    def __init__(self):
        super().__init__(URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        limiter = self.limiter
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap,
                )
            limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})")
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (
                        error.reason if isinstance(error, URLError) else error
                    )
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    limiter.observe(status, headers)
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
            finally:
                limiter.complete(inventory)
                now = time.time()
                limiter.retry_at = max(
                    limiter.retry_at, now + limiter.physical_gap
                )
                if inventory:
                    limiter.inventory_at = now
            if headers.get("cf-mitigated", "").lower() == "challenge":
                raise Blocked(f"Publisher challenge at {path}")
            if status == 429 or 500 <= status < 600:
                if re.search(
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"captcha|challenge-platform|access denied|"
                    rb"request blocked|"
                    rb"just a moment\.\.\.", body, re.I,
                ):
                    raise Blocked(f"Publisher refusal at {path}")
                if not attempt:
                    print(f"HTTP {status} {path}, waiting before retry")
                    continue
            return status, headers, body


def collect(client, previous):
    print("1. Check publisher access")
    response = client.check_access()
    print("2. Check robots rules")
    client.check_robots(response)
    client.rules.check(URL)
    print("3. Collect the international calendar")
    intakes = get_data(client)
    print("4. Format current intakes")
    checked = datetime.now(timezone.utc)
    return format_records(intakes, previous, checked)


def prepare(directory):
    attempt = datetime.now(timezone.utc).isoformat(timespec="seconds")
    backup = timing.restore(WORKFLOW, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    client = AnuClient()
    limiter = client.limiter
    timing.apply(limiter, backup, metadata.get("timing", {}))
    # Leave time for the timing upload and publication within the Actions job.
    limiter.collect_until = time.monotonic() + 6 * 3600 - 300
    state = "success"
    message = "Validated official direct admission refresh"
    try:
        records = collect(client, previous)
        if limiter.retry_at <= time.time() + limiter.physical_gap:
            limiter.strikes = 0
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = str(error) if isinstance(error, RuntimeError) else (
            f"ANU collection failed: {type(error).__name__}"
        )
        records = previous
    finally:
        waits = timing.snapshot(limiter)
        (directory / "timing.json").write_text(json.dumps(waits), "utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    print(f"{state}: {message}")
    if state != "success" and not metadata.get("last_success_at"):
        raise SystemExit(1)
    metadata.update(
        source=SOURCE, source_url=URL, website_url="https://www.anu.edu.au/",
        publisher_country="AU", publisher_type="university", language="en",
        display_name="Australian National University", state=state,
        status="success" if state == "success" else "fail",
        last_attempt_at=attempt, record_count=len(records), message=message,
        error=None if state == "success" else message, timing=waits,
    )
    if state == "success":
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        metadata.update(last_success_at=stamp, last_checked_at=stamp)
    result = dict(baseline=baseline, records=records, metadata=metadata)
    (directory / "result.json").write_text(json.dumps(result), "utf-8")


def main():
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run collection and formatting directly on the host")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["--publish"]:
        result = json.loads((directory / "result.json").read_text("utf-8"))
        publish(result)
        if result["metadata"]["state"] != "success":
            raise SystemExit(1)
    else:
        prepare(directory)


if __name__ == "__main__":
    main()
