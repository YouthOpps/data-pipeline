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

from common import data_source, timing
from common.http_access import Blocked, Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from get_data import POSTS, SOURCE, WEBSITE, Gone, Unavailable, get_data
from publish import publish, utc_now


TIMING_NAME = "youth-opportunities-publisher-timing"
CHALLENGE = re.compile(
    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
    rb"verify (?:that )?you are human|checking your browser|"
    rb"just a moment\.\.\.)", re.I
)


class PublisherLimit(RateLimit):
    """Keep the shared budget and carry outstanding waits forward."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self, strikes=0):
        super().__init__(strikes=strikes)
        self.started = float(os.environ.get("PUBLISHER_JOB_START", time.time()))
        # The shared limiter's legacy 160-minute cutoff does not apply here.
        self.collect_until = float("inf")

    def observe(self, status, headers):
        explicit = _retry_delay(headers.get("Retry-After"))
        super().observe(status, headers)
        if status == 429:
            if explicit is None:
                fallback = time.time() + 1800 * 2 ** min(self.strikes - 1, 38)
                self.retry_at = min(253402300799, max(self.retry_at, fallback))
            for name, floor in (("physical_gap", 12.2), ("inventory_gap", 30)):
                gap = getattr(self, name)
                if gap < 2 * floor:
                    setattr(self, name, min(2 * floor, gap * 2))

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        # Leave room for the longest request and the timing/publication steps.
        if self.retry_at + 90 + 180 >= self.started + 6 * 3600:
            raise RuntimeError("Publisher wait exceeds remaining job time")
        super().wait(inventory)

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
            self.limiter.wait(inventory)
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
                if not attempt and response.status in (429, 500, 502, 503, 504):
                    print(f"HTTP {response.status} {path}, paced retry",
                          flush=True)
                    continue
                if response.status == 410 and re.fullmatch(POSTS + r"/\d+", url):
                    raise Gone(f"HTTP 410 at {path}")
                if (self.rules is not None
                        and (response.status in (404, 410)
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
                if isinstance(reason, ssl.SSLError) or (
                        phase == "body" and response.status == 429):
                    raise RuntimeError(message) from error
                if phase == "body" or attempt:
                    raise Unavailable(message) from error
            finally:
                self.limiter.complete(
                    inventory, transport_error=phase == "headers"
                )


def collect(baseline, previous, backup):
    client = PublisherClient(WEBSITE)
    strikes = previous.get("rate_limit_strikes", 0)
    client.limiter = PublisherLimit(strikes=strikes)
    timing.apply(client.limiter, previous, backup)
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        client.limiter.retry_at = max(client.limiter.retry_at,
                                      time.time() + client.limiter.robots_delay)
        client.rules.check(POSTS)
        print("robots.txt permits the WordPress archive", flush=True)
        stage = "get_data"
        rows, elapsed = get_data(client)
        result.update(rows=rows, elapsed=elapsed, state="success")
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        result.update(state=state,
                      stage=stage, error=" ".join(str(error).split())[:250])
    result["timing"] = timing.snapshot(client.limiter)
    return result


def report(result):
    line = f"Youth Opportunities — {result['state']}"
    if result["state"] == "success":
        line += f", {result['record_count']} stored records"
    else:
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        path = os.environ["GITHUB_STEP_SUMMARY"]
        with open(path, "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "youth-opportunities.json"
    if sys.argv[1:] == ["collect"]:
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        backup = timing.restore(384711975, TIMING_NAME)
        outcome = collect(baseline, previous, backup)
        timing_path = handoff.with_name("timing.json")
        timing_path.write_text(json.dumps(outcome["timing"]))
        handoff.write_text(json.dumps(outcome), encoding="utf-8")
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
