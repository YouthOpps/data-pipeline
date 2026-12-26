"""Map native post identities and publish a complete source snapshot."""

import re
from datetime import date, datetime, timedelta, timezone

from common import data_source
from get_data import POSTS, SOURCE, WEBSITE

PUBLISHER = "Opportunities for Youth"
TIMES = {
    "created_at",
    "updated_at",
    "first_seen_at",
    "last_seen_at",
    "last_checked_at",
}
LATEST_DAY = timezone(timedelta(hours=-12))
MONTHS = (
    "january february march april may june july august september october "
    "november december"
).split()
DEADLINE = re.compile(
    r"\b(?:(?:application|submission)\s+)?deadline\s*[:–-]?\s*"
    r"(?P<day>\d{4}-\d{2}-\d{2}|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|"
    r"May|June|July|August|September|October|November|December)"
    r"\s*,?\s*\d{4}|"
    r"(?:January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+"
    r"\d{1,2}(?:st|nd|rd|th)?\s*,?\s*\d{4})(?=\b|T\d)"
    r"(?:(?:T|\s*,\s*|\s+)(?:at\s+)?"
    r"(?P<clock>\d{1,2}:\d{2}(?::\d{2})?|noon)\s*(?P<meridiem>am|pm)?\s*"
    r"(?P<zone>Z\b|UTC\b|GMT\b|[+-]\d{2}:\d{2}))?",
    re.I,
)


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def _calendar(value):
    if "-" in value:
        return date.fromisoformat(value)
    words = (
        re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value.lower())
        .replace(",", " ")
        .split()
    )
    if words[0].isdigit():
        day, month, year = words
    else:
        month, day, year = words
    return date(int(year), MONTHS.index(month) + 1, int(day))


def _deadline(text):
    """Keep the original label and avoid guessing between different calls."""
    labels = list(DEADLINE.finditer(text))
    if not labels:
        return "", None
    summary = "Publisher-stated " + labels[0][0]
    if len(labels) != 1 or len(re.findall(r"\bdeadlines?\b", text, re.I)) != 1:
        return summary, None
    label = labels[0]
    try:
        day = _calendar(label["day"])
        if label["clock"]:
            clock = label["clock"].lower()
            if clock == "noon":
                if label["meridiem"]:
                    return summary, None
                clock = "12:00"
            hours, minutes = clock.split(":", 1)
            hour = int(hours)
            if label["meridiem"]:
                if not 1 <= hour <= 12:
                    return summary, None
                hour %= 12
                if label["meridiem"].lower() == "pm":
                    hour += 12
            zone = label["zone"].upper()
            if zone in ("UTC", "GMT"):
                zone = "Z"
            instant = datetime.fromisoformat(f"{day}T{hour:02}:{minutes}{zone}")
            return summary, instant.astimezone(
                timezone.utc
            ).isoformat().replace("+00:00", "Z")
        if re.match(
            r"\s*(?:T\d|[,–-]?\s*(?:\d|at\b|by\b|noon\b|midnight\b)|or\b)",
            text[label.end() :],
            re.I,
        ):
            return summary, None
        return summary, day.isoformat()
    except (ValueError, OverflowError):
        return summary, None


def _expired(deadline, checked):
    if not deadline:
        return False
    if "T" in deadline:
        return checked > datetime.fromisoformat(deadline)
    return checked.astimezone(LATEST_DAY).date() > date.fromisoformat(deadline)


def _records(rows, previous, checked):
    existing = {}
    for record in previous:
        native = record["id"]
        if not re.fullmatch(SOURCE + r"[-:][1-9][0-9]*", native):
            raise ValueError("Invalid previous WordPress post ID")
        key = native.replace(":", "-", 1)
        if (
            key in existing
            or record["source"] != SOURCE
            or record["source_url"] != POSTS
        ):
            raise ValueError("Duplicate or foreign prior record")
        existing[key] = record

    records = []
    instant = datetime.fromisoformat(checked)
    for row in rows:
        native = row["native"]
        if type(native) is not int or native <= 0:
            raise ValueError("Invalid WordPress post ID")
        published = datetime.fromisoformat(row["date_gmt"])
        if published.tzinfo is not None:
            raise ValueError("Unexpected timezone in WordPress date_gmt")
        published = published.isoformat(timespec="milliseconds") + "Z"
        summary, deadline = _deadline(row["text"])
        if _expired(deadline, instant):
            continue
        record_id = f"{SOURCE}-{native}"
        url = row["url"]
        record = {
            "id": record_id,
            "title": row["title"],
            "url": url,
            "source": SOURCE,
            "source_url": POSTS,
            "published_at": published,
            "summary": summary,
            "tags": row["tags"],
            "location": None,
            "deadline": deadline,
            "language": "en",
            "category": row["categories"][0],
            "categories": row["categories"],
            "kind": "opportunity",
            "host_countries": [],
            "eligible_countries": [],
            "publisher_country": None,
            "status": "open" if deadline else "unknown",
            "classification": {
                "method": "publisher-taxonomy-and-full-content",
                "status": "classified",
                "evidence": [url],
            },
        }
        old = existing.get(record_id, {})
        same = record == {
            key: value for key, value in old.items() if key not in TIMES
        }
        if old:
            record.update(
                created_at=old["created_at"],
                first_seen_at=old["first_seen_at"],
                updated_at=old["updated_at"] if same else checked,
            )
        else:
            record.update(
                created_at=checked, first_seen_at=checked, updated_at=checked
            )
        record.update(last_seen_at=checked, last_checked_at=checked)
        records.append(record)
    records.sort(key=lambda record: record["id"])
    records.sort(key=lambda record: record["published_at"], reverse=True)
    return records


def publish(outcome):
    """Keep the prior blob and success times on an incomplete refresh."""
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            if old and old["record_count"] != len(previous):
                raise ValueError("The previous source pair disagrees")
            files["data.json"] = _records(outcome["rows"], previous, checked)
            expired = len(outcome["rows"]) - len(files["data.json"])
            print(f"Excluded {expired} expired posts.")
        except Exception as error:
            outcome.update(
                state="failed", stage="format", error=type(error).__name__
            )
    success = outcome["state"] == "success"
    if not success and not old:
        print("No prior successful snapshot. No source pair created.")
        return
    count = len(files["data.json"]) if success else old["record_count"]
    metadata = {
        "source": SOURCE,
        "display_name": PUBLISHER,
        "source_url": POSTS,
        "website_url": WEBSITE,
        "language": "en",
        "publisher_type": "aggregator",
        "publisher_country": None,
        "attribution": PUBLISHER,
        "inventory_scope": "complete-public-wordpress-post-archive",
        "state": outcome["state"],
        "status": "success" if success else "fail",
        "record_count": count,
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old["last_success_at"],
        "last_checked_at": checked if success else old["last_checked_at"],
        "message": f"Published {count} records"
        if success
        else "Last good data retained",
        "error": outcome.get("error"),
        "retry_at": outcome["retry_at"],
        "rate_limit_strikes": outcome["rate_limit_strikes"],
        "physical_gap_seconds": outcome["physical_gap_seconds"],
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    files["metadata.json"] = metadata
    revision = data_source.commit(SOURCE, baseline, files)
    action = "Published" if success else "Retained"
    print(
        f"{action} {count} records at data-source revision {revision}",
        flush=True,
    )
