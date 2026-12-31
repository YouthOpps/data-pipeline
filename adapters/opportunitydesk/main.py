"""Run access, robots, collection and publication in a single Actions job."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.http_access import Blocked
from common.rate_limit import collection_window
from access import DeskClient
from get_data import ENTRY, SOURCE, WEBSITE, get_data
from publish import publish, utc_now


def collect(previous, backup, records):
    result = {"previous": previous, "attempt": utc_now(), "rows": {}}
    stage = "http"
    with collection_window() as window:
        client = DeskClient(WEBSITE, strikes=previous.get("rate_limit_strikes", 0))
        limiter = client.limiter
        timing.apply(limiter, previous, backup)
        try:
            window.check()
            response = client.check_access()
            stage = "robots"
            client.check_robots(response)
            client.rules.check(ENTRY)
            print("robots.txt permits the Opportunity Desk feed", flush=True)
            stage = "get_data"
            get_data(client, response[0], records, result["rows"], window)
            result["state"] = "success"
        except Exception as error:
            state = "partial" if result["rows"] else "failed"
            if isinstance(error, Blocked):
                state = "blocked"
            result.update(state=state,
                          stage=stage, error=" ".join(str(error).split())[:250])
        limiter.retry_at = max(limiter.retry_at, limiter.inventory_at,
                               limiter.next_request_at(inventory=True))
        result["timing"] = timing.snapshot(limiter)
    result["rows"] = list(result["rows"].values())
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
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        try:
            backup = timing.restore(378391285, "opportunitydesk-publisher-timing")
            if not isinstance(backup, dict):
                raise ValueError("Invalid publisher timing record")
        except Exception as error:
            # Unknown waits must survive for the next run. Skip publisher
            # access and timing upload, but still clean expired records.
            outcome = {
                "previous": previous, "attempt": utc_now(), "rows": [],
                "state": "failed", "stage": "timing",
                "error": f"Timing restore failed: {type(error).__name__}",
            }
        else:
            records = data_source.read(SOURCE, baseline, "data.json", [])
            outcome = collect(previous, backup, records)
            handoff.with_name("timing.json").write_text(
                json.dumps(outcome["timing"]), encoding="utf-8"
            )
        outcome["baseline"] = baseline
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
