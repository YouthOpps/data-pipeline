"""Run the four collection stages and retain publisher timing before upload."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import CalendarClient, WEBSITE, get_data
from publish import SOURCE_ID, format_records, publish

ARTIFACT = "at-tu-graz-msc-selection-timing"
WORKFLOW = 421938207


def collect(directory):
    """Read the baseline and prepare a result without write credentials."""
    client = CalendarClient(WEBSITE)
    limiter = client.limiter
    restored = timing.restore(WORKFLOW, ARTIFACT)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    timing.apply(limiter, restored, previous.get("timing", {}))
    # Leave time for the timing upload before the six-hour runner limit.
    limiter.collect_until = time.monotonic() + 6 * 3600 - 300
    attempt = datetime.now(timezone.utc)
    checked = attempt
    failure = None
    records = []
    stage = "baseline"
    try:
        records = data_source.read(SOURCE_ID, baseline, "data.json", [])
        stage = "collection"
        windows = get_data(client)
        checked = datetime.now(timezone.utc)
        stage = "format"
        print("4. Format and publish")
        records = format_records(windows, records, checked)
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = type(error).__name__
        if isinstance(error, RuntimeError) or stage == "collection" and (
            type(error) is ValueError
        ):
            message = str(error)
        failure = (state, stage, message)
        print(f"{state} at {stage}: {message}")
    finally:
        waits = timing.snapshot(limiter)
        (directory / "timing.json").write_text(
            json.dumps(waits), encoding="utf-8"
        )
    result = {
        "baseline": baseline,
        "previous": previous,
        "records": records,
        "attempt": attempt.isoformat(),
        "checked_at": checked.isoformat(),
        "timing": waits,
        "failure": failure,
    }
    (directory / "result.json").write_text(json.dumps(result), encoding="utf-8")


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Run production through the source workflow")
    if os.environ.get("GRAZ_STAGE") == "collect":
        collect(directory)
        return
    if not os.environ.get("DATA_SOURCE_TOKEN"):
        raise RuntimeError("Missing data-source publication token")
    result = json.loads((directory / "result.json").read_text(encoding="utf-8"))
    for key in ("attempt", "checked_at"):
        result[key] = datetime.fromisoformat(result[key])
    publish(**result)
    if result["failure"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
