"""Run access, robots, collection and publication in a single Actions job."""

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

from common import data_source, rate_limit, timing
from common.http_access import Blocked, Client, USER_AGENT
from get_data import (
    POSTS, SOURCE, WEBSITE, CoverageGap, Gone, Unavailable, get_data,
)
from publish import publish, utc_now


TIMING_NAME = "youth-opportunities-publisher-timing"
CHALLENGE = re.compile(
    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
    rb"verify (?:that )?you are human|checking your browser|"
    rb"just a moment\.\.\.)", re.I
)


class PublisherLimit(rate_limit.RateLimit):
    """Keep the shared budget and carry outstanding waits forward."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def observe(self, status, headers):
        explicit = rate_limit._retry_delay(headers.get("Retry-After"))
        super().observe(status, headers)
        if status == 429:
            if explicit is None:
                fallback = time.time() + 1800 * 2 ** min(self.strikes - 1, 38)
                self.retry_at = min(253402300799, max(self.retry_at, fallback))
            for name, floor in (("physical_gap", 12.2), ("inventory_gap", 30)):
                gap = getattr(self, name)
                if gap < 2 * floor:
                    setattr(self, name, min(2 * floor, gap * 2))

    def wait(self, inventory, timeout=90):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        super().wait(inventory, timeout=timeout)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.retry_at = max(self.retry_at, now + max(
            self.physical_gap, self.robots_delay, self.quota_interval or 0
        ))
        if inventory:
            self.inventory_at = now + self.inventory_gap


class PublisherClient(Client):
    """Retry transient connection errors or completed server responses."""

    def _request(self, url, inventory):
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory, timeout=90)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            phase = "headers"
            refusal = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    phase = "body"
                    if response.status in (401, 403, 451):
                        refusal = f"HTTP {response.status} at {path}"
                    elif response.headers.get("cf-mitigated") == "challenge":
                        refusal = f"Publisher challenge at {path}"
                    self.limiter.observe(response.status, response.headers)
                    if not refusal:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b"):
                            try:
                                body = gzip.decompress(body)
                            except (EOFError, zlib.error) as error:
                                if response.status != 200:
                                    raise
                                raise Unavailable(
                                    f"Invalid gzip body at {path}"
                                ) from error
                        if CHALLENGE.search(body):
                            refusal = f"Publisher challenge at {path}"
                if refusal:
                    raise Blocked(refusal)
                if not attempt and response.status in (
                        429, 500, 502, 503, 504):
                    print(f"HTTP {response.status} {path}, paced retry",
                          flush=True)
                    continue
                if (response.status == 410
                        and re.fullmatch(POSTS + r"/\d+", url)):
                    raise Gone(f"HTTP 410 at {path}")
                if (self.rules is not None
                        and (response.status in (400, 404, 410)
                             or 500 <= response.status < 600)):
                    raise Unavailable(f"HTTP {response.status} at {path}")
                return response.status, response.headers, body
            except (OSError, HTTPException) as error:
                # Cleanup errors must not downgrade an observed refusal.
                if refusal:
                    raise Blocked(refusal) from error
                reason = error.reason if isinstance(error, URLError) else error
                message = f"{path} {phase}: {type(reason).__name__}"
                print(message, flush=True)
                if phase == "body" and response.status == 429:
                    raise RuntimeError(message) from error
                if (isinstance(reason, ssl.SSLError)
                        or phase == "body" or attempt):
                    raise Unavailable(message) from error
            finally:
                self.limiter.complete(
                    inventory, transport_error=phase == "headers"
                )


def collect():
    with rate_limit.collection_window() as window:
        result = {
            "attempt": utc_now(), "rows": [], "elapsed": {}, "removed": [],
            "timing": {},
            "previous": {}, "baseline": None,
        }
        stage = "restore"
        try:
            # Charge runner setup before the Python entry point.
            started = float(os.environ.get("PUBLISHER_JOB_START", time.time()))
            window.deadline -= max(0, time.time() - started)
            window.check()
            baseline = data_source.snapshot(SOURCE)
            result["baseline"] = baseline
            window.check()
            previous = data_source.read(SOURCE, baseline, "metadata.json", {})
            result["previous"] = previous
            window.check()
            backup = timing.restore(384711975, TIMING_NAME)
            strikes = previous.get("rate_limit_strikes", 0)
            limiter = PublisherLimit(strikes=strikes)
            timing.apply(limiter, previous, backup)
        except Exception as error:
            reason = f"Timing recovery failed: {type(error).__name__}"
            if isinstance(error, rate_limit.CollectionStopped):
                reason = str(error)
            result.update(state="failed", stage=stage, error=reason)
            return result
        try:
            stage = "http"
            window.check()
            client = PublisherClient(WEBSITE)
            client.limiter = limiter
            window.check()
            response = client.check_access()
            window.check()
            stage = "robots"
            client.check_robots(response)
            limiter.retry_at = max(limiter.retry_at,
                                   time.time() + limiter.robots_delay)
            window.check()
            client.rules.check(POSTS)
            print("robots.txt permits the WordPress archive", flush=True)
            stage = "get_data"
            get_data(client, window, result)
            window.check()
            result["state"] = "success"
        except Exception as error:
            if isinstance(error, Blocked):
                state = "blocked"
            elif isinstance(error, (CoverageGap, rate_limit.CollectionStopped)):
                state = "partial"
            else:
                state = "failed"
            reason = " ".join(str(error).split()) or type(error).__name__
            result.update(state=state, stage=stage, error=reason[:250])
        limiter.retry_at = max(limiter.retry_at, limiter.inventory_at,
                               limiter.next_request_at(inventory=True))
        result["timing"] = timing.snapshot(limiter)
        return result


def report(result):
    line = f"Youth Opportunities — {result['state']}"
    if "record_count" in result:
        line += f", {result['record_count']} stored records"
    if result["state"] != "success":
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        path = os.environ["GITHUB_STEP_SUMMARY"]
        with open(path, "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "youth-opportunities.json"
    if sys.argv[1:] == ["collect"]:
        outcome = collect()
        handoff.write_text(json.dumps(outcome), encoding="utf-8")
        if outcome["timing"]:
            timing_path = handoff.with_name("timing.json")
            timing_path.write_text(json.dumps(outcome["timing"]))
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            publish(outcome)
            report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
