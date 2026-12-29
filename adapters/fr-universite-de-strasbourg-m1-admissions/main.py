"""Run access, robots, collection and atomic publication in the source Action."""

import json
import os
from pathlib import Path
import re
import sys
import time

from common import data_source
from common.http_access import Client
from common.robots import Blocked, Robots
from get_data import ENTRY, SOURCE, check_challenge, get_data
from publish import publish, utc_now


class PublisherRules:
    """Apply current rules and the previously reviewed legacy crawler group."""

    def __init__(self, body):
        agents = re.findall(r"^\s*user-agent\s*:\s*([^#\s]+)", body, re.I | re.M)
        agents = {agent.casefold() for agent in agents}
        groups = set()
        for token in ("youthoppsbot", "youthopps"):
            matched = [agent for agent in agents if token.startswith(agent)]
            groups.add(max(matched, key=len) if matched else token)
        self.rules = [Robots(body, agent=group) for group in sorted(groups)]
        self.delay = max(12.2, *(rule.delay for rule in self.rules))

    def check(self, url):
        for rule in self.rules:
            rule.check(url)


def collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    refusal = previous.get("publisher_refusal")
    if isinstance(refusal, dict) and refusal.get("state") == "active":
        result.update(
            state="blocked", stage=refusal.get("stage", "http"),
            error="Known publisher refusal remains active; no publisher requests made",
            publisher_refusal=refusal, retry_at=previous.get("retry_at") or 0,
            rate_limit_strikes=previous.get("rate_limit_strikes", 0),
        )
        print("Publisher requests skipped until the refusal is resolved", flush=True)
        return result
    client = Client(ENTRY, retry_at=previous.get("retry_at"),
                    strikes=previous.get("rate_limit_strikes", 0))
    timer = client.limiter
    timer.collect_until = time.monotonic() + 25 * 60
    stage = "http"
    try:
        response = client.check_access()
        check_challenge(response[0])
        stage = "robots"
        client.check_robots(response)
        client.rules = PublisherRules(response[0])
        timer.robots_delay = client.rules.delay
        client.rules.check(ENTRY)
        print("robots.txt permits the admissions page for current and legacy crawler rules",
              flush=True)
        stage = "get_data"
        result.update(rows=get_data(client), state="success")
    except Exception as error:
        result.update(state="blocked" if isinstance(error, Blocked) else "failed",
                      stage=stage, error=" ".join(str(error).split())[:250])
        if isinstance(error, Blocked):
            result["publisher_refusal"] = {
                "state": "active", "stage": stage, "observed_at": utc_now(),
                "evidence": "https://github.com/YouthOpps/data-pipeline/actions/runs/"
                            + os.environ.get("GITHUB_RUN_ID", ""),
                "reason": result["error"],
            }
    gap = timer.quota_interval or (0 if timer.explicit_delay else 30)
    result["retry_at"] = max(timer.retry_at, time.time() + max(timer.robots_delay, gap))
    result["rate_limit_strikes"] = timer.strikes
    return result


def report(result):
    line = f"Strasbourg M1 admissions — {result['state']}"
    if result["state"] == "success":
        line += f". {result['publication']}"
    else:
        line += f" during {result['stage']}: {result['error']}"
    print(line, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print(line, file=summary)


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
