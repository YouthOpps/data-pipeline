"""Format Worldwide notices and publish a single atomic source pair."""

from datetime import datetime
from hashlib import sha256
import re

from common import data_source
from .get_data import INVENTORY, WEBSITE

SOURCE = "at-oead-ernst-mach"
STAMP_FIELDS = {
    "created_at", "updated_at", "first_seen_at", "last_seen_at",
    "last_checked_at",
}
DATE = r"\b(\d{4}-\d\d-\d\d|\d{1,2}\.?\s+[A-Za-z]+\s+\d{4})\b"


def deadline(page):
    """Use application dates only, excluding the publication and study dates."""
    dates = set()
    for text in [page.heading, *page.paragraphs]:
        if not re.search(
            r"\b(deadline|applications? close|apply by)\b", text, re.I
        ):
            continue
        for match in re.finditer(DATE, text):
            value = match[1].replace(".", "")
            for pattern in ("%d %B %Y", "%d %b %Y", "%Y-%m-%d"):
                try:
                    day = datetime.strptime(value, pattern).date()
                    break
                except ValueError:
                    continue
            else:
                raise ValueError("Invalid application day")
            tail = text[match.end():]
            clock = re.match(
                r"[\s,T]*(?:at\s+)?(\d{1,2}:\d{2}(?::\d{2})?)\s*"
                r"(CET|CEST|UTC|Z|[+-]\d\d:\d\d)?",
                tail, re.I,
            )
            if clock:
                if not clock[2]:
                    raise ValueError("Closing time without timezone")
                offset = {"CET": "+01:00", "CEST": "+02:00", "UTC": "+00:00"}
                zone = offset.get(clock[2].upper(), clock[2])
                hour, minute = clock[1].split(":", 1)
                instant = datetime.fromisoformat(
                    f"{day}T{hour.zfill(2)}:{minute}{zone}"
                )
                dates.add(instant.isoformat())
            else:
                dates.add(day.isoformat())
    instants = {value for value in dates if "T" in value}
    dates.difference_update(value[:10] for value in instants)
    if len(dates) > 1:
        raise ValueError("Conflicting application deadlines")
    return next(iter(dates), None)


def expired(value, now):
    if not value:
        return False
    if "T" in value:
        return now >= datetime.fromisoformat(value)
    day = datetime.fromisoformat(value).date()
    return now.astimezone(data_source.LATEST_DAY).date() > day


def format_records(notices, previous, now):
    """Keep the original canonical URL identity and content-change timestamp."""
    old = {row["id"]: row for row in previous}
    stamp = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    records = []
    for url, page in sorted(notices.items()):
        key = sha256(f"{SOURCE}|{url}".encode()).hexdigest()[:24]
        text = " ".join([page.heading, *page.paragraphs])
        prior = old.get(key, {})
        closed = re.search(
            r"\b(?:applications?|call|application period) (?:are |is |has )?"
            r"(?:now )?(?:closed|ended|cancelled)\b", text, re.I,
        )
        if closed and not prior:
            print(key, "closed")
            continue
        closing = deadline(page)
        if closed:
            closing = closing or prior.get("deadline")
            if not closing:
                print(key, "closed")
                continue
        if closed or expired(closing, now):
            print(key, "expired", closing)
            if not prior:
                continue
            status = "expired"
        else:
            status = "open" if closing else "unknown"
        record = {
            "id": key, "title": page.heading, "url": url, "source": SOURCE,
            "source_url": INVENTORY, "published_at": None, "summary": "",
            "tags": ["programme-overview"], "location": None,
            "deadline": closing,
            "language": "en", "category": "scholarships",
            "categories": ["scholarships"], "kind": "programme-overview",
            "host_countries": [], "eligible_countries": [],
            "publisher_country": "AT",
            "status": status,
            "classification": {
                "method": "editorial-review", "status": "classified",
                "evidence": [url],
            },
            "created_at": prior.get("created_at", stamp),
            "first_seen_at": prior.get("first_seen_at", stamp),
            "last_seen_at": stamp, "last_checked_at": stamp,
            "updated_at": stamp,
        }
        if prior:
            content = {k: v for k, v in record.items() if k not in STAMP_FIELDS}
            before = {k: v for k, v in prior.items() if k not in STAMP_FIELDS}
            if content == before:
                record["updated_at"] = prior.get("updated_at", stamp)
        records.append(record)
    return records


def publish(baseline, previous, metadata, result):
    success = result["state"] == "success"
    if not success and not baseline["files"]:
        return
    count = len(result["records"]) if success else metadata.get(
        "record_count", len(previous)
    )
    stamp = result["attempt"]
    details = {
        "display_name": "OeAD", "source": SOURCE, "source_url": INVENTORY,
        "website_url": WEBSITE, "language": "en", "publisher_country": "AT",
        "publisher_type": "public-institution", "attribution": "© OeAD",
        "status": "success" if success else "fail", "state": result["state"],
        "last_attempt_at": stamp, "last_checked_at": stamp,
        "last_success_at": (
            stamp if success else metadata.get("last_success_at")
        ),
        "record_count": count, "message": result["message"],
        "error": None if success else result["message"],
        "timing": result["timing"],
    }
    files = {"metadata.json": details}
    if success:
        files["data.json"] = result["records"]
        revision = data_source.commit(
            SOURCE, baseline, files, date_zone=data_source.LATEST_DAY
        )
    else:
        revision = data_source.commit(SOURCE, baseline, files)
    stored = files["metadata.json"]["record_count"]
    print("Published", revision, stored, "records")
