"""Check publisher access, collect the inventory and prepare publication."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from get_data import Publisher, get_data
from publish import SOURCE, format_records, metadata


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    output = Path(os.environ["GITHUB_OUTPUT"])
    attempt = timestamp()
    backup = timing.restore(378391272, SOURCE + "-timing-v1")
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    client = Publisher(backup, previous.get("timing", {}))
    step = "read previous data"
    state = "failed"
    records = None
    try:
        old = data_source.read(SOURCE, baseline, "data.json", [])
        step = "HTTP access"
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        inventory = get_data(client)
        step = "format"
        records = format_records(inventory, old, timestamp())
        state = "success"
        message = (
            f"Collected {len(inventory[1]) + 1} pages, {len(records)} records"
        )
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        reason = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError)):
            reason = str(error)
        message = f"{step} {state}: {reason}"
        print(message, flush=True)
        raise
    finally:
        waits = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(
            json.dumps(waits), encoding="utf8"
        )
        with output.open("a", encoding="utf8") as stream:
            print("timing=ready", file=stream)
        if state == "success" or previous.get("last_success_at"):
            info = metadata(previous, records, attempt, state, message, waits)
            result = {
                "baseline": baseline, "metadata": info, "records": records,
            }
            (directory / "result.json").write_text(
                json.dumps(result), encoding="utf8"
            )
            with output.open("a", encoding="utf8") as stream:
                print("publish=ready", file=stream)
    print(message)


if __name__ == "__main__":
    main()
