"""Collect anonymously before the separate publication step."""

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
import zlib

from common import data_source, timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import CollectionStopped, collection_window
from common.robots import Blocked, Robots
from get_data import (
    IncompleteScan, SOURCE_ID, TransportError, WEBSITE_URL, get_data, utc_now,
)


class Publisher(Client):
    """Apply one budget and inspect error bodies before retry."""

    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        self.legacy = None
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0
        timing.apply(limit, *sources)

    def check_robots(self, response):
        super().check_robots(response)
        self.legacy = Robots(response[0], "YouthOpp")
        self.limiter.robots_delay = max(
            self.rules.delay, self.legacy.delay
        )

    def _request(self, url, inventory):
        if self.legacy:
            self.legacy.check(url)
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        limit = self.limiter
        for attempt in range(2):
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            if len(limit.starts) == 5:
                limit.retry_at = max(
                    limit.retry_at, time.time() + limit.starts[0]
                    + 60 - time.monotonic()
                )
            self.path = path
            limit.wait(inventory, timeout=90)
            print("GET", path, attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise TransportError(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    prior_until = limit.quota_until
                    prior_gap = limit.quota_interval or 0
                    limit.observe(status, headers)
                    if prior_until > time.time():
                        limit.quota_until = max(limit.quota_until, prior_until)
                        limit.quota_interval = max(
                            prior_gap, limit.quota_interval or 0
                        )
                    if status == 429:
                        limit.physical_gap = max(
                            limit.physical_gap, min(60, limit.physical_gap * 2)
                        )
                        limit.inventory_gap = max(
                            limit.inventory_gap,
                            min(90, limit.inventory_gap * 2)
                        )
                        if not limit.explicit_delay:
                            limit.retry_at = max(
                                limit.retry_at,
                                min(253402300799, time.time() + 1800 *
                                    2 ** min(limit.strikes - 1, 38))
                            )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if status == 429:
                            raise RuntimeError(
                                f"HTTP 429 at {path} — publisher cooldown"
                            ) from error
                        if (attempt or status in (404, 410)
                                or isinstance(error, ssl.SSLError)):
                            raise TransportError(
                                f"{path} failed with {type(error).__name__}"
                            ) from error
                        continue
                if re.search(
                    rb"(?is)<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                    rb"request blocked|verify (?:that )?you are human|"
                    rb"checking your browser|just a moment|sign in|log in)"
                    rb"|/cdn-cgi/challenge-platform/|complete the captcha"
                    rb"|prove (?:that )?you are human", body
                ):
                    raise Blocked(f"Publisher challenge or login at {path}")
                if not attempt and (status == 429 or 500 <= status < 600):
                    print("Retry after HTTP", status, path)
                    continue
                return status, headers, body
            finally:
                limit.complete(inventory)
                ended = time.time()
                if inventory:
                    limit.inventory_at = ended
                limit.retry_at = max(
                    limit.retry_at, ended + limit.robots_delay,
                    ended + (limit.quota_interval or 0)
                )
                print("Completed", datetime.fromtimestamp(ended, timezone.utc))


def collect(client, window, records):
    window.check()
    response = client.check_access()
    client.check_robots(response)
    return get_data(client, window, records)


def run(folder):
    baseline = data_source.snapshot(SOURCE_ID)
    metadata = dict(last_attempt_at=utc_now(), state="success",
                    status="success", error=None)
    records = {}
    client = None
    stage = "Reading previous timing"
    try:
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        stage = "Restoring publisher timing"
        backup = timing.restore(378390042, "at-fulbright-austria-timing")
        with collection_window() as window:
            stage = "Starting collection"
            window.check()
            client = Publisher(previous, backup)
            stage = "Collection"
            collect(client, window, records)
    except Exception as error:
        state = "partial" if records else "failed"
        if isinstance(error, Blocked):
            state = "blocked"
        cause = type(error).__name__
        if isinstance(error, (Blocked, IncompleteScan, CollectionStopped)):
            cause = str(error)
        elif str(error).startswith("HTTP "):
            cause = str(error)
        if client and not isinstance(error, IncompleteScan):
            stage += " at " + getattr(client, "path", "/robots.txt")
        message = f"{stage}: {cause}"
        metadata.update(state=state, status="fail", message=message,
                        error=message)
        raise
    finally:
        if client:
            limit = client.limiter
            limit.retry_at = max(
                limit.retry_at, limit.next_request_at(inventory=True),
                limit.inventory_at + limit.inventory_gap,
            )
            metadata.update(timing.snapshot(limit))
        metadata["last_checked_at"] = utc_now()
        (folder / "result.json").write_text(
            json.dumps(dict(metadata=metadata, records=list(records.values()),
                            baseline=baseline["files"])),
            encoding="utf-8"
        )
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("ready=true", file=out)
            if client:
                (folder / "timing.json").write_text(
                    json.dumps(timing.snapshot(limit)), encoding="utf-8"
                )
                print("timing=true", file=out)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
