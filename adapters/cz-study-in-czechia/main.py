"""Collect first, save publisher timing, then publish with the Action token."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import AdapterError, SOURCE_ID, get_data, utc_now
from .publish import format_records, publish
from .publisher import DetailUnavailable, ORIGINS, Publisher

BACKUPS = (
    (378390058, "cz-dzs-publisher-timing"),
    (378390060, "cz-study-in-czechia-publisher-timing"),
)


def collect(directory):
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    sibling = data_source.read(
        "cz-dzs", {"head": baseline["head"], "files": {"metadata.json": None}},
        "metadata.json", {},
    )
    publisher = Publisher(
        previous.get("timing", {}), sibling.get("timing", {}),
        *(timing.restore(*backup) for backup in BACKUPS),
    )
    records = None
    try:
        stage = "Access and robots"
        publisher.check(ORIGINS[0])
        stage = "Catalogue and details"
        raw = get_data(publisher)
        stage = "Formatting"
        records = format_records(raw, old, attempt, utc_now())
        state = "success"
        message = f"Complete three-scope catalogue, {len(records)} current"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = f"{stage}: {type(error).__name__}"
        if isinstance(error, (AdapterError, Blocked, DetailUnavailable)):
            message = f"{message}: {error}"[:400]
    observed = timing.snapshot(publisher.budget)
    print(state, message, observed)
    (directory / "timing.json").write_text(json.dumps(observed), "utf-8")
    result = dict(
        baseline=baseline, previous=previous, records=records,
        attempt=attempt, state=state, message=message, timing=observed,
    )
    (directory / "result.json").write_text(json.dumps(result), "utf-8")


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads((directory / "result.json").read_text("utf-8"))
        publish(**result)
        if result["state"] != "success":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
