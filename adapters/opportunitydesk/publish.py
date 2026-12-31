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


def _record(row, urls, checked, now):
    prior = urls.get(row["url"].rstrip("/"), {})
    if row["closed"]:
        return {"id": prior["id"], "status": "closed"}

    title = row["title"]
    url = prior.get("url", row["url"])
    choices = row["deadlines"]
    deadline = choices[0] if len(choices) == 1 else None
    # Mirror the website review boundary and retain the reported date.
    review = deadline and int(deadline[:4]) > 2100
    elapsed = choices and all(expired(d, now) for d in choices)
    if elapsed:
        if prior:
            return {"id": prior["id"], "status": "expired"}
        return None
    if not prior and len(choices) > 1 and all(
            data_source.near_deadline({"deadline": d}, now,
                                      date_zone=data_source.LATEST_DAY)
            for d in choices):
        return None
    categories = _categories(row["tags"], title)
    record_id = prior.get("id") or hashlib.sha256(
        f"{SOURCE}|{url}".encode()).hexdigest()[:24]
    if review:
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
        "status": "open" if deadline and not review else "unknown",
        "classification": {
            "method": "publisher-taxonomy-and-article-v2",
            "status": "classified",
            "evidence": [url],
        },
    }
    content = {k: v for k, v in prior.items() if k not in TIMES}
    same = record == content
    updated = prior.get("updated_at", checked) if same else checked
    record.update(created_at=prior.get("created_at", checked),
                  first_seen_at=prior.get("first_seen_at", checked),
                  updated_at=updated,
                  last_checked_at=checked, last_seen_at=checked)
    return record


def _records(outcome, previous, checked):
    urls = {item["url"].rstrip("/"): item for item in previous}
    now = datetime.fromisoformat(checked)
    records = {}
    conflicts = set()
    for index, row in enumerate(outcome["rows"], 1):
        try:
            record = _record(row, urls, checked, now)
            if record is None:
                continue
            key = record["id"]
            if key in records or key in conflicts:
                conflicts.add(key)
                records.pop(key, None)
                raise ValueError(f"Duplicate record ID {key}")
            records[key] = record
        except Exception as error:
            message = f"Format failure at row {index}: {type(error).__name__}"
            if outcome["state"] == "success":
                outcome.update(state="failed", stage="format", error=message)
            print(message, flush=True)
    if outcome["state"] in ("failed", "partial"):
        outcome["state"] = "partial" if records else "failed"
    return [records[key] for key in sorted(records)]


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    records = _records(outcome, previous, checked)
    files = {"data.json": records}
    success = outcome["state"] == "success"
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
        "record_count": len(records),
        "message": (f"Refresh retained {len(records)} records" if success
                    else f"Incomplete refresh during {outcome['stage']}: "
                         f"{outcome['error']}"),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
    if "timing" in outcome:
        metadata.update(outcome["timing"])
    else:
        for key in ("retry_at", "strikes", "physical_gap", "inventory_gap",
                    "inventory_at", "quota_interval", "quota_until"):
            if key in old:
                metadata[key] = old[key]
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=not success)
    if revision:
        print(f"Published {metadata['record_count']} records at {revision}")
