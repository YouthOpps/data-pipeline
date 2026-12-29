"""Format public TalTech scholarships and publish a complete source pair."""

from hashlib import sha256
import unicodedata
from urllib.parse import unquote
from .get_data import DIRECTORY, TALLINN

SOURCE = "ee-taltech"
STAMPS = {
    "created_at", "first_seen_at", "updated_at", "last_seen_at",
    "last_checked_at",
}


def format_records(awards, previous, now):
    """Preserve historical season/statute identities and content timestamps."""
    local = now.astimezone(TALLINN)
    stamp = now.isoformat().replace("+00:00", "Z")
    old = {record["id"]: record for record in previous}
    unique = {}
    for award in awards:
        statute = award["url"]
        key = unicodedata.normalize("NFC", unquote(statute))
        cycle = award["tags"][0]
        identity = sha256(f"{SOURCE}|{cycle}|{key}".encode()).hexdigest()[:24]
        if identity in unique:
            first = unique[identity]
            if first != dict(
                award, page=first["page"], evidence=first["evidence"]
            ):
                raise ValueError("Conflicting awards for one season and statute")
            for link in award["evidence"]:
                if link not in first["evidence"]:
                    first["evidence"].append(link)
            continue
        unique[identity] = dict(award, evidence=award["evidence"].copy())

    records = []
    for identity, award in unique.items():
        closing = award["deadline"]
        statute = award["url"]
        prior = old.get(identity, {})
        if award["closed"]:
            deadline = closing.isoformat() if closing else prior.get("deadline")
            if not prior or not deadline:
                continue
            record = dict(
                prior, status="expired", deadline=deadline,
                last_seen_at=stamp, last_checked_at=stamp,
            )
            if prior.get("status") != "expired" or prior.get("deadline") != deadline:
                record["updated_at"] = stamp
            records.append(record)
            continue
        if closing and local >= closing:
            if not prior:
                continue
            status = "expired"
        elif closing and award["start"] and award["start"] <= local.date():
            status = "open"
        else:
            status = "unknown"
        categories = award["categories"]
        record = {
            "id": identity, "title": award["title"], "url": statute,
            "source": SOURCE, "source_url": award["page"],
            "published_at": None, "summary": award["summary"],
            "tags": award["tags"], "location": None,
            "deadline": closing.isoformat() if closing else None,
            "language": "et/en", "category": categories[0],
            "categories": categories, "kind": "opportunity",
            "host_countries": ["EE"], "eligible_countries": award["countries"],
            "publisher_country": "EE",
            "created_at": prior.get("created_at", stamp),
            "updated_at": stamp,
            "first_seen_at": prior.get("first_seen_at", stamp),
            "last_seen_at": stamp, "last_checked_at": stamp,
            "status": status,
            "classification": {
                "method": "publisher-award-html", "status": "classified",
                "evidence": award["evidence"],
            },
        }
        if prior and all(
            prior.get(k) == v for k, v in record.items() if k not in STAMPS
        ):
            record["updated_at"] = prior["updated_at"]
        records.append(record)
    return sorted(records, key=lambda record: record["id"])


def publish(baseline, previous, metadata, result):
    from common import data_source

    success = result["state"] == "success"
    if not success and not baseline["files"]:
        return
    stamp = result["attempt"]
    count = len(result["records"] if success else previous)
    details = {
        "display_name": "TalTech Development Fund",
        "source": SOURCE, "source_url": DIRECTORY,
        "website_url": "https://taltech.ee/en/scholarships",
        "language": "et/en", "publisher_country": "EE",
        "publisher_type": "university",
        "attribution": "Tallinn University of Technology Development Fund",
        "status": "success" if success else "fail", "state": result["state"],
        "last_attempt_at": stamp,
        "last_success_at": stamp if success else metadata["last_success_at"],
        "last_checked_at": stamp if success else metadata["last_checked_at"],
        "record_count": count, "message": result["message"],
        "error": None if success else result["message"],
        "timing": result["timing"],
    }
    files = {"metadata.json": details}
    if success:
        files["data.json"] = result["records"]
        revision = data_source.commit(SOURCE, baseline, files, date_zone=TALLINN)
    else:
        revision = data_source.commit(SOURCE, baseline, files)
    print("Published", revision, files["metadata.json"]["record_count"], "records")
