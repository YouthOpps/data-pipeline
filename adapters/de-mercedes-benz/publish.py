"""Format current Mercedes-Benz facts and publish a complete source pair."""

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import re

from common import data_source
from get_data import material, SOURCE_ID, SOURCE_URL

WEBSITE_URL = "https://jobs.mercedes-benz.com/"
LANGUAGE = "multi"
PUBLISHER_COUNTRY = "DE"
PUBLISHER_TYPE = "company"
SOURCE_NAME = "Mercedes-Benz — public youth vacancies"
ATTRIBUTION = (
    "Mercedes-Benz official public job portal; original factual summaries and "
    "direct links"
)
TIMES = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def material_hash(descriptor):
    return hashlib.sha256(
        json.dumps(
            material(descriptor), ensure_ascii=False, sort_keys=True,
            separators=(",", ":")
        ).encode()
    ).hexdigest()


def _deadline(variants):
    """Use only an explicit application deadline, never a publication date."""
    deadlines = set()
    for row in variants:
        value = row.get("ApplicationDeadline")
        if value is None or value == "":
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            deadlines.add(date.fromisoformat(value).isoformat())
            continue
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None:
            raise ValueError("Ambiguous application closing instant")
        canonical = instant.astimezone(timezone.utc).isoformat()
        deadlines.add(canonical.replace("+00:00", "Z"))
    if len(deadlines) > 1:
        raise ValueError("Conflicting application deadlines")
    return next(iter(deadlines), None)


def _position_id(position):
    return hashlib.sha256(
        (SOURCE_ID + "|mercedes-public-position|" + position).encode()
    ).hexdigest()[:24]


