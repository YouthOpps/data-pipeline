"""Run the SAIA collector and stage its result for the publication step."""

import json
import os
from pathlib import Path
from urllib.error import HTTPError

from common.data_source import read, snapshot
from common.robots import Blocked
from common.timing import restore, snapshot as timing_snapshot
from get_data import Catalogue, get_data, utc_now
from publish import SOURCE, format_records

SIBLING = "sk-national-scholarship-programme"


def collect():
    folder = Path(os.environ["RUNNER_TEMP"])
    head = snapshot(SOURCE)
    previous = read(SOURCE, head, "metadata.json", {})
    old = read(SOURCE, head, "data.json", [])
    sibling = dict(head, files={"metadata.json": True})
    try:
        other = read(SIBLING, sibling, "metadata.json", {})
    except HTTPError as error:
        if error.code != 404:
            raise
        other = {}
    client = Catalogue(
        previous.get("timing", {}), other.get("timing", {}),
        restore(379149745, SIBLING + "-publisher-timing"),
        restore(380684485, SOURCE + "-publisher-timing"),
    )
    attempt = utc_now()
    stage = "collection"
    try:
        pages = {}
        entries = get_data(client, pages)
        stage = "format"
        records = format_records(entries, pages, old)
        result = dict(state="success", records=records)
        print("Read", len(entries), "Published candidates", len(records))
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = type(error).__name__
        if isinstance(error, Blocked):
            reason = str(error)
        result = dict(state=state, error=reason, failure_stage=stage)
        print(state, stage, result["error"])
    finally:
        timing = timing_snapshot(client.limiter)
        (folder / "timing.json").write_text(json.dumps(timing))
    result.update(head=head, attempt=attempt, timing=timing)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    collect()
