"""Format DZS offers and preserve publication history."""

import datetime
import re
import urllib.parse
import zoneinfo


def format_record(record, before, attempt, checked):
    key = record["id"]
    temporal = {"created_at", "updated_at", "first_seen_at", "last_seen_at",
                "last_checked_at"}
    if not key:
        raise ValueError("Missing DZS identity")
    url = urllib.parse.urlsplit(record["url"])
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
        value = datetime.datetime.fromisoformat(deadline)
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
    return record


def closing_time(value):
    closing = datetime.datetime.fromisoformat(value)
    if closing.tzinfo is None:
        closing += datetime.timedelta(days=1)
        closing = closing.replace(tzinfo=zoneinfo.ZoneInfo("Europe/Prague"))
    return closing


def superseded(record, before):
    """Keep later rounds and provider amendments on incomplete coverage."""
    old = before.get("deadline")
    new = record["deadline"]
    closed = record["status"] == "closed"
    if closed and before and record["url"] != before.get("url"):
        return True
    if old and not closed:
        try:
            if not new or closing_time(new) < closing_time(old):
                return True
        except (ValueError, OverflowError, TypeError):
            return True
    if before and record["status"] == "expired":
        if old != new or record["url"] != before.get("url"):
            return True
    evidence = before.get("classification", {}).get("evidence", [])
    current = record["classification"]["evidence"]
    for line in evidence:
        if (line.startswith("Delegated course details: ")
                and line not in current):
            return True
        if (line.startswith("Call timeline: ") and "/vyzva" in line
                and not any(item.startswith("Call timeline: ")
                            and "/vyzva" in item for item in current)):
            return True
    return False


def format_records(records, old, attempt, checked, gaps):
    prior = {row["id"]: row for row in old}
    result = []
    for key, record in records.items():
        if record is None:
            continue
        try:
            before = prior.get(key, {})
            result.append(format_record(record, before, attempt, checked))
        except Exception as error:
            gaps.append(f"Format {key}: {type(error).__name__}")
    if gaps:
        result = [row for row in result
                  if not superseded(row, prior.get(row["id"], {}))]
    return sorted(result, key=lambda row: row["id"])
