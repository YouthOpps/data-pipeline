"""Format the native M1 records and publish the source pair atomically."""

from datetime import date, datetime, timezone
import re
import time

from common import data_source
from get_data import ATTRIBUTION, ENTRY, PARIS, PUBLISHER, SOURCE, WEBSITE

TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _records(rows, previous, checked):
    existing = {record["id"]: record for record in previous}
    if len(existing) != len(previous):
        raise ValueError("Duplicate prior identities")
    instant = datetime.fromisoformat(checked.replace("Z", "+00:00"))
    today = instant.astimezone(PARIS).date()
    result = []
    for row in rows:
        native = row["native"]
        year = row["year"]
        name = row["name"]
        if not re.fullmatch(r"ME\d+", native) or not 2000 <= year < 2100 or not name:
            raise ValueError("Invalid native programme identity")
        record_id = f"{SOURCE}-{native}-{year}"
        old = existing.get(record_id, {})
        deadline = row["deadline"]
        if row["closed"] and deadline is None:
            deadline = old.get("deadline")
        expired = False
        if deadline is not None:
            if "T" in deadline:
                cutoff = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
                expired = instant > cutoff
            else:
                expired = date.fromisoformat(deadline) < today
        if (row["closed"] or expired) and (not old or not deadline):
            continue
        record = {
            "id": record_id,
            "title": f"Université de Strasbourg · {name} M1 ({year}–{year + 1})",
            "url": ENTRY, "source": SOURCE, "source_url": ENTRY, "published_at": None,
            "summary": (
                f"First-year master’s admission in {name} at the University of Strasbourg. "
                "The faculty directs applicants to Mon Master and lists other procedures by "
                "applicant situation. Check the university’s official instructions for opening "
                "dates and the applicable application route."
            ),
            "tags": ["master-admissions", "university-admissions"],
            "category": "training", "categories": ["training"], "kind": "opportunity",
            "location": "Strasbourg, France", "language": "en", "summary_language": "en",
            "host_countries": ["FR"], "eligible_countries": [], "publisher_country": "FR",
            "attribution": ATTRIBUTION, "deadline": deadline,
            "status": "expired" if row["closed"] or expired else "unknown",
            "classification": {
                "method": "editorial-review", "status": "unknown", "evidence": [ENTRY],
            },
        }
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=old.get("updated_at", checked) if same else checked,
                      last_checked_at=checked, last_seen_at=checked)
        result.append(record)
    if len({record["id"] for record in result}) != len(result):
        raise ValueError("Duplicate first-year programme identities")
    return sorted(result, key=lambda record: record["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            if old and (old.get("source") != SOURCE or old.get("source_url") != ENTRY
                        or old.get("record_count") != len(previous)):
                raise ValueError("The previous Strasbourg source pair disagrees")
            files["data.json"] = _records(outcome["rows"], previous, checked)
            scanned = len(outcome["rows"])
            submitted = {record["id"] for record in files["data.json"]}
        except Exception as error:
            files.clear()
            outcome.update(state="failed", stage="format", error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "source": SOURCE, "display_name": PUBLISHER, "source_url": ENTRY,
        "website_url": WEBSITE, "language": "en", "publisher_type": "university",
        "publisher_country": "FR", "attribution": ATTRIBUTION,
        "state": outcome["state"], "status": "success" if success else "fail",
        "record_count": count, "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "message": f"Refresh published {count} records" if success else "Last good data retained",
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    if outcome["rate_limit_strikes"]:
        metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=PARIS if success else None
    )
    count = files["metadata.json"]["record_count"]
    if success:
        stored = {record["id"] for record in files["data.json"]}
        excluded = scanned - len(submitted & stored)
        retained = sum(record["id"] in stored for record in previous)
        outcome["publication"] = (
            f"Read {scanned} programme records, excluded {excluded}, "
            f"retained {retained} previous IDs and stored {count} records at {revision}"
        )
    else:
        print(f"Published {outcome['state']} metadata at {revision}; retained {count} records",
              flush=True)
