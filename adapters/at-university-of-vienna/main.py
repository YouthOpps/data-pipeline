"""Run Vienna's collection and publication steps in GitHub Actions."""

import json
import os
from pathlib import Path
import sys

from common import data_source, robots, timing
from get_data import Pacing, SOURCE_ID, get_data
from publish import format_records, metadata, utc_now

ARTIFACT = "at-university-of-vienna-operating-timing"


def collect():
    limiter = Pacing()
    timing.apply(limiter, timing.restore(378390048, ARTIFACT))
    baseline = previous = None
    step = "Reading previous snapshot"
    try:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(
            SOURCE_ID, baseline, "metadata.json", {}
        )
        timing.apply(limiter, previous.get("timing", {}))
        old = data_source.read(SOURCE_ID, baseline, "data.json", [])
        step = "Access, robots and collection"
        print(step)
        allocations = get_data(limiter)
        step = "Formatting allocations"
        print(step)
        records = format_records(allocations, old, utc_now())
        result = metadata(previous, timing.snapshot(limiter), len(records))
        pair = {"data.json": records, "metadata.json": result}
    except Exception as error:
        reason = f"{step}: {type(error).__name__}"
        if isinstance(error, robots.Blocked):
            reason = str(error)
        print(reason)
        if not previous or not baseline["files"]:
            raise
        state = "blocked" if isinstance(error, robots.Blocked) else "failed"
        result = metadata(
            previous, timing.snapshot(limiter), previous["record_count"],
            state, reason
        )
        pair = {"metadata.json": result}
    finally:
        path = Path(os.environ["RUNNER_TEMP"]) / "timing.json"
        path.write_text(
            json.dumps(timing.snapshot(limiter)), encoding="utf-8"
        )
    Path(os.environ["RUNNER_TEMP"], "vienna.json").write_text(
        json.dumps({"baseline": baseline, "pair": pair}), encoding="utf-8"
    )


def publish():
    path = Path(os.environ["RUNNER_TEMP"], "vienna.json")
    payload = json.loads(path.read_text(encoding="utf-8"))
    pair = payload["pair"]
    try:
        revision = data_source.commit(
            SOURCE_ID, payload["baseline"], pair,
            date_zone=data_source.LATEST_DAY
        )
    except Exception as error:
        print("Publication failed:", type(error).__name__)
        raise SystemExit(1) from None
    print("Publication", revision)
    print(pair["metadata.json"]["message"])
    if pair["metadata.json"]["state"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Publication requires GitHub Actions")
    if sys.argv[1:] == ["collect"]:
        collect()
    elif sys.argv[1:] == ["publish"]:
        publish()
    else:
        raise SystemExit("Expected collect or publish")
