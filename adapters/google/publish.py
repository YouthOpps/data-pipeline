"""Format Google's programme records and atomically publish the source pair."""

from datetime import datetime, timezone
from hashlib import sha256
import time
from urllib.parse import urlsplit

from common import data_source
from get_data import ENTRY, REVIEWED, SOURCE, SOURCE_URL

NAME = "Google — student and early-career programme information"
ATTRIBUTION = "Google — official student and early-career programme information"
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at",
         "last_checked_at"}


def utc_now():
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return now.replace("+00:00", "Z")


def _record_id(url):
    parts = urlsplit(url)
    identity = url if parts.path.rstrip("/") in REVIEWED else url.rstrip("/")
    return sha256(f"{SOURCE}|{identity}".encode()).hexdigest()[:24]


def _records(rows, previous, checked):
    existing = {record["id"]: record for record in previous}
    records, identities = [], set()
    for row in rows:
        identity = _record_id(row["url"])
        if identity in identities:
            raise ValueError("Duplicate Google programme identity")
        identities.add(identity)
        record = {
            **row, "id": identity, "source": SOURCE, "source_url": SOURCE_URL,
            "category": row["categories"][0], "kind": "programme-overview",
            "eligible_countries": [], "language": "en",
            "summary_language": "en",
            "publisher_country": "US", "published_at": None, "location": None,
            "tags": [], "classification": {
                "method": "editorial-review", "status": "classified",
                "evidence": ["Google official programme information",
                             row["url"]],
            },
        }
        old = existing.get(identity, {})
        if record["status"] == "expired" and not record["deadline"]:
            record["deadline"] = old.get("deadline")
        before = {key: value for key, value in old.items() if key not in TIMES}
        updated = old.get("updated_at") if record == before else checked
        record.update(created_at=old.get("created_at") or checked,
                      first_seen_at=old.get("first_seen_at") or checked,
                      updated_at=updated or checked,
                      last_seen_at=checked, last_checked_at=checked)
        records.append(record)
    return sorted(records, key=lambda record: record["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            records = _records(outcome["rows"], previous, checked)
        except (RuntimeError, ValueError, OSError, TypeError,
                KeyError) as error:
            message = " ".join(str(error).split())[:250]
            outcome.update(state="failed", stage="format", error=message)
        else:
            files["data.json"] = records
    success = outcome["state"] == "success"
    if not success and not baseline["files"]:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "source": SOURCE, "source_url": SOURCE_URL, "website_url": ENTRY,
        "display_name": "Google", "name": NAME, "language": "en",
        "publisher_country": "US", "publisher_type": "company",
        "attribution": ATTRIBUTION,
        "status": "success" if success else "fail", "state": outcome["state"],
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count, "error": outcome.get("error"),
        "message": (f"Google programme inventory contains {count} records"
                    if success else "Last good data retained"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
    for name in ("publisher_refusal", "rate_limit_strikes"):
        if outcome.get(name):
            metadata[name] = outcome[name]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    files["metadata.json"] = metadata
    stats = outcome["stats"]
    if not success:
        outcome["data_revision"] = data_source.commit(SOURCE, baseline, files)
        stats["published_records"] = 0
        stats["last_good_records"] = count
        return

    outcome["data_revision"] = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY
    )
    previous_ids = {record["id"] for record in previous}
    submitted_ids = {record["id"] for record in records}
    stored_ids = {record["id"] for record in files["data.json"]}
    stats.update(
        published_records=files["metadata.json"]["record_count"],
        retained_ids=len(previous_ids & stored_ids),
        excluded_expired=len(submitted_ids - stored_ids),
        stored_expired=sum(record["status"] == "expired"
                           for record in files["data.json"]),
    )
