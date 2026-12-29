"""Run the FEBA Alumni collection and publication steps in Actions."""

import datetime as dt
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Publisher, get_data
from publish import SOURCE_ID, format_records, publish


def save(directory, name, value):
    path = directory / f"{name}.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"{name}=ready", file=output)


def collect(directory):
    """Restore timing before contact and save it even on collection failure."""
    client = Publisher()
    backup = timing.restore(378431598, "bg-feba-alumni-timing")
    timing.apply(client.limiter, backup)
    baseline = data_source.snapshot(SOURCE_ID)
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    timing.apply(client.limiter, metadata.get("timing", {}))
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    if not isinstance(previous, list):
        raise ValueError("Invalid previous FEBA records")
    step = "HTTP access"
    try:
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        posts = get_data(client)
        step = "formatting"
        checked = dt.datetime.now(dt.timezone.utc)
        records = format_records(posts, previous, checked)
        state = "success"
        message = f"Read {len(posts)}, submitted {len(records)}"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError)):
            message += f" ({error})"
        records = previous
    finally:
        saved = timing.snapshot(client.limiter)
        print(f"Publisher timing {saved}", flush=True)
        save(directory, "timing", saved)
    print(f"{state}: {message}", flush=True)
    result = dict(baseline=baseline, records=records, metadata=metadata,
                  state=state, message=message, timing=saved)
    save(directory, "result", result)
    return state == "success"


if __name__ == "__main__":
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise SystemExit("Use get_data and format_records for host checks")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        sys.exit(0 if collect(directory) else 1)
    if sys.argv[1:] == ["publish"]:
        result = json.loads((directory / "result.json").read_text("utf-8"))
        publish(**result)
    else:
        raise SystemExit("Expected collect or publish")
