"""Format Harno's academic programmes and publish only its source pair."""

from datetime import date, datetime, timezone
import re
import time

from common import data_source
from get_data import ATTRIBUTION, SOURCE_ID, SOURCE_URL, TALLINN

TIMES = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}

# First sightings for IDs absent from the current pair. The source history
# at 98eb83ef and c07de516 records identical creation and first-seen times.
RETURNING_IDS = {
    **dict.fromkeys((
        "9c335c7274ade4d27fe84718", "a3910f205b2a01d3aa8ff239",
        "b83cfbb0dfd31c22d7214ed5", "c5ed1ee0fa27835265cbd090",
        "faa8ba066a793bec8fa3c705",
    ), "2026-10-08T23:43:59.883Z"),
    **dict.fromkeys((
        "0125d235db215f8fd86b5539", "0db33048f47332b392f8a26a",
        "382655c774ccc96a507e6b59", "48ba2cfb53dcf5a61acf5c58",
        "55a9c36a9d1186dda64e3731", "9bc31221862d2d5a40627625",
        "bc4d14caae0ff752cec68d0f", "d8a8870f2b15e721cd8b8a9e",
        "f64e096a77c5cfeb1d9e4bef",
    ), "2026-10-14T21:06:55.286Z"),
}


def utc_now():
    """Return a timestamp in the existing source's UTC format."""
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def _expired(deadline, now):
    """Keep local calendar days inclusive and honor explicit instants."""
    if not deadline:
        return False
    if "T" in deadline:
        return datetime.fromisoformat(deadline) < now
    return date.fromisoformat(deadline) < now.astimezone(TALLINN).date()


def _status(row, now):
    """Exclude only proven closures and fully elapsed application windows."""
    if row["closed"] or _expired(row["deadline"], now):
        return "expired"
    windows = row["application_windows"]
    if windows and all(_expired(window["deadline"], now) for window in windows):
        return "expired"
    today = now.astimezone(TALLINN).date()
    for window in windows:
        opening = window["opening"]
        if (opening and date.fromisoformat(opening) <= today
                and window["deadline"]
                and not _expired(window["deadline"], now)):
            return "open"
    return "unknown"


def _records(rows, previous, checked):
    """Preserve prior identities, creation times and first sightings."""
    if not rows:
        raise ValueError("Missing complete Harno inventory")
    existing = {record["id"]: record for record in previous}
    now = datetime.fromisoformat(checked)
    records = {}
    for row in rows:
        status = _status(row, now)
        record_id = row["id"]
        deadline = row["deadline"]
        if status == "expired":
            if record_id not in existing:
                continue
            # Multi-window programmes have no single deadline while current.
            windows = row["application_windows"]
            if not deadline:
                deadline = (
                    windows[-1]["deadline"] if windows
                    else existing[record_id].get("deadline")
                )
        if record_id in records or not re.fullmatch(r"[a-f0-9]{24}", record_id):
            raise ValueError("Invalid or duplicate Harno ID")
        if (not row["title"].strip()
                or len(row["summary"].encode("utf-16-le")) // 2 > 600):
            raise ValueError("Invalid Harno title or summary")
        record = {
            "id": record_id,
            "title": row["title"],
            "url": row["url"],
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "published_at": None,
            "summary": row["summary"],
            "tags": [],
            "location": None,
            "deadline": deadline,
            "language": row["language"],
            "category": row["category"],
            "categories": [row["category"]],
            "kind": row["kind"],
            "host_countries": row["host_countries"],
            "eligible_countries": row["eligible_countries"],
            "publisher_country": "EE",
            "status": status,
            "classification": {
                "method": "publisher-html",
                "status": "classified",
                "evidence": row["evidence"],
            },
            "application_windows": row["application_windows"],
        }
        old = existing.get(record_id, {})
        before = {key: value for key, value in old.items() if key not in TIMES}
        updated = old.get("updated_at") if before == record else checked
        first_seen = RETURNING_IDS.get(record_id, checked)
        record.update(
            created_at=old.get("created_at") or first_seen,
            first_seen_at=old.get("first_seen_at") or first_seen,
            updated_at=updated or checked,
            last_seen_at=checked,
            last_checked_at=checked,
        )
        records[record_id] = record
    return [records[key] for key in sorted(records)]


def publish(outcome):
    """Commit a complete pair on success, or metadata alone on failure."""
    baseline = outcome["baseline"]
    old = outcome["previous"]
    has_pair = bool(baseline["files"])
    if has_pair and (old.get("source") != SOURCE_ID
                     or not old.get("last_success_at")
                     or type(old.get("record_count")) is not int
                     or old["record_count"] < 0):
        raise ValueError("Invalid previous Harno metadata")
    checked = utc_now()
    stats = outcome["stats"]
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
            if has_pair and len(previous) != old["record_count"]:
                raise ValueError("Inconsistent Harno source pair")
            records = _records(outcome["rows"], previous, checked)
        except (OSError, RuntimeError, TypeError, ValueError,
                LookupError) as error:
            outcome.update(
                state="failed", stage="format", error=type(error).__name__
            )
        else:
            files["data.json"] = records
    success = outcome["state"] == "success"
    if not success and not has_pair:
        return
    count = len(files["data.json"]) if success else old["record_count"]
    metadata = {
        "display_name": "Harno",
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": SOURCE_URL,
        "language": "en",
        "publisher_country": "EE",
        "publisher_type": "government",
        "attribution": ATTRIBUTION,
        "state": outcome["state"],
        "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old["last_success_at"],
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": (f"Stored {count} Harno records" if success
                    else "Last good Harno records retained"),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        stats["retained"] = count
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    if outcome["rate_limit_strikes"]:
        metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    files["metadata.json"] = metadata
    if success:
        outcome["revision"] = data_source.commit(
            SOURCE_ID, baseline, files, date_zone=TALLINN
        )
        stored = {record["id"] for record in files["data.json"]}
        stats["excluded"] = sum(
            row["id"] not in stored for row in outcome["rows"]
        )
        stats["published"] = files["metadata.json"]["record_count"]
    else:
        outcome["revision"] = data_source.commit(SOURCE_ID, baseline, files)
