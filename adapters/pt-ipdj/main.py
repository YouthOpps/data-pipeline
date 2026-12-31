"""Collect IPDJ without publication credentials, then publish separately."""

import json
import os
import re
from pathlib import Path
import sys

from common import data_source, timing
from common.rate_limit import CollectionStopped, collection_window
from common.robots import Blocked
from get_data import (
    Publisher, SOURCE_ID, collect_details, detail_order, get_data, read_html, utc_now,
)
from publish import prepare, publish

BACKUPS = ("ipdj-inventory", "ipdj-first", "ipdj-second")
ROOT = Path(os.environ["RUNNER_TEMP"])
RUN = [os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]]


def scan(client, window, old, outcome):
    """Use one collection budget from robots through the last detail."""
    window.check()
    response = client.check_access()
    client.check_robots(response)
    details, gaps = get_data(client, old)
    outcome["failures"].extend(gaps)
    outcome["total"] = len(details)
    ordered = detail_order(details, outcome["cursor"])
    collect_details(
        lambda url: read_html(client, url), ordered, client, window, outcome
    )
    if outcome["failures"]:
        return "partial", f"{len(outcome['failures'])} inventory or detail gaps"
    if outcome["completed"] != outcome["total"]:
        return "partial", "Incomplete detail coverage"
    return "success", "Complete IPDJ collection"


def collect():
    with collection_window() as window:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        outcome = dict(
            baseline=baseline, previous=previous, attempt=utc_now(), run=RUN,
            records=[], failures=[], withdrawn=[], completed=0, total=None,
            cursor=previous.get("detail_cursor"),
        )
        client = Publisher(previous)
        restored = False
        try:
            for name in BACKUPS:
                window.check()
                timing.apply(client.limiter, timing.restore(378391600, name))
            restored = True
            old = data_source.read(SOURCE_ID, baseline, "data.json", [])
            state, message = scan(client, window, old, outcome)
        except Blocked as error:
            state, message = "blocked", str(error)
        except CollectionStopped as error:
            state, message = "partial", str(error)
        except Exception as error:
            state, message = "failed", f"{type(error).__name__}: {error}"
        finally:
            limit = client.limiter
            limit.retry_at = max(
                limit.retry_at, limit.next_request_at(inventory=True)
            )
            waits = timing.snapshot(limit)
    message = re.sub(r"[?][^\s]+", "", message)
    coverage = (
        f"Read {outcome['completed']} of {outcome['total']} details"
        if outcome["total"] is not None else "Inventory incomplete"
    )
    message = f"{coverage}. {' '.join(message.split())}"[:300]
    print(state, message)
    outcome.update(state=state, message=message, timing=waits)
    # Never replace the newest authoritative backup with a partial restore.
    if restored:
        (ROOT / "timing.json").write_text(json.dumps(waits), encoding="utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("timing_ready=true", file=output)
    (ROOT / "ipdj-result.json").write_text(json.dumps(outcome), encoding="utf-8")


def finish():
    outcome = json.loads((ROOT / "ipdj-result.json").read_text("utf-8"))
    if outcome["run"] != RUN:
        raise ValueError("Unexpected IPDJ handoff")
    old = data_source.read(SOURCE_ID, outcome["baseline"], "data.json", [])
    prepare(outcome, old, utc_now())
    revision = publish(
        **{key: outcome[key] for key in (
            "baseline", "previous", "attempt", "state", "message", "timing",
            "records", "cursor",
        )}
    )
    print(f"Publication revision {revision}")
    if outcome["state"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect()
    elif sys.argv[1] == "publish":
        finish()
    else:
        sys.exit("Specify collect or publish")
