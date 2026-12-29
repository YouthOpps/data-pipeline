"""Collect IPDJ without publication credentials, then publish separately."""

import json
import os
import re
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import (
    Publisher, SOURCE_ID, collect_details, get_data, read_html, utc_now,
)
from publish import format_records, publish

BACKUPS = ("ipdj-inventory", "ipdj-first", "ipdj-second")
ROOT = Path(os.environ["RUNNER_TEMP"])
RUN = [os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]]


def load_result(step):
    result = json.loads((ROOT / "ipdj-result.json").read_text("utf-8"))
    if result["run"] != RUN or result["step"] != step:
        raise ValueError("Unexpected IPDJ handoff")
    return result


def collect(step):
    if step:
        outcome = load_result(step - 1)
        if outcome["state"] != "pending":
            raise ValueError("No pending IPDJ collection")
    else:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        outcome = dict(
            baseline=baseline, previous=previous, attempt=utc_now(),
            records=[], failures=[], timing={}, run=RUN,
        )
    client = Publisher(
        outcome["previous"], outcome["timing"],
        *(timing.restore(378391600, name) for name in BACKUPS),
    )
    outcome["step"] = step
    stage = "access"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        stage = "collection"
        if not step:
            old = data_source.read(
                SOURCE_ID, baseline, "data.json", []
            )
            outcome["urls"], outcome["inventory_gaps"] = get_data(client, old)
            outcome["total"] = len(outcome["urls"])
            outcome["completed"] = 0
        else:
            urls = outcome["urls"]
            covered = outcome["completed"] + len(outcome["failures"])
            if len(urls) + covered != outcome["total"]:
                raise ValueError("Incomplete IPDJ detail plan")
            count = (len(urls) + 1) // 2 if step == 1 else len(urls)
            records, failures = collect_details(
                lambda url: read_html(client, url), urls[:count], client
            )
            outcome["records"].extend(records)
            outcome["failures"].extend(failures)
            outcome["completed"] += count - len(failures)
            outcome["urls"] = urls[count:]
            gaps = outcome["inventory_gaps"] + outcome["failures"]
            if step == 2 and gaps:
                raise RuntimeError(
                    f"{len(gaps)} unresolved inventory or detail gaps: {gaps[0]}"
                )
        state = "pending" if step < 2 else "success"
        message = f"Read {outcome['completed']} of {outcome['total']} details"
    except Blocked as error:
        state, message = "blocked", str(error)
    except Exception as error:
        state, message = "failed", f"{type(error).__name__}: {error}"
    finally:
        waits = timing.snapshot(client.limiter)
        output = Path(os.environ["RUNNER_TEMP"]) / "timing.json"
        output.write_text(json.dumps(waits), encoding="utf-8")
    if state != "success":
        message = re.sub(r"[?][^\s]+", "", message)
        message = f"{stage}: {' '.join(message.split())}"[:300]
    print(state, message)
    outcome.update(state=state, message=message, timing=waits)
    path = ROOT / "ipdj-result.json"
    path.write_text(json.dumps(outcome), encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"state={state}", file=output)


def finish():
    outcome = load_result(int(sys.argv[2]))
    if outcome["state"] == "success":
        try:
            if outcome["step"] != 2 or outcome["urls"] or (
                outcome["completed"] != outcome["total"]
            ):
                raise ValueError("Incomplete IPDJ coverage")
            old = data_source.read(
                SOURCE_ID, outcome["baseline"], "data.json", []
            )
            outcome["records"] = format_records(
                outcome["records"], old, outcome["attempt"], utc_now()
            )
            outcome["message"] += ", complete IPDJ collection"
        except Exception as error:
            outcome.update(
                state="failed", message=f"format: {type(error).__name__}"
            )
    elif outcome["state"] != "blocked":
        outcome["state"] = "failed"
    revision = publish(
        **{key: outcome[key] for key in (
            "baseline", "previous", "attempt", "state", "message", "timing",
            "records",
        )}
    )
    print(f"Publication revision {revision}")
    if outcome["state"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1] == "collect":
        collect(int(sys.argv[2]))
    elif sys.argv[1] == "publish":
        finish()
    else:
        sys.exit("Specify collect or publish")
