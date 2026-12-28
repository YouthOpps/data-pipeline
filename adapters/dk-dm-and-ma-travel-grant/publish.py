"""Format DM records and publish a single atomic source pair."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

from common import data_source
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def format_records(records, previous, checked):
    old = {item["id"]: item for item in previous}
    instant = datetime.fromisoformat(checked)
    # DM supplies no closing clock or zone. Keep the date through UTC-12.
    today = (instant - timedelta(hours=12)).date().isoformat()
    local_day = instant.date().isoformat()
    result = []
    for item in records:
        windows = item["application_windows"]
        if windows and all(w["deadline"] < today for w in windows):
            continue
        record = dict(item)
        record["status"] = "open" if any(
            w["opening"] and w["opening"] <= local_day
            and today <= w["deadline"]
            for w in windows
        ) else "unknown"
        prior = old.get(record["id"], {})
        created = prior.get("created_at", checked)
        record.update(
            created_at=created,
            first_seen_at=prior.get("first_seen_at", created),
        )
        unchanged = all(prior.get(k) == v for k, v in record.items())
        record.update(
            last_seen_at=checked,
            last_checked_at=checked,
            updated_at=prior.get("updated_at", checked) if unchanged
            else checked,
        )
        if len(record["summary"].encode("utf-16-le")) > 1200:
            raise ValueError("Summary exceeds site limit")
        result.append(record)
    return sorted(result, key=lambda record: record["id"])


def publish():
    """Publish only after the workflow has saved the operational timing."""
    directory = Path(os.environ["RUNNER_TEMP"])
    result = json.loads((directory / "dm-result.json").read_text("utf-8"))
    baseline = result["baseline"]
    previous = result["metadata"]
    state = result["state"]
    checked = result["checked"]
    records = result["records"]
    if state != "success" and not baseline["files"]:
        return
    metadata = dict(
        display_name="DM", source=SOURCE_ID, source_url=SOURCE_URL,
        website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, state=state,
        status="success" if state == "success" else "fail",
        last_attempt_at=result["attempt"], last_checked_at=checked,
        last_success_at=result["attempt"] if state == "success"
        else previous["last_success_at"],
        record_count=len(records) if state == "success"
        else previous["record_count"],
        message=result["message"], error=result["error"],
        timing=result["timing"],
    )
    files = {"metadata.json": metadata}
    if state == "success":
        files["data.json"] = records
    print("Published", data_source.commit(SOURCE_ID, baseline, files))
