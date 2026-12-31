"""Format verified ABB postings and publish only the source pair."""

import datetime
import re

from adapters.abb import get_data
from common import data_source

ATTRIBUTION = "ABB official early-career listings"


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")


def summary(text):
    result = "ABB lists this US Discovery graduate rotational opportunity."
    if re.search(r"must have valid U\.S\. work authorization", text, re.I):
        result += " Valid US work authorization is required."
    if re.search(r"must not require visa sponsorship \(including CPT or OPT\)",
                 text, re.I):
        result += (" ABB excludes applicants needing its visa sponsorship, "
                   "including CPT or OPT, now or in the future.")
    graduation = re.search(
        r"expected graduation date between ([A-Za-z]+ 20[0-9]{2}) and "
        r"([A-Za-z]+ 20[0-9]{2})", text, re.I)
    if graduation:
        result += f" Expected graduation: {graduation[1]} to {graduation[2]}."
    return result


def expired(value, now):
    if not value:
        return False
    closing = datetime.datetime.fromisoformat(value)
    if closing.tzinfo is None:
        # Only a date without a time runs through the final publisher day.
        if len(value) != 10:
            raise ValueError("Closing time has no timezone")
        closing = closing.replace(tzinfo=data_source.LATEST_DAY)
        closing += datetime.timedelta(days=1)
    return closing <= now


def format_records(postings, previous, records=None):
    now = datetime.datetime.now(datetime.timezone.utc)
    checked = timestamp()
    old = {row["id"]: row for row in previous}
    if records is None:
        records = []
    errors = []
    for key, posting in sorted(postings.items()):
        try:
            record = format_record(key, posting, old, now, checked)
        except (ValueError, KeyError, TypeError, OverflowError,
                AttributeError) as error:
            errors.append(f"{key} ({type(error).__name__})")
            continue
        if record is not None:
            records.append(record)
    if errors:
        raise ValueError(f"ABB formatting failed for {errors[0]}")
    return records


def format_record(key, posting, old, now, checked):
    identifier = "abb-" + key
    if posting is None or posting.get("closed"):
        return dict(id=identifier, status="closed")
    deadline = posting.get("deadline")
    validity = posting.get("validThrough")
    if expired(deadline, now) or expired(validity, now):
        print(key, "expired")
        return dict(id=identifier, status="expired")
    status = "open" if deadline else "unknown"
    title = posting["title"]
    description = summary(posting["text"])
    if validity:
        end = datetime.datetime.fromisoformat(validity).date().isoformat()
        description += f" The publisher lists validity through {end}."
    category = "jobs"
    if re.search(r"\b(?:interns?(?:ships?)?|co[ -]?ops?)\b", title, re.I):
        category = "internships"
    elif re.search(r"apprentic|work[ -]based learning|trainee", title,
                   re.I):
        category = "training"
    published = datetime.datetime.fromisoformat(posting["datePosted"]).date()
    url = posting["url"]
    record = dict(
        id=identifier, source="abb", source_url=get_data.SOURCE_URL,
        title=title, url=url, category=category, summary=description,
        status=status, deadline=deadline,
        published_at=published.isoformat(), host_countries=["US"],
        eligible_countries=[],
        location=posting["location"], employer="ABB",
        publisher_country="US", attribution=ATTRIBUTION,
        source_documents=[get_data.SOURCE_URL, url])
    prior = old.get(identifier, {})
    unchanged = all(prior.get(k) == v for k, v in record.items())
    record.update(
        created_at=prior.get("created_at", checked),
        first_seen_at=prior.get("first_seen_at", checked),
        updated_at=prior.get("updated_at", checked) if unchanged
        else checked,
        last_seen_at=checked, last_checked_at=checked)
    return record


def publish(result):
    if "baseline" not in result:
        return
    baseline = result["baseline"]
    previous = result["previous"]
    if not previous and baseline["files"]:
        previous = data_source.read("abb", baseline, "metadata.json", {})
    success = result["state"] == "success"
    now = timestamp()
    metadata = dict(
        source="abb", display_name="ABB US Discovery",
        source_url=get_data.SOURCE_URL,
        website_url=get_data.WEBSITE_URL, publisher_country="US",
        attribution=ATTRIBUTION, state=result["state"],
        status="success" if success else "fail",
        last_attempt_at=now, last_checked_at=now,
        last_success_at=now if success else previous.get("last_success_at"),
        record_count=len(result["records"]),
        message=result["message"], error=None if success else result["message"],
        timing=result["timing"] or previous.get("timing", {}))
    files = {"metadata.json": metadata, "data.json": result["records"]}
    revision = data_source.commit(
        "abb", baseline, files, date_zone=data_source.LATEST_DAY,
        partial=not success)
    print("ABB revision", revision, "records",
          files["metadata.json"]["record_count"])
