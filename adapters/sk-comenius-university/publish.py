"""Preserve record history and publish only a complete source pair."""

from datetime import datetime
import hashlib
from zoneinfo import ZoneInfo

from common import data_source

SOURCE = "sk-comenius-university"
ATTRIBUTION = ("Comenius University, Faculty of Mathematics, "
               "Physics and Informatics (FMFI)")


def format_records(records, previous, checked):
    old = {row["id"]: row for row in previous}
    today = datetime.fromisoformat(checked).astimezone(
        ZoneInfo("Europe/Bratislava")
    ).date().isoformat()
    result = {}
    for key, record in records.items():
        deadline = record.get("deadline")
        if record.get("closed") or deadline and deadline < today:
            continue
        identity = hashlib.sha256(
            f"{SOURCE}|{key}".encode()
        ).hexdigest()[:24]
        prior = old.get(identity, {})
        row = dict(record, source=SOURCE, id=identity, language="sk",
                   summary_language="en",
                   publisher_country="SK", eligible_countries=[],
                   status="open" if deadline and deadline > today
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
    print("Published", data_source.commit(SOURCE, baseline, files))
