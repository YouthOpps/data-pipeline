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


def match_ids(records, prior, used_ids, *, relist=True):
    """Reserve exact IDs before matching unique titles, URLs and tracks."""
    old_tracks = {}
    new_tracks = {}
    for record in prior.values():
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
    used_ids.update(record["id"] for record in records if record["id"] in prior)
    for record in prior.values():
        identities.setdefault(
            (record["url"], folded(record["title"])), []
        ).append(record)
        prior_urls.setdefault(record["url"], []).append(record)
    for record in records:
        current_urls[record["url"]] = current_urls.get(record["url"], 0) + 1
        identity = (record["url"], folded(record["title"]))
        current_identities[identity] = current_identities.get(identity, 0) + 1
    for record in records:
        identity = (record["url"], folded(record["title"]))
        matches = (
            identities.get(identity, [])
            if current_identities[identity] == 1
            else []
        )
        if (
            relist and len(matches) != 1
            and len(prior_urls.get(record["url"], [])) == 1
            and current_urls[record["url"]] == 1
        ):
            matches = prior_urls[record["url"]]
        key = track_key(record)
        if (relist and key and len(new_tracks[key]) == 1
                and len(old_tracks.get(key, [])) == 1):
            matches = old_tracks[key]
        if not relist:
            matches = [
                old for old in matches if track_key(old) == key
            ]
        if (
            record["id"] not in prior
            and len(matches) == 1
            and matches[0]["id"] not in used_ids
        ):
            record["id"] = matches[0]["id"]
            used_ids.add(record["id"])


def format_records(records, old, attempt, checked):
    now = datetime.fromisoformat(checked)
    day = now.astimezone(source.ZAGREB).date().isoformat()
    prior = {record["id"]: record for record in old}
    active = []
    inactive = []
    closed = expired = 0
    for record in records:
        deadline = record.get("deadline")
        if deadline and (
            deadline < day if len(deadline) == 10
            else datetime.fromisoformat(deadline) < now
        ):
            expired += 1
            inactive.append(record)
        elif record["status"] == "expired":
            closed += 1
            inactive.append(record)
        else:
            active.append(record)

    # A live relisting takes precedence over its elapsed archive entry.
    used_ids = set()
    match_ids(active, prior, used_ids)
    historical = [r for r in inactive if r["id"] not in used_ids]
    # An archive entry cannot close a relisting at another URL.
    match_ids(historical, prior, used_ids, relist=False)
    eligible = list(active)
    for record in historical:
        before = prior.get(record["id"])
        if not before or before["url"] != record["url"]:
            continue
        record.update(status="expired",
                      deadline=record.get("deadline") or before.get("deadline"))
        eligible.append(record)

    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in eligible:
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
    undated = sum(not r.get("deadline") for r in active)
    print(f"Read {len(records)}, closed {closed}, past deadline {expired}, "
          f"expired updates {len(eligible) - len(active)}, active {len(active)} "
          f"({undated} undated)")
    return sorted(eligible, key=lambda record: record["id"])


def publish(baseline, previous, records, attempt, timing, failure=None,
            message=None, resume=None):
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
            last_success_at=previous.get("last_success_at"),
            last_checked_at=previous.get("last_checked_at"),
            record_count=previous.get("record_count", 0),
            message=message,
        )
        if resume:
            metadata["resume"] = resume
    else:
        metadata.update(
            state="success", status="success", last_success_at=attempt,
            last_checked_at=source.utc_now(), record_count=len(records),
            message=f"Collected {len(records)} University of Zagreb records",
        )
    files = {"metadata.json": metadata, "data.json": records}
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=source.ZAGREB,
        partial=bool(failure),
    )
    print("Published", revision)
    if revision:
        print("Published records", files["metadata.json"]["record_count"])


if __name__ == "__main__":
    path = Path(os.environ["RUNNER_TEMP"]) / "publication.json"
    if path.exists():
        try:
            publish(**json.loads(path.read_text("utf8")))
        finally:
            path.unlink()
