"""Format DZS offers and preserve publication history."""

from datetime import datetime
import re
from urllib.parse import urlsplit


def format_records(records, old, attempt, checked):
    prior = {row["id"]: row for row in old}
    temporal = {"created_at", "updated_at", "first_seen_at", "last_seen_at",
                "last_checked_at"}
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
        if not key:
            raise ValueError("Missing DZS identity")
        url = urlsplit(record["url"])
        if (url.scheme != "https" or not url.hostname or url.username
                or url.password):
            raise ValueError("Invalid DZS opportunity URL")
        summary = record["summary"]
        if (not record["title"].strip() or not summary.strip()
                or len(summary.encode("utf-16-le")) > 1200
                or re.search(r"<[^>]+>", summary)):
            raise ValueError("Invalid opportunity description")
        deadline = record["deadline"]
        if deadline:
            value = datetime.fromisoformat(deadline)
            if value.tzinfo is None and deadline != value.date().isoformat():
                raise ValueError("Ambiguous opportunity deadline")
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt, last_checked_at=checked,
        )
        if key in result and result[key] != record:
            raise ValueError("Conflicting records for DZS identity")
        result[key] = record
    return sorted(result.values(), key=lambda row: row["id"])
