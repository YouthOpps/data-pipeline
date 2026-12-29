"""Collect once, back up operational timing, then publish on Actions."""

import json
import os
import re
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Publisher, get_data
from publish import SOURCE, format_records, publish, timestamp


def collect(directory):
    client = Publisher()
    attempt = timestamp()
    backup = timing.restore(385743125, "gr-iky-timing")
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(client.limiter, backup, previous)
    old = data_source.read(SOURCE, baseline, "data.json", [])
    records = error = None
    stage = "collection"
    try:
        rows = get_data(client)
        stage = "formatting"
        records = format_records(rows, old, attempt)
        print(f"Read {len(rows)}, excluded {len(rows) - len(records)}, "
              f"formatted {len(records)}")
    except Exception as exc:
        outcome = "blocked" if isinstance(exc, Blocked) else "failed"
        if client.rules is None:
            stage = "robots"
        cause = re.sub(r"[?#]\S+|[\x00-\x1f]+", " ", str(exc))
        error = f"{outcome}: {stage} {client.path}: {cause[:240]}"
        print(error)
    finally:
        state = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(state))
    result = [baseline, previous, attempt, state, records, error]
    (directory / "iky-result.json").write_text(json.dumps(result))


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Production requires GitHub Actions")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        path = directory / "iky-result.json"
        result = json.loads(path.read_text())
        path.unlink()
        publish(*result)
        if result[-1]:
            raise SystemExit(1)
    else:
        raise ValueError("Expected collect or publish")


if __name__ == "__main__":
    main()
