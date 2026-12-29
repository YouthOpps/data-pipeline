"""Run the grants.at refresh from the repository root."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import get_data, Publisher
from publish import format_records, publish, SOURCE, timestamp

BACKUP = "at-grants-at-timing"


def collect(folder):
    attempt = timestamp()
    backup = timing.restore(385560984, BACKUP)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    old = data_source.read(SOURCE, baseline, "data.json", [])
    client = Publisher(backup, previous.get("timing", {}))
    state = "failed"
    records = None
    step = "access and collection"
    try:
        data = get_data(client)
        step = "reconciliation and formatting"
        records = format_records(data, old, timestamp())
        state = "success"
        message = (f"Reconciled {len(data[0])} categories and "
                   f"{len(records)} programmes")
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, RuntimeError):
            message += f" ({error})"
    finally:
        waits = timing.snapshot(client.limiter)
        (folder / "timing.json").write_text(json.dumps(waits), encoding="utf-8")
    print(state, message, flush=True)
    result = dict(baseline=baseline, previous=previous, attempt=attempt,
                  state=state, message=message, records=records, timing=waits)
    (folder / "refresh.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(json.loads((directory / "refresh.json").read_text("utf-8")))
    else:
        raise SystemExit("Expected collect or publish")
