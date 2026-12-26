"""Run Harno's access, robots, collection and publication steps in Actions."""

from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import time

from common import data_source
from common.http_access import Client
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots
from get_data import SOURCE_ID, SOURCE_URL, excluded_path, get_data
from publish import publish, utc_now


# The original non-robots refusal was corroborated by the final physical
# request and the owned state. It has no known expiry or narrower permission.
# Keep this gate even when migrating from metadata without a refusal field.
KNOWN_REFUSAL = {
    "state": "active",
    "kind": "content_http_403",
    "observed_at": "2026-10-21T09:53:16.375Z",
    "evidence": (
        "https://github.com/YouthOpps/data-pipeline/actions/runs/"
        "39579458718/job/119153148873"
    ),
}


class HarnoRateLimit(RateLimit):
    """Retain Harno's response and inventory floors under explicit quotas."""

    def __init__(self, retry_at, strikes):
        super().__init__(retry_at, strikes)
        self.collect_until = time.monotonic() + 25 * 60
        self.robots_delay = 12.2 * 2 ** self.strikes

    def wait(self, inventory):
        if inventory:
            gap = 30 * 2 ** self.strikes
            remaining = self.last_page + gap - time.monotonic()
            self.retry_at = max(self.retry_at, time.time() + remaining)
        super().wait(inventory)

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            # The shared client stops before reading the body. Preserve the
            # longer of Retry-After and Harno's escalating minimum.
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
            )


class HarnoRules:
    """Apply the legacy product group only when explicitly named."""

    def __init__(self, text, current):
        self.current = current
        legacy = re.search(
            r"^\s*user-agent\s*:\s*youthopp(?:\s*#.*)?\s*$",
            text, re.I | re.M,
        )
        self.legacy = Robots(text, agent="YouthOpp") if legacy else None
        self.delay = max(current.delay, self.legacy.delay if legacy else 0)

    def check(self, url):
        if excluded_path(url):
            raise ValueError("Harno request outside academic funding scope")
        self.current.check(url)
        if self.legacy:
            self.legacy.check(url)


class HarnoClient(Client):
    """Keep the original single transient server retry on the shared budget."""

    def _request(self, url, inventory):
        if self.rules is None and url != "https://www.harno.ee/robots.txt":
            raise ValueError("Harno robots redirect outside the policy route")
        return super()._request(url, inventory)

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except RuntimeError as error:
            transient = ("HTTP 502 ", "HTTP 503 ", "HTTP 504 ")
            if not str(error).startswith(transient):
                raise
            return super()._get(url, inventory, policy)


def collect():
    """Check retained restrictions before contacting any publisher endpoint."""
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    outcome = {
        "baseline": baseline,
        "previous": previous,
        "attempt": utc_now(),
        "stats": {"pages": 0, "records_read": 0, "excluded": 0, "published": 0},
        "retry_at": previous.get("retry_at") or 0,
        "rate_limit_strikes": previous.get("rate_limit_strikes", 0),
    }
    legacy = previous.get("publisher_next_request_at")
    if legacy:
        outcome["retry_at"] = max(
            outcome["retry_at"], datetime.fromisoformat(legacy).timestamp()
        )
    refusal = previous.get("publisher_refusal")
    if not isinstance(refusal, dict) or refusal.get("state") != "active":
        refusal = KNOWN_REFUSAL
    if refusal:
        outcome.update(
            state="blocked", stage="http", publisher_refusal=refusal,
            error="Retained Harno HTTP 403 on content. No publisher requests.",
        )
        if refusal == KNOWN_REFUSAL:
            print("Active publisher refusal", refusal["evidence"], flush=True)
        return outcome

    client = HarnoClient(SOURCE_URL)
    timer = HarnoRateLimit(outcome["retry_at"], outcome["rate_limit_strikes"])
    client.limiter = timer
    stage = "http"
    try:
        access = client.check_access()
        stage = "robots"
        response_floor = timer.robots_delay
        client.check_robots(access)
        client.rules = HarnoRules(access[0], client.rules)
        timer.robots_delay = max(response_floor, client.rules.delay)
        client.rules.check(SOURCE_URL)
        stage = "get_data"
        outcome.update(rows=get_data(client, outcome["stats"]), state="success")
    except Blocked as error:
        reason = " ".join(str(error).split())[:240]
        outcome.update(state="blocked", stage=stage, error=reason)
        if not reason.startswith("robots.txt disallows"):
            outcome["publisher_refusal"] = {
                "state": "active", "reason": reason, "observed_at": utc_now(),
                "run_id": os.environ.get("GITHUB_RUN_ID"),
            }
    except (OSError, RuntimeError, ValueError, LookupError) as error:
        reason = type(error).__name__
        if str(error).startswith("HTTP 429 at "):
            reason = "HTTP 429. Publisher cooldown retained."
        outcome.update(state="failed", stage=stage, error=reason)
    outcome["retry_at"] = max(timer.retry_at, timer.quota_until)
    if timer.starts:
        outcome["retry_at"] = max(
            outcome["retry_at"], time.time() + max(timer.robots_delay, 120)
        )
    outcome["rate_limit_strikes"] = timer.strikes
    return outcome


def report(outcome):
    """Report the actual source result, including retained record counts."""
    lines = [f"Harno — {outcome['state']}"]
    if outcome["state"] != "success":
        lines.append(f"Stage {outcome['stage']}: {outcome['error']}")
    lines.append(json.dumps(outcome["stats"], sort_keys=True))
    if outcome.get("revision"):
        lines.append(f"Data-source revision {outcome['revision']}")
    for line in lines:
        print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            print("\n".join(lines), file=file)


def main():
    """Pass the collection outcome locally without exposing the write token."""
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE_ID}.json"
    if sys.argv[1:] == ["collect"]:
        handoff.write_text(json.dumps(collect()), encoding="utf-8")
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish(outcome)
            except (OSError, RuntimeError, ValueError, LookupError) as error:
                outcome.update(
                    state="failed", stage="publish", error=type(error).__name__
                )
            report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
