"""Format verified projects and preserve first-seen dates."""

import datetime
import re
import urllib.parse

from common import data_source

from . import get_data as source

SOURCE_ID = source.SOURCE_ID


def validate_record(record):
    """Check publisher-derived fields before publication."""
    identifier = record["id"]
    if not re.fullmatch(SOURCE_ID + r"-\d+", identifier):
        raise ValueError("Invalid publisher ID")
    if record.get("status") == "closed":
        return
    url = urllib.parse.urlsplit(record["url"])
    if (url.scheme != "https" or url.netloc != "youthforeurope.eu"
            or not url.path.startswith("/project/")):
        raise ValueError("Unexpected publisher record URL")
    if not record["title"] or len(record["summary"]) > 600:
        raise ValueError("Invalid title or summary")
    published = record["published_at"]
    if published is not None:
        if not isinstance(published, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?"
                r"(?:Z|[+-]\d{2}:\d{2})", published):
            raise ValueError("Invalid publication timestamp")
        datetime.datetime.fromisoformat(published)


def format_records(records, previous, errors):
    formatted = []
    prior = {item["id"]: item for item in previous}
    timestamps = {
        "created_at", "first_seen_at", "updated_at", "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        try:
            validate_record(record)
        except (ValueError, TypeError, KeyError, OverflowError) as error:
            errors.append(f"{record['id']}: {error}")
            continue
        old = prior.get(record["id"], {})
        for key in ("first_seen_at", "created_at"):
            if old.get(key):
                record[key] = old[key]
        if old.get("updated_at") and all(
                record.get(key) == old.get(key)
                for key in record.keys() | old.keys()
                if key not in timestamps):
            record["updated_at"] = old["updated_at"]
        formatted.append(record)
    return formatted


def closing_time(value):
    """Compare date-only deadlines at the end of their publisher day."""
    if not value:
        return None
    closing = datetime.datetime.fromisoformat(value)
    if closing.tzinfo is None:
        closing = closing.replace(tzinfo=data_source.LATEST_DAY)
        closing += datetime.timedelta(days=1)
    return closing


def protect_extensions(records, previous):
    """Protect active extensions while allowing verified reopenings."""
    now = datetime.datetime.now(datetime.timezone.utc)
    prior = {row["id"]: row for row in previous}
    verified = []
    for row in records:
        old = prior.get(row["id"], {})
        if (old.get("deadline") and row["status"] != "closed"
                and old.get("status") not in ("expired", "closed")):
            try:
                prior_close = closing_time(old["deadline"])
                current = closing_time(row["deadline"])
            except (TypeError, ValueError, OverflowError):
                continue
            if now < prior_close and (not current or current < prior_close):
                print(f"Preserving prior deadline for {row['id']}")
                continue
        verified.append(row)
    return verified
