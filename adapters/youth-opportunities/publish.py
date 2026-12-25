"""Convert current publisher facts to the YouthOpps catalog and publish them."""

from datetime import datetime, timezone
import time

from common import data_source
from get_data import API, BROWSE, SOURCE, WEBSITE

TAXONOMY = {
    "Scholarships": "scholarships", "Masters/Post Graduate": "scholarships",
    "PhD/Post Doctoral": "scholarships", "Undergraduate": "scholarships",
    "Internships": "internships", "Jobs": "jobs", "Voluntary": "volunteering",
    "Fellowships": "fellowships", "Workshops": "training",
    "Summer School/Winter School": "training", "Competitions": "competitions",
    "Awards": "competitions", "Grants": "grants",
}
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _deadline(row):
    """Use a flagged Unix time or the Browse card's published closing instant."""
    flag, epoch = row["has_deadline"], row["deadline"]
    label = row["visible_deadline"]
    if flag in (None, False, 0, "0", "") and not label:
        return None  # The API can retain a stale epoch for an ongoing listing.
    closing = None
    if flag in (True, 1, "1") and str(epoch).isascii() and str(epoch).isdecimal():
        try:
            if int(epoch) > 0:
                closing = datetime.fromtimestamp(int(epoch), timezone.utc)
        except (OverflowError, OSError, ValueError):
            pass
    if label:
        try:
            visible = datetime.fromisoformat(label)
            if visible.tzinfo:
                if closing and closing != visible:
                    raise RuntimeError(f"Conflicting closing times for post {row['id']}")
                closing = visible.astimezone(timezone.utc)
        except ValueError:
            pass
    if not closing:
        raise ValueError(f"Unreadable closing time for post {row['id']}")
    return closing.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _records(rows, previous, checked):
    existing = {item["id"].replace(SOURCE + ":", SOURCE + "-", 1): item
                for item in previous}
    records = []
    for row in rows:
        native_id = str(row["id"])
        record_id = SOURCE + "-" + native_id
        if not row["title"]:
            raise ValueError(f"{record_id} has no title")
        deadline = _deadline(row)
        if deadline and deadline < checked:
            continue
        tags = row["tags"]
        categories = list(dict.fromkeys(TAXONOMY[t] for t in tags if t in TAXONOMY)) or ["other"]
        summary = "A Youth Opportunities listing"
        if tags:
            summary += " classified as " + ", ".join(tags)
        summary += "."
        if row["location"]:
            summary += " Listed location: " + row["location"] + "."
        if deadline:
            summary += (" The publisher supplies a closing instant; check the linked "
                        "announcement for eligibility and application instructions.")
        else:
            summary += (" No active closing instant is supplied; check the linked "
                        "announcement for availability, eligibility and application instructions.")
        record = {
            "id": record_id, "title": row["title"], "url": row["url"],
            "source": SOURCE, "source_url": BROWSE, "publisher_country": "BD",
            "language": "en", "kind": "opportunity", "published_at": None,
            "summary": summary.encode("utf-16-le")[:1200].decode("utf-16-le", "ignore"),
            "tags": tags, "category": categories[0], "categories": categories,
            "host_countries": [], "eligible_countries": [], "location": row["location"],
            "deadline": deadline, "status": "open" if deadline else "unknown",
            "classification": {
                "method": "publisher-complete-browse-and-compact-facts",
                "status": "classified", "evidence": [BROWSE, API + "posts/" + native_id],
            },
        }
        old = existing.get(record_id, {})
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=old.get("updated_at", checked) if same else checked,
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
            print(f"Scanned {scanned} records, excluded {scanned - len(files['data.json'])} expired.")
        except Exception as error:
            outcome.update(state="failed", stage="format", error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "display_name": "Youth Opportunities", "attribution": "Youth Opportunities",
        "source": SOURCE, "source_url": BROWSE, "website_url": WEBSITE,
        "language": "en", "publisher_country": "BD", "publisher_type": "aggregator",
        "inventory_scope": "complete-publisher-browse-opportunities",
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": f"Refresh retained {count} records" if success else "Last good data retained",
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        if outcome["rate_limit_strikes"]:
            metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    files["metadata.json"] = metadata
    revision = data_source.commit(SOURCE, baseline, files)
    if success:
        print(f"Published {count} records at data-source revision {revision}")
    else:
        print(f"Published {outcome['state']} metadata at {revision}, retained {count} records")
