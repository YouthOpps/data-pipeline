"""Format a complete WBI refresh and publish its source pair."""

from datetime import datetime
from urllib.parse import urlsplit

from common import data_source
from get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, utc_now,
)

TIMESTAMPS = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}


def format_records(records, previous, attempt, checked, closures):
    prior = {row["id"]: row for row in previous}
    now = datetime.fromisoformat(checked)
    today = now.astimezone(data_source.LATEST_DAY).date()
    result = {}
    for row in records:
        path = urlsplit(row["url"]).path
        if not row["title"].strip() or len(row["summary"]) > 600:
            raise ValueError(f"{path}: missing title or overlong summary")
        deadline = row["deadline"]
        if deadline:
            # Unknown closing timezone follows the website's UTC-12 bound.
            try:
                end = datetime.fromisoformat(deadline)
            except ValueError as error:
                raise ValueError(f"{path}: invalid deadline") from error
            if end.tzinfo is None:
                elapsed = today > end.date()
            else:
                elapsed = now >= end
            if elapsed:
                print("Expired", row["id"], deadline)
                if row["id"] not in prior:
                    continue
                row = dict(row, status="expired")
        key = row["id"]
        if key in result:
            raise ValueError(f"{path}: duplicate WBI opportunity identity")
        result[key] = dict(row, summary_language="en")
    # Current calls already include reconciled programme aliases.
    matches = {marker: [] for marker in closures}
    for old in prior.values():
        evidence = old.get("classification", {}).get("evidence", [])
        for marker in evidence:
            if marker in matches:
                matches[marker].append(old)
                break
    for marker, rows in matches.items():
        for old in rows:
            key = old["id"]
            if key in result:
                continue
            deadline = old.get("deadline")
            if len(rows) == 1 and (
                not deadline or old.get("status") != "expired"
            ):
                deadline = closures[marker] or deadline
            if deadline:
                result[key] = dict(old, status="expired", deadline=deadline)
    for key, row in result.items():
        old = prior.get(key, {})
        unchanged = all(
            old.get(field) == value for field, value in row.items()
            if field not in TIMESTAMPS
        )
        result[key] = dict(
            row, created_at=old.get("created_at", attempt),
            first_seen_at=old.get("first_seen_at", attempt),
            updated_at=old.get("updated_at", attempt) if unchanged else attempt,
            last_seen_at=attempt, last_checked_at=checked,
        )
    return [result[key] for key in sorted(result)]


def publish(attempt, timing, records=None, failure=None, closures=None):
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    if previous and previous.get("source") != SOURCE_ID:
        raise ValueError("Wrong WBI source metadata")
    files = {}
    metadata = dict(
        previous, last_attempt_at=attempt, timing=timing,
        display_name="Wallonie-Bruxelles International", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION,
    )
    format_failed = False
    if not failure:
        checked = utc_now()
        try:
            result = format_records(
                records, old, attempt, checked, closures or {}
            )
        except Exception as error:
            format_failed = True
            cause = str(error) if isinstance(error, ValueError) else (
                type(error).__name__
            )
            failure = dict(
                state="failed", stage="format", message=f"Format: {cause}"
            )
            print(failure["message"])
    if failure:
        if not previous.get("last_success_at"):
            raise SystemExit(1)
        metadata.update(
            status="fail", state=failure["state"], error=failure["message"],
            message=failure["message"], failure_stage=failure["stage"],
            record_count=len(old),
        )
    else:
        files["data.json"] = result
        metadata.pop("failure_stage", None)
        metadata.update(
            status="success", state="success", last_success_at=attempt,
            last_checked_at=checked, record_count=len(result), error=None,
            message="WBI inventory complete",
        )
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE_ID, baseline, files,
        date_zone=None if failure else data_source.LATEST_DAY,
    )
    print("Published", files["metadata.json"]["record_count"], revision)
    if format_failed:
        raise SystemExit(1)
