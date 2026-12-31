"""Format CampusBourses programme overviews and publish an atomic pair."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from html import unescape
import json
from pathlib import Path
import re

from common import data_source
from get_data import CoverageGap, HOME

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


def programme(row, number, deadlines):
    title = " ".join(unescape(row["title"]).split())
    title.encode("utf-8")
    if not title or re.search(r"<[^>]+>", title):
        raise ValueError(f"Invalid programme title for {number}")
    types = sorted(row["typeListId"].split(","))
    if len(types) != len(set(types)) or not TYPES.keys() >= set(types):
        raise ValueError(f"Invalid support types for {number}")
    deadline = row.get("endAt")
    if deadline not in (None, ""):
        try:
            closing = datetime.fromisoformat(deadline)
            if closing.tzinfo:
                deadline = closing.isoformat()
            elif deadline != closing.date().isoformat():
                raise ValueError("Expected a date or an offset-aware timestamp")
        except (TypeError, ValueError) as error:
            raise ValueError("Invalid endAt") from error
    return title, types, deadline if deadlines else None, deadlines


def format_records(reads, previous, checked, records):
    old = {row["id"]: row for row in previous}
    facts = {}
    rejected = set()
    inventories = []
    error = None
    for result, deadlines in reads:
        if not isinstance(result, dict) or result.get("op") != 1:
            error = "Invalid CampusBourses response"
            continue
        rows = result.get("programs")
        if not isinstance(rows, list) or not rows:
            error = "Empty or invalid CampusBourses catalogue"
            continue
        if len(rows) != result.get("count"):
            error = "Incomplete CampusBourses catalogue"
        ids = set()
        inventories.append(ids)
        for row in rows:
            number = row.get("bourseId") if isinstance(row, dict) else None
            if type(number) is not int or number <= 0:
                error = "Invalid programme ID"
                continue
            ids.add(number)
            try:
                item = programme(row, number, deadlines)
                if number in facts and facts[number] != item:
                    raise ValueError(f"Conflicting programme facts for {number}")
                facts[number] = item
            except (ValueError, KeyError, TypeError, AttributeError) as failure:
                rejected.add(number)
                error = f"Invalid programme {number}: {failure}"

    if len(inventories) != 2 or inventories[0] != inventories[1]:
        error = error or "Two matching CampusBourses inventories required"
    # Resolve conflicts across both reads before emitting any affected ID.
    for number in sorted(facts.keys() - rejected):
        key = f"{SOURCE}-{number}"
        try:
            record = format_record(key, facts[number], old.get(key, {}), checked)
            records.append(record)
        except (ValueError, KeyError, TypeError, AttributeError) as failure:
            error = f"Formatting programme {number}: {failure}"
    if error:
        raise CoverageGap(error)


def format_record(key, facts, prior, checked):
    title, types, deadline, verified = facts
    if not verified:
        deadline = prior.get("deadline")
    url = HOME
    summary = (
        "Find this programme by its title in the official CampusBourses "
        "catalogue. Check the programme details there for application "
        "conditions and dates."
    )
    if title == CARE_URL:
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
        "status": "unknown",
        "classification": {
            "method": "publisher-financial-support-catalogue",
            "status": "classified",
            "evidence": ["CampusBourses financial-support programme"],
        },
        "summary_language": "en",
    }
    if not verified and prior.get("status") in ("closed", "expired"):
        record["status"] = prior["status"]
    changed = any(prior.get(k) != v for k, v in record.items())
    record.update(
        created_at=prior.get("created_at", checked),
        first_seen_at=prior.get("first_seen_at", checked),
        updated_at=checked if changed else prior["updated_at"],
        last_seen_at=checked,
        last_checked_at=checked,
    )
    return record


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
        "last_success_at": checked if success else previous.get("last_success_at"),
        "last_checked_at": checked if success else previous.get("last_checked_at"),
        "record_count": count,
        "message": (
            f"Validated {count} CampusBourses programmes" if success
            else "Incomplete refresh. Verified programmes and expiry updates only."
        ),
        "error": error,
        "timing": timing,
    }


def publish(report):
    baseline = data_source.snapshot(SOURCE)
    if baseline["files"] != report.pop("baseline"):
        raise RuntimeError("CampusBourses snapshot changed during collection")
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    records = json.loads(Path("data.json").read_text(encoding="utf-8"))
    files = {
        "data.json": records,
        "metadata.json": metadata(previous, count=len(records), **report),
    }
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=DATE_ZONE,
        partial=report["state"] != "success",
    )
    if revision:
        count = files["metadata.json"]["record_count"]
        print(f"Published {revision} with {count} programmes")
