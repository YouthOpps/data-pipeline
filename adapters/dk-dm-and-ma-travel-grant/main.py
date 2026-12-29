"""Run one DM collection or publish its formatted result in Actions."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .access import DMClient
from .get_data import get_data, SOURCE_ID
from .publish import format_records, publish, timestamp

TIMING_NAME = "dk-dm-and-ma-travel-grant-timing"


def collect(client, previous):
    client.stage = "HTTP access"
    response = client.check_access()
    client.stage = "robots"
    client.check_robots(response)
    client.stage = "collection"
    records = get_data(client)
    client.stage = "formatting"
    checked = timestamp()
    formatted = format_records(records, previous, checked)
    print(f"Read {len(records)}, excluded {len(records) - len(formatted)}, "
          f"formatted {len(formatted)}")
    return formatted, checked


def run():
    directory = Path(os.environ["RUNNER_TEMP"])
    client = DMClient()
    backup = timing.restore(378390315, TIMING_NAME)
    baseline = data_source.snapshot(SOURCE_ID)
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    timing.apply(client.limiter, backup, metadata.get("timing", {}))
    attempt = timestamp()
    records = []
    error = None
    try:
        records, checked = collect(client, previous)
        state = "success"
        message = f"Formatted {len(records)} DM programmes for publication"
    except Exception as exc:
        checked = timestamp()
        state = "blocked" if isinstance(exc, Blocked) else "failed"
        cause = str(exc) if isinstance(exc, (RuntimeError, ValueError)) else (
            type(exc).__name__
        )
        message = f"{client.stage}: {cause}"[:240]
        error = message
    finally:
        waits = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(waits), "utf-8")
    result = dict(
        baseline=baseline, metadata=metadata, records=records,
        state=state, checked=checked, attempt=attempt, message=message,
        error=error, timing=waits,
    )
    (directory / "dm-result.json").write_text(json.dumps(result), "utf-8")
    print(state, message)
    if error:
        raise SystemExit(1)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Use collect(client, previous) for local checks")
    if sys.argv[1:] == ["--publish"]:
        publish()
    else:
        run()
