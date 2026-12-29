"""Format Vienna allocations and preserve their publication history."""

from datetime import datetime, timezone
from hashlib import sha256
import re
from urllib.parse import urlencode

from common import data_source
from get_data import (
    ATTRIBUTION, COUNTRIES, PORTAL, SOURCE_ID, SOURCE_URL, WEBSITE_URL,
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def record_for(query, year, result_url, allocation, now):
    cells, flags, partner_id, signature, qualification = allocation
    country, partner, field, programme = cells[1:5]
    identity = "|".join((
        SOURCE_ID, query["aust_prog_id"], query["studj_id"], partner_id, field
    ))
    title = f"{partner} — {programme} ({year})"
    summary = (
        "University of Vienna outgoing student exchange. "
        f"Academic year: {year}; "
        f'study field: {field or "not specified"}; '
        f"total places: {cells[6]}; free places: {cells[7]}; "
        f'teaching language: {cells[5] or "not specified"}.'
    )
    if signature:
        identity += "|" + signature
        title += " — " + qualification
        summary += f" Study cycles/duration: {qualification}."
    partner_query = {**query, "inst_id_partner": partner_id}
    available = "Application currently possible" in flags and int(cells[7]) > 0
    return {
        "id": sha256(identity.encode()).hexdigest()[:24],
        "title": title,
        "url": PORTAL + "?" + urlencode(partner_query),
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": summary,
        "tags": ["student-exchange"],
        "location": country,
        "deadline": None,
        "language": "en",
        "category": "training",
        "categories": ["training"],
        "kind": "opportunity",
        "host_countries": [COUNTRIES[country]],
        "eligible_countries": [],
        "publisher_country": "AT",
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "open" if available else "unknown",
        "classification": {
            "method": "publisher-listing",
            "status": "classified",
            "evidence": [SOURCE_URL, result_url],
        },
        "attribution": ATTRIBUTION,
    }


def refresh(record, previous):
    if not previous:
        return
    for key in ("created_at", "first_seen_at", "updated_at"):
        record[key] = previous[key]
    if any(value != previous.get(key) for key, value in record.items()
           if key not in ("last_seen_at", "last_checked_at")):
        record["updated_at"] = record["last_seen_at"]


def metadata(previous, timing, count, state="success", error=None):
    now = utc_now()
    success = state == "success"
    message = (
        f"Validated refresh retains {count} records" if success
        else f"{state}: {error}"
    )
    return {
        "display_name": "University of Vienna",
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": "en",
        "publisher_country": "AT",
        "publisher_type": "university",
        "status": "success" if success else "fail",
        "state": state,
        "last_attempt_at": now,
        "last_success_at": now if success else previous["last_success_at"],
        "last_checked_at": now,
        "record_count": count,
        "message": message,
        "error": error,
        "attribution": ATTRIBUTION,
        "timing": timing,
    }


def closure(flags, today, previous_deadline=None):
    """Return closure and any confirmed closing date from the portal."""
    closed = any(
        re.search(r"\bapplications? closed\b", text, re.I) for text in flags
    )
    periods = set()
    for text in flags:
        periods.update(re.findall(
            r"\bapplication\s+(?:period(?:\s+was)?|is not possible)\b"
            r"\s*[:(]?\s*"
            r"(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2})\s*-\s*"
            r"(\d{2}\.\d{2}\.\d{4} \d{2}:\d{2}:\d{2})", text, re.I
        ))
    if not periods:
        return closed, previous_deadline if closed else None
    if len(periods) != 1:
        raise ValueError("Ambiguous application periods")
    start, end = (
        datetime.strptime(value, "%d.%m.%Y %H:%M:%S")
        for value in periods.pop()
    )
    if start > end:
        raise ValueError("Reversed application period")
    if closed or end.date() < today:
        return True, end.date().isoformat()
    return False, None


def format_records(allocations, old, now):
    today = datetime.fromisoformat(now).astimezone(data_source.LATEST_DAY).date()
    previous = {record["id"]: record for record in old}
    seen = {}
    records = []
    for query, year, result_url, allocation in allocations:
        record = record_for(query, year, result_url, allocation, now)
        key = record["id"]
        if key in seen:
            if seen[key] != allocation:
                raise ValueError("Ambiguous exchange allocation")
            continue
        seen[key] = allocation
        prior = previous.get(key)
        closed, deadline = closure(
            allocation[1], today, prior.get("deadline") if prior else None
        )
        if closed:
            if not prior or not deadline:
                continue
            record = dict(prior, last_seen_at=now, last_checked_at=now)
            record.update(deadline=deadline, status="expired")
        refresh(record, prior)
        records.append(record)
    print("Read", len(allocations), "excluded", len(allocations) - len(records))
    return sorted(records, key=lambda record: record["id"])
