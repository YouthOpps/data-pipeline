"""Format complete Fulbright Bulgaria records and publish the source pair."""

import datetime
import hashlib
import re

from common import data_source
import get_data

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
    for track in get_data.TRACKS
}


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def record_id(track):
    key = f"{get_data.SOURCE_ID}|{track}"
    return hashlib.sha256(key.encode()).hexdigest()[:24]


def closing_time(deadline):
    if not deadline:
        return None
    value = datetime.datetime.fromisoformat(deadline)
    if value.tzinfo is None:
        if deadline != value.date().isoformat():
            raise ValueError("Invalid date-only deadline")
        value = value.replace(tzinfo=data_source.LATEST_DAY)
        value += datetime.timedelta(days=1)
    return value


def format_records(outcome, previous, checked):
    """Validate each track separately and protect newer rounds on gaps."""
    old = {item["id"]: item for item in previous}
    records = {}
    verified = {}
    format_error = None
    for row in outcome["rows"]:
        try:
            if not isinstance(row["track"], str) or not row["track"].strip():
                raise ValueError("Invalid applicant identity")
            identity = record_id(row["track"])
            prior = old.get(identity, {})
            closing_time(row.get("deadline"))
            verified[identity] = row
            if "excluded" in row:
                if prior and row["excluded"] != "removed track":
                    if conflicting_period(row, prior):
                        format_error = "Conflicting programme rounds"
                        continue
                    records[identity] = {"id": identity, "status": "closed"}
                continue
            records[identity] = format_record(row, identity, prior, checked)
        except (ValueError, LookupError, TypeError, AttributeError) as error:
            format_error = f"Invalid track ({type(error).__name__})"
            print("Invalid track", type(error).__name__)
    if format_error or outcome["state"] != "success":
        for identity, row in verified.items():
            if identity in records and identity in old:
                if stale(row, old[identity]):
                    del records[identity]
    if format_error and outcome["state"] == "success":
        outcome.update(state="partial" if records else "failed",
                       stage="format", error=format_error)
    elif (outcome["state"] == "partial" and not records
          and not outcome.get("budget_stop")):
        outcome["state"] = "failed"
    return [records[key] for key in sorted(records)]


def conflicting_period(row, prior):
    """Compare explicit academic rounds before considering deadlines."""
    period = row.get("period")
    if not period:
        return False
    title = prior.get("title", "").replace("-", "–")
    years = re.findall(r"\b20\d{2}–\d{2}(?:\d{2})?\b", title)
    return bool(years) and period.replace("-", "–") not in years


def stale(row, prior):
    """Require matching round evidence for a partial closure."""
    previous = closing_time(prior.get("deadline"))
    current = closing_time(row.get("deadline"))
    regresses = bool(previous and (not current or current < previous))
    if "excluded" not in row:
        return regresses
    if row["excluded"] == "ended edition":
        return False
    period = row.get("period")
    if period:
        title = prior.get("title", "").replace("-", "–")
        if period.replace("-", "–") not in title:
            return True
        # An elapsed original deadline alone cannot cancel an extension.
        return row["excluded"] == "deadline" and regresses
    return not previous or current != previous


def format_record(row, identity, prior, checked):
    track = row["track"]
    if row["deadline"] is not None and not row["deadline"]:
        raise ValueError("Invalid deadline")
    category = row["categories"]
    countries = row["hosts"] + row["eligible"]
    if (not row["title"].strip() or not row["summary"].strip()
            or len(row["summary"].encode("utf-16-le")) // 2 > 600
            or not get_data.public_path(row["url"])
            or not category or any(c not in CATEGORIES for c in category)
            or any(not re.fullmatch(r"[A-Z]{2}", c) for c in countries)
            or row["status"] not in {"open", "unknown"}):
        raise ValueError("Invalid Fulbright Bulgaria record")
    record = {
        "id": identity, "title": row["title"], "url": row["url"],
        "source": get_data.SOURCE_ID, "source_url": get_data.SOURCE_URL,
        "published_at": None, "summary": row["summary"],
        "tags": [], "location": None, "deadline": row["deadline"],
        "language": row["language"], "category": category[0],
        "categories": category, "kind": row["kind"],
        "host_countries": row["hosts"],
        "eligible_countries": row["eligible"],
        "publisher_country": get_data.PUBLISHER_COUNTRY,
        "status": row["status"],
        "classification": {
            "method": "publisher-field-extraction",
            "status": "unknown" if category == ["other"] else "classified",
            "evidence": [
                get_data.ATTRIBUTION, "Programme/track: " + track,
                "Current source fields: " + row["summary"],
            ],
        },
        "summary_language": "en",
    }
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
    return record


def publish(outcome):
    """Publish verified tracks and clean elapsed deadlines on every attempt."""
    baseline = outcome.get("baseline") or data_source.snapshot(
        get_data.SOURCE_ID
    )
    previous = outcome.get("previous")
    if previous is None:
        previous = data_source.read(
            get_data.SOURCE_ID, baseline, "metadata.json", {}
        )
    old = data_source.read(get_data.SOURCE_ID, baseline, "data.json", [])
    if baseline["files"] and (previous.get("source") != get_data.SOURCE_ID
                              or len(old) != previous.get("record_count")):
        raise ValueError("Inconsistent source pair")
    checked = utc_now()
    stats = outcome["stats"]
    records = format_records(outcome, old, checked)
    success = outcome["state"] == "success"
    count = len(records)
    metadata = {
        "display_name": "Fulbright Bulgaria",
        "source": get_data.SOURCE_ID, "source_url": get_data.SOURCE_URL,
        "website_url": get_data.WEBSITE_URL, "language": get_data.LANGUAGE,
        "publisher_country": get_data.PUBLISHER_COUNTRY,
        "publisher_type": get_data.PUBLISHER_TYPE,
        "attribution": get_data.ATTRIBUTION,
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": (checked if success else
                            previous.get("last_success_at")),
        "last_checked_at": (checked if success else
                            previous.get("last_checked_at")),
        "record_count": count,
        "message": (f"Stored {count} Fulbright Bulgaria records"
                    if success else "Incomplete Fulbright Bulgaria refresh"),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        refusal = outcome.get("publisher_refusal")
        if not refusal and "retry_at" not in outcome:
            refusal = previous.get("publisher_refusal")
        if refusal:
            metadata["publisher_refusal"] = refusal
    timing = outcome if "retry_at" in outcome else previous
    for key in ("rate_limit_strikes", "interval", "page_interval",
                "robots_delay", "quota_until", "quota_interval",
                "retry_at", "not_before"):
        if key in timing:
            metadata[key] = timing[key]
    files = {"data.json": records, "metadata.json": metadata}
    outcome["revision"] = data_source.commit(
        get_data.SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=not success,
    )
    stored = {item["id"] for item in files["data.json"]}
    stats["published"] = len(stored) if outcome["revision"] else 0
    stats["excluded"] = sum(
        record_id(row["track"]) not in stored for row in outcome["rows"]
        if isinstance(row, dict) and isinstance(row.get("track"), str)
    )
