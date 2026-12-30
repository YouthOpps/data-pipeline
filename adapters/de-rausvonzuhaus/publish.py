"""Format the complete inventory and publish the source pair."""

from datetime import date, datetime, timezone
import json
from pathlib import Path
import sys

from common import data_source
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, card_record,
)


def withdrawals(previous, current, instant):
    """Keep only missing cards with a valid, unelapsed application date."""
    today = instant.astimezone(data_source.LATEST_DAY).date()
    ids = []
    for row in previous:
        if (row["id"] in current or row.get("status") == "expired"
                or row.get("deadline_precision") != "date"):
            continue
        deadline = row.get("deadline")
        if not isinstance(deadline, str):
            continue
        try:
            closing = date.fromisoformat(deadline)
        except ValueError:
            continue
        if deadline == closing.isoformat() and closing >= today:
            ids.append(row["id"])
    return ids


def recover_references(previous, old, revision, metadata, published=None):
    """Reconcile a transition against the latest records and saved evidence."""
    references = {
        head: list(ids)
        for head, ids in metadata.get("pending_expiry", {}).items()
    }
    known = {row["id"] for row in previous}
    if published is not None:
        known.update(row["id"] for row in published)
    for ids in references.values():
        known.update(ids)
    instant = datetime.fromisoformat(metadata["last_success_at"])
    missing = withdrawals(old, known, instant)
    if missing:
        references.setdefault(revision, []).extend(missing)
    return references


def pending_references(previous, baseline, metadata):
    """Recover missing history only on the first successful upgrade."""
    references = metadata.get("pending_expiry", {})
    if (metadata.get("tracks_withdrawals")
            or not metadata.get("last_success_at")):
        return references
    commits = data_source._github(
        f"/commits?sha={baseline['head']}&path=datas/{SOURCE_ID}/data.json"
        "&per_page=2"
    )
    if len(commits) >= 2:
        revision = commits[1]["sha"]
        old = data_source._read_records(SOURCE_ID, revision)
        references = recover_references(previous, old, revision, metadata)

    # The verified #1249 transition can predate the latest source refresh.
    before = "8faacea341b54422665029f595181ff4b40d634a"
    after = "3e0b9ae2dc4f7212aefd4529c09e58c68a3a8dc2"
    snapshot = {"head": after, "files": {"metadata.json": True}}
    proof = data_source.read(SOURCE_ID, snapshot, "metadata.json", None)
    proof["pending_expiry"] = references
    return recover_references(
        previous, data_source._read_records(SOURCE_ID, before), before, proof,
        data_source._read_records(SOURCE_ID, after),
    )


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
    if success or previous.get("tracks_withdrawals"):
        result["tracks_withdrawals"] = True
    return result


def pending_expiry(current, previous, history, references, revision, now):
    """Keep references outside the listing until renewal or actual expiry."""
    seen = {row["id"] for row in current}
    waiting = withdrawals(previous, seen, now)
    pending = {}
    if waiting:
        pending[revision] = waiting
    remaining = set(withdrawals(history, seen, now))
    for head, ids in references.items():
        if remaining.intersection(ids):
            pending.setdefault(head, []).extend(
                key for key in ids if key in remaining
            )
    return pending


def prepare_records(cards, previous, baseline, metadata, attempt):
    """Recover prior identities only after a complete inventory scan."""
    references = pending_references(previous, baseline, metadata)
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
