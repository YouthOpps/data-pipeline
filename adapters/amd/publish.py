"""Format the complete AMD inventory and atomically update its source pair."""

from datetime import date, datetime, timedelta, timezone
import time

from common import data_source
from get_data import ENTRY, SOURCE

ATTRIBUTION = "AMD official early-career job listings"
TIMES = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at",
}
# Match the website's conservative cutoff for an unstated publisher timezone.
LATEST_DAY = timezone(-timedelta(hours=12))


def utc_now():
    current = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return current.replace("+00:00", "Z")


def _expired(deadline, checked):
    if not deadline:
        return False
    if "T" in deadline:
        return datetime.fromisoformat(deadline) <= checked
    return date.fromisoformat(deadline) < checked.astimezone(LATEST_DAY).date()


def _records(rows, previous, checked, stats):
    existing = {record["id"]: record for record in previous}
    records = []
    now = datetime.fromisoformat(checked)
    stats["excluded"]["expired"] = 0
    for row in rows:
        old = existing.get(row["id"])
        deadline = row["deadline"]
        if row.get("closed") and old and not deadline:
            deadline = old.get("deadline")
        expired = _expired(deadline, now)
        if expired and not row.get("closed"):
            stats["excluded"]["expired"] += 1
        if old and deadline and (expired or row.get("closed")):
            record = {**old, "status": "expired", "deadline": deadline,
                      "last_checked_at": checked}
            if old.get("status") != "expired" or old.get("deadline") != deadline:
                record["updated_at"] = checked
            records.append(record)
        if expired or row.get("closed"):
            continue
        record = {
            **row, "source": SOURCE, "source_url": ENTRY, "status": "open",
            "host_countries": ["US"], "eligible_countries": [], "employer": "AMD",
            "publisher_country": "US", "attribution": ATTRIBUTION,
            "source_documents": [ENTRY, row["url"]],
        }
        old = old or {}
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
            records = _records(outcome["rows"], previous, checked, outcome["stats"])
        except (RuntimeError, ValueError, OSError, TypeError, KeyError) as error:
            message = " ".join(str(error).split())[:250]
            outcome.update(state="failed", stage="format", error=message)
        else:
            files["data.json"] = records
            stats = outcome["stats"]
            stats["open_vacancies"] = sum(record["status"] == "open"
                                          for record in records)
    success = outcome["state"] == "success"
    if not success and not baseline["files"]:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    files["metadata.json"] = {
        "source": SOURCE, "source_url": ENTRY, "website_url": ENTRY,
        "display_name": "AMD", "name": "AMD US early-career vacancies",
        "description": ATTRIBUTION, "publisher_country": "US",
        "attribution": ATTRIBUTION, "status": "success" if success else "fail",
        "state": outcome["state"], "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count, "error": outcome.get("error"),
        "message": (f"US early-career inventory contains "
                    f"{stats['open_vacancies']} open vacancies"
                    if success else "Last good data retained"),
    }
    metadata = files["metadata.json"]
    if not success:
        metadata["failure_stage"] = outcome["stage"]
    if outcome.get("publisher_refusal"):
        metadata["publisher_refusal"] = outcome["publisher_refusal"]
    if outcome["rate_limit_strikes"]:
        metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    outcome["data_revision"] = data_source.commit(
        SOURCE, baseline, files, date_zone=LATEST_DAY
    )
    outcome["stats"]["published_records"] = metadata["record_count"] if success else 0
    if success:
        previous_ids = {record["id"] for record in previous}
        stats["retained_ids"] = sum(record["id"] in previous_ids
                                    for record in files["data.json"])
    else:
        outcome["stats"]["last_good_records"] = count
