"""Refresh ONEK in the ordinary main workflow."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import AdapterError, get_data, Publisher
from .publish import format_records, SOURCE_ID, utc_now, write_snapshot

WORKFLOW = 380368061
TIMING = "cy-onek-youth-funds-timing"


def collect(folder):
    """Keep the timing backup independent of token creation and publication."""
    client = Publisher()
    attempt = utc_now()
    backup = timing.restore(WORKFLOW, TIMING)
    timing.apply(client.limiter, backup)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    timing.apply(client.limiter, previous.get("timing", {}))
    step = "HTTP access"
    records = old
    try:
        print("1. HTTP access")
        response = client.check_access()
        step = "robots"
        print("2. Robots and publisher restrictions")
        client.check_robots(response)
        step = "collection"
        print("3. Inventory")
        data = get_data(client)
        step = "formatting"
        print("4. Format and publish")
        records = format_records(data, old, attempt, utc_now())
        state = "success"
        message = f"Complete inventory: {len(records)} current opportunities"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError, AdapterError)):
            message += f" ({error})"
    finally:
        operating = timing.snapshot(client.limiter)
        (folder / "timing.json").write_text(
            json.dumps(operating), encoding="utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    print(f"{state}: {message}")
    result = dict(state=state, attempt=attempt, checked=utc_now(),
                  records=records, message=message, timing=operating,
                  baseline=baseline, previous=previous)
    (folder / "refresh.json").write_text(
        json.dumps(result, ensure_ascii=False), encoding="utf-8")


def publish(folder):
    result = json.loads((folder / "refresh.json").read_text(encoding="utf-8"))
    write_snapshot(result)
    if result["state"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise SystemExit("Use the source workflow for publication")
    directory = Path(os.environ["RUNNER_TEMP"])
    {"collect": collect, "publish": publish}[sys.argv[1]](directory)
