"""Run the Tartu collection and publication steps in the ordinary Action."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from .get_data import Tartu, access, get_data
from .publish import SOURCE_ID, format_records, publish, utc_now

BACKUP = "tartu-operating-timing"


def collect():
    """Restore timing before contacting the publisher or writing a backup."""
    client = Tartu()
    saved = timing.restore(378390326, BACKUP)
    baseline = data_source.snapshot(SOURCE_ID)
    meta = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    timing.apply(client.limiter, saved, meta.get("timing", {}))
    client.limiter.collect_until = time.monotonic() + 6 * 3600 - 300
    result = {"baseline": baseline, "metadata": meta}
    step = "access and robots"
    try:
        if saved.get("blocked") or meta.get("timing", {}).get("blocked"):
            raise Blocked("Retained explicit publisher refusal")
        access(client)
        step = "collection"
        sections, pages = get_data(client)
        step = "formatting"
        previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
        records = format_records(sections, pages, previous, utc_now())
        result.update(
            state="success", records=records,
            message=f"Collected {len(records)} mobility opportunities",
        )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        detail = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError)):
            detail = str(error).split("?")[0][:160]
        result.update(state=state, message=f"{step}: {detail}", records=[])
    finally:
        result["timing"] = timing.snapshot(client.limiter)
        if result.get("state") == "blocked":
            result["timing"]["blocked"] = True
        Path("timing.json").write_text(
            json.dumps(result["timing"]), encoding="utf-8"
        )
    print(result["state"], result["message"])
    path = Path(os.environ["RUNNER_TEMP"]) / "tartu-result.json"
    path.write_text(json.dumps(result), encoding="utf-8")


def finish():
    """Use only the completed collection handoff, including on failure."""
    path = Path(os.environ["RUNNER_TEMP"]) / "tartu-result.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    publish(result["baseline"], result["metadata"], result["records"],
            result["state"], result["message"], result["timing"])
    if result["state"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Use the ordinary GitHub Action for publication")
    if sys.argv[1:] == ["collect"]:
        collect()
    elif sys.argv[1:] == ["publish"]:
        finish()
    else:
        raise SystemExit("Expected collect or publish")
