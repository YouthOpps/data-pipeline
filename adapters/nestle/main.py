"""Run the Nestlé refresh, keeping publisher access separate from writes."""

import json
import os
from pathlib import Path
import sys

from adapters.nestle.get_data import get_data, Publisher, SOURCE_ID
from adapters.nestle.publish import format_records
from common import data_source, timing
from common.robots import Blocked


def main():
    backup = timing.restore(420478959, "nestle-timing")
    baseline = data_source.snapshot(SOURCE_ID)
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    client = Publisher(backup, metadata)
    stage = "access"
    try:
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        stage = "collection"
        raw = get_data(client)
        stage = "format"
        records = format_records(raw, previous)
        state = "success"
        message = f"Read {len(raw)} vacancies, prepared {len(records)} records"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        cause = str(error).split("?", 1)[0].splitlines()
        reason = cause[0] if cause else type(error).__name__
        message = f"{stage}: {type(error).__name__}: {reason}"[:400]
        records = []
    finally:
        path = Path(os.environ["RUNNER_TEMP"]) / "timing.json"
        path.write_text(json.dumps(timing.snapshot(client.limiter)))
    print(state, message)
    handoff = dict(baseline=baseline, metadata=metadata,
                   records=records, state=state, message=message,
                   stage=None if state == "success" else stage)
    Path(os.environ["RUNNER_TEMP"], "nestle.json").write_text(
        json.dumps(handoff), encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("ready=true", file=output)
    return state != "success"


if __name__ == "__main__":
    sys.exit(main())
