"""Run BMW collection before creating publication credentials."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Client, get_data
from publish import SOURCE, format_records, now, publish

ARTIFACT = "de-bmw-group-timing"


def collect(folder):
    attempt = now()
    backup = timing.restore(385601295, ARTIFACT)
    client = Client(backup)
    state = "failed"
    step = "snapshot"
    records = None
    try:
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(client.limiter, previous.get("timing", {}))
        old = data_source.read(SOURCE, baseline, "data.json", [])
        step = "1 HTTP access"
        response = client.check_access()
        step = "2 robots"
        client.check_robots(response)
        step = "3 inventory"
        data = get_data(client)
        step = "4 formatting"
        records = format_records(data, old, now())
        message = f"Two complete inventories, {len(records)} vacancies collected"
        state = "success"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        reason = str(error) if isinstance(error, (Blocked, RuntimeError)) else (
            type(error).__name__
        )
        message = f"{step}: {reason}"
        if step == "snapshot":
            raise
    finally:
        waits = timing.snapshot(client.limiter)
        (folder / "timing.json").write_text(json.dumps(waits), "utf-8")
    print(state, message, flush=True)
    handoff = [baseline, previous, attempt, waits, records, state, message]
    (folder / "result.json").write_text(json.dumps(handoff), "utf-8")


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Only the main workflow can run this entry point")
    folder = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(folder)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads((folder / "result.json").read_text("utf-8"))
        publish(*result)
        if result[-2] != "success":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
