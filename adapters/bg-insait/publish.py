"""Format the complete inventory and publish one atomic source pair."""

from datetime import datetime, timezone

from common import data_source
from .get_data import SOURCE_ID, SOURCE_URL, WEBSITE_URL, ATTRIBUTION


def now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def format_records(records, old, attempt, checked):
    prior = {record["id"]: record for record in old}
    temporal = {
        "created_at", "updated_at", "first_seen_at",
        "last_seen_at", "last_checked_at",
    }
    result = {}
    for record in records:
        key = record["id"]
        before = prior.get(key, {})
        if record["status"] == "expired":
            if not before:
                continue
            record["deadline"] = record["deadline"] or before.get("deadline")
            if not record["deadline"]:
                continue
        if key in result or not record["title"] or not record["summary"]:
            raise ValueError("Duplicate or incomplete opportunity")
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
        result[key] = record
    return [result[key] for key in sorted(result)]


def publish(baseline, previous, records, attempt, timing, state, error):
    if error and not baseline["files"]:
        return
    metadata = dict(
        previous, source=SOURCE_ID, display_name="INSAIT",
        name="INSAIT — public research, recruitment and EXPLORER programmes",
        website_url=WEBSITE_URL, source_url=SOURCE_URL,
        language="en", publisher_country="BG", publisher_type="university",
        attribution=ATTRIBUTION, last_attempt_at=attempt,
        last_checked_at=now(), timing=timing,
        state=state, status="fail" if error else "success",
        error=error, message=error or f"Validated {len(records)} opportunities",
    )
    files = {"metadata.json": metadata}
    if not error:
        metadata.update(last_success_at=attempt, record_count=len(records))
        files["data.json"] = records
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY
    )
    print(revision)
    if not error:
        print(f"Published {files['metadata.json']['record_count']} opportunities")
