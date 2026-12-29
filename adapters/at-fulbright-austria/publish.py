"""Format the complete inventory and update only the source pair."""

import json
from pathlib import Path
import sys

from common import data_source
from get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, utc_now,
)


def format_records(records, previous, checked):
    old = {row["id"]: row for row in previous}
    result = []
    for row in records:
        prior = old.get(row["id"], {})
        if row["status"] in ("closed", "expired") and not prior:
            print("Excluded", row["status"], row["title"])
            continue
        item = dict(row)
        if item["status"] == "closed":
            item["status"] = "expired"
            item["deadline"] = item["deadline"] or prior.get("deadline")
        item["created_at"] = prior.get("created_at", checked)
        item["first_seen_at"] = prior.get("first_seen_at", checked)
        item["last_seen_at"] = item["last_checked_at"] = checked
        item["updated_at"] = checked
        if prior and all(
            prior.get(key) == value for key, value in item.items()
            if key not in ("last_seen_at", "last_checked_at", "updated_at")
        ):
            item["updated_at"] = prior.get("updated_at", checked)
        result.append(item)
    return result


def publish(folder):
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    run = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if baseline["files"] != run["baseline"]:
        raise RuntimeError("Source changed during collection")
    metadata.update(run["metadata"])
    files = {}
    if run["records"] is None:
        if not metadata.get("last_success_at"):
            return
    else:
        rows = format_records(run["records"], previous, utc_now())
        metadata.update(
            display_name="Fulbright Austria", source=SOURCE_ID,
            name="Fulbright Austria", source_url=SOURCE_URL,
            website_url=WEBSITE_URL, language=LANGUAGE,
            publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
            attribution=ATTRIBUTION, record_count=len(rows),
            last_success_at=metadata["last_attempt_at"],
            message=f"Published {len(rows)} Fulbright Austria opportunities",
        )
        files["data.json"] = rows
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY
    )
    print(files["metadata.json"]["message"], revision)


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
