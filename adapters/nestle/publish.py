"""Format the complete inventory and publish the Nestlé source pair."""

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

from adapters.nestle.get_data import ATTRIBUTION, SOURCE_ID, SOURCE_URL
from adapters.nestle.get_data import WEBSITE_URL
from common import data_source


def format_records(records, previous, now=None):
    """Keep stable dates and exclude only proven expirations."""
    now = now or datetime.now(timezone.utc)
    checked = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    prior = {item["id"]: item for item in previous}
    result = []
    for record in records:
        deadline = record["deadline"]
        if deadline:
            end = datetime.fromisoformat(deadline)
            if end.tzinfo is None:
                last_zone = timezone(timedelta(hours=-12))
                expired = end.date() < now.astimezone(last_zone).date()
            else:
                expired = end < now
            if expired:
                print(f"Expired {record['id']}")
                continue
        old = prior.get(record["id"], {})
        item = dict(record, last_seen_at=checked, last_checked_at=checked)
        for key in ("created_at", "first_seen_at"):
            item[key] = old.get(key, checked)
        dates = {"updated_at", "last_checked_at", "last_seen_at"}
        same = all(old.get(k) == v for k, v in item.items() if k not in dates)
        item["updated_at"] = old.get("updated_at", checked) if same else checked
        result.append(item)
    return sorted(result, key=lambda item: item["id"])


def publish(baseline, metadata, records, state, message, stage):
    """On failure keep the old data and last successful refresh."""
    success = state == "success"
    if not success and not baseline["files"]:
        return
    now = datetime.now(timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")
    info = dict(
        source=SOURCE_ID, source_url=SOURCE_URL, website_url=WEBSITE_URL,
        display_name="Nestle internships and university jobs",
        publisher_country="CH", attribution=ATTRIBUTION,
        status="success" if success else "fail", state=state,
        last_attempt_at=now, failure_stage=stage,
        last_checked_at=now if success else metadata.get("last_checked_at"),
        last_success_at=now if success else metadata.get("last_success_at"),
        record_count=len(records) if success else metadata["record_count"],
        message=message, error=None if success else message,
        **json.loads(Path(os.environ["RUNNER_TEMP"], "timing.json").read_text())
    )
    files = {"metadata.json": info}
    if success:
        files["data.json"] = records
    revision = data_source.commit(SOURCE_ID, baseline, files)
    print(f"Published {revision}")


if __name__ == "__main__":
    path = Path(os.environ["RUNNER_TEMP"], "nestle.json")
    publish(**json.loads(path.read_text(encoding="utf-8")))
