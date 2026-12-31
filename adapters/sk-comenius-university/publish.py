"""Preserve record history and submit verified FMFI records."""

import datetime
import hashlib
import zoneinfo

from common import data_source

SOURCE = "sk-comenius-university"
DATE_ZONE = zoneinfo.ZoneInfo("Europe/Bratislava")
ATTRIBUTION = ("Comenius University, Faculty of Mathematics, "
               "Physics and Informatics (FMFI)")


def format_records(records, previous, checked, *, partial=False, errors=None):
    old = {row["id"]: row for row in previous}
    result = []
    for key, record in records.items():
        try:
            identity = hashlib.sha256(
                f"{SOURCE}|{key}".encode()
            ).hexdigest()[:24]
            prior = old.get(identity, {})
            row = format_record(record, identity, prior, checked)
            if row:
                result.append(row)
        except (KeyError, ValueError, TypeError, OverflowError) as error:
            if errors is None:
                raise
            errors.append(f"Formatting {key}: {type(error).__name__}")
    if partial or errors:
        result = [row for row in result if compatible(row, old)]
    return result


def compatible(row, old):
    """An incomplete scan can miss an amendment to the same call."""
    previous = old.get(row["id"], {}).get("deadline")
    if not previous:
        return True
    deadline = row["deadline"]
    return bool(deadline and closing_time(deadline) >= closing_time(previous))


def format_record(record, identity, prior, checked):
    deadline = record.get("deadline")
    old_date = prior.get("deadline")
    closed = record.get("closed")
    if closed:
        if not prior:
            return None
        if deadline is None:
            deadline = old_date
        if record["url"] != prior["url"] or deadline != old_date:
            raise ValueError("Unconfirmed closure period")
    if deadline:
        closing_time(deadline)
    row = dict(record, source=SOURCE, id=identity, language="sk",
               summary_language="en", publisher_country="SK",
               eligible_countries=[], deadline=deadline,
               status="closed" if closed else "open" if deadline
               else "unknown")
    row.pop("closed", None)
    row.setdefault("source_url", row["url"])
    row.setdefault("published_at", None)
    row.update(categories=[row["category"]], tags=[], location=None)
    row["classification"] = {
        "method": "faculty-programme" if row["kind"] == "programme-overview"
                  else "faculty-call",
        "status": "classified",
        "evidence": [ATTRIBUTION, row["url"], row["title"], row["summary"]],
    }
    changed = any(prior.get(k) != v for k, v in row.items())
    row.update(
        created_at=prior.get("created_at", checked),
        first_seen_at=prior.get("first_seen_at", checked),
        updated_at=checked if changed else prior.get("updated_at", checked),
        last_seen_at=checked, last_checked_at=checked,
    )
    return row


def closing_time(value):
    """Compare local calendar deadlines at the start of the following day."""
    closing = datetime.datetime.fromisoformat(value)
    if closing.tzinfo is None:
        if value != closing.date().isoformat():
            raise ValueError("Missing timezone")
        closing += datetime.timedelta(days=1)
        closing = closing.replace(tzinfo=DATE_ZONE)
    return closing


def publish(baseline, files):
    partial = files["metadata.json"]["status"] == "fail"
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=DATE_ZONE, partial=partial
    )
    count = files["metadata.json"]["record_count"]
    print("Published", revision, "records", count)
