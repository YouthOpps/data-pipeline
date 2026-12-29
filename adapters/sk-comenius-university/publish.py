"""Preserve record history and publish only a complete source pair."""

from datetime import datetime
import hashlib
from zoneinfo import ZoneInfo

from common import data_source

SOURCE = "sk-comenius-university"
DATE_ZONE = ZoneInfo("Europe/Bratislava")
ATTRIBUTION = ("Comenius University, Faculty of Mathematics, "
               "Physics and Informatics (FMFI)")


def format_records(records, previous, checked):
    old = {row["id"]: row for row in previous}
    local_time = datetime.fromisoformat(checked).astimezone(DATE_ZONE)
    today = local_time.date().isoformat()
    result = {}
    for key, record in records.items():
        deadline = record.get("deadline")
        identity = hashlib.sha256(
            f"{SOURCE}|{key}".encode()
        ).hexdigest()[:24]
        prior = old.get(identity, {})
        elapsed = bool(deadline and deadline < today)
        if elapsed:
            # Shared publication retains unchanged elapsed deadlines.
            if not prior or prior.get("deadline") == deadline:
                continue
        elif record.get("closed"):
            deadline = deadline or prior.get("deadline")
            if not prior or not deadline:
                continue
            elapsed = True
        elif not deadline and prior.get("deadline") and prior["deadline"] < today:
            # Leave elapsed records to shared retention.
            continue
        row = dict(record, source=SOURCE, id=identity, language="sk",
                   summary_language="en",
                   publisher_country="SK", eligible_countries=[],
                   deadline=deadline,
                   status="expired" if elapsed else "open" if deadline
                   else "unknown")
        row.pop("closed", None)
        row.setdefault("source_url", row["url"])
        row.setdefault("published_at", None)
        row.update(categories=[row["category"]], tags=[], location=None)
        row["classification"] = {
            "method": "faculty-programme" if row["kind"] == "programme-overview"
                      else "faculty-call",
            "status": "classified",
            "evidence": [ATTRIBUTION, row["url"], row["title"], row["summary"]],
        }
        changed = any(prior.get(k) != v for k, v in row.items())
        row.update(
            created_at=prior.get("created_at", checked),
            first_seen_at=prior.get("first_seen_at", checked),
            updated_at=checked if changed else prior.get("updated_at", checked),
            last_seen_at=checked, last_checked_at=checked,
        )
        result[identity] = row
    return list(result.values())


def publish(baseline, files):
    revision = data_source.commit(SOURCE, baseline, files, date_zone=DATE_ZONE)
    count = files["metadata.json"]["record_count"]
    print("Published", revision, "records", count)
