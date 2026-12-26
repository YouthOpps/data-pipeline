"""Run Mercedes-Benz access, robots, collection and publication in Actions."""

from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import signal
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common import data_source
from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots
from get_data import (
    API, check_challenge, CRITERIA, get_data, GROUP, GROUP_PAGES, search_url,
    SOURCE_ID,
)
from publish import publish, utc_now

# The authenticated family state recorded a content refusal, with no expiry.
# Preserve this gate even when there is no prior source pair or the old
# Actions artifact expires. Only reviewed publisher clearance can remove it.
KNOWN_REFUSAL = {
    "state": "active",
    "kind": "content_http_403",
    "url": CRITERIA[0],
    "observed_at": "2026-10-15T13:10:29.399780Z",
    "evidence": (
        "https://github.com/YouthOpps/data-pipeline/actions/runs/"
        "38740150497/job/116439445329"
    ),
}
RETAINED_NOT_BEFORE = 1792069840.1914506
MAX_REQUESTS = 42
MAX_RESPONSE_BYTES = 8 * 1024 * 1024
MAX_PUBLISHER_BYTES = 64 * 1024 * 1024


def _retained(previous, key, floor):
    value = previous.get(key, floor)
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Invalid retained publisher timing")
    return max(value, floor)


class PublisherBudget(RateLimit):
    """One budget across both origins, including every redirect and retry."""

    def __init__(self, previous, deadline):
        strikes = previous.get("rate_limit_strikes", 0)
        if type(strikes) is not int or not 0 <= strikes <= 100:
            raise ValueError("Invalid rate limit history")
        super().__init__(strikes=strikes)
        self.retry_at = _retained(previous, "retry_at", RETAINED_NOT_BEFORE)
        self.robots_delay = _retained(
            previous, "interval", 12.2 * 2 ** strikes
        )
        self.page_interval = _retained(
            previous, "page_interval", 30 * 2 ** strikes
        )
        self.collect_until = deadline
        self.requests = 0
        self.bytes_read = 0

    def wait(self, inventory):
        if self.requests >= MAX_REQUESTS:
            raise RuntimeError("Publisher request cap reached")
        if self.bytes_read >= MAX_PUBLISHER_BYTES:
            raise RuntimeError("Publisher byte cap reached")
        now = time.monotonic()
        gap = self.last + self.robots_delay - now
        if inventory:
            gap = max(gap, self.last_page + self.page_interval - now)
        if len(self.starts) == 5:
            gap = max(gap, self.starts[0] + 60 - now)
        if self.quota_interval and self.quota_until > time.time():
            gap = max(gap, self.last + self.quota_interval - now)
        self.retry_at = max(self.retry_at, time.time() + gap)
        if self.retry_at - time.time() + 120 > self.collect_until - now:
            raise RuntimeError("Publisher delay exceeds collection budget")
        super().wait(inventory)
        self.requests += 1

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            self.robots_delay *= 2
            self.page_interval *= 2
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
            )

    def retained(self):
        retry_at = max(self.retry_at, self.quota_until)
        if self.requests:
            retry_at = max(retry_at, time.time() + self.robots_delay)
        return {
            "retry_at": retry_at,
            "rate_limit_strikes": self.strikes,
            "interval": self.robots_delay,
            "page_interval": self.page_interval,
        }


class PublisherRules:
    """Apply the current bot group and any explicit legacy YouthOpps rules."""

    def __init__(self, text, current):
        self.current = current
        legacy = re.search(
            r"^\s*user-agent\s*:\s*youthopps(?:\s*#.*)?\s*$",
            text, re.I | re.M,
        )
        self.legacy = Robots(text, agent="YouthOpps") if legacy else None
        self.delay = max(current.delay, self.legacy.delay if self.legacy else 0)

    def check(self, url):
        self.current.check(url)
        if self.legacy:
            self.legacy.check(url)


