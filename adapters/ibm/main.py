"""Run the IBM collection and publication steps in the ordinary Action."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from adapters.ibm.get_data import client_for, get_data
from adapters.ibm.publish import SOURCE_ID, format_records
from common import data_source, timing
from common.robots import Blocked

BACKUP = "ibm-publisher-timing-v1"


def now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def collect():
    """Restore timing before contact and back it up before authentication."""
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    backup = timing.restore(380775192, BACKUP)
    client = client_for(backup, metadata.get("timing", {}))
    attempt = now()
    state = "success"
    message = ""
    records = previous
    try:
        pages = get_data(client)
        records = format_records(pages, previous, attempt, now())
        message = f"Collected {len(records)} IBM programmes"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = str(error) if isinstance(error, RuntimeError) else (
            f"Collection failed with {type(error).__name__}"
        )
        print(f"{state}: {message}")
    finally:
        waits = timing.snapshot(client.limiter)
        Path("timing.json").write_text(json.dumps(waits), encoding="utf-8")
    result = dict(
        baseline=baseline, previous=metadata, records=records, state=state,
        attempt=attempt, checked=now(), message=message, waits=waits,
    )
    Path(os.environ["RUNNER_TEMP"], "ibm.json").write_text(
        json.dumps(result), encoding="utf-8"
    )


if __name__ == "__main__":
    collect()
