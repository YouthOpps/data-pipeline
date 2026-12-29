"""Format verified ABB postings and publish only the source pair."""

from datetime import datetime, timedelta, timezone
import re

from adapters.abb.get_data import SOURCE_URL, WEBSITE_URL
from common import data_source

ATTRIBUTION = "ABB official early-career listings"


def timestamp():
    return datetime.now(timezone.utc).isoformat(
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
    closing = datetime.fromisoformat(value)
    if closing.tzinfo is None:
        # Only a date without a time runs through the final publisher day.
        if len(value) != 10:
            raise ValueError("Closing time has no timezone")
        closing = closing.replace(tzinfo=timezone.utc) + timedelta(hours=36)
    return closing <= now


def format_records(postings, previous):
    now = datetime.now(timezone.utc)
    checked = timestamp()
    old = {row["id"]: row for row in previous}
    records = []
    for key, posting in sorted(postings.items()):
        identifier = "abb-" + key
        if posting is None:
            # A noindex directive overrides the writer's historical fallback.
            records.append(dict(id=identifier, status="closed"))
            continue
        deadline = posting.get("deadline")
        deadline_elapsed = expired(deadline, now)
        if posting.get("closed"):
            # A confirmed closure carries only the verified deadline, if any.
            prior = old.get(identifier)
            if prior:
                deadline = deadline or prior.get("deadline")
                records.append(dict(prior, status="expired", deadline=deadline))
            continue
        title = posting["title"]
        text = posting["text"]
        validity = posting.get("validThrough")
        status = "open" if deadline else "unknown"
        if expired(validity, now) or deadline_elapsed:
            print(key, "expired")
            if not deadline_elapsed or identifier not in old:
                continue
            status = "expired"
        description = summary(text)
        if validity:
            end = datetime.fromisoformat(validity).date().isoformat()
            description += f" The publisher lists validity through {end}."
        category = "jobs"
        if re.search(r"\b(?:interns?(?:ships?)?|co[ -]?ops?)\b", title, re.I):
            category = "internships"
        elif re.search(r"apprentic|work[ -]based learning|trainee", title,
                       re.I):
            category = "training"
        published = datetime.fromisoformat(posting["datePosted"]).date()
        url = posting["url"]
        record = dict(
            id=identifier, source="abb", source_url=SOURCE_URL,
            title=title, url=url, category=category, summary=description,
            status=status, deadline=deadline,
            published_at=published.isoformat(), host_countries=["US"],
            eligible_countries=[],
            location=posting["location"], employer="ABB",
            publisher_country="US", attribution=ATTRIBUTION,
            source_documents=[SOURCE_URL, url])
        prior = old.get(identifier, {})
        unchanged = all(prior.get(k) == v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", checked),
            first_seen_at=prior.get("first_seen_at", checked),
            updated_at=prior.get("updated_at", checked) if unchanged
            else checked,
            last_seen_at=checked, last_checked_at=checked)
        records.append(record)
    return records


def publish(result):
    if "baseline" not in result:
        return
    baseline = result["baseline"]
    previous = result["previous"]
    success = result["state"] == "success"
    if not success and not previous.get("last_success_at"):
        return
    now = timestamp()
    metadata = dict(
        source="abb", display_name="ABB US Discovery", source_url=SOURCE_URL,
        website_url=WEBSITE_URL, publisher_country="US",
        attribution=ATTRIBUTION, state=result["state"],
        status="success" if success else "fail",
        last_attempt_at=now, last_checked_at=now,
        last_success_at=now if success else previous["last_success_at"],
        record_count=(len(result["records"]) if success
                      else previous["record_count"]),
        message=result["message"], error=None if success else result["message"],
        timing=result["timing"])
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = result["records"]
        revision = data_source.commit(
            "abb", baseline, files, date_zone=data_source.LATEST_DAY)
    else:
        revision = data_source.commit("abb", baseline, files)
    print("ABB revision", revision, "records",
          files["metadata.json"]["record_count"])
