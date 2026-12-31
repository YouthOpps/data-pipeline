"""Format verified cards and publish the source pair."""

from datetime import datetime
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from common import data_source
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, card_record,
)


DATE_ZONE = ZoneInfo("Europe/Berlin")


def format_card(card, prior, attempt):
    """Preserve provenance on updates and reopening."""
    today = datetime.now(DATE_ZONE).date()
    record = card_record(card, today)
    old = prior.get(record["id"], {})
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
    return record


def metadata(previous, attempt, state, count, message, timing):
    success = state == "success"
    result = dict(
        display_name="Eurodesk Deutschland", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, state=state,
        status="success" if success else "fail", record_count=count,
        last_checked_at=attempt, last_attempt_at=attempt,
        last_success_at=attempt if success else previous.get("last_success_at"),
        message=message, error=None if success else message, timing=timing,
    )
    if not success and "pending_expiry" in previous:
        # Override the shared writer's carryover on the first partial refresh.
        result["pending_expiry"] = {}
    return result


def publish(path):
    """Consume only the prepared pair for this run."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    files = payload["files"]
    revision = data_source.commit(
        SOURCE_ID, payload["baseline"], files, date_zone=DATE_ZONE,
        retention_history=payload["provenance"],
        partial=files["metadata.json"]["status"] == "fail",
    )
    count = files["metadata.json"]["record_count"]
    print(f"Data revision {revision}, {count} records")


if __name__ == "__main__":
    publish(sys.argv[1])
