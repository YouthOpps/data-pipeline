"""Run HTTP access, robots, collection and publication in the source Action."""

import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urljoin

from common import data_source
from common.http_access import Client
from common.robots import Blocked
from get_data import ENTRIES, SOURCE, WEBSITE, get_data
from publish import publish, utc_now


class PortalClient(Client):
    """Expose the actual response route and retry a server failure once."""

    def __init__(self, website, retry_at, strikes):
        super().__init__(website, retry_at=retry_at, strikes=strikes)
        self.response_url = website

    def _request(self, url, inventory):
        self.response_url = url
        response = super()._request(url, inventory)
        if 500 <= response[0] < 600:
            print(f"Retrying HTTP {response[0]} at {urlsplit(url).path}", flush=True)
            response = super()._request(url, inventory)
        return response


def collect():
    """Collect anonymously and record any outcome for the separate publication step."""
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    outcome = {
        "baseline": baseline, "previous": previous, "attempt": utc_now(), "policies": [],
        "stats": {"programme_pages": 0, "archive_pages": 0, "archive_cards": 0, "articles": 0,
                  "editorial": 0, "records_read": 0},
    }
    client = PortalClient(WEBSITE, retry_at=previous.get("retry_at"),
                          strikes=previous.get("rate_limit_strikes", 0))
    timer = client.limiter
    timer.collect_until = time.monotonic() + 25 * 60
    refusal = previous.get("publisher_refusal")
    stage = "http"
    try:
        if isinstance(refusal, dict) and refusal.get("state") == "active":
            raise Blocked("Recorded publisher refusal remains active")
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        for path in ENTRIES:
            client.rules.check(urljoin(WEBSITE, path))
        print("robots.txt permits the programme and news entry routes", flush=True)
        stage = "get_data"
        rows = get_data(client, outcome["stats"], outcome["policies"])
        outcome["stats"]["records_read"] = len(rows)
        outcome.update(rows=rows, state="success")
        timer.strikes = 0
    except (RuntimeError, ValueError, OSError) as error:
        blocked = isinstance(error, Blocked)
        message = " ".join(str(error).split())[:250]
        outcome.update(state="blocked" if blocked else "failed", stage=stage, error=message)
        if blocked and not message.startswith("robots.txt disallows "):
            outcome["publisher_refusal"] = refusal or {
                "state": "active", "reason": message, "observed_at": utc_now(),
                "run_id": os.environ.get("GITHUB_RUN_ID"),
            }
    if timer.quota_until > time.time():
        timer.retry_at = max(timer.retry_at, timer.quota_until)
    gap = max(timer.robots_delay, timer.quota_interval or (0 if timer.explicit_delay else 30))
    outcome["retry_at"] = max(timer.retry_at, time.time() + gap)
    outcome["rate_limit_strikes"] = timer.strikes
    return outcome


def report(outcome):
    lines = [f"Study in Croatia — {outcome['state']}"]
    if outcome["state"] != "success":
        lines.append(f"Stage {outcome['stage']}: {outcome['error']}")
    lines.append(", ".join(f"{key.replace('_', ' ')}: {value}"
                           for key, value in outcome["stats"].items()))
    if outcome.get("data_revision"):
        lines.append(f"Data revision {outcome['data_revision']}")
    if outcome["policies"]:
        lines += ["Publisher policy observations", *outcome["policies"]]
    for line in lines:
        print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            for line in lines:
                print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        handoff.write_text(json.dumps(collect(), ensure_ascii=False), encoding="utf-8")
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish(outcome)
            except (RuntimeError, ValueError, OSError) as error:
                message = " ".join(str(error).split())[:250]
                outcome.update(state="failed", stage="publish", error=message)
            report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