def _plain_robots(text):
    """Keep comments out of challenge checks only for recognizable REP text."""
    lines = [line.partition("#")[0].strip() for line in text.splitlines()]
    rules = [line for line in lines if line]
    if not any(re.match(r"^user-agent\s*:", line, re.I) for line in rules):
        return text
    if not all(re.match(r"^[a-zA-Z][\w-]*\s*:", line) for line in rules):
        return text
    return "\n".join(rules)


class PublisherClient(Client):
    """Bound the publisher body before decoding and keep the original route."""

    def _request(self, url, inventory):
        if self.rules is None:
            allowed = url == self.website + "/robots.txt"
        elif inventory:
            allowed = url.startswith(API + "/search?data=")
        else:
            allowed = url in GROUP_PAGES
        if not allowed:
            raise ValueError("Unexpected publisher redirect")
        request = Request(url, headers={
            "User-Agent": USER_AGENT, "Accept-Encoding": "identity",
        })
        for attempt in range(2):
            self.limiter.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=60)
                except HTTPError as error:
                    response = error
                with response:
                    status = response.status
                    headers = response.headers
                    self.limiter.observe(status, headers)
                    mitigation = headers.get("cf-mitigated", "").casefold()
                    if mitigation == "challenge":
                        raise Blocked("Mercedes-Benz access challenge")
                    if status not in (200, 404, 410, 503):
                        return status, headers, b""
                    limit = min(
                        MAX_RESPONSE_BYTES,
                        MAX_PUBLISHER_BYTES - self.limiter.bytes_read,
                    )
                    length = headers.get("Content-Length")
                    encoding = headers.get("Content-Encoding", "identity")
                    if limit <= 0 or encoding != "identity":
                        raise ValueError("Unsupported publisher response")
                    if length is not None and (
                        not length.isdigit() or int(length) > limit
                    ):
                        raise ValueError("Invalid publisher response length")
                    body = response.read(limit + 1)
                    self.limiter.bytes_read += len(body)
                    if len(body) > limit or length and len(body) != int(length):
                        raise ValueError("Incomplete or oversized response")
                    # Check even missing-policy and transient error bodies.
                    # Job description HTML inside normal JSON is not a gate.
                    text = body.decode("utf-8-sig", "replace")
                    if (self.rules is None and status == 200
                            and headers.get_content_type() == "text/plain"):
                        text = _plain_robots(text)
                        body = text.encode("utf-8")
                    is_json = text.lstrip().startswith(("{", "["))
                    if not inventory or not is_json:
                        check_challenge(text)
                    if status == 503 and not attempt:
                        self.limiter.retry_at = max(
                            self.limiter.retry_at, time.time() + 30
                        )
                        continue
                    return status, headers, body
            except (OSError, HTTPException) as error:
                cause = error.reason if isinstance(error, URLError) else error
                transient = isinstance(cause, (TimeoutError, ConnectionError))
                if attempt or isinstance(cause, ssl.SSLError) or not transient:
                    raise RuntimeError("Publisher transport failure") from None
                self.limiter.retry_at = max(
                    self.limiter.retry_at, time.time() + 30
                )
            finally:
                self.limiter.complete(inventory)

    def get(self, url, inventory=False):
        if not inventory:
            return super().get(url, inventory)
        # Inspect the JSON endpoint separately so the shared HTML interstitial
        # check cannot match markup inside a legitimate job description.
        self.rules.check(url)
        status, headers, body = self._request(url, inventory=True)
        print(f"HTTP {status} /search", flush=True)
        if status in (401, 403, 451):
            raise Blocked(f"HTTP {status} at /search")
        if status != 200:
            raise RuntimeError(f"HTTP {status} at /search")
        return body.decode("utf-8-sig"), headers


def _collect(result, timer):
    """Reuse each robots response and carry the strictest delay forward."""
    api = PublisherClient(API)
    group = PublisherClient(GROUP)
    for client in (api, group):
        client.limiter = timer
        result["stage"] = "http"
        access = client.check_access()
        result["stage"] = "robots"
        floor = timer.robots_delay
        client.check_robots(access)
        client.rules = PublisherRules(access[0], client.rules)
        timer.robots_delay = max(floor, client.rules.delay)
    api.rules.check(search_url(1))
    for url in GROUP_PAGES:
        group.rules.check(url)
    result["stage"] = "get_data"
    result["rows"] = get_data(api, group, result["stats"])
    result["state"] = "success"


