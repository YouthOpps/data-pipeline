"""Format complete Fulbright Bulgaria records and publish the source pair."""

from datetime import datetime, timezone
import hashlib
import re
import time

from common import data_source
from get_data import (ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE,
                      SOURCE_ID, SOURCE_URL, TRACKS, WEBSITE_URL, expired,
                      public_path)

CATEGORIES = (
    "scholarships",
    "internships",
    "volunteering",
    "fellowships",
    "training",
    "competitions",
    "grants",
    "jobs",
    "other",
)

TIMES = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}
# Published source history provides timing for tracks that left the dataset.
ORIGINAL = "2026-10-09T04:04:19.711Z"
ADDED = "2026-10-14T21:18:28.910Z"
FIRST_SEEN = {
    track["track"]: (ADDED if track["key"] in {
        "opportunity-funds", "group-advising"
    } else ORIGINAL)
    for track in TRACKS
}


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def record_id(track):
    return hashlib.sha256(f"{SOURCE_ID}|{track}".encode()).hexdigest()[:24]


def format_records(rows, previous, checked):
    """Preserve each applicant identity including multiple tracks per URL."""
    old = {item["id"]: item for item in previous}
    if not rows or len(old) != len(previous):
        raise ValueError("Invalid source inventory")
    records = {}
    seen = set()
    now = datetime.fromisoformat(checked)
    for row in rows:
        track = row["track"]
        identity = record_id(track)
        if identity in seen:
            raise ValueError("Duplicate Fulbright Bulgaria track")
        seen.add(identity)
        if "excluded" in row or expired(row["deadline"], now):
            if identity in old and "deadline" in row:
                deadline = row["deadline"] or old[identity].get("deadline")
                if not deadline:
                    continue
                records[identity] = dict(
                    old[identity], deadline=deadline, status="expired",
                    last_checked_at=checked,
                )
            continue
        category = row["categories"]
        countries = row["hosts"] + row["eligible"]
        if (not row["title"].strip() or not row["summary"].strip()
                or len(row["summary"].encode("utf-16-le")) // 2 > 600
                or not public_path(row["url"])
                or not category or any(c not in CATEGORIES for c in category)
                or any(not re.fullmatch(r"[A-Z]{2}", c) for c in countries)
                or row["status"] not in {"open", "unknown"}):
            raise ValueError("Invalid Fulbright Bulgaria record")
        record = {
            "id": identity, "title": row["title"], "url": row["url"],
            "source": SOURCE_ID, "source_url": SOURCE_URL,
            "published_at": None, "summary": row["summary"],
            "tags": [], "location": None, "deadline": row["deadline"],
            "language": row["language"], "category": category[0],
            "categories": category, "kind": row["kind"],
            "host_countries": row["hosts"],
            "eligible_countries": row["eligible"],
            "publisher_country": PUBLISHER_COUNTRY, "status": row["status"],
            "classification": {
                "method": "publisher-field-extraction",
                "status": "unknown" if category == ["other"] else "classified",
                "evidence": [
                    ATTRIBUTION, "Programme/track: " + track,
                    "Current source fields: " + row["summary"],
                ],
            },
            "summary_language": "en",
        }
        prior = old.get(identity, {})
        before = {key: value for key, value in prior.items()
                  if key not in TIMES}
        first = prior.get("first_seen_at") or FIRST_SEEN.get(track, checked)
        record.update(
            created_at=prior.get("created_at") or first,
            first_seen_at=first,
            updated_at=(prior.get("updated_at") or checked
                        if before == record else checked),
            last_seen_at=checked, last_checked_at=checked,
        )
        records[identity] = record
    return [records[key] for key in sorted(records)]


def publish(outcome):
    """Retain the previous successful snapshot on any incomplete scan."""
    baseline = outcome["baseline"]
    previous = outcome["previous"]
    has_pair = bool(baseline["files"])
    if has_pair and (previous.get("source") != SOURCE_ID
                     or not previous.get("last_success_at")
                     or type(previous.get("record_count")) is not int
                     or previous["record_count"] < 0):
        raise ValueError("Invalid previous source metadata")
    checked = utc_now()
    stats = outcome["stats"]
    files = {}
    if outcome["state"] == "success":
        try:
            old = data_source.read(SOURCE_ID, baseline, "data.json", [])
            if has_pair and len(old) != previous["record_count"]:
                raise ValueError("Inconsistent source pair")
            records = format_records(outcome["rows"], old, checked)
        except (OSError, RuntimeError, TypeError, ValueError,
                LookupError) as error:
            outcome.update(state="failed", stage="format",
                           error=type(error).__name__)
        else:
            files["data.json"] = records
    success = outcome["state"] == "success"
    if not success and not has_pair:
        return
    count = len(files["data.json"]) if success else previous["record_count"]
    metadata = {
        "display_name": "Fulbright Bulgaria",
        "source": SOURCE_ID, "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL, "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE, "attribution": ATTRIBUTION,
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else previous["last_success_at"],
        "last_checked_at": (checked if success else
                            previous.get("last_checked_at")),
        "record_count": count,
        "message": (f"Stored {count} Fulbright Bulgaria records"
                    if success else "Last good Fulbright records retained"),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        stats["retained"] = count
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    for key in ("rate_limit_strikes", "interval", "page_interval",
                "robots_delay"):
        metadata[key] = outcome[key]
    files["metadata.json"] = metadata
    if success:
        outcome["revision"] = data_source.commit(
            SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY
        )
        stats["published"] = files["metadata.json"]["record_count"]
        stats["expired"] = sum(
            record["status"] == "expired" for record in files["data.json"]
        )
        current = stats["published"] - stats["expired"]
        stats["excluded"] = len(outcome["rows"]) - current
    else:
        outcome["revision"] = data_source.commit(SOURCE_ID, baseline, files)
