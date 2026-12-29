"""Run the ordinary INSAIT collection and publication stages."""

import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

from common import data_source, timing
from common.robots import Blocked
from .get_data import Publisher, SOURCE_ID, get_data
from .publish import format_records, now, publish


def collect(directory):
    attempt = now()
    publisher = Publisher()
    stage = "restore timing"
    error = None
    state = "success"
    records = None
    restored = False
    try:
        backup = timing.restore(378390055, "bg-insait-timing")
        timing.apply(publisher.limit, backup)
        stage = "read previous snapshot"
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        timing.apply(publisher.limit, previous.get("timing", {}))
        old = data_source.read(SOURCE_ID, baseline, "data.json", [])
        restored = True
        stage = "access and robots"
        if publisher.limit.retry_at > time.time():
            raise RuntimeError("Publisher cooldown is still active")
        publisher.access()
        stage = "collect"
        inventory = get_data(publisher)
        stage = "format"
        records = format_records(inventory, old, attempt, now())
        print(f"Read {len(inventory)} records, formatted {len(records)} candidates")
    except Exception as exc:
        state = "blocked" if isinstance(exc, Blocked) else "failed"
        path = urlsplit(publisher.path).path
        reason = type(exc).__name__
        if isinstance(exc, (Blocked, RuntimeError, ValueError)):
            reason += " " + str(exc).split("?")[0][:160]
        error = f"{stage} {path} {reason}".strip()
        print(error)
        if not restored:
            return 1
    waits = timing.snapshot(publisher.limit)
    (directory / "timing.json").write_text(
        json.dumps(waits), encoding="utf-8"
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("timing_ready=true", file=output)
    if not error or previous.get("last_success_at"):
        result = dict(
            baseline=baseline, previous=previous, records=records,
            attempt=attempt, timing=waits, error=error, state=state,
        )
        (directory / "insait-result.json").write_text(
            json.dumps(result), encoding="utf-8"
        )
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print("ready=true", file=output)
    return int(error is not None)


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        return collect(directory)
    if sys.argv[1:] == ["publish"]:
        result = (directory / "insait-result.json").read_text(encoding="utf-8")
        publish(**json.loads(result))
        return 0
    raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    sys.exit(main())
