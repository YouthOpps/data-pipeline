"""Run the Opportunities for Youth production Action in four stages."""

import json
import os
import re
import sys
import time
from pathlib import Path

from common import data_source
from common.http_access import Client
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots
from get_data import POSTS, SOURCE, WEBSITE, get_data
from publish import publish, utc_now

# Issue #203 requires reviewed evidence of access and a feasible full crawl
# before removing this origin-wide hold. Neither missing metadata nor elapsed
# time can clear it.
HISTORICAL_REFUSAL = {
    "state": "active",
    "stage": "http",
    "observed_at": "2026-10-15T12:24:38Z",
    "evidence": "https://github.com/YouthOpps/data-pipeline/actions/runs/38720084089",
    "reason": "HTTP 403 on an unidentified publisher request",
}
MIN_GAP = 30
HISTORICAL_COMPLETION = 1792067078  # 2026-10-15 12:24:38 UTC
HISTORICAL_EMBARGO = 1792013933.5680666


class PublisherLimit(RateLimit):
    """Keep the known interval even when a header supplies shorter timing."""

    def __init__(self, retry_at, strikes, gap, started):
        super().__init__(retry_at, strikes)
        self.robots_delay = gap
        self.retry_at = max(self.retry_at, time.time() + 60)
        # Reserve the last five minutes of the 30-minute job for publication.
        self.collect_until = started + 25 * 60

    def observe(self, status, headers):
        super().observe(status, headers)
        # This source also accepts the publisher's fractional-second delays.
        delay = headers.get("Retry-After", "").strip()
        if re.fullmatch(r"[0-9]{1,11}\.[0-9]+", delay):
            self.retry_at = max(self.retry_at, time.time() + float(delay))
        if status == 429:
            self.robots_delay *= 2
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
            )


class PublisherOpener:
    """Keep the original 30-second timeout on this client's requests."""

    def __init__(self, opener):
        self.opener = opener

    def open(self, request, timeout):
        return self.opener.open(request, timeout=min(timeout, 30))


class PublisherClient(Client):
    def _request(self, url, inventory):
        if self.rules is None and url != WEBSITE + "robots.txt":
            raise ValueError("Robots redirect outside the policy route")
        return super()._request(url, inventory)

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except RuntimeError as error:
            if not str(error).startswith("HTTP 503 "):
                raise
            self.limiter.retry_at = max(
                self.limiter.retry_at, time.time() + 120
            )
            return super()._get(url, inventory, policy)


class PublisherRules:
    """Keep distinct crawler groups independent when their rules conflict."""

    def __init__(self, response, current):
        self.groups = [current]
        if re.search(
            r"^\s*user-agent\s*:\s*youthopp\s*(?:#.*)?$", response, re.I | re.M
        ):
            self.groups.append(Robots(response, agent="youthopp"))
        self.delay = max(group.delay for group in self.groups)

    def check(self, url):
        for group in self.groups:
            group.check(url)


def collect():
    started = time.monotonic()
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    if baseline["files"] and (
        previous.get("source") != SOURCE
        or previous.get("source_url") != POSTS
        or not previous.get("last_success_at")
        or type(previous.get("record_count")) is not int
        or previous["record_count"] < 0
    ):
        raise ValueError("Invalid previous Opportunities for Youth metadata")
    strikes = previous.get("rate_limit_strikes", 0)
    gap = max(
        MIN_GAP * 2**strikes, previous.get("physical_gap_seconds", MIN_GAP)
    )
    retry_at = max(
        previous.get("retry_at", 0),
        HISTORICAL_EMBARGO,
        HISTORICAL_COMPLETION + gap,
    )
    result = {
        "attempt": attempt,
        "baseline": baseline,
        "previous": previous,
        "retry_at": retry_at,
        "rate_limit_strikes": strikes,
        "physical_gap_seconds": gap,
    }
    refusal = previous.get("publisher_refusal")
    if not refusal or refusal.get("state") != "active":
        refusal = HISTORICAL_REFUSAL
    if refusal:
        result.update(
            state="blocked",
            stage="http",
            publisher_refusal=refusal,
            error="Unresolved publisher HTTP 403 (run 38720084089). "
            "Publisher requests 0, pages scanned 0, posts read 0, "
            "excluded 0, newly published 0, "
            f"retained {previous.get('record_count', 0)}.",
        )
        return result

    client = PublisherClient(WEBSITE)
    client.opener = PublisherOpener(client.opener)
    timer = PublisherLimit(retry_at, strikes, gap, started)
    client.limiter = timer
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        # Keep the legacy crawler group's restrictions alongside YouthOppsBot.
        client.rules = PublisherRules(response[0], client.rules)
        timer.robots_delay = max(gap, client.rules.delay)
        # The client checks each full URL, including its query and redirects.
        stage = "get_data"
        result.update(state="success", rows=get_data(client))
    except Blocked as error:
        reason = " ".join(str(error).split())[:250]
        result.update(
            state="blocked",
            stage=stage,
            error=reason,
            publisher_refusal={
                "state": "active",
                "stage": stage,
                "observed_at": utc_now(),
                "reason": reason,
                "evidence": "https://github.com/YouthOpps/data-pipeline/actions/runs/"
                + os.environ["GITHUB_RUN_ID"],
            },
        )
    except Exception as error:
        reason = type(error).__name__
        if timer.strikes > strikes:
            reason = "HTTP 429. Publisher cooldown retained."
        result.update(state="failed", stage=stage, error=reason)
    result.update(
        retry_at=max(
            timer.retry_at, timer.quota_until, time.time() + timer.robots_delay
        ),
        rate_limit_strikes=timer.strikes,
        physical_gap_seconds=timer.robots_delay,
    )
    return result


def report(line):
    print(line, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(
            os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8"
        ) as summary:
            print(line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        try:
            outcome = collect()
        except Exception as error:
            report(
                f"Opportunities for Youth — failed during snapshot: "
                f"{type(error).__name__}. Publisher HTTP 403 hold remains. "
                "Publisher requests 0, pages scanned 0, posts read 0, "
                "excluded 0, newly published 0, retained count unavailable."
            )
            sys.exit(1)
        handoff.write_text(
            json.dumps(outcome, ensure_ascii=False), encoding="utf-8"
        )
        return
    if sys.argv[1:] != ["publish"]:
        sys.exit("Expected collect or publish")
    try:
        outcome = json.loads(handoff.read_text(encoding="utf-8"))
        try:
            publish(outcome)
        except Exception as error:
            if outcome["state"] == "blocked":
                report(f"Publisher hold remains active. {outcome['error']}")
            report(
                f"Opportunities for Youth — failed during publish: "
                f"{type(error).__name__}."
            )
            sys.exit(1)
        line = f"Opportunities for Youth — {outcome['state']}"
        if outcome["state"] != "success":
            line += f" during {outcome['stage']}: {outcome['error']}"
        report(line)
        if outcome["state"] != "success":
            sys.exit(1)
    finally:
        handoff.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
