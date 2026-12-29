"""Refresh one source pair and preserve the last successful inventory."""

from zoneinfo import ZoneInfo

from common import data_source
from .get_data import (
    ATTRIBUTION, SOURCE_ID, SOURCE_URL, WEBSITE_URL, _IDENTITY_GROUPS,
    programme_id, utc_now,
)


# Published in 8fdc9162 and absent from the December snapshot. These native
# identities supply missing dates only, independently of collection scope.
_INITIAL_PUBLICATION = "2026-10-09T19:24:12.922Z"
_PREVIOUSLY_PUBLISHED = {
    7, 14, 16, 17, *range(23, 28), *range(46, 58), *range(59, 62), 63,
    86, *range(88, 91), *range(92, 95), *range(96, 110), 111, 114,
    *range(116, 119), 120, 122, 124, 130, 131, 134, *range(137, 140),
    142, *range(144, 147), *range(148, 154), 155, 157, 159, 160,
    *range(163, 171), *range(173, 176), 333, 334, 335, 337, *range(339, 345),
}


def format_records(records, previous, attempt, checked):
    """Filter each live channel before combining equivalent programme IDs."""
    prior = {row["id"]: row for row in previous}
    current = {}
    expired = []
    excluded = []
    for identity, record in records.items():
        if record["status"] == "expired":
            old = prior.get(record["id"])
            # An early closure can remove the published application deadline.
            deadline = record["deadline"] or (old and old.get("deadline"))
            if old and deadline:
                expired.append(dict(record, deadline=deadline))
            else:
                excluded.append(identity)
            continue
        current[identity] = record.copy()
        classification = record["classification"].copy()
        classification["evidence"] = list(classification["evidence"])
        current[identity]["classification"] = classification
    print(f"Excluded {len(excluded)} elapsed programmes: {excluded}")
    for alias, representative in _IDENTITY_GROUPS.items():
        if alias not in current or representative not in current:
            continue
        channel = current.pop(alias)
        target = current[representative]
        target["classification"]["evidence"].extend([
            "Nomination channel: " + channel["url"],
            "Channel title: " + channel["title"],
            *channel["classification"]["evidence"][3:],
        ])
        target["host_countries"] = sorted(
            set(target["host_countries"] + channel["host_countries"])
        )
        if target["eligible_countries"] != channel["eligible_countries"]:
            target["eligible_countries"] = []
        if channel["deadline"] != target["deadline"]:
            target["deadline"] = None
            target["status"] = "unknown"
        elif channel["status"] != target["status"]:
            target["status"] = "unknown"

    # Keep elapsed channels separate from live nomination channel groups.
    candidates = [*current.values(), *expired]
    timestamps = {
        "created_at", "updated_at", "first_seen_at", "last_seen_at",
        "last_checked_at",
    }
    for record in candidates:
        old = prior.get(record["id"], {})
        fallback = attempt
        if programme_id(record["url"]) in _PREVIOUSLY_PUBLISHED:
            fallback = _INITIAL_PUBLICATION
        for key in ("first_seen_at", "created_at"):
            record[key] = old.get(key) or fallback
        record["last_seen_at"] = attempt
        record["last_checked_at"] = checked
        unchanged = all(
            old.get(key) == record.get(key)
            for key in old.keys() | record.keys() if key not in timestamps
        )
        record["updated_at"] = (
            old.get("updated_at") if unchanged else None
        ) or attempt
    return sorted(candidates, key=lambda row: row["id"])


def publish(baseline, previous, records, attempt, state, message, timing):
    if records is None and not baseline["files"]:
        return
    checked = utc_now()
    metadata = {
        "source": SOURCE_ID,
        "display_name": "DZS",
        "name": "Study in Czechia",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": "en",
        "publisher_country": "CZ",
        "publisher_type": "government",
        "attribution": ATTRIBUTION,
        "last_attempt_at": attempt,
        "last_checked_at": checked,
        "state": state,
        "timing": timing,
        "message": message,
    }
    if records is None:
        metadata.update(
            status="fail", error=message,
            last_success_at=previous["last_success_at"],
            record_count=previous["record_count"],
        )
        files = {"metadata.json": metadata}
        revision = data_source.commit(SOURCE_ID, baseline, files)
    else:
        metadata.update(
            status="success", error=None, last_success_at=attempt,
            record_count=len(records),
        )
        files = {"data.json": records, "metadata.json": metadata}
        revision = data_source.commit(
            SOURCE_ID, baseline, files, date_zone=ZoneInfo("Europe/Prague")
        )
    count = files["metadata.json"]["record_count"]
    print(f"{state}: {count} records, revision {revision}")
