"""Run the OeAD collector and publication as separate Actions steps."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Publisher, get_data
from .publish import SOURCE, format_records, publish

ARTIFACT = "at-oead-ernst-mach-timing-v1"


def collect(directory):
    client = Publisher()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(
        client.limiter, metadata.get("timing", {}),
        timing.restore(378390045, ARTIFACT),
    )
    result = {
        "attempt": datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    }
    step = "HTTP access"
    try:
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        notices = get_data(client, previous)
        step = "formatting"
        records = format_records(notices, previous, datetime.now(timezone.utc))
        result.update(
            state="success", records=records,
            message=f"Checked {len(notices)} notices, retained {len(records)}",
        )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = (str(error) if isinstance(error, Blocked)
                  else type(error).__name__)
        result.update(state=state, message=f"{step}: {reason}")
    finally:
        result["timing"] = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(result["timing"]))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("timing_ready=true", file=output)
    print(result["state"], result["message"])
    handoff = [baseline, previous, metadata, result]
    (directory / "oead.json").write_text(json.dumps(handoff), encoding="utf-8")


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1] == "collect":
        collect(directory)
    elif sys.argv[1] == "publish":
        handoff = json.loads(
            (directory / "oead.json").read_text(encoding="utf-8")
        )
        publish(*handoff)
        if handoff[-1]["state"] != "success":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
