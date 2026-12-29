"""Format the complete inventory and preserve first-seen dates."""

import datetime
import re
from urllib.parse import urlsplit
from importlib import import_module

source = import_module("adapters.youth-for-europe.get_data")
SOURCE_ID = source.SOURCE_ID


def validate_records(records):
    """Check publisher-derived fields before publication."""
    ids = set()
    for record in records:
        identifier = record["id"]
        if identifier in ids or not re.fullmatch(SOURCE_ID + r"-\d+", identifier):
            raise ValueError("Invalid or duplicate publisher ID")
        ids.add(identifier)
        url = urlsplit(record["url"])
        if (url.scheme != "https" or url.netloc != "youthforeurope.eu"
                or not url.path.startswith("/project/")):
            raise ValueError("Unexpected publisher record URL")
        if not record["title"] or len(record["summary"]) > 600:
            raise ValueError("Invalid title or summary")
        published = record["published_at"]
        if published and datetime.datetime.fromisoformat(
                published.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Unzoned publication timestamp")


def format_records(records, previous):
    validate_records(records)
    prior = {item["id"]: item for item in previous}
    timestamps = {
        "created_at", "first_seen_at", "updated_at", "last_seen_at", "last_checked_at",
    }
    for record in records:
        old = prior.get(record["id"], {})
        for key in ("first_seen_at", "created_at"):
            if old.get(key):
                record[key] = old[key]
        if old.get("updated_at") and all(
                record.get(key) == old.get(key) for key in record.keys() | old.keys()
                if key not in timestamps):
            record["updated_at"] = old["updated_at"]
    return records
