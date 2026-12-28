"""Preserve record identity and publish a complete source pair."""

from datetime import datetime
import json
import os
from pathlib import Path
import re
from importlib import import_module

from common import data_source

source = import_module("adapters.hr-university-of-zagreb.get_data")
SOURCE_ID = source.SOURCE_ID
folded = source.folded


def track_key(record):
    """Match a relisted call only when the full title and track agree."""
    code = re.match(r"(SMS|SMT|BIP):", record["summary"])
    if code:
        title = re.sub(r"^novo\s*:\s*", "", folded(record["title"]))
        return title, code[1]


def format_records(records, old, attempt, checked):
    now = datetime.fromisoformat(checked)
    day = now.astimezone(source.ZAGREB).date().isoformat()
    eligible = []
    closed = expired = 0
    for record in records:
        deadline = record.get("deadline")
        if record["status"] == "expired":
            closed += 1
        elif deadline and (deadline < day if len(deadline) == 10
                           else datetime.fromisoformat(deadline) < now):
            expired += 1
        else:
            eligible.append(record)
    print(f"Read {len(records)}, closed {closed}, past deadline {expired}, "
          f"eligible {len(eligible)}")
    records = eligible
    prior = {record["id"]: record for record in old}
    old_tracks = {}
    new_tracks = {}
    for record in old:
        key = track_key(record)
        if key:
            old_tracks.setdefault(key, []).append(record)
    for record in records:
        key = track_key(record)
        if key:
            new_tracks.setdefault(key, []).append(record)
    identities = {}
    prior_urls = {}
    current_urls = {}
    current_identities = {}
    used_ids = {record["id"] for record in records if record["id"] in prior}
    for record in old:
        identities.setdefault(
            (record["url"], folded(record["title"])), []
        ).append(record)
        prior_urls.setdefault(record["url"], []).append(record)
    for record in records:
        current_urls[record["url"]] = current_urls.get(record["url"], 0) + 1
        identity = (record["url"], folded(record["title"]))
        current_identities[identity] = current_identities.get(identity, 0) + 1
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        identity = (record["url"], folded(record["title"]))
        matches = (
            identities.get(identity, [])
            if current_identities[identity] == 1
            else []
        )
        if (
            len(matches) != 1
            and len(prior_urls.get(record["url"], [])) == 1
            and current_urls[record["url"]] == 1
        ):
            matches = prior_urls[record["url"]]
        key = track_key(record)
        if (key and len(new_tracks[key]) == 1
                and len(old_tracks.get(key, [])) == 1):
            matches = old_tracks[key]
        if (
            record["id"] not in prior
            and len(matches) == 1
            and matches[0]["id"] not in used_ids
        ):
            record["id"] = matches[0]["id"]
            used_ids.add(record["id"])
        before = prior.get(record["id"], {})
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])

    return records


def publish(baseline, previous, records, attempt, timing, failure=None,
            message=None):
    if failure and not previous.get("last_success_at"):
        return
    metadata = {
        "display_name": "University of Zagreb",
        "source": SOURCE_ID,
        "name": "University of Zagreb — public calls and catalogue",
        "source_url": source.SOURCE_URL,
        "website_url": source.WEBSITE_URL,
        "language": source.LANGUAGE,
        "publisher_country": source.PUBLISHER_COUNTRY,
        "publisher_type": source.PUBLISHER_TYPE,
        "attribution": source.ATTRIBUTION,
        "last_attempt_at": attempt,
        "timing": timing,
    }
    if failure:
        metadata.update(
            state=failure, status="fail",
            last_success_at=previous["last_success_at"],
            last_checked_at=previous.get("last_checked_at"),
            record_count=previous["record_count"],
            message=message,
        )
        files = {"metadata.json": metadata}
    else:
        metadata.update(
            state="success", status="success", last_success_at=attempt,
            last_checked_at=source.utc_now(), record_count=len(records),
            message=f"Collected {len(records)} University of Zagreb records",
        )
        files = {"metadata.json": metadata, "data.json": records}
    print("Published", data_source.commit(SOURCE_ID, baseline, files))


if __name__ == "__main__":
    path = Path(os.environ["RUNNER_TEMP"]) / "publication.json"
    if path.exists():
        try:
            publish(**json.loads(path.read_text("utf8")))
        finally:
            path.unlink()
