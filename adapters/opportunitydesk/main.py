"""Run access, robots, collection and publication in a single Actions job."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.http_access import Blocked
from access import DeskClient
from get_data import ENTRY, SOURCE, WEBSITE, get_data
from publish import publish, utc_now


def collect(previous, backup, records, collect_until=float("inf")):
    client = DeskClient(WEBSITE, strikes=previous.get("rate_limit_strikes", 0))
    client.limiter.collect_until = collect_until
    timing.apply(client.limiter, previous, backup)
    result = {"previous": previous, "attempt": utc_now()}
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        client.rules.check(ENTRY)
        print("robots.txt permits the Opportunity Desk feed", flush=True)
        stage = "get_data"
        rows = get_data(client, response[0], records)
        result.update(rows=rows, state="success")
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        result.update(state=state,
                      stage=stage, error=" ".join(str(error).split())[:250])
    result["timing"] = timing.snapshot(client.limiter)
    return result


def report(result):
    line = f"Opportunity Desk — {result['state']}"
    if result["state"] != "success":
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        path = os.environ["GITHUB_STEP_SUMMARY"]
        with open(path, "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "opportunitydesk.json"
    if sys.argv[1:] == ["collect"]:
        # Reserve time for timing upload, token creation and publication.
        elapsed = time.time() - float(os.environ["JOB_STARTED"])
        collect_until = time.monotonic() + 6 * 3600 - elapsed - 20 * 60
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        backup = timing.restore(378391285, "opportunitydesk-publisher-timing")
        records = data_source.read(SOURCE, baseline, "data.json", [])
        outcome = collect(previous, backup, records, collect_until)
        outcome["baseline"] = baseline
        handoff.with_name("timing.json").write_text(
            json.dumps(outcome["timing"]), encoding="utf-8"
        )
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
