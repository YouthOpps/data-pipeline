"""Run the Commission refresh in two credential-separated Action steps."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Commission, get_data
from publish import SOURCE_ID, WARSAW, format_records, metadata, utc_now

ARTIFACT = "pl-fulbright-poland-timing-v1"
WORKFLOW = 378997972


def collect(directory):
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    saved = timing.restore(WORKFLOW, ARTIFACT)
    client = Commission(saved, previous.get("timing", {}))
    records = None
    state = "failed"
    message = "Incomplete collection"
    try:
        records = format_records(get_data(client), old)
        state = "success"
        message = "Complete refresh"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        message = f"{state}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError)):
            message += f" {error}"
        print(message)
        message = message[:350]
    finally:
        waits = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(waits))
    if records is None and not previous:
        raise RuntimeError(message)
    info = metadata(previous, attempt, state, message, records, waits)
    handoff = {"baseline": baseline, "metadata": info, "records": records}
    (directory / "refresh.json").write_text(
        json.dumps(handoff, ensure_ascii=False), encoding="utf-8"
    )


def publish(directory):
    result = json.loads((directory / "refresh.json").read_text("utf-8"))
    info = result["metadata"]
    files = {"metadata.json": info}
    if result["records"] is not None:
        files["data.json"] = result["records"]
    revision = data_source.commit(
        SOURCE_ID, result["baseline"], files, date_zone=WARSAW
    )
    info = files["metadata.json"]
    print(f"{info['state']} {revision} {info['record_count']} records. "
          f"{info['message']}")
    if info["state"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    location = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(location)
    elif sys.argv[1:] == ["publish"]:
        publish(location)
    else:
        raise SystemExit("Expected collect or publish")
