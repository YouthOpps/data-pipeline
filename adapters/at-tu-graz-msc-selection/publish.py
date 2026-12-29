"""Format the selection calendar and publish the source pair."""

from calendar import month_name
from datetime import timezone
from zoneinfo import ZoneInfo

from common import data_source
from get_data import ENTRY, WEBSITE

SOURCE_ID = "at-tu-graz-msc-selection"
SOURCE_URL = ENTRY
DISPLAY_NAME = "Graz University of Technology"
VIENNA = ZoneInfo("Europe/Vienna")
TIMESTAMPS = (
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
)


def checked_time(value):
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def day_label(day):
    return f"{day.day} {month_name[day.month]} {day.year}"


def record_id(cohort):
    return f"{SOURCE_ID}-{cohort}-{(cohort + 1) % 100:02d}"


def format_record(cohort, opening, deadline, checked_at):
    stamp = checked_time(checked_at)
    current_day = checked_at.astimezone(VIENNA).date()
    if current_day > deadline:
        status = "expired"
    elif current_day >= opening:
        status = "open"
    else:
        status = "unknown"
    cycle = f"{cohort}/{(cohort + 1) % 100:02d}"
    return {
        "id": record_id(cohort),
        "title": (
            f"TU Graz master's admissions with a selection procedure {cycle}"
        ),
        "url": SOURCE_URL,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": (
            f"TU Graz lists {day_label(opening)} to {day_label(deadline)} "
            "for registration and document upload for the master's selection "
            "procedure. The route applies to programmes that require selection "
            "and to applicants who need to complete it. Check the official "
            "page for programmes, exemptions and document requirements."
        ),
        "tags": ["masters", "admissions", "international-students"],
        "location": "Graz, Austria",
        "deadline": deadline.isoformat(),
        "language": "en",
        "category": "other",
        "categories": ["other"],
        "kind": "opportunity",
        "host_countries": ["AT"],
        "eligible_countries": [],
        "publisher_country": "AT",
        "status": status,
        "classification": {
            "method": "publisher-admissions-calendar",
            "status": "unknown",
            "evidence": [
                "TU Graz dates and deadlines for master's programmes "
                "requiring selection"
            ],
        },
        **dict.fromkeys(TIMESTAMPS, stamp),
    }


def format_records(windows, previous, checked_at):
    """Keep confirmed closures and elapsed periods only for published years."""
    old = {item["id"]: item for item in previous}
    records = []
    for year, (dates, closed) in windows.items():
        prior = old.get(record_id(year))
        if closed and not prior:
            continue
        if dates:
            record = format_record(year, *dates, checked_at)
        else:
            # The registration notice replaced the dates for this cohort.
            if not prior.get("deadline"):
                continue
            record = dict(prior)
            record.update(dict.fromkeys(TIMESTAMPS, checked_time(checked_at)))
        if closed:
            record["status"] = "expired"
        if record["status"] == "expired" and not prior:
            continue
        if prior:
            record["created_at"] = prior["created_at"]
            record["first_seen_at"] = prior["first_seen_at"]
            if all(
                prior.get(key) == value for key, value in record.items()
                if key not in TIMESTAMPS
            ):
                record["updated_at"] = prior["updated_at"]
        records.append(record)
    return records


def publish(baseline, previous, records, attempt, checked_at, timing, failure):
    """Only update metadata on a failed refresh with a last-good pair."""
    if failure and not baseline["files"]:
        return
    state, stage, message = failure or (
        "success", None, f"Collected {len(records)} selection records"
    )
    metadata = {
        "display_name": DISPLAY_NAME,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE,
        "language": "en",
        "publisher_country": "AT",
        "publisher_type": "university",
        "attribution": DISPLAY_NAME,
        "status": "fail" if failure else "success",
        "state": state,
        "last_attempt_at": checked_time(attempt),
        "last_success_at": (
            previous.get("last_success_at") if failure
            else checked_time(attempt)
        ),
        "last_checked_at": (
            previous.get("last_checked_at") if failure
            else checked_time(checked_at)
        ),
        "record_count": previous["record_count"] if failure else len(records),
        "message": message,
        "failure_stage": stage,
        "error": message if failure else None,
        "timing": timing,
    }
    files = {"metadata.json": metadata}
    if not failure:
        files["data.json"] = records
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=None if failure else VIENNA
    )
    count = files["metadata.json"]["record_count"]
    print(f"Published {state} at {revision} with {count} records")
