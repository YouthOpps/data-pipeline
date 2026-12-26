"""Format current records and update only Croatia's atomic source pair."""

from datetime import date, datetime, timedelta, timezone
import hashlib
import re
import time
from zoneinfo import ZoneInfo

from common import data_source
from get_data import CLOSED, REOPENED, SOURCE, WEBSITE

PUBLISHER = "Agency for Mobility and EU Programmes"
ATTRIBUTION = f"Study in Croatia — {PUBLISHER} and the named programme administrators"
ZAGREB = ZoneInfo("Europe/Zagreb")
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}
MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
DAY = r"\d{1,2}(?:st|nd|rd|th)?\.?"
DATE = (
    rf"(?:20\d\d-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[./]\d{{1,2}}[./]20\d\d|"
    rf"{DAY}\s+(?:{MONTH})\.?[,]?\s+20\d\d|(?:{MONTH})\.?\s+{DAY}[,]?\s+20\d\d)"
)
CLOCK = (
    r"(?:\s*[,]?\s*(?:at|by)?\s+"
    r"(?P<hour>[01]?\d|2[0-3])[:.]"
    r"(?P<minute>[0-5]\d)(?:[:](?P<second>[0-5]\d))?\s*"
    r"(?P<meridiem>[ap]\.?(?:m)\.?)?\s*"
    r"(?P<zone>CEST|CET|UTC|GMT|[+-]\d\d:?\d\d)?\b)?"
)
DEADLINE = re.compile(
    r"\b(?:(?:(?:application|submission|enrolment|enrollment|registration) )?"
    r"deadline(?: for [\w /’'-]{1,60})?\s*(?:is|was|will be|has been extended to|:|–|-)?|"
    r"(?:applications?|submissions?|registration|enrolment|enrollment)\s+"
    r"(?:(?:period|window)\s+)?(?:(?:is|are|were|must be|can be|may be|should be|will be)\s+)?"
    r"(?:(?:open|submitted|accepted|received|due|sent)\s+)?"
    r"(?P<application_boundary>no later than|up to and including|on or before|before|by|until|"
    r"through|close(?:s|d)?(?: on)?|end(?:s|ed)?(?: on)?)|"
    r"(?:apply|submit|send|register|enrol|enroll)"
    r"(?: (?:the |their |your |an? |completed )?(?:applications?|documents?|forms?)){0,2}\s+"
    r"(?P<action_boundary>no later than|on or before|before|by|until|through))"
    r"\s*(?:the\s+)?[(:]?(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day,?\s+)?"
    rf"(?P<day>{DATE})\b{CLOCK}", re.I
)
WINDOW = re.compile(
    r"\b(?:application|registration|enrolment|enrollment)(?: period| window| dates?)?"
    rf"\s*[:–-]?\s+(?:(?:runs|is open|is)\s+)?(?:from\s+)?(?P<start>{DATE})"
    rf"\s+(?:to|through|until|–|—|-)\s+(?P<day>{DATE})\b{CLOCK}", re.I
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _day(value):
    clean = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    if re.fullmatch(r"20\d\d-\d{1,2}-\d{1,2}", clean):
        return date(*(int(part) for part in clean.split("-")))
    if re.fullmatch(r"\d{1,2}[./]\d{1,2}[./]20\d\d", clean):
        day, month, year = (int(part) for part in re.split(r"[./]", clean))
        return date(year, month, day)
    fields = re.sub(r"[.,]", "", clean).split()
    if not fields[0].isdigit():
        fields[0], fields[1] = fields[1], fields[0]
    day, month, year = fields
    return date(int(year), datetime.strptime(month[:3], "%b").month, int(day))


def _close(match):
    day = _day(match["day"])
    groups = match.groupdict()
    boundary = groups.get("application_boundary") or groups.get("action_boundary")
    exclusive = boundary and boundary.casefold() == "before"
    if not match["hour"]:
        return day - timedelta(days=1) if exclusive else day
    hour = int(match["hour"])
    meridiem = match["meridiem"]
    if meridiem:
        if not 1 <= hour <= 12:
            raise ValueError("Invalid 12-hour application closing time")
        hour = hour % 12 + (12 if meridiem.casefold().startswith("p") else 0)
    label = (match["zone"] or "").upper()
    if label in ("UTC", "GMT"):
        zone = timezone.utc
    elif label in ("CET", "CEST"):
        zone = timezone(timedelta(hours=2 if label == "CEST" else 1))
    elif label:
        digits = label[1:].replace(":", "")
        offset = timedelta(hours=int(digits[:2]), minutes=int(digits[2:]))
        zone = timezone(offset if label[0] == "+" else -offset)
    else:
        zone = ZAGREB
    return datetime(day.year, day.month, day.day, hour, int(match["minute"]),
                    int(match["second"] or 0), tzinfo=zone).astimezone(timezone.utc)


def _deadline(body, checked):
    deadlines = {
        _close(match) for pattern in (DEADLINE, WINDOW) for match in pattern.finditer(body)
    }
    if len(deadlines) != 1:
        return None, False
    closing = deadlines.pop()
    if isinstance(closing, datetime):
        return closing.isoformat().replace("+00:00", "Z"), closing <= checked
    return closing.isoformat(), closing < checked.astimezone(ZAGREB).date()


def _summary(row):
    body = row["body"]
    examples = []
    if re.search(r"\b(?:students? exchange|student mobility|study abroad)\b", body, re.I):
        examples.append("student mobility")
    if re.search(r"\b(?:tuition fees?|tuition waivers?)\b", body, re.I):
        examples.append("tuition")
    if re.search(r"\b(?:online|distance learning|e-learning)\b", body, re.I):
        examples.append("online participation")
    if re.search(r"\b(?:monthly (?:support|scholarship|stipend)|living (?:allowance|costs))\b",
                 body, re.I):
        examples.append("living support")
    if re.search(r"\b(?:entrance exam|admission test|selection interview)\b", body, re.I):
        examples.append("selection requirements")
    if re.search(r"\b(?:application documents|required documents|application form)\b", body, re.I):
        examples.append("application documents")
    if not examples:
        return ("See the official programme page for current details."
                if row["kind"] == "programme-overview"
                else "See the official announcement for participation and application details.")
    topics = " and ".join(examples[:2])
    return f"The official page provides information on {topics}."


def _records(rows, previous, checked):
    if not isinstance(previous, list):
        raise ValueError("Previous source data is not a record list")
    existing = {item["id"]: item for item in previous}
    records = {}
    seen = set()
    excluded = 0
    now = datetime.fromisoformat(checked)
    for row in rows:
        record_id = hashlib.sha256(f"{SOURCE}|{row['key']}".encode()).hexdigest()[:24]
        if record_id in seen:
            continue
        seen.add(record_id)
        deadline, expired = _deadline(row["body"], now)
        closed = CLOSED.search(row["body"]) and not REOPENED.search(row["body"])
        if closed or expired:
            excluded += 1
            continue
        if not row["title"].strip() or not row["categories"]:
            raise ValueError("Current programme lacks a title or category")
        method = "publisher-archive" if row["published_at"] else "publisher-programme-page"
        record = {
            "id": record_id, "title": row["title"], "url": row["url"],
            "source": SOURCE, "source_url": WEBSITE, "published_at": row["published_at"],
            "summary": _summary(row), "summary_language": "en", "tags": [], "location": None,
            "deadline": deadline, "language": "en", "category": row["categories"][0],
            "categories": row["categories"], "kind": row["kind"], "host_countries": row["hosts"],
            "eligible_countries": [], "publisher_country": "HR",
            "status": "open" if deadline else "unknown",
            "classification": {
                "method": method, "status": "classified",
                "evidence": [ATTRIBUTION, row["url"]],
            },
        }
        old = existing.get(record_id, {})
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at") or checked,
                      first_seen_at=old.get("first_seen_at") or checked,
                      updated_at=(old.get("updated_at") or checked) if same else checked,
                      last_seen_at=checked, last_checked_at=checked)
        records[record_id] = record
    return [records[record_id] for record_id in sorted(records)], excluded


