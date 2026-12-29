"""Run HTTP access, robots, collection and publication in the source Action."""

import json
import os
from pathlib import Path
import re
import sys
import time

from common import data_source
from common.http_access import Client
from common.robots import Blocked, Robots
from get_data import ENTRY, SOURCE, SecurityCheck, get_data
from publish import publish, utc_now


# The normal Action recorded an HTTP 200 security-check interstitial and the
# previous parser misclassified it. Keep the hold until legitimate publisher
# evidence establishes that this particular restriction is resolved.
KNOWN_REFUSAL = {
    "state": "active",
    "kind": "security_check",
    "observed_at": "2026-12-26T01:00:43.494037Z",
    "evidence": "https://github.com/YouthOpps/data-pipeline/actions/runs/51874435166/job/160378978765",
}


class PublisherRules:
    """Retain applicable current and explicit legacy crawler restrictions."""

    def __init__(self, body, current):
        self.current = current
        legacy = re.search(r"^\s*user-agent\s*:\s*youthopp(?:\s*#.*)?\s*$",
                           body, re.I | re.M)
        self.legacy = Robots(body, agent="YouthOpp") if legacy else None
        self.delay = max(current.delay, self.legacy.delay if self.legacy else 0)

    def check(self, url):
        self.current.check(url)
        if self.legacy:
            self.legacy.check(url)


def collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    refusal = previous.get("publisher_refusal")
    if not isinstance(refusal, dict) or refusal.get("state") != "active":
        refusal = KNOWN_REFUSAL
    if refusal:
        observed = str(refusal.get("observed_at", ""))[:10]
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", observed):
            observed = "an unknown date"
        result.update(
            state="blocked", stage="get_data",
            error=(
                f"Unresolved prior Security Check observed on {observed} (UTC). "
                "No publisher requests made this run."
            ),
            publisher_refusal=refusal,
            retry_at=previous.get("retry_at") or 0,
            rate_limit_strikes=previous.get("rate_limit_strikes", 0),
        )
        evidence = refusal.get("evidence", "")
        if re.fullmatch(r"https://github\.com/YouthOpps/data-pipeline/actions/runs/"
                        r"\d+(?:/job/\d+)?", evidence):
            print("Prior challenge evidence:", evidence, flush=True)
        print(result["error"], flush=True)
        return result
    client = Client(ENTRY, retry_at=previous.get("retry_at"),
                    strikes=previous.get("rate_limit_strikes", 0))
    timer = client.limiter
    timer.collect_until = time.monotonic() + 25 * 60
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        client.rules = PublisherRules(response[0], client.rules)
        timer.robots_delay = max(12.2, client.rules.delay)
        client.rules.check(ENTRY)
        print("robots.txt permits the programme page", flush=True)
        stage = "get_data"
        result.update(rows=get_data(client), state="success")
    except Exception as error:
        result.update(state="blocked" if isinstance(error, Blocked) else "failed",
                      stage=stage, error=" ".join(str(error).split())[:250])
        if isinstance(error, SecurityCheck):
            result["publisher_refusal"] = {
                "state": "active", "kind": "security_check", "observed_at": utc_now(),
                "evidence": "https://github.com/YouthOpps/data-pipeline/actions/runs/"
                            + os.environ.get("GITHUB_RUN_ID", ""),
            }
    gap = timer.quota_interval or (0 if timer.explicit_delay else 30)
    result["retry_at"] = max(timer.retry_at, time.time() + max(timer.robots_delay, gap))
    result["rate_limit_strikes"] = timer.strikes
    return result


def report(result):
    line = f"Klagenfurt — {result['state']}"
    if result["state"] != "success":
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        handoff.write_text(json.dumps(collect(), ensure_ascii=False), encoding="utf-8")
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
