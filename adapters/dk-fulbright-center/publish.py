"""Format the complete inventory and publish a single source pair."""

from datetime import datetime, timezone
import re

from common import data_source
from get_data import (
    ATTRIBUTION, CLOSING_ZONE, SOURCE_ID, SOURCE_URL, WEBSITE_URL,
    parse_programme,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def academic_year(row):
    """Identify a single stated cycle, excluding historical terms."""
    summary = row.get("summary") or ""
    match = re.match(r"Academic year: (20\d{2}/20\d{2})\b", summary)
    if match and set(re.findall(r"20\d{2}/20\d{2}", summary)) == {match[1]}:
        return match[1]
    return None


def format_records(pages, previous, checked):
    old = {row["id"]: row for row in previous}
    records = {}
    seen = set()
    for url, root in sorted(pages.items()):
        tracks = parse_programme(url, root, pages, checked)
        print("Tracks", url, len(tracks))
        for row, undated in tracks:
            key = row["id"]
            if key in seen:
                raise ValueError(f"Duplicate programme identity at {url}")
            seen.add(key)
            if row["status"] == "expired" and key not in old:
                print("Excluded", row["title"], row["deadline"])
                continue
            if key in old:
                prior = old[key]
                if (
                    row["status"] == "expired"
                    and not row["deadline"]
                    and prior.get("deadline")
                ):
                    cycle = academic_year(row)
                    if cycle and cycle == academic_year(prior):
                        if not undated:
                            raise ValueError(f"Unresolved closure date at {url}")
                        row["deadline"] = prior["deadline"]
                for field in ("created_at", "first_seen_at"):
                    row[field] = prior[field]
                changes = {"updated_at", "last_checked_at", "last_seen_at"}
                if all(row[k] == prior.get(k) for k in row.keys() - changes):
                    row["updated_at"] = prior["updated_at"]
            records[key] = row
    if not seen:
        raise ValueError("No programme tracks identified")
    print("Read", len(seen), "excluded", len(seen) - len(records),
          "submitted", len(records))
    return [records[key] for key in sorted(records)]


def publish(baseline, previous, attempt, timing, records=None, failure=None):
    if failure and not baseline["files"]:
        return
    metadata = dict(
        display_name="Fulbright Denmark", source=SOURCE_ID,
        source_url=SOURCE_URL, website_url=WEBSITE_URL, language="en",
        publisher_country="DK", publisher_type="government",
        attribution=ATTRIBUTION, last_attempt_at=attempt, **timing,
    )
    files = {"metadata.json": metadata}
    if failure:
        state, reason = failure
        metadata.update(
            state=state, status="fail", error=reason, message=reason,
            record_count=previous["record_count"],
            last_success_at=previous["last_success_at"],
            last_checked_at=previous["last_checked_at"],
        )
        revision = data_source.commit(SOURCE_ID, baseline, files)
        print("Published failure metadata", revision)
        return

    metadata.update(
        state="success", status="success", error=None,
        message=f"Validated {len(records)} Fulbright Denmark programmes",
        last_success_at=timestamp(), last_checked_at=timestamp(),
        record_count=len(records),
    )
    files["data.json"] = records
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=CLOSING_ZONE
    )
    print("Published", revision, "records", metadata["record_count"])
