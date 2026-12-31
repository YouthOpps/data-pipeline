"""Run the JobSearch refresh in the source workflow."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.rate_limit import CollectionStopped, collection_window
from common.robots import Blocked
from .get_data import CoverageGap, JobSearch, get_data
from .publish import SOURCE_ID, format_records, publish

ARTIFACT = SOURCE_ID + "-timing"


def collect(directory):
    inventory = {}
    records = []
    previous_records = []
    baseline = None
    previous = None
    timing_recovered = False
    interruption = None
    stage = "source snapshot"
    with collection_window() as window:
        client = JobSearch()
        limit = client.limiter
        try:
            baseline = data_source.snapshot(SOURCE_ID)
            previous = data_source.read(
                SOURCE_ID, baseline, "metadata.json", {}
            )
            timing.apply(limit, previous.get("timing", {}))
            previous_records = data_source.read(
                SOURCE_ID, baseline, "data.json", []
            )
            stage = "publisher timing"
            backup = timing.restore(421150898, ARTIFACT)
            timing.apply(limit, backup)
            timing_recovered = True
            stage = "HTTP access"
            window.check()
            response = client.check_access()
            stage = "robots"
            window.check()
            client.check_robots(response)
            stage = "collection"
            get_data(client, window, inventory)
        except Exception as error:
            interruption = error
        finally:
            if timing_recovered:
                limit.retry_at = limit.next_request_at(inventory=True)
                saved = timing.snapshot(limit)
                (directory / "timing.json").write_text(json.dumps(saved))
            else:
                # A fallback artifact could mask a longer unpublished wait.
                saved = None
                if previous is not None:
                    saved = previous.get("timing", {})

    if baseline is None:
        raise SystemExit(f"{stage} failed ({type(interruption).__name__})")
    checked = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    try:
        format_records(inventory, previous_records, checked, records)
    except Exception as error:
        detail = type(error).__name__
        if type(error) is RuntimeError:
            detail = str(error)
        failure = f"formatting failed ({detail})"
    else:
        failure = None

    if interruption is None:
        state = "failed" if failure else "success"
        message = failure or "Complete JobSearch inventory"
    else:
        state = "failed"
        if isinstance(interruption, Blocked):
            state = "blocked"
        elif not failure and records and isinstance(
                interruption, (CoverageGap, CollectionStopped)):
            state = "partial"
        detail = type(interruption).__name__
        if isinstance(interruption, RuntimeError):
            detail = str(interruption)
        message = f"{stage} {state} ({detail})"
        if failure:
            message += f"; {failure}"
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