def collect():
    """Reject the retained family refusal before any publisher traffic."""
    deadline = time.monotonic() + 1800
    result = {
        "attempt": utc_now(), "stage": "http",
        "stats": {
            "publisher_requests": 0, "pages": 0, "records_read": 0,
            "excluded": 0, "published": 0,
        },
    }
    try:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        timer = PublisherBudget(previous, deadline)
    except (OSError, RuntimeError, ValueError, LookupError, TypeError,
            AttributeError, OverflowError) as error:
        result.update(
            state="failed", stage="snapshot", error=type(error).__name__,
            publisher_refusal=KNOWN_REFUSAL,
        )
        return result
    result.update(baseline=baseline, previous=previous)
    refusal = previous.get("publisher_refusal")
    if not isinstance(refusal, dict) or refusal.get("state") != "active":
        refusal = KNOWN_REFUSAL
    if refusal:
        result.update(
            state="blocked", publisher_refusal=refusal,
            error="Active publisher-family HTTP 403 on required Group content "
                  + CRITERIA[0] + ". No publisher requests.",
            pacing=timer.retained(),
        )
        return result

    timer.retry_at = max(timer.retry_at, time.time() + 60)
    try:
        _collect(result, timer)
    except Blocked as error:
        reason = " ".join(str(error).split())[:240]
        result.update(state="blocked", error=reason)
        if not reason.startswith("robots.txt disallows"):
            result["publisher_refusal"] = {
                "state": "active", "reason": reason, "observed_at": utc_now(),
                "run_id": os.environ.get("GITHUB_RUN_ID"),
            }
    except (OSError, RuntimeError, ValueError, LookupError, TypeError) as error:
        reason = type(error).__name__
        if str(error).startswith("HTTP 429 at "):
            reason = "HTTP 429. Publisher cooldown retained."
        result.update(state="failed", error=reason)
    result["stats"]["publisher_requests"] = timer.requests
    result["pacing"] = timer.retained()
    return result


def report(result):
    lines = [f"Mercedes-Benz — {result['state']}"]
    if result["state"] != "success":
        lines.append(f"Stage {result['stage']}: {result['error']}")
    lines.append(json.dumps(result["stats"], sort_keys=True))
    if result.get("revision"):
        lines.append(f"Data-source revision {result['revision']}")
    if result.get("publisher_refusal") and KNOWN_REFUSAL:
        lines.append("Active publisher-family HTTP 403: " + CRITERIA[0])
        lines.append("Retained refusal evidence: " + KNOWN_REFUSAL["evidence"])
    if result["stats"]["publisher_requests"]:
        lines.append("Publisher pacing: " + json.dumps(result["pacing"]))
    for line in lines:
        print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            print("\n".join(lines), file=file)


def _timeout(signum, frame):
    raise TimeoutError("Mercedes-Benz phase budget exhausted")


def main():
    """Pass only a publishable result to the separate credentialed step."""
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE_ID}.json"
    signal.signal(signal.SIGALRM, _timeout)
    if sys.argv[1:] == ["collect"]:
        signal.alarm(1800)
        result = collect()
        has_pair = result.get("baseline", {}).get("files")
        if result["state"] == "success" or has_pair:
            handoff.write_text(json.dumps(result), encoding="utf-8")
            with open(os.environ["GITHUB_OUTPUT"], "a",
                      encoding="utf-8") as output:
                print("publish=true", file=output)
            return
    elif sys.argv[1:] == ["publish"]:
        try:
            result = json.loads(handoff.read_text(encoding="utf-8"))
            signal.alarm(240 if result["state"] == "success" else 120)
            try:
                publish(result)
            except (OSError, RuntimeError, ValueError, LookupError, TypeError,
                    AttributeError, OverflowError) as error:
                result.update(
                    state="failed", stage="publish", error=type(error).__name__
                )
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")
    signal.alarm(0)
    report(result)
    if result["state"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