def publish(outcome):
    """Update both files on success or only the existing snapshot's status on failure."""
    baseline = outcome["baseline"]
    old = outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            files["data.json"], outcome["stats"]["excluded"] = _records(
                outcome["rows"], previous, checked
            )
        except (ValueError, KeyError, TypeError, OSError) as error:
            outcome.update(state="failed", stage="format", error=str(error)[:250])

    success = outcome["state"] == "success"
    if not success and not old.get("last_success_at"):
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    files["metadata.json"] = {
        "display_name": PUBLISHER, "name": "Study in Croatia",
        "source": SOURCE, "source_url": WEBSITE, "website_url": WEBSITE,
        "language": "en", "publisher_country": "HR", "publisher_type": "national-education-agency",
        "attribution": ATTRIBUTION, "status": "success" if success else "fail",
        "state": outcome["state"], "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old["last_success_at"],
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": f"Refresh published {count} records" if success else "Last good data retained",
        "error": outcome.get("error"),
    }
    meta = files["metadata.json"]
    if not success:
        meta["failure_stage"] = outcome["stage"]
    if outcome["retry_at"] > time.time():
        meta["retry_at"] = outcome["retry_at"]
    if outcome["rate_limit_strikes"]:
        meta["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome.get("publisher_refusal"):
        meta["publisher_refusal"] = outcome["publisher_refusal"]
    outcome["data_revision"] = data_source.commit(SOURCE, baseline, files)
    outcome["stats"]["published" if success else "retained"] = count
