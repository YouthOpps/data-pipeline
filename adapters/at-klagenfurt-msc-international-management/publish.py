"""Format and atomically publish the current MSc registration windows."""

from datetime import date, datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo
import time

from common import data_source
from get_data import ENTRY, PUBLISHER, SOURCE, WEBSITE

VIENNA = ZoneInfo("Europe/Vienna")
CENTRAL_OFFSETS = {
    "CET": timezone(timedelta(hours=1)),
    "CEST": timezone(timedelta(hours=2)),
}
GROUPS = {"general": "General registration", "non-eu-eea": "Non-EU/EEA registration"}
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _day_label(day):
    return f"{day.day} {day.strftime('%B %Y')}"


def _record_id(row):
    return f"{SOURCE}-{row['year']}-{row['group']}"


def _later_midnight(day, fixed_zone):
    next_day = day + timedelta(days=1)
    return max(datetime.combine(next_day, datetime.min.time(), zone)
               for zone in (VIENNA, fixed_zone))


def _date_zone(record):
    """Recover the stated offset even for historical rows absent from the calendar."""
    clock = re.search(r"The university lists \d{2}:\d{2} (CET|CEST) for ",
                      record.get("summary", ""))
    if not clock:
        return VIENNA
    day = date.fromisoformat(record["deadline"])
    return _later_midnight(day, CENTRAL_OFFSETS[clock[1]]).tzinfo


def _cutoff(row):
    """A date-only cutoff lasts through the publisher day; honor unambiguous clocks."""
    day = date.fromisoformat(row["deadline"])
    if not row["clock"]:
        midnight = datetime.combine(day + timedelta(days=1), datetime.min.time(), VIENNA)
        return day.isoformat(), midnight, midnight
    clock = datetime.strptime(row["clock"], "%H:%M").time()
    local = datetime.combine(day, clock, VIENNA)
    fixed_zone = CENTRAL_OFFSETS[row["zone"]]
    explicit = datetime.combine(day, clock, fixed_zone)
    if local.utcoffset() == explicit.utcoffset():
        instant = explicit.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        return instant, explicit, explicit
    # The English calendar previously labeled an April cutoff CET, rather
    # than the offset then in effect in Vienna. Do not select either meaning.
    return day.isoformat(), _later_midnight(day, fixed_zone), min(local, explicit)


def _records(rows, previous, checked):
    existing = {record["id"]: record for record in previous}
    instant = datetime.fromisoformat(checked.replace("Z", "+00:00"))
    today = instant.astimezone(VIENNA).date()
    result = []
    for row in rows:
        group = row["group"]
        label = GROUPS[group]
        opening = date.fromisoformat(row["opening"])
        day = date.fromisoformat(row["deadline"])
        deadline, end, cautious_end = _cutoff(row)
        record_id = _record_id(row)
        expired = instant > end or ("T" not in deadline and instant == end)
        if expired:
            if record_id not in existing:
                continue
            status = "expired"
        elif row["closed"]:
            continue
        else:
            status = "open" if today >= opening and instant < cautious_end else "unknown"
        if group == "general":
            eligibility = (
                "Non-EU/EEA applicants have an earlier deadline." if row["earlier"]
                else "The university separately lists the non-EU/EEA registration window."
            )
            if row["clock"]:
                eligibility = (f"The university lists {row['clock']} {row['zone']} "
                               f"for the general cutoff. {eligibility}")
        else:
            eligibility = (
                "This is the earlier window listed for non-EU/EEA applicants." if row["earlier"]
                else "This is the window listed for non-EU/EEA applicants."
            )
            if row["clock"]:
                eligibility += (
                    f" The university lists {row['clock']} {row['zone']} for this cutoff."
                )
        record = {
            "id": record_id,
            "title": (
                f"University of Klagenfurt MSc International Management {row['year']} ({label})"
            ),
            "url": ENTRY, "source": SOURCE, "source_url": ENTRY, "published_at": None,
            "summary": (
                f"Registration for the special admission procedure runs from {_day_label(opening)} "
                f"to {_day_label(day)}. {eligibility} Registration is for admission selection. "
                "Check the university page for application requirements and the closing time."
            ),
            "tags": ["masters", "admissions", "international-students"],
            "location": "Klagenfurt, Austria", "deadline": deadline, "language": "en",
            "category": "other", "categories": ["other"], "kind": "opportunity",
            "host_countries": ["AT"], "eligible_countries": [], "publisher_country": "AT",
            "status": status, "classification": {
                "method": "publisher-admissions-calendar", "status": "unknown",
                "evidence": [f"Official programme registration calendar, {label.lower()}"],
            },
        }
        old = existing.get(record_id, {})
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=old.get("updated_at", checked) if same else checked,
                      last_checked_at=checked, last_seen_at=checked)
        result.append(record)
    if len({record["id"] for record in result}) != len(result):
        raise ValueError("Duplicate registration identities")
    return sorted(result, key=lambda record: record["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            if old and (old.get("source") != SOURCE
                        or old.get("record_count") != len(previous)):
                raise ValueError("The previous Klagenfurt source pair disagrees")
            files["data.json"] = _records(outcome["rows"], previous, checked)
        except Exception as error:
            files.clear()
            outcome.update(state="failed", stage="format", error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "display_name": PUBLISHER, "source": SOURCE, "source_url": ENTRY,
        "website_url": WEBSITE, "language": "en", "publisher_country": "AT",
        "publisher_type": "university", "attribution": PUBLISHER,
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": f"Refresh retained {count} records" if success else "Last good data retained",
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    if outcome["rate_limit_strikes"]:
        metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    files["metadata.json"] = metadata
    revision = data_source.commit(SOURCE, baseline, files, date_zone=_date_zone)
    count = metadata["record_count"]
    if success:
        scanned_ids = {_record_id(row) for row in outcome["rows"]}
        retained = {record["id"] for record in files["data.json"]}
        previous_ids = {record["id"] for record in previous}
        print(f"Read {len(outcome['rows'])} windows, excluded {len(scanned_ids - retained)}; "
              f"retained {len(previous_ids & retained)} previous IDs.", flush=True)
        print(f"Published {count} records at data-source revision {revision}", flush=True)
    else:
        print(f"Published {outcome['state']} metadata at {revision}, retained {count} records",
              flush=True)
