"""Format Opportunity Desk calls and publish the source pair."""

from datetime import datetime, timezone
import hashlib
import re

from common import data_source
from get_data import ENTRY, SOURCE, WEBSITE, expired

PUBLISHER = "Opportunity Desk"
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at",
         "last_checked_at"}
RULES = {
    "scholarships": r"scholarships?|bursaries|bursary",
    "internships": r"internships?",
    "volunteering": r"volunteer(?:ing|s)?",
    "fellowships": r"fellowships?",
    "training": r"training|courses?|workshops?",
    "competitions": r"competitions?|contests?|awards?|prizes?|challenges?",
    "grants": r"grants?",
    "jobs": r"jobs?|careers?",
}


def utc_now():
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return stamp.replace("+00:00", "Z")


def _categories(tags, title):
    names = [name for name, rule in RULES.items()
             if any(re.fullmatch(rule, tag, re.I) for tag in tags)]
    if not names:
        names = [name for name, rule in RULES.items()
                 if re.search(rf"\b(?:{rule})\b", title, re.I)]
    return names or ["other"]


def _records(rows, previous, checked):
    existing = {item["id"]: item for item in previous}
    urls = {item["url"].rstrip("/"): item for item in previous}
    now = datetime.fromisoformat(checked)
    records = []
    for row in rows:
        title = row["title"]
        prior = urls.get(row["url"].rstrip("/"), {})
        url = prior.get("url", row["url"])
        choices = row["deadlines"]
        deadline = choices[0] if len(choices) == 1 else None
        closed = row["closed"]
        if closed and not choices:
            deadline = prior.get("deadline")
        # Mirror the existing website review boundary and retain its evidence.
        review = deadline and int(deadline[:4]) > 2100
        if closed and (not prior or not deadline or review):
            continue
        elapsed = choices and all(expired(d, now) for d in choices)
        if (elapsed and not closed
                and (not prior or not deadline or prior.get("deadline") == deadline)):
            continue
        categories = _categories(row["tags"], title)
        record_id = prior.get("id") or hashlib.sha256(
            f"{SOURCE}|{url}".encode()).hexdigest()[:24]
        if closed:
            summary = ("Opportunity Desk confirms applications are closed. "
                       f"The listed deadline was {deadline}.")
        elif review:
            summary = (
                f"Opportunity Desk reports {deadline}. "
                "The deadline remains unverified."
            )
        elif deadline:
            summary = f"Opportunity Desk lists a deadline of {deadline}."
        elif choices:
            summary = ("Opportunity Desk lists several deadlines. "
                       "Check which applies to your application.")
        elif row["ongoing"]:
            summary = ("Opportunity Desk lists no fixed "
                       "closing date for this call.")
        else:
            summary = ("Opportunity Desk lists this call. "
                       "Check the original announcement for the closing date.")
        record = {
            "id": record_id, "title": title, "url": url, "source": SOURCE,
            "source_url": ENTRY,
            "language": "en", "published_at": row["published_at"],
            "tags": row["tags"],
            "location": row["location"], "summary": summary,
            "category": categories[0],
            "categories": categories, "kind": "opportunity",
            "host_countries": row["hosts"],
            "eligible_countries": row["eligible"], "publisher_country": None,
            "deadline": deadline,
            "status": ("expired" if closed or elapsed else
                       "open" if deadline and not review else "unknown"),
            "classification": {
                "method": "publisher-taxonomy-and-article-v2",
                "status": "classified",
                "evidence": [url],
            },
        }
        old = existing.get(record_id, {})
        content = {k: v for k, v in old.items() if k not in TIMES}
        same = record == content
        updated = old.get("updated_at", checked) if same else checked
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=updated,
                      last_checked_at=checked, last_seen_at=checked)
        records.append(record)
    return sorted(records, key=lambda item: item["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            files["data.json"] = _records(outcome["rows"], previous, checked)
            scanned = len(outcome["rows"])
            expired_count = scanned - len(files["data.json"])
            print(f"Rechecked {scanned} calls before publication, "
                  f"excluded {expired_count} newly expired.")
            retained = {item["id"] for item in files["data.json"]}
            matched = sum(item["id"] in retained for item in previous)
            print(f"Retained {matched} "
                  f"of {len(previous)} previous IDs")
        except Exception as error:
            outcome.update(state="failed", stage="format",
                           error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "display_name": PUBLISHER, "attribution": PUBLISHER,
        "source": SOURCE,
            "source_url": ENTRY, "website_url": WEBSITE,
        "language": "en", "publisher_country": None,
        "publisher_type": "aggregator",
        "inventory_scope": "individual-public-announcements",
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": (f"Refresh retained {count} records" if success
                    else "Last good data retained"),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
    metadata.update(outcome["timing"])
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY)
    if success:
        count = files["metadata.json"]["record_count"]
        print(f"Published {count} records at data-source revision {revision}")
    else:
        print(f"Published {outcome['state']} metadata at {revision}, "
              f"retained {count} records")
