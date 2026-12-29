"""Format and publish the Fulbright Germany scholarship snapshot."""

from datetime import datetime, timezone
from hashlib import sha256
import json

from common import data_source, timing
from .get_data import BERLIN, SOURCE, URL, Pacing, expired


def format_records(calls, previous, now, identity_dates=None):
    """Reuse the programme identity across refreshes and application cycles."""
    checked = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    records = []
    for call in calls:
        identity = sha256(f"{SOURCE}|{URL}".encode()).hexdigest()[:24]
        old = next((r for r in previous if r["id"] == identity), {})
        dates = identity_dates or {}
        deadline = call["deadline"]
        status = "expired" if expired(deadline, now) else call["status"]
        if status == "expired":
            # The programme URL is shared by successive application rounds.
            start = call.get("application_start")
            previous_start = dates.get("application_start")
            if not old:
                continue
            if start and previous_start and start != previous_start:
                continue
            if not deadline:
                if not start or start != previous_start:
                    continue
                if not old.get("deadline"):
                    continue
                record = dict(old, status="expired", last_seen_at=checked,
                              last_checked_at=checked)
                if old["status"] != "expired":
                    record["updated_at"] = checked
                records.append(record)
                continue
        old = old or dates
        record = dict(
            id=identity, title=call["title"], url=URL, source=SOURCE,
            source_url=URL, published_at=None, summary=call["summary"],
            summary_language="de", tags=["programme-overview"],
            location=None, deadline=deadline, language="de/en",
            category="scholarships", categories=["scholarships"],
            kind="programme-overview", host_countries=["US"],
            eligible_countries=["DE"], publisher_country="DE",
            status=status,
            classification=dict(method="editorial-review",
                                status="classified", evidence=[URL]))
        unchanged = all(old.get(key) == value
                        for key, value in record.items())
        record.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            updated_at=old.get("updated_at", checked) if unchanged else checked,
            last_seen_at=checked, last_checked_at=checked)
        records.append(record)
    return records


def publish(directory):
    """Preserve the previous pair on collection or formatting failure."""
    result = json.loads((directory / "result.json").read_text())
    saved = json.loads((directory / "timing.json").read_text())
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    limiter = Pacing()
    timing.apply(limiter, previous.get("timing", {}), saved)
    now = datetime.now(timezone.utc)
    checked = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    state = result["state"]
    message = result.get("message")
    files = {}
    if state == "success":
        try:
            old = data_source.read(SOURCE, baseline, "data.json", [])
            dates = previous.get("programme_dates", {})
            records = format_records(result["calls"], old, now, dates)
            start = dates.get("application_start")
            if records:
                start = result["calls"][0].get("application_start")
            for record in records or old:
                if record["url"] == URL:
                    dates = {key: record[key] for key in
                             ("first_seen_at", "created_at")}
                    if start:
                        dates["application_start"] = start
            files["data.json"] = records
            message = "Read one programme"
        except Exception as error:
            state = "failed"
            message = f"Format: {type(error).__name__}"
    print(state, message)
    if state != "success" and not previous.get("last_success_at"):
        return False
    metadata = dict(
        display_name="Fulbright Germany", source=SOURCE, source_url=URL,
        website_url=URL, language="de/en", publisher_country="DE",
        publisher_type="unknown", state=state, status="fail",
        last_attempt_at=result["attempt"], message=message, error=message,
        last_success_at=previous.get("last_success_at"),
        last_checked_at=previous.get("last_checked_at"),
        record_count=previous.get("record_count", 0),
        timing=timing.snapshot(limiter))
    if "programme_dates" in previous:
        metadata["programme_dates"] = previous["programme_dates"]
    if state == "success":
        metadata.update(status="success", error=None, last_success_at=checked,
                        programme_dates=dates,
                        last_checked_at=checked, record_count=len(records))
    files["metadata.json"] = metadata
    if state == "success":
        revision = data_source.commit(SOURCE, baseline, files, date_zone=BERLIN)
        print("Published", revision, "records", metadata["record_count"])
    else:
        print("Published", data_source.commit(SOURCE, baseline, files))
    return state == "success"
