"""Run collection and save publisher timing before publication."""

import json
import os
import sys
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from get_data import Publisher, SOURCE_ID, get_data
from publish import format_records, publish, timestamp

TIMING_NAME = "dk-fulbright-center-timing"


def collect(client):
    print("1. Check publisher access")
    response = client.check_access()
    print("2. Evaluate robots rules")
    client.check_robots(response)
    print("3. Discover programmes")
    return get_data(client)


def main():
    handoff = Path(os.environ["HANDOFF_PATH"])
    if sys.argv[1:] == ["--publish"]:
        publish(**json.loads(handoff.read_text()))
        return
    attempt = timestamp()
    client = Publisher()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    timing.apply(
        client.limiter, previous, timing.restore(378390318, TIMING_NAME)
    )
    failure = None
    records = None
    step = "Collection"
    try:
        pages = collect(client)
        step = "Formatting"
        print("4. Format programmes")
        old = data_source.read(SOURCE_ID, baseline, "data.json", [])
        records = format_records(pages, old, timestamp())
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = f"{step}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError, ValueError)):
            reason += f" — {str(error).split('?')[0][:180]}"
        failure = state, reason
        print(state, reason)
    waits = timing.snapshot(client.limiter)
    Path(os.environ["TIMING_PATH"]).write_text(json.dumps(waits))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print("timing_ready=true", file=output)
    handoff.write_text(json.dumps(dict(
        baseline=baseline, previous=previous, attempt=attempt, timing=waits,
        records=records, failure=failure,
    )))
    if failure:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
