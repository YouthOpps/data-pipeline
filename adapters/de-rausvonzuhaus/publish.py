"""Format the complete inventory and publish the source pair."""

from datetime import datetime
import json
from pathlib import Path
import sys

from common import data_source
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, card_record,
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
    return dict(
        display_name="Eurodesk Deutschland", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, state=state,
        status="success" if success else "fail", record_count=count,
        last_checked_at=attempt, last_attempt_at=attempt,
        last_success_at=attempt if success else previous["last_success_at"],
        message=message, error=None if success else message, timing=timing,
    )


def publish(path):
    """Consume only the prepared pair for this run."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    files = payload["files"]
    revision = data_source.commit(
        SOURCE_ID, payload["baseline"], files, date_zone=data_source.LATEST_DAY
    )
    count = files["metadata.json"]["record_count"]
    print(f"Data revision {revision}, {count} records")


if __name__ == "__main__":
    publish(sys.argv[1])
