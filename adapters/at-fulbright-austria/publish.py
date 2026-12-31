"""Format verified awards and update only the source pair."""

import json
from pathlib import Path
import sys

from common import data_source
from get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE,
    SOURCE_ID, SOURCE_URL, WEBSITE_URL, closing_time, utc_now,
)


def format_record(row, prior, checked):
    item = dict(row)
    if not item["id"] or not item["title"] or not item["summary"]:
        raise ValueError("Missing award content")
    item["created_at"] = prior.get("created_at", checked)
    item["first_seen_at"] = prior.get("first_seen_at", checked)
    item["last_seen_at"] = item["last_checked_at"] = checked
    item["updated_at"] = checked
    if prior and all(
        prior.get(key) == value for key, value in item.items()
        if key not in ("last_seen_at", "last_checked_at", "updated_at")
    ):
        item["updated_at"] = prior.get("updated_at", checked)
    return item


def superseded(row, prior):
    """A partial scan may miss an amendment to this award."""
    if not prior:
        return False
    deadline = prior.get("deadline")
    if row["status"] == "closed":
        if row["url"] != prior["url"]:
            return True
        if not deadline:
            return False
        return not row["deadline"] or (
            closing_time(row["deadline"]) != closing_time(deadline)
        )
    if not deadline:
        return False
    if not row["deadline"]:
        if row["url"] != prior["url"]:
            return True
        if row["status"] == "open":
            return False
        # An explicit next round must follow the stored closing time.
        previous_end = row.get("_previous_round_end")
        return not previous_end or (
            closing_time(previous_end) != closing_time(deadline)
        )
    return closing_time(row["deadline"]) < closing_time(deadline)


def format_records(records, previous, checked, metadata):
    old = {row["id"]: row for row in previous}
    result = []
    errors = []
    for row in records:
        try:
            prior = old.get(row["id"], {})
            if row["status"] in ("closed", "expired") and not prior:
                continue
            result.append(format_record(row, prior, checked))
        except Exception as error:
            errors.append(type(error).__name__)
    if errors:
        message = f"Formatting failed for {len(errors)} awards: {errors[0]}"
        if metadata["status"] == "fail":
            message = metadata["message"] + ". " + message
        metadata.update(status="fail", message=message, error=message)
    if metadata["status"] == "fail":
        verified = []
        for row in result:
            try:
                if not superseded(row, old.get(row["id"])):
                    verified.append(row)
            except (KeyError, ValueError, TypeError, OverflowError):
                print("Unresolved period", row["id"])
        result = verified
        if metadata["state"] != "blocked":
            metadata["state"] = "partial" if result else "failed"
    for row in result:
        row.pop("_previous_round_end", None)
    return sorted(result, key=lambda row: row["id"])


def publish(folder):
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "data.json", [])
    metadata = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    run = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    if baseline["files"] != run["baseline"]:
        raise RuntimeError("Source changed during collection")
    metadata.update(run["metadata"])
    rows = format_records(run["records"], previous, utc_now(), metadata)
    metadata.update(
        display_name="Fulbright Austria", source=SOURCE_ID,
        name="Fulbright Austria", source_url=SOURCE_URL,
        website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, record_count=len(rows),
    )
    partial = metadata["status"] == "fail"
    if not partial:
        metadata.update(
            last_success_at=metadata["last_attempt_at"],
            message=f"Published {len(rows)} Fulbright Austria opportunities",
        )
    files = {"data.json": rows, "metadata.json": metadata}
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=partial,
    )
    print(metadata["message"], revision)
    if partial and run["metadata"]["status"] == "success":
        raise RuntimeError(metadata["message"])


if __name__ == "__main__":
    publish(Path(sys.argv[1]))
