"""Run anonymous collection and publication as separate Actions steps."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from .get_data import SOURCE, Publisher, get_data

ARTIFACT = "de-fulbright-germany-operating-timing"


def collect(directory):
    client = Publisher()
    attempt = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    # A failed restore must leave the previous operating backup authoritative.
    timing.apply(client.limiter, timing.restore(378390061, ARTIFACT))
    baseline = data_source.snapshot(SOURCE)
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(client.limiter, metadata.get("timing", {}))
    stage = "HTTP access"
    try:
        response = client.check_access()
        stage = "Robots"
        client.check_robots(response)
        stage = "Collection"
        result = dict(state="success", calls=get_data(client))
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = type(error).__name__
        if isinstance(error, Blocked):
            reason = str(error)
        if isinstance(error, RuntimeError) and str(error).startswith(
                ("HTTP ", "Publisher ", "/robots.txt:", "/stipendien/")):
            reason = str(error)
        result = dict(state=state, message=f"{stage}: {reason}")
        print(state, result["message"])
    finally:
        saved = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(saved))
    result["attempt"] = attempt
    (directory / "result.json").write_text(json.dumps(result), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("collect", "publish"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.step == "collect":
        collect(args.directory)
    else:
        from .publish import publish
        if not publish(args.directory):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
