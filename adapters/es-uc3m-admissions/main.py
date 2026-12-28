"""Run the ordinary UC3M Action with separate collection and publication."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import SOURCE, Publisher, get_data
from publish import format_records, publish

ARTIFACT = "es-uc3m-admissions-timing"


def collect(directory):
    """Restore active limits before accessing the publisher."""
    client = Publisher()
    restored = timing.restore(421904773, ARTIFACT)
    timing.apply(client.limiter, restored)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(client.limiter, previous.get("timing", {}))
    old = data_source.read(SOURCE, baseline, "data.json", [])
    attempt = datetime.now(timezone.utc).isoformat()
    records = []
    try:
        pages = get_data(client)
        records = format_records(pages, old, datetime.now(timezone.utc))
        state, message = "success", "Validated official early admission"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = (str(error) if isinstance(error, (RuntimeError, ValueError))
                   else type(error).__name__)
        message = message.splitlines()[0][:240] if message else state
    finally:
        limits = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(limits), "utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    print(state, message, flush=True)
    handoff = [baseline, previous, records, state, message, attempt, limits]
    (directory / "result.json").write_text(json.dumps(handoff), "utf-8")


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Use the read-only collector for host checks")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads((directory / "result.json").read_text("utf-8"))
        publish(*result)
        if result[3] != "success":
            raise SystemExit(result[3])
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
