"""Format ANU intakes and publish the source pair."""

from datetime import datetime
import os

from common import data_source
from get_data import CANBERRA, SOURCE, URL

TIMESTAMPS = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}


def format_records(intakes, previous, checked):
    """Keep local closing days inclusive and preserve unchanged timestamps."""
    prior = {row["id"]: row for row in previous}
    stamp = checked.isoformat(timespec="seconds")
    today = checked.astimezone(CANBERRA).date()
    records = []
    for (semester, year), (deadline, status) in intakes.items():
        uid = f"{SOURCE}-{year}-semester-{semester}"
        old = prior.get(uid, {})
        closing = (
            old.get("deadline") if deadline is None else deadline.isoformat()
        )
        if isinstance(deadline, datetime):
            expired = checked >= deadline
        else:
            expired = deadline is not None and today > deadline
        if status == "closed" or expired:
            print(f"Expired: {uid}")
            if not old or not closing:
                continue
            status = "expired"
        record = {
            "id": uid,
            "title": (
                f"ANU direct international admission – Semester {semester}, "
                f"{year}"
            ),
            "source": SOURCE,
            "source_url": URL,
            "url": URL,
            "kind": "opportunity",
            "category": "other",
            "categories": ["other"],
            "language": "en",
            "publisher_country": "AU",
            "host_countries": ["AU"],
            "eligible_countries": [],
            "location": "Canberra, Australia",
            "published_at": None,
            "deadline": closing,
            "status": status,
            "tags": ["university admissions", "international students"],
            "summary": (
                "ANU direct applications for international undergraduate and "
                "postgraduate admission. Australian and New Zealand citizens, "
                "Australian permanent residents and permanent humanitarian "
                "visa holders are outside this route. Applicants taking "
                "Australian Year 12, the IB Diploma or New Zealand NCEA are "
                "directed to UAC. Courses with additional selection criteria "
                "may set different application deadlines. Offer acceptance "
                "is a separate step."
            ),
        }
        content = {key: value for key, value in old.items()
                   if key not in TIMESTAMPS}
        if status == "expired":
            record.update(content, deadline=closing, status=status)
        record.update(
            created_at=old.get("created_at", stamp),
            first_seen_at=old.get("first_seen_at", stamp),
            updated_at=old.get("updated_at", stamp) if record == content
            else stamp,
            last_seen_at=stamp,
            last_checked_at=stamp,
        )
        records.append(record)
    print(f"Excluded: {len(intakes) - len(records)}, submitted: {len(records)}")
    return records


def publish(result):
    """Write successful pairs atomically or refresh last-good metadata only."""
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Publication requires GitHub Actions")
    files = {"metadata.json": result["metadata"]}
    if result["metadata"]["state"] == "success":
        files["data.json"] = result["records"]
        revision = data_source.commit(
            SOURCE, result["baseline"], files, date_zone=CANBERRA
        )
        result["records"] = files["data.json"]
    else:
        revision = data_source.commit(SOURCE, result["baseline"], files)
    count = files["metadata.json"]["record_count"]
    print(f"Published {SOURCE} at {revision} with {count} records")
