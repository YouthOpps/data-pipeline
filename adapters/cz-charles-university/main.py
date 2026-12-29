"""Collect anonymously, save timing, then publish the complete source pair."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, Budget, Publisher, get_data,
)
from .publish import PRAGUE, format_records, utc_now

ARTIFACT = "charles-operating-timing"
WORKFLOW = 378390057


def read_previous():
    baseline = data_source.snapshot(SOURCE_ID)
    meta = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    records = data_source.read(SOURCE_ID, baseline, "data.json", [])
    return baseline, meta, records


def collect(folder):
    saved = timing.restore(WORKFLOW, ARTIFACT)
    baseline, meta, previous = read_previous()
    budget = Budget(saved, meta.get("timing", {}))
    # Leave room for the timing upload and the publication steps.
    budget.collect_until = time.monotonic() + 6 * 3600 - 300
    publisher = Publisher(budget)
    step = "HTTP access"
    state = "failed"
    attempt = utc_now()
    try:
        response = publisher.check_access()
        step = "robots"
        publisher.check_robots(response)
        publisher.policies[publisher.host] = publisher.rules
        publisher.physical_delay()
        step = "collection"
        pages = get_data(publisher)
        step = "formatting"
        records = format_records(pages, previous)
        print("Pages", len(pages), "records before retention", len(records))
        state = "success"
        message = f"Collected {len(pages)} funding pages and notices"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError)) and not isinstance(
            error, OSError
        ):
            message += " " + str(error)[:160]
        print(message)
    finally:
        saved = timing.snapshot(budget)
        (folder / "timing.json").write_text(json.dumps(saved))
    result = dict(
        display_name=ATTRIBUTION, attribution=ATTRIBUTION, source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        state=state, status="success" if state == "success" else "fail",
        last_attempt_at=attempt, last_checked_at=utc_now(), message=message,
        timing=saved,
    )
    files = {"metadata.json": result}
    if state == "success":
        result.update(
            last_success_at=result["last_checked_at"],
            record_count=len(records),
            error=None,
        )
        files["data.json"] = records
    elif meta.get("last_success_at"):
        result.update(
            last_success_at=meta["last_success_at"], record_count=len(previous),
            error=message,
        )
    else:
        return 1
    (folder / "result.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8"
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("ready=true", file=output)
    return int(state != "success")


def publish(folder):
    baseline, files = json.loads(
        (folder / "result.json").read_text(encoding="utf-8")
    )
    revision = data_source.commit(SOURCE_ID, baseline, files, date_zone=PRAGUE)
    print("Published", revision, "records", files["metadata.json"]["record_count"])


if __name__ == "__main__":
    folder = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        sys.exit(collect(folder))
    if sys.argv[1:] == ["publish"]:
        publish(folder)
    else:
        sys.exit("Expected collect or publish")
