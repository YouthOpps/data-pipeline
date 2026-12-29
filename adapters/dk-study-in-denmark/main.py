"""Run access, robots, collection and publication in a single Actions job."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source
from common.http_access import Blocked, Client
from get_data import ENTRY, SOURCE, WEBSITE, get_data
from publish import publish, utc_now


def collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    client = Client(WEBSITE, retry_at=previous.get("retry_at"),
                    strikes=previous.get("rate_limit_strikes", 0))
    client.limiter.collect_until = time.monotonic() + 25 * 60
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        client.rules.check(ENTRY)
        print("robots.txt permits the scholarship directory", flush=True)
        stage = "get_data"
        result.update(rows=get_data(client), state="success")
    except Exception as error:
        result.update(state="blocked" if isinstance(error, Blocked) else "failed",
                      stage=stage, error=" ".join(str(error).split())[:250])
    result["retry_at"] = max(client.limiter.retry_at, time.time() + max(
        30, client.limiter.robots_delay, client.limiter.quota_interval or 0
    ))
    result["rate_limit_strikes"] = client.limiter.strikes
    return result


def report(result):
    line = f"Study in Denmark — {result['state']}"
    if result["state"] == "success":
        line += f" — {result['record_count']} records stored"
    else:
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "dk-study-in-denmark.json"
    if sys.argv[1:] == ["collect"]:
        outcome = collect()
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
