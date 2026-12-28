"""Run the JobSearch refresh in the source workflow."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from .get_data import JobSearch, get_data
from .publish import SOURCE_ID, format_records, publish

ARTIFACT = SOURCE_ID + "-timing"


def collect(directory):
    client = JobSearch()
    limit = client.limiter
    backup = timing.restore(421150898, ARTIFACT)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    timing.apply(limit, backup, previous.get("timing", {}))
    # Reserve time for the timing upload and publication in the Actions job.
    remaining = float(os.environ["JOB_END"]) - time.time()
    limit.collect_until = time.monotonic() + remaining - 300
    stage = "HTTP access"
    records = None
    state = "failed"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        stage = "collection"
        inventory = get_data(client)
        stage = "formatting"
        previous_records = data_source.read(
            SOURCE_ID, baseline, "data.json", []
        )
        checked = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        records = format_records(inventory, previous_records, checked)
        state = "success"
        message = f"Complete JobSearch inventory retains {len(records)} ads"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        detail = str(error) if type(error) in (Blocked, RuntimeError) else (
            type(error).__name__
        )
        message = f"{stage} {state} ({detail})"
    finally:
        saved = timing.snapshot(limit)
        (directory / "timing.json").write_text(json.dumps(saved))
    print(message)
    result = dict(baseline=baseline, previous=previous, records=records,
                  state=state, message=message, timing=saved)
    (directory / "result.json").write_text(json.dumps(result), encoding="utf-8")


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(json.loads((directory / "result.json").read_text(
            encoding="utf-8"
        )))
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
