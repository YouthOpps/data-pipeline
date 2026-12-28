"""Collect and format TalTech awards before requesting publication access."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Client, get_data
from .publish import SOURCE, format_records, publish


def collect(directory):
    backup = timing.restore(378390324, "ee-taltech-timing-v1")
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    client = Client(metadata, metadata.get("timing", {}), backup)
    result = {"attempt": datetime.now(timezone.utc).isoformat()}
    step = "HTTP access"
    try:
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        awards = get_data(client)
        step = "formatting"
        records = format_records(awards, previous, datetime.now(timezone.utc))
        result.update(
            state="success", records=records,
            message=f"Checked {len(awards)} awards, retained {len(records)}",
        )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = str(error) if isinstance(error, (Blocked, RuntimeError)) \
            else type(error).__name__
        result.update(state=state, message=f"{step}: {reason}")
    finally:
        result["timing"] = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(result["timing"]))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    print(result["state"], result["message"])
    handoff = [baseline, previous, metadata, result]
    (directory / "taltech.json").write_text(json.dumps(handoff))


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1] == "collect":
        collect(directory)
    elif sys.argv[1] == "publish":
        handoff = json.loads((directory / "taltech.json").read_text())
        publish(*handoff)
        if handoff[-1]["state"] != "success":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
