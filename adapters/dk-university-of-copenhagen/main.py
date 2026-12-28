"""Collect first, retain publisher timing, then publish on Actions."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import PublisherBudget, SOURCE_ID, get_data
from publish import format_records, publish

TIMING_NAME = SOURCE_ID + "-publisher-timing"


def collect(directory):
    """Prepare a disposable handoff without a publication credential."""
    budget = PublisherBudget()
    elapsed = time.time() - int(os.environ["COLLECTION_STARTED"])
    budget.collect_until = time.monotonic() + 6 * 3600 - elapsed - 120
    restored = timing.restore(378390320, TIMING_NAME)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    timing.apply(budget, restored, previous.get("timing", {}))
    result = {"baseline": baseline, "metadata": previous}
    try:
        result["records"] = format_records(get_data(budget), old)
        result["state"] = "success"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = f"Collection {state}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError)):
            message += f" ({error})"
        print(message)
        result.update(state=state, message=message)
    finally:
        result["timing"] = timing.snapshot(budget)
        (directory / "timing.json").write_text(
            json.dumps(result["timing"]), encoding="utf-8"
        )
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    (directory / "result.json").write_text(
        json.dumps(result, ensure_ascii=False), encoding="utf-8"
    )


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Use get_data and format_records for host checks")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(directory)
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