def _record(variants):
    """Normalize the current publisher fields for a single position."""
    selected = next(
        (
            d
            for d in variants
            if str(d["PublicationLanguage"].get("Code")) == "2"
        ),
        variants[0],
    )
    position = selected["PositionID"]
    title = " ".join(selected["PositionTitle"].split())
    levels = sorted(
        {str(level["Name"]) for d in variants for level in d["CareerLevel"]}
    )
    label = (title + " " + " ".join(levels)).casefold()
    codes = {
        str(level["Code"]) for row in variants for level in row["CareerLevel"]
    }
    working = "25" in codes or bool(
        re.search(r"werks?student|working.student|holiday|ferien", label)
    )
    internship = bool(re.search(r"praktik|internship|\bintern\b", label))
    training = bool(codes & {"23", "24"}) or bool(
        re.search(r"ausbildung|apprentice|duales? stud|dual stud", label)
    )
    categories = (
        ["training"]
        if training
        else (
            ["jobs"]
            if working
            else ["internships"] if internship else ["jobs"]
        )
    )
    if working and internship:
        categories.append("internships")
    countries = sorted(
        {
            location["CountryCode"]
            for d in variants
            for location in d["PositionLocation"]
        }
    )
    locations = list(dict.fromkeys(
        location["CityName"].strip()
        for row in variants
        for location in row["PositionLocation"]
        if location["CityName"].strip()
    ))
    listing = {
        "jobs": "job",
        "internships": "internship",
        "training": "training position",
    }[categories[0]]
    summary = (
        "Mercedes-Benz advertises this "
        + listing
        + " in "
        + ", ".join(locations or countries)
        + ". Publisher career levels: "
        + ", ".join(levels)
        + ". Check the original notice for "
        "role-specific eligibility, conditions and application instructions."
    )
    if len(summary.encode("utf-16-le")) // 2 > 550:
        summary = (
            "Mercedes-Benz youth " + listing + ". "
            "Check the original notice for the advertised location, "
            "role-specific eligibility, conditions and application details."
        )
    evidence = [
        ATTRIBUTION,
        "Publisher PositionID: " + position,
        "Publisher career levels: " + ", ".join(levels),
    ]
    for descriptor in variants:
        evidence.extend(
            [
                descriptor["PositionURI"],
                "Vacancy facts SHA256: " + material_hash(descriptor),
                "Publisher factual dates: "
                + json.dumps(
                    {
                        key: descriptor.get(key)
                        for key in (
                            "PublicationStartDate",
                            "PublicationEndDate",
                            "PositionStartDate",
                        )
                    },
                    sort_keys=True,
                ),
            ]
        )
        evidence.extend(
            "Additional publisher entry conditions: " + url
            for url in material(descriptor)["criteria"]
        )
    return {
        "id": _position_id(position),
        "title": title,
        "url": selected["PositionURI"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": summary,
        "summary_language": "en",
        "tags": levels,
        "location": ", ".join(locations) or None,
        "deadline": _deadline(variants),
        "language": None,
        "category": categories[0],
        "categories": categories,
        "kind": "opportunity",
        "host_countries": countries,
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "status": "unknown",
        "classification": {
            "method": "publisher-api",
            "status": "classified",
            "evidence": list(dict.fromkeys(evidence)),
        },
    }


def _expired(deadline, now):
    if not deadline:
        return False
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
        # The global portal does not specify a timezone for date-only deadlines.
        return date.fromisoformat(deadline) < now.astimezone(
            timezone(timedelta(hours=-12))
        ).date()
    return datetime.fromisoformat(deadline) < now


def _previous(baseline, metadata):
    """Validate the last-good snapshot before any publication."""
    if not baseline["files"]:
        return {}
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    if (metadata.get("source") != SOURCE_ID
            or metadata.get("source_url") != SOURCE_URL
            or not metadata.get("last_success_at")
            or metadata.get("status") not in {"success", "fail"}
            or not isinstance(previous, list)
            or metadata.get("record_count") != len(previous)):
        raise ValueError("Invalid previous Mercedes-Benz source pair")
    records = {}
    for record in previous:
        identity = record["id"]
        if (record["source"] != SOURCE_ID or record["source_url"] != SOURCE_URL
                or not re.fullmatch(r"[a-f0-9]{24}", identity)
                or identity in records):
            raise ValueError("Invalid previous Mercedes-Benz identity")
        records[identity] = record
    return records


def _records(outcome, previous, checked):
    """Filter closed positions and preserve first sightings and freshness."""
    now = datetime.fromisoformat(checked)
    records = {}
    for variants in outcome["rows"]:
        open_variants = [
            row for row in variants
            if row.get("ApplicationClosed") is not True
            and str(row.get("ApplicationStatus", "")).casefold() != "closed"
        ]
        active = [
            row for row in open_variants
            if not _expired(_deadline([row]), now)
        ]
        identity = _position_id(variants[0]["PositionID"])
        old = previous.get(identity, {})
        if active:
            record = _record(active)
        else:
            # Only transfer an established position deadline to the shared
            # retention path. A closure alone supplies no date.
            if not old:
                continue
            deadline = _deadline(variants)
            if not open_variants and old.get("deadline"):
                deadline = old["deadline"]
            elif not _expired(deadline, now):
                continue
            record = _record(variants)
            record["deadline"] = deadline
            record["status"] = "expired"
        if identity in records:
            raise ValueError("Duplicate Mercedes-Benz position")
        if re.search(r"<[^>]+>|[\x00-\x1f\x7f]", record["summary"]):
            raise ValueError("Invalid factual summary")
        before = {key: value for key, value in old.items() if key not in TIMES}
        updated = old.get("updated_at") if before == record else checked
        record.update(
            created_at=old.get("created_at") or outcome["attempt"],
            first_seen_at=old.get("first_seen_at") or outcome["attempt"],
            updated_at=updated or checked,
            last_seen_at=outcome["attempt"],
            last_checked_at=checked,
        )
        records[identity] = record
    outcome["stats"]["excluded"] = len(outcome["rows"]) - sum(
        record["status"] != "expired" for record in records.values()
    )
    return [records[key] for key in sorted(records)]


def publish(outcome):
    """Write a full replacement or failure metadata for a last-good pair."""
    baseline = outcome["baseline"]
    old = outcome["previous"]
    previous = _previous(baseline, old)
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            files["data.json"] = _records(outcome, previous, checked)
        except (ValueError, TypeError, LookupError, OverflowError) as error:
            outcome.update(
                state="failed", stage="format", error=type(error).__name__
            )
    success = outcome["state"] == "success"
    if not success and not baseline["files"]:
        return
    count = len(files["data.json"]) if success else len(previous)
    metadata = {
        "display_name": "Mercedes-Benz",
        "source": SOURCE_ID,
        "name": SOURCE_NAME,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "attribution": ATTRIBUTION,
        "state": outcome["state"],
        "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": (
            outcome["attempt"] if success else old["last_success_at"]
        ),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": (
            "Mercedes-Benz vacancy inventory refreshed" if success
            else "Last good Mercedes-Benz records retained"
        ),
        "error": outcome.get("error"),
        **outcome["pacing"],
    }
    if outcome.get("group_restriction"):
        metadata["group_restriction"] = outcome["group_restriction"]
    if not success:
        outcome["stats"]["retained"] = count
        metadata["failure_stage"] = outcome["stage"]
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    files["metadata.json"] = metadata
    outcome["revision"] = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY
    )
    if success:
        outcome["stats"]["published"] = metadata["record_count"]
