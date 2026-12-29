"""Run the Qualcomm collector and publish only through its production Action."""

import json
import os
from pathlib import Path
import sys
import time

from adapters.qualcomm.get_data import SOURCE_ID, get_data, make_client
from adapters.qualcomm.publish import format_records, publish
from common import data_source, timing
from common.robots import Blocked


def collect(client, previous):
    rows, excluded = get_data(client)
    client.stage = "formatting"
    records = format_records(rows, previous)
    if len(rows) > len(records):
        excluded["expired listing"] = len(rows) - len(records)
    message = f"US early-career scan formatted {len(records)}"
    if excluded:
        reasons = ", ".join(f"{key} {count}" for key, count in sorted(
            excluded.items()))
        message += f". Excluded {reasons}"
    return records, message


def stage(directory):
    started = time.monotonic()
    client = make_client(timing.restore(442499873, "qualcomm-timing"))
    client.limiter.collect_until = started + 6 * 3600 - 180
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    timing.apply(client.limiter, previous.get("timing", {}))
    records = old
    try:
        records, message = collect(client, old)
        state = "success"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = (str(error) if isinstance(error, RuntimeError)
                   else type(error).__name__)
        message = f"{client.stage} {message}"
        print(message, file=sys.stderr)
    finally:
        (directory / "timing.json").write_text(
            json.dumps(timing.snapshot(client.limiter)), encoding="utf-8")
    print(state, message)
    outcome = [baseline, previous, records, state, message,
               timing.snapshot(client.limiter)]
    (directory / "publication.json").write_text(
        json.dumps(outcome), encoding="utf-8")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Publication requires the production workflow")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        stage(directory)
        return 0
    if sys.argv[1:] != ["publish"]:
        raise SystemExit("Expected collect or publish")
    handoff = directory / "publication.json"
    try:
        outcome = json.loads(handoff.read_text(encoding="utf-8"))
        publish(*outcome)
        return 0 if outcome[3] == "success" else 1
    finally:
        handoff.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
