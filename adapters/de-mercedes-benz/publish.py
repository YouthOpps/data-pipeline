"""Format Mercedes-Benz facts and publish the verified source outcome."""

from datetime import datetime, timezone
import hashlib
import json
import re

from common import data_source
import get_data

SOURCE_ID = get_data.SOURCE_ID
SOURCE_URL = get_data.SOURCE_URL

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
            get_data.material(descriptor), ensure_ascii=False, sort_keys=True,
            separators=(",", ":")
        ).encode()
    ).hexdigest()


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
            for url in get_data.material(descriptor)["criteria"]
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
        "deadline": get_data.deadline(variants),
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


def _previous(baseline, metadata):
    """Validate the last-good snapshot before any publication."""
    if not baseline["files"]:
        return {}
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    if (metadata.get("source") != SOURCE_ID
            or metadata.get("source_url") != SOURCE_URL
            or (metadata.get("status") == "success"
                and not metadata.get("last_success_at"))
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


def _position(variants, old, now, complete, partial):
    """Only complete variant evidence can establish a position closure."""
    opened, active = get_data.application_variants(variants, now)
    if not active and (not old or not complete):
        return None
    record = _record(active or opened or variants)
    if not active:
        record["status"] = "expired" if opened else "closed"
    if partial and old:
        if not active and old.get("url") not in {
            row["PositionURI"] for row in variants
        }:
            return None
        prior = get_data.closing(old.get("deadline"))
        current = get_data.closing(record["deadline"])
        if prior and prior > now and (not current or current < prior):
            if not active:
                return None
            record["deadline"] = old["deadline"]
        if not complete and current and not prior:
            return None
    return record


def _records(outcome, previous, checked):
    """Isolate bad positions and keep independently formatted vacancies."""
    now = datetime.fromisoformat(checked)
    records = []
    complete = set(outcome["complete"])
    conflicts = set(outcome["conflicts"])
    partial = outcome["state"] != "success"
    errors = []
    for position, group in sorted(outcome["rows"].items()):
        identity = _position_id(position)
        old = previous.get(identity, {})
        try:
            if position in conflicts:
                raise ValueError("Conflicting variants")
            variants = [group[key] for key in sorted(group)]
            record = _position(
                variants, old, now, position in complete, partial
            )
            if record is None:
                continue
            if re.search(r"<[^>]+>|[\x00-\x1f\x7f]", record["summary"]):
                raise ValueError("Invalid factual summary")
            before = {
                key: value for key, value in old.items() if key not in TIMES
            }
            updated = old.get("updated_at") if before == record else checked
            record.update(
                created_at=old.get("created_at") or outcome["attempt"],
                first_seen_at=old.get("first_seen_at") or outcome["attempt"],
                updated_at=updated or checked,
                last_seen_at=outcome["attempt"],
                last_checked_at=checked,
            )
            json.dumps(record, ensure_ascii=False).encode()
            records.append(record)
        except (ValueError, TypeError, LookupError, OverflowError,
                AttributeError, RecursionError) as error:
            errors.append(f"{identity}: {type(error).__name__}")
    if errors and not partial:
        outcome.update(
            state="failed", stage="format",
            error=f"{len(errors)} invalid positions, first {errors[0]}",
        )
        # A formatting gap also requires the partial deadline safeguards.
        return _records(outcome, previous, checked)
    outcome["stats"]["excluded"] = len(outcome["rows"]) - sum(
        record["status"] == "unknown" for record in records
    )
    return sorted(records, key=lambda row: row["id"])


def publish(outcome):
    """Recover a missing snapshot before cleanup, preserving its timing."""
    baseline = outcome.get("baseline") or data_source.snapshot(SOURCE_ID)
    old = outcome.get("previous")
    if old is None:
        old = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    previous = _previous(baseline, old)
    checked = utc_now()
    files = {"data.json": _records(outcome, previous, checked)}
    success = outcome["state"] == "success"
    if not success and files["data.json"] and outcome["state"] != "blocked":
        outcome["state"] = "partial"
    count = len(files["data.json"])
    pacing = outcome.get("pacing")
    if pacing is None:
        pacing = {
            key: old[key] for key in (
                "retry_at", "rate_limit_strikes", "interval", "page_interval"
            ) if key in old
        }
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
            outcome["attempt"] if success else old.get("last_success_at")
        ),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": (
            "Mercedes-Benz vacancy inventory refreshed" if success
            else "Incomplete Mercedes-Benz refresh: " + outcome["error"]
        ),
        "error": outcome.get("error"),
        **pacing,
    }
    if outcome.get("group_restriction"):
        metadata["group_restriction"] = outcome["group_restriction"]
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        refusal = outcome.get("publisher_refusal")
        if not refusal and not outcome["stats"]["publisher_requests"]:
            refusal = old.get("publisher_refusal")
        if refusal:
            metadata["publisher_refusal"] = refusal
    files["metadata.json"] = metadata
    outcome["revision"] = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=not success,
    )
    if outcome["revision"]:
        outcome["stats"]["published"] = metadata["record_count"]
