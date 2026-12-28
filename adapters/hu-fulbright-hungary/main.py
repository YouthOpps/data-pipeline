"""Run the four collection stages and retain publisher timing on failure."""

import json
import os
from pathlib import Path

from common import data_source
from common import timing
from common.robots import Blocked
from get_data import Access, AdapterError, SOURCE_ID, get_data
from publish import format_records


def main():
    backup = timing.restore(378774441, SOURCE_ID + "-timing")
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    client = Access(backup, previous.get("timing", {}))
    records = []
    try:
        calls = get_data(client)
        client.stage = "formatting"
        client.path = SOURCE_ID
        records = format_records(calls, old)
        state = "success"
        message = f"Complete refresh retains {len(records)} records"
    except Blocked as error:
        state = "blocked"
        message = f"{client.stage} {client.path}: {error}"
    except Exception as error:
        state = "failed"
        cause = type(error).__name__
        if isinstance(error, (AdapterError, RuntimeError)):
            cause = str(error)
        message = f"{client.stage} {client.path}: {cause}"
    budget = timing.snapshot(client.limiter)
    Path(os.environ["RUNNER_TEMP"], "timing.json").write_text(
        json.dumps(budget), encoding="utf-8")
    print(state, message, flush=True)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"state={state}", file=output)
    handoff = dict(baseline=baseline, previous=previous, records=records,
                   state=state, message=message, budget=budget)
    Path(os.environ["RUNNER_TEMP"], "refresh.json").write_text(
        json.dumps(handoff), encoding="utf-8")


if __name__ == "__main__":
    main()
