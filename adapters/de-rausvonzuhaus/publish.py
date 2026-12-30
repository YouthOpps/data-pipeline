"""Format the complete inventory and publish the source pair."""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

from common import data_source
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, card_record,
)


def closing_day_withdrawals(previous, current, instant):
    """Find missing date-only calls on their last application day."""
    day = instant.astimezone(data_source.LATEST_DAY).date().isoformat()
    return [
        row for row in previous
        if row["id"] not in current and row.get("status") != "expired"
        and row.get("deadline_precision") == "date"
        and row.get("deadline") == day
    ]


def read_at(revision, name):
    """Read a known source file at an immutable publication revision."""
    snapshot = {"head": revision, "files": {name: True}}
    return data_source.read(SOURCE_ID, snapshot, name, None)


def historical_withdrawals():
    """Recover provenance once from the immutable pair documented in #1246."""
    before = "6fe394dd8ed412404dd0c5bfdf9acce77b1d704f"
    after = "8faacea341b54422665029f595181ff4b40d634a"
    old = read_at(before, "data.json")
    remaining = read_at(after, "data.json")
    publication = read_at(after, "metadata.json")
    instant = datetime.fromisoformat(publication["last_success_at"])
    missing = closing_day_withdrawals(
        old, {row["id"] for row in remaining}, instant
    )
    return {before: [row["id"] for row in missing]} if missing else {}


def pending_references(previous):
    """Bootstrap once, then use only the last successful refresh's evidence."""
    if "pending_expiry" in previous:
        return previous["pending_expiry"]
    return historical_withdrawals() if previous.get("last_success_at") else {}


def format_records(cards, previous, attempt):
    """Retain identity and change timestamps across complete refreshes."""
    today = datetime.now(data_source.LATEST_DAY).date()
    prior = {item["id"]: item for item in previous}
    seen = set()
    records = []
    for card in cards:
        record = card_record(card, today)
        key = record["id"]
        if key in seen:
            raise ValueError("Duplicate vacancy identity")
        seen.add(key)
        old = prior.get(key, {})
        if record["status"] == "expired":
            if not old:
                continue
            # A blank deadline beside a closure omits the last reported date.
            if (not record["deadline"] and old.get("deadline")
                    and old.get("deadline_precision") == "date"):
                record["deadline"] = old["deadline"]
                record["deadline_precision"] = "date"
                record["classification"]["evidence"].append(
                    f"Last reported application deadline: {old['deadline']}"
                )
        record.update(
            created_at=old.get("created_at", attempt),
            first_seen_at=old.get("first_seen_at", attempt),
            updated_at=old.get("updated_at", attempt),
            last_seen_at=old.get("last_seen_at", attempt),
            last_checked_at=old.get("last_checked_at", attempt),
        )
        if old != record:
            record["updated_at"] = attempt
        record["last_seen_at"] = record["last_checked_at"] = attempt
        records.append(record)
    print(f"Unique cards {len(seen)}, excluded {len(seen) - len(records)}")
    return sorted(records, key=lambda record: record["id"])


def metadata(previous, attempt, state, count, message, timing):
    success = state == "success"
    result = dict(
        display_name="Eurodesk Deutschland", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, state=state,
        status="success" if success else "fail", record_count=count,
        last_checked_at=attempt, last_attempt_at=attempt,
        last_success_at=attempt if success else previous["last_success_at"],
        message=message, error=None if success else message, timing=timing,
    )
    if "pending_expiry" in previous:
        result["pending_expiry"] = previous["pending_expiry"]
    return result


def pending_expiry(current, previous, history, references, revision, now):
    """Keep evidence for missing cards only until their closing day ends."""
    seen = {row["id"] for row in current}
    waiting = closing_day_withdrawals(previous, seen, now)
    pending = {}
    if waiting:
        pending[revision] = [row["id"] for row in waiting]
    remaining = {
        row["id"] for row in closing_day_withdrawals(history, seen, now)
    }
    for head, ids in references.items():
        if remaining.intersection(ids):
            pending.setdefault(head, []).extend(
                key for key in ids if key in remaining
            )
    return pending


def prepare_records(cards, previous, baseline, metadata, attempt):
    """Recover prior identities only after a complete inventory scan."""
    references = pending_references(metadata)
    history = data_source.retention_records(SOURCE_ID, references)
    prior = data_source.merge_history(previous, history)
    records = format_records(cards, prior, attempt)
    pending = pending_expiry(
        records, previous, prior[len(previous):], references, baseline["head"],
        datetime.now(timezone.utc),
    )
    return records, references, pending


def publish(path):
    """Consume only the prepared pair for this run."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    files = payload["files"]
    revision = data_source.commit(
        SOURCE_ID, payload["baseline"], files, date_zone=data_source.LATEST_DAY,
        retention_history=payload.get("retention_history"),
    )
    count = files["metadata.json"]["record_count"]
    print(f"Data revision {revision}, {count} records")


if __name__ == "__main__":
    publish(sys.argv[1])
