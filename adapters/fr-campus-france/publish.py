"""Format CampusBourses programme overviews and publish an atomic pair."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from html import unescape
import json
from pathlib import Path
import re

from common import data_source
from get_data import HOME

SOURCE = "fr-campus-france"
DATE_ZONE = ZoneInfo("Europe/Paris")
TYPES = {
    "1": "Study",
    "2": "Research",
    "3": "Internship",
    "4": "Travel",
    "5": "Partial tuition fee waivers",
    "6": "Partial fee waivers (CVEC, Health insurance)",
}
CARE_URL = (
    "https://www.sciencespo.fr/students/fr/financer/"
    "bourses-aides-financieres/bourse-care/"
)


def now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def inventory(result, deadlines):
    rows = result["programs"]
    if result["op"] != 1 or not rows or len(rows) != result["count"]:
        raise ValueError("Incomplete or empty CampusBourses catalogue")
    facts = {}
    for row in rows:
        number = row["bourseId"]
        if type(number) is not int or number <= 0:
            raise ValueError("Invalid programme ID")
        title = " ".join(unescape(row["title"]).split())
        if not title or re.search(r"<[^>]+>", title):
            raise ValueError(f"Invalid programme title for {number}")
        types = sorted(row["typeListId"].split(","))
        if len(types) != len(set(types)) or not TYPES.keys() >= set(types):
            raise ValueError(f"Invalid support types for {number}")
        deadline = row.get("endAt") if deadlines else None
        if deadline:
            try:
                deadline = date.fromisoformat(deadline).isoformat()
            except (TypeError, ValueError):
                deadline = None
        programme = title, types, deadline or None
        if number in facts and facts[number] != programme:
            raise ValueError(f"Conflicting programme facts for {number}")
        facts[number] = programme
    return facts


def format_records(first, second, previous, checked, deadlines):
    facts = inventory(first, deadlines)
    if facts != inventory(second, deadlines):
        raise ValueError("CampusBourses inventories disagree")
    old = {row["id"]: row for row in previous}
    records = []
    today = datetime.fromisoformat(checked).astimezone(
        DATE_ZONE
    ).date().isoformat()
    for number, (title, types, deadline) in sorted(facts.items()):
        key = f"{SOURCE}-{number}"
        expired = deadline is not None and deadline < today
        if expired and key not in old:
            continue
        prior = old.get(key, {})
        url = HOME
        summary = (
            "Find this programme by its title in the official CampusBourses "
            "catalogue. Check the programme details there for application "
            "conditions and dates."
        )
        if number == 1745 and title == CARE_URL:
            title = "Sciences Po — Bourse CARE"
            url = CARE_URL
            summary = (
                "CampusBourses lists this financial support programme. "
                "See the Sciences Po page for application conditions and dates."
            )
        categories = ["grants"] if "2" in types else []
        if "1" in types or not categories:
            categories.insert(0, "scholarships")
        record = {
            "id": key,
            "title": title,
            "url": url,
            "source": SOURCE,
            "source_url": HOME,
            "published_at": None,
            "summary": summary,
            "tags": [TYPES[t] for t in types],
            "location": None,
            "deadline": deadline,
            "language": "und",
            "category": categories[0],
            "categories": categories,
            "kind": "programme-overview",
            "host_countries": [],
            "eligible_countries": [],
            "publisher_country": "FR",
            "status": "expired" if expired else "unknown",
            "classification": {
                "method": "publisher-financial-support-catalogue",
                "status": "classified",
                "evidence": ["CampusBourses financial-support programme"],
            },
            "summary_language": "en",
        }
        changed = any(prior.get(k) != v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", checked),
            first_seen_at=prior.get("first_seen_at", checked),
            updated_at=checked if changed else prior["updated_at"],
            last_seen_at=checked,
            last_checked_at=checked,
        )
        records.append(record)
    skipped = len(facts) - len(records)
    print(f"Read {len(facts)}, skipped {skipped} unpublished expired")
    return records



def metadata(previous, timing, attempt, state, count, checked, error):
    success = state == "success"
    return {
        "display_name": "Campus France",
        "source": SOURCE,
        "name": "CampusBourses / Campus France",
        "source_url": HOME,
        "website_url": HOME.split("?")[0],
        "language": "und",
        "publisher_country": "FR",
        "publisher_type": "public-institution",
        "attribution": "Source: CampusBourses / Campus France",
        "state": state,
        "status": "success" if success else "fail",
        "last_attempt_at": attempt,
        "last_success_at": checked if success else previous["last_success_at"],
        "last_checked_at": checked if success else previous["last_checked_at"],
        "record_count": count,
        "message": (
            f"Validated {count} CampusBourses programmes" if success
            else "Collection failed. Previous records retained."
        ),
        "error": error,
        "timing": timing,
    }


def publish(report):
    baseline = data_source.snapshot(SOURCE)
    if baseline["files"] != report.pop("baseline"):
        raise RuntimeError("CampusBourses snapshot changed during collection")
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    if report["state"] == "success":
        records = json.loads(Path("data.json").read_text(encoding="utf-8"))
        files = {"data.json": records}
        count = len(records)
    elif previous.get("last_success_at"):
        files = {}
        count = previous["record_count"]
    else:
        return
    files["metadata.json"] = metadata(previous, count=count, **report)
    date_zone = DATE_ZONE if report["state"] == "success" else None
    revision = data_source.commit(SOURCE, baseline, files, date_zone=date_zone)
    count = files["metadata.json"]["record_count"]
    print(f"Published {revision} with {count} programmes")
