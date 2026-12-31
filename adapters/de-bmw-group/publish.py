"""Format BMW vacancies and publish the source pair."""

from datetime import datetime, timezone
import re

from common import data_source
from get_data import SOURCE_URL, WEBSITE, YOUTH_TYPES

SOURCE = "de-bmw-group"
CATEGORIES = dict(YOUTH_TYPES.values())
# Last publication before the vacancy disappeared, after the unrelated
# earlier intake had already left the inventory.
HISTORY = "dd34918ae81a140030f572d95fec01a6a44a1cdb"


def now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def format_records(data, previous, checked):
    """Retain the original identity and only date material changes."""
    rows, locations = data
    prior = {item["id"]: item for item in previous}
    records = []
    for number in sorted(rows, key=int):
        _, path, title, location, employer, field, date, kind = rows[number]
        identifier = f"{SOURCE}-{number}"
        old = prior.get(identifier, {})
        countries = locations.get(location.casefold(), set())
        # BMW's US rows can append a state to the city-only facet.
        if not countries:
            city = re.fullmatch(r"(.+), [A-Z]{2}", location)
            if city and locations.get(city[1].casefold()) == {"US"}:
                countries = {"US"}
        category = CATEGORIES[kind]
        record = {
            "id": identifier,
            "title": title,
            "url": WEBSITE.rstrip("/") + path,
            "source": SOURCE,
            "source_url": SOURCE_URL,
            "published_at": (
                datetime.strptime(date, "%Y%m%d").date().isoformat()
            ),
            "summary": (
                f"BMW Group lists a {kind.lower()} opportunity in {location}. "
                "Check the original vacancy for application conditions "
                "and availability."
            ),
            "tags": [kind, field],
            "location": location,
            "deadline": None,
            "language": "und",
            "category": category,
            "categories": [category],
            "kind": "opportunity",
            "host_countries": sorted(countries) if len(countries) == 1 else [],
            "eligible_countries": [],
            "publisher_country": "DE",
            "created_at": old.get("created_at", checked),
            "first_seen_at": old.get("first_seen_at", checked),
            "status": "unknown",
            "classification": {
                "method": "publisher-career-type",
                "status": "classified",
                "evidence": ["Publisher career type: " + kind],
            },
            "institution": employer,
            "summary_language": "en",
        }
        unchanged = all(old.get(key) == value for key, value in record.items())
        record["updated_at"] = old["updated_at"] if unchanged else checked
        record["last_seen_at"] = record["last_checked_at"] = checked
        records.append(record)
    return records


def publish(baseline, previous, attempt, timing, records, state, message):
    """Publish metadata alone on failure when a good pair exists."""
    success = state == "success"
    if not success and not previous:
        return
    metadata = {
        "display_name": "BMW Group",
        "source": SOURCE,
        "name": "BMW Group \u2014 public youth vacancies",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE,
        "language": "und",
        "publisher_country": "DE",
        "publisher_type": "company",
        "status": "success" if success else "fail",
        "state": state,
        "last_attempt_at": attempt,
        "last_success_at": attempt if success else previous["last_success_at"],
        "last_checked_at": now(),
        "record_count": len(records) if success else previous["record_count"],
        "message": message,
        "error": None if success else message,
        "attribution": "Source: BMW Group public jobfinder",
        "timing": timing,
    }
    if "provenance_revision" in previous:
        metadata["provenance_revision"] = previous["provenance_revision"]
    files = {"metadata.json": metadata}
    if success:
        history = None
        if metadata.get("provenance_revision") != HISTORY:
            history = HISTORY
            metadata["provenance_revision"] = HISTORY
        files["data.json"] = records
        revision = data_source.commit(
            SOURCE, baseline, files, date_zone=data_source.LATEST_DAY,
            history_revision=history,
        )
        print("Published records", files["metadata.json"]["record_count"])
    else:
        revision = data_source.commit(SOURCE, baseline, files)
    print("Source revision", revision)
