"""Format and atomically publish Fulbright Hungary's current calls."""

import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from common import data_source
from get_data import ATTRIBUTION, SOURCE_ID, SOURCE_URL, utc_now

# Identity continuity from the December 16 snapshot, before the #737 omission.
FIRST_SEEN = {
    "23263163912fe5430b6f00a2": "2026-10-08T17:41:38.476Z",
    "30f5c843ffb40ae0da52cd6a": "2026-10-08T17:41:38.476Z",
    "f4b2b67733189e4485d725e0": "2026-10-08T17:41:38.476Z",
    "a7b113f53b9804062bad27a8": "2026-12-16T23:25:28.645Z",
}
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at",
         "last_checked_at"}


def format_records(records, previous):
    """Preserve identity dates and change updated_at only for content edits."""
    prior = {row["id"]: row for row in previous}
    now = utc_now()
    result = []
    for row in sorted(records, key=lambda item: item["id"]):
        old = prior.get(row["id"], {})
        first = old.get("first_seen_at", FIRST_SEEN.get(row["id"], now))
        same = ({k: v for k, v in old.items() if k not in TIMES}
                == {k: v for k, v in row.items() if k not in TIMES})
        result.append(dict(
            row, created_at=old.get("created_at", first), first_seen_at=first,
            updated_at=old.get("updated_at", now) if same else now,
            last_seen_at=now, last_checked_at=now))
    return result


def metadata(previous, state, message, budget, count):
    now = utc_now()
    success = state == "success"
    return dict(
        display_name="Fulbright Hungary", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=SOURCE_URL, language="hu/en",
        publisher_country="HU", publisher_type="foundation",
        attribution=ATTRIBUTION, state=state,
        status="success" if success else "fail", last_attempt_at=now,
        last_checked_at=now if success else previous.get(
            "last_checked_at", previous["last_success_at"]),
        record_count=count,
        message=f"{message} retains {count} records" if success else message,
        error=None if success else message,
        last_success_at=now if success else previous["last_success_at"],
        timing=budget)


def publish(baseline, previous, records, state, message, budget):
    if state != "success" and not previous.get("last_success_at"):
        return
    count = len(records) if state == "success" else previous["record_count"]
    files = {"metadata.json": metadata(previous, state, message, budget, count)}
    if state == "success":
        files["data.json"] = records
        revision = data_source.commit(
            SOURCE_ID, baseline, files, date_zone=ZoneInfo("Europe/Budapest"))
        print("Published", revision, files["metadata.json"]["record_count"], "records")
    else:
        print("Published", data_source.commit(SOURCE_ID, baseline, files))


if __name__ == "__main__":
    path = Path(os.environ["RUNNER_TEMP"], "refresh.json")
    handoff = json.loads(path.read_text(encoding="utf-8"))
    publish(**handoff)
    raise SystemExit(int(handoff["state"] != "success"))
