"""Map KAUST project facts to the public opportunity contract."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256

from .get_data import ENTRY, WEBSITE

SOURCE = "sa-kaust-vsrp"
NAME = "King Abdullah University of Science and Technology"
IDENTITY = {
    "display_name": NAME,
    "source": SOURCE,
    "source_url": ENTRY,
    "website_url": WEBSITE,
    "language": "en",
    "publisher_country": "SA",
    "publisher_type": "university",
    "attribution": NAME,
}


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def format_records(projects, availability, previous, checked_at):
    """Preserve first discovery and distinguish refreshes from edits."""
    if projects.keys() != availability.keys():
        raise ValueError("Incomplete project availability check")
    now = datetime.fromisoformat(checked_at)
    today = now.astimezone(timezone(timedelta(hours=3))).date()
    old = {row["id"]: row for row in previous}
    records = []
    for url, title in projects.items():
        status, deadline = availability[url]
        if status == "closed":
            continue
        if deadline:
            cutoff = datetime.fromisoformat(deadline)
            expired = cutoff < now if cutoff.tzinfo else cutoff.date() < today
            if expired:
                continue
        key = SOURCE + "-" + sha256(url.encode()).hexdigest()[:24]
        record = {
            "id": key,
            "title": title,
            "url": url,
            "source": SOURCE,
            "source_url": ENTRY,
            "published_at": None,
            "summary": (
                "Research internship in the KAUST Visiting Student Research "
                "Program."
            ),
            "tags": ["research", "internship"],
            "location": "Saudi Arabia",
            "deadline": deadline,
            "language": "en",
            "category": "internships",
            "categories": ["internships"],
            "kind": "opportunity",
            "host_countries": ["SA"],
            "eligible_countries": [],
            "publisher_country": "SA",
            "status": status,
            "classification": {
                "method": "publisher-project-inventory",
                "status": status,
                "evidence": [url] if deadline else [ENTRY],
            },
        }
        before = old.get(key, {})
        unchanged = all(before.get(k) == v for k, v in record.items())
        record.update(
            created_at=before.get("created_at", checked_at),
            first_seen_at=before.get("first_seen_at", checked_at),
            updated_at=before["updated_at"] if unchanged else checked_at,
            last_seen_at=checked_at,
            last_checked_at=checked_at,
        )
        records.append(record)
    return records
