"""Format Copenhagen records and publish one atomic source update."""

from datetime import datetime
import json
from zoneinfo import ZoneInfo

from common import data_source
from get_data import (
    ATTRIBUTION,
    LANGUAGE,
    PUBLISHER_COUNTRY,
    PUBLISHER_TYPE,
    SOURCE_ID,
    SOURCE_URL,
    WEBSITE_URL,
    utc_now,
)


DATE_ZONE = ZoneInfo("Europe/Copenhagen")


def expiry_deadline(current, previous):
    """Keep a verified clock when the closure repeats only its local date."""
    if not current:
        return previous
    if not previous or len(current) != 10:
        return current
    try:
        instant = datetime.fromisoformat(previous)
    except ValueError:
        return current
    if instant.tzinfo and (
        instant.astimezone(DATE_ZONE).date().isoformat() == current
    ):
        return previous
    return current


def format_records(records, previous):
    """Preserve first sightings and distinguish a refresh from an edit."""
    old = {item["id"]: item for item in previous}
    current = {}
    for record in records:
        key = record["id"]
        if record["status"] == "expired" and key not in old:
            continue
        if key in current:
            raise ValueError("Duplicate opportunity identity")
        prior = old.get(key)
        if prior:
            if record["status"] == "expired":
                # An early closure may replace the full notice with a stub.
                deadline = expiry_deadline(
                    record["deadline"], prior.get("deadline")
                )
                record = {**prior, **record, "deadline": deadline}
            for field in ("created_at", "first_seen_at"):
                record[field] = prior[field]
            timestamps = {"last_seen_at", "last_checked_at", "updated_at"}
            if all(record[field] == prior.get(field)
                   for field in record.keys() - timestamps):
                record["updated_at"] = prior["updated_at"]
        current[key] = record
    print(f"Excluded {len(records) - len(current)} previously unseen expiries")
    return [current[key] for key in sorted(current)]


def metadata(previous, state, count, message, timing):
    now = utc_now()
    success = state == "success"
    return {
        "display_name": ATTRIBUTION,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "attribution": ATTRIBUTION,
        "state": state,
        "status": "success" if success else "fail",
        "last_attempt_at": now,
        "last_success_at": now if success else previous.get("last_success_at"),
        "last_checked_at": now if success else previous.get("last_checked_at"),
        "record_count": count,
        "message": message,
        "error": None if success else message,
        "timing": timing,
    }


def publish(directory):
    """Use the exact pre-collection baseline for success or failure."""
    result = json.loads((directory / "result.json").read_text("utf-8"))
    baseline = result["baseline"]
    previous = result["metadata"]
    state = result["state"]
    files = {}
    if state == "success":
        records = result["records"]
        count = len(records)
        files["data.json"] = records
        message = "Complete refresh"
    elif previous.get("last_success_at"):
        count = previous["record_count"]
        message = result["message"]
    else:
        raise RuntimeError("No previous successful pair")
    files["metadata.json"] = metadata(
        previous, state, count, message, result["timing"]
    )
    revision = data_source.commit(
        SOURCE_ID, baseline, files,
        date_zone=DATE_ZONE if state == "success" else None,
    )
    count = files["metadata.json"]["record_count"]
    print(f"{state}: {count} records at {revision}")
    if state != "success":
        raise SystemExit(1)
