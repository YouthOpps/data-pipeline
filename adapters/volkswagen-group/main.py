"""Run Volkswagen AG's four production collection/publication stages."""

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
from get_data import CAREER_TERMS, LISTINGS, PORTAL_TERMS, SOURCE, get_data, read_terms
from publish import publish, utc_now


class PublisherRules:
    """Apply the current product and any explicit legacy YouthOpp rules."""

    def __init__(self, body, current):
        self.current = current
        # The previous source used both bot product names; do not bypass an
        # explicit legacy publisher rule by changing the advertised token.
        legacy = re.search(r"^\s*user-agent\s*:\s*youthopp(?:\s*#.*)?\s*$",
                           body, re.I | re.M)
        self.legacy = Robots(body, agent="YouthOpp") if legacy else None
        self.delay = max(current.delay, self.legacy.delay if self.legacy else 0)

    def check(self, url):
        self.current.check(url)
        if self.legacy is not None:
            self.legacy.check(url)


def check_origin(client):
    print(f"Checking {client.host}", flush=True)
    response = client.check_access()
    return response


def apply_robots(client, response, timer):
    prior_delay = timer.robots_delay
    client.check_robots(response)
    client.rules = PublisherRules(response[0], client.rules)
    # The source has always used this minimum across its publisher family.
    timer.robots_delay = max(12.2, prior_delay, client.rules.delay)
    print(f"Read current robots.txt at {client.host}", flush=True)


def collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timer = RateLimit(previous.get("retry_at"), previous.get("rate_limit_strikes", 0))
    timer.collect_until = time.monotonic() + 120 * 60
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    stage = "http"
    try:
        # Keep a single publisher budget from the first robots response through
        # both reviewed terms pages, listings, details, redirects and retries.
        for terms in (CAREER_TERMS, PORTAL_TERMS):
            stage = "http"
            if timer.quota_interval and timer.quota_until > time.time():
                timer.retry_at = max(timer.retry_at, time.time() + timer.quota_interval)
            timer.quota_interval = None
            timer.quota_until = 0
            timer.explicit_delay = False
            client = Client(terms)
            client.limiter = timer
            response = check_origin(client)
            stage = "robots"
            apply_robots(client, response, timer)
            client.rules.check(terms)
            read_terms(client, terms)
        for seed in LISTINGS.values():
            client.rules.check(seed)
        stage = "get_data"
        profiles, withdrawn = get_data(client)
        result.update(profiles=profiles, withdrawn=withdrawn, state="success")
    except Exception as error:
        result.update(state="blocked" if isinstance(error, Blocked) else "failed",
                      stage=stage, error=" ".join(str(error).split())[:250])
    gap = timer.quota_interval or (0 if timer.explicit_delay else 30)
    result["retry_at"] = max(timer.retry_at, time.time() + max(timer.robots_delay, gap))
    result["rate_limit_strikes"] = timer.strikes
    return result


def report(result):
    line = f"Volkswagen — {result['state']}"
    if result["state"] == "success":
        line += f" — {result['record_count']} records stored"
    else:
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "volkswagen-group.json"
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
