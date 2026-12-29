"""Format current records and update only Croatia's atomic source pair."""

from datetime import date, datetime, timedelta, timezone
import hashlib
import re
import time
from zoneinfo import ZoneInfo

from common import data_source
from get_data import CLOSED, REOPENED, SOURCE, URL_TEXT, WEBSITE

PUBLISHER = "Agency for Mobility and EU Programmes"
ATTRIBUTION = f"Study in Croatia — {PUBLISHER} and the named programme administrators"
ZAGREB = ZoneInfo("Europe/Zagreb")
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}
# The first migrated refresh displaced these two standing programme identities.
# Recover timestamps only for identities confirmed by the current native scan.
RECOVERY_SNAPSHOT = {
    "head": "cc77bc15b6fffefd0986207fa4b9ac5841b09334",
    "files": {"data.json": "7edac369dd862f4d5c82735c312266e510812735"},
}
RECOVERABLE_IDS = {"2b63b4a9a15f57557649ef1e", "8a365f5803f5c0932090c5e7"}
MONTH = (
    r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
)
DAY = r"\d{1,2}(?:st|nd|rd|th)?\.?"
DATE = (
    rf"(?:20\d\d-\d{{1,2}}-\d{{1,2}}|\d{{1,2}}[./]\d{{1,2}}[./]20\d\d|"
    rf"{DAY}\s+(?:{MONTH})\.?(?:[,]?\s+20\d\d)?|"
    rf"(?:{MONTH})\.?\s+{DAY}(?:[,]?\s+20\d\d)?)"
)
CLOCK = (
    r"(?:\s*[,]?\s*(?:at|by)?\s+"
    r"(?P<hour>[01]?\d|2[0-3])[:.]"
    r"(?P<minute>[0-5]\d)(?:[:](?P<second>[0-5]\d))?\s*"
    r"(?P<meridiem>[ap]\.?(?:m)\.?)?\s*"
    r"(?P<zone>(?:UTC|GMT)?[+-]\d\d:?\d\d|CEST|CET|UTC|GMT)?\b)?"
)
APPLICATION = r"(?:applications?|submissions?|registration|enrolment|enrollment)"
APPLICATION_SCOPE = r"(?:\s+(?:for|to|of)\s+[^.;!?\n]{1,70}?)?"
DEADLINE = re.compile(
    rf"\b(?:(?<!payment )(?<!exam )(?<!tuition )(?:(?:{APPLICATION}) )?"
    rf"deadline{APPLICATION_SCOPE}\s*(?:is|was|will be|has been extended (?:to|until)|:|–|-)?|"
    rf"{APPLICATION}{APPLICATION_SCOPE}\s+"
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
    rf"\b{APPLICATION}(?: period| window| dates?)?{APPLICATION_SCOPE}"
    r"\s*[:–-]?\s+(?:(?:runs?|(?:is|are|will be) (?:open|accepted)|is|are)\s+)?(?:from\s+)?"
    rf"(?P<start>{DATE}|{DAY})\s*(?:\b(?:to|through|until)\b|[–—-])\s*(?P<day>{DATE})\b"
    rf"{CLOCK}", re.I
)
ROUTE_DEADLINE = re.compile(
    r"\b(?:online|remote|in[- ]person|on[- ]?site)\s+"
    r"(?:(?:applications?|registration|round|route|track|session|window)\s+)?"
    r"(?P<application_boundary>close(?:s|d)?(?: on)?|end(?:s|ed)?(?: on)?|until|by|before)"
    rf"\s+(?P<day>{DATE})\b{CLOCK}", re.I
)
DEADLINE_LIST = re.compile(
    rf"^(?:the )?{APPLICATION} (?:submission )?(?:deadlines?|closing dates?)"
    r"(?: (?:are|is) (?:as follows|listed below))?\s*:?$", re.I | re.M
)
EXTENSION = re.compile(
    rf"\b(?:the )?(?:(?:application|submission|registration) deadline|deadline|application period)"
    rf"{APPLICATION_SCOPE}"
    r"\s+(?:(?:has been|is|was) )?extended (?:to|until|through)\s+"
    rf"(?P<day>{DATE})\b{CLOCK}", re.I
)
LIST_DATE = re.compile(rf"\b(?P<day>{DATE})\b{CLOCK}", re.I)
EXAM_DATE = re.compile(
    r"\bentrance exam(?:ination)?\b[^.!?\n]{0,80}?\b(?:on|for)\s+"
    rf"(?P<day>{DATE})\b", re.I
)
SESSION_YEAR = re.compile(
    r"\b(?:(20\d\d) (?:calendar year )?(?:admissions?|application|entrance exam) "
    r"(?:cycle|season|session)|(?:admissions?|application|entrance exam) "
    r"(?:cycle|season|session) (?:of |for )?(20\d\d))\b(?!\s*[-–/])", re.I
)
UNKNOWN_CLOSING = re.compile(
    rf"\b(?:{APPLICATION} (?:date|deadline)s?|deadline for {APPLICATION})"
    r"\s+(?:is |are |will be )?(?:to be announced|pending|forthcoming|"
    r"published separately|available on (?:the |our )?(?:website|application portal))\b", re.I
)
YEAR = re.compile(r"\b(20\d\d)\b")
ROUTE = re.compile(
    r"\b(?:(?P<online>online|remote)|(?P<in_person>in[- ]person|on[- ]?site|face[- ]to[- ]face)|"
    r"(?P<label>(?:round|route|track|session|window) (?:[A-Z]|\d+|one|two|three)|"
    r"(?:first|second|third) (?:round|route|track|session|window)))\b", re.I
)
CLAUSE_BOUNDARY = re.compile(
    r"[;\n]+|[.!?](?=\s+(?:The|This|Applications|Registration|For|Online|"
    r"In.person|On.site|Applicants)\b)|,?\s+\b(?:while|whereas|but)\b\s+", re.I
)
ROUTE_HEADING = re.compile(
    r"(?:online|remote|in[- ]person|on[- ]?site|face[- ]to[- ]face)"
    r"(?: (?:entrance )?(?:exams?|applications?|route|track|session|window))?[: ]*|"
    r"(?:first|second|third) (?:round|route|track|session|window)[: ]*", re.I
)
GLOBAL_HEADING = re.compile(
    r"(?:general information|application status|important update|update on the call|"
    r"cancellation|all applications)[: ]*", re.I
)
BODY_LINE = re.compile(r"[^\n]+")
MULTIPLE_WINDOWS = re.compile(
    r"\b(?:separate|different|individual) (?:application )?(?:deadlines|windows)\b|"
    r"\b(?:each|both) (?:route|track|round|window)s? (?:has|have) (?:its|their) own deadline\b",
    re.I,
)
SCOPED_CLOSED = re.compile(
    rf"\b(?:{APPLICATION}|(?:application|registration) (?:window|period)|"
    r"(?:this|the) (?:call|round|route|track|session|window)|"
    r"(?:online|remote|in[- ]person|on[- ]?site) (?:entrance )?(?:exams?|"
    rf"applications?|route|track|session|window)){APPLICATION_SCOPE}\s+"
    r"(?:(?:is|are|has been|have been|was|were)\s+)?(?:now\s+)?"
    r"(?:closed|cancelled|canceled|withdrawn|ended|expired|no longer open|"
    r"no longer accepted)\b(?!\s+(?:on|at|from|in)\b)", re.I
)
CALL_WIDE = re.compile(
    r"\b(?:(?:this|the) (?:entire |whole )?(?:call|competition)|"
    r"all (?:applications?|application (?:routes|windows)|routes|windows|tracks))\b", re.I
)
DELIVERY_MODE = r"(?:online|remote|in[- ]person|on[- ]?site|face[- ]to[- ]face)"
ROUTE_SUBJECT = r"(?:entrance exams?|exams?|applications?|application (?:routes?|windows?)|routes?|windows?)"
JOINT_CLOSURE = re.compile(
    rf"\b(?:both )?{DELIVERY_MODE}(?: {ROUTE_SUBJECT})? and {DELIVERY_MODE} {ROUTE_SUBJECT}"
    r"\s+(?:(?:are|have been|were)\s+)?(?:now\s+)?"
    r"(?:closed|cancelled|canceled|withdrawn|ended|expired|no longer open|"
    r"no longer accepted)\b(?!\s+(?:on|at|from|in)\b)", re.I
)


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _day(value, year=None):
    clean = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    if re.fullmatch(r"20\d\d-\d{1,2}-\d{1,2}", clean):
        return date(*(int(part) for part in clean.split("-")))
    if re.fullmatch(r"\d{1,2}[./]\d{1,2}[./]20\d\d", clean):
        day, month, year = (int(part) for part in re.split(r"[./]", clean))
        return date(year, month, day)
    fields = re.sub(r"[.,]", "", clean).split()
    if not fields[0].isdigit():
        fields[0], fields[1] = fields[1], fields[0]
    day, month, *explicit = fields
    year = explicit[0] if explicit else year
    if year is None:
        return None
    return date(int(year), datetime.strptime(month[:3], "%b").month, int(day))


def _close(match, article_year, exam_dates):
    groups = match.groupdict()
    start_text = groups.get("start") or ""
    start = _day(start_text) if YEAR.search(start_text) else None
    day = _day(match["day"])
    if start:
        if day is not None and day < start:
            return None
        if day is None:
            month_day = _day(match["day"], 2000)
            if month_day.month == start.month and month_day.day < start.day:
                return None
            closing_year = start.year + (month_day.month < start.month)
            day = _day(match["day"], closing_year)
    if day is None:
        day = _day(match["day"], article_year)
    if day is None:
        possible = {_day(match["day"], exam.year) for exam in exam_dates}
        if len(possible) == 1 and all(next(iter(possible)) <= exam for exam in exam_dates):
            day = possible.pop()
    if day is None:
        return None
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
    if label.startswith(("UTC+", "UTC-", "GMT+", "GMT-")):
        label = label[3:]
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


def _route_labels(text):
    return frozenset(match["label"].casefold() if match["label"] else match.lastgroup
                     for match in ROUTE.finditer(text))


def _clause(body, match):
    """Keep the qualifier following a deadline or status in its native clause."""
    start = 0
    for boundary in CLAUSE_BOUNDARY.finditer(body):
        if boundary.end() <= match.start():
            start = boundary.end()
        elif boundary.start() >= match.end():
            break
    else:
        boundary = None
    stop = boundary.start() if boundary else len(body)
    clause = body[start:stop]
    routes = _route_labels(clause)
    if not routes:
        for line in reversed(body[:start].splitlines()):
            preceding = line.strip()
            if GLOBAL_HEADING.fullmatch(preceding):
                break
            if ROUTE_HEADING.fullmatch(preceding):
                routes = _route_labels(preceding)
                break
    return clause, routes


def _deadline(body, checked):
    years = {match[1] or match[2] for match in SESSION_YEAR.finditer(body)}
    article_year = next(iter(years)) if len(years) == 1 else None
    exam_dates = {exam for match in EXAM_DATE.finditer(body) if (exam := _day(match["day"]))}
    matches = [match for pattern in (DEADLINE, WINDOW, ROUTE_DEADLINE)
               for match in pattern.finditer(body)]
    for header in DEADLINE_LIST.finditer(body):
        for line in BODY_LINE.finditer(body, header.end()):
            start, end = line.span()
            dates = list(LIST_DATE.finditer(body, start, end))
            if not dates:
                break
            if not DEADLINE.search(body, start, end) and not WINDOW.search(body, start, end):
                matches.extend(dates)
    updates = [(match, *_clause(body, match)) for match in EXTENSION.finditer(body)]
    openings = [(match, *_clause(body, match)) for match in REOPENED.finditer(body)]
    closures = [(match, *_clause(body, match)) for match in CLOSED.finditer(body)]
    for pattern in (SCOPED_CLOSED, JOINT_CLOSURE):
        for match in pattern.finditer(body):
            clause, scope = _clause(body, match)
            if scope:
                closures.append((match, clause, scope))
    dated = [(match, _clause(body, match)[1]) for match in matches
             if not any(match.start() < update.end() and update.start() < match.end()
                        for update, _, _ in updates)]
    routes = set().union(*(scope for _, scope in dated),
                         *(scope for _, _, scope in updates + openings + closures))
    for line in body.splitlines():
        if ROUTE_HEADING.fullmatch(line.strip()):
            routes.update(_route_labels(line))
    separate = len(routes) > 1 or bool(MULTIPLE_WINDOWS.search(body))
    for match, clause, scope in updates:
        if len(scope) > 1:
            return None, False
        if not scope:
            if CALL_WIDE.search(clause):
                dated = []
            elif separate:
                return None, False
            elif len({_close(date_match, article_year, exam_dates) for date_match, _ in dated}) > 1:
                return None, False
            else:
                dated = []
        else:
            dated = [(date_match, route) for date_match, route in dated if route != scope]
        dated.append((match, scope))
    for match, clause, scope in openings:
        if any(match.start() <= update.end() and update.start() <= match.end()
               for update, _, _ in updates):
            continue
        affected = [(date_match, route) for date_match, route in dated
                    if route == scope or (not scope and (not separate or CALL_WIDE.search(clause)))]
        if not any(date_match.end() > match.end() for date_match, _ in affected):
            return None, False
        dated = [(date_match, route) for date_match, route in dated
                 if (date_match, route) not in affected or date_match.end() > match.end()]
    closed_routes = set()
    call_closed = False
    distinct_dates = {_close(match, article_year, exam_dates) for match, _ in dated}
    multiple = separate or len(distinct_dates) > 1
    for match, clause, scope in closures:
        reopened = any(opening.start() > match.start() and (
            open_scope == scope or (not open_scope and CALL_WIDE.search(open_clause))
        ) for opening, open_clause, open_scope in openings)
        if reopened:
            continue
        if not scope and (not multiple or CALL_WIDE.search(clause)):
            call_closed = True
            break
        if len(scope) == 1:
            closed_routes.update(scope)
        elif joint := JOINT_CLOSURE.search(clause):
            affected = _route_labels(joint[0])
            reopened_routes = {route for opening, _, open_scope in openings
                               if opening.start() > match.start() for route in open_scope}
            closed_routes.update(affected - reopened_routes)
    call_closed = call_closed or (
        bool(routes) and routes <= closed_routes and all(scope for _, scope in dated)
    )
    deadlines = distinct_dates if call_closed else {
        _close(match, article_year, exam_dates) for match, scope in dated
        if not scope or not scope <= closed_routes
    }
    unresolved = routes - closed_routes - {route for _, scope in dated for route in scope}
    if unresolved and separate:
        return None, call_closed
    if not deadlines or None in deadlines or UNKNOWN_CLOSING.search(body):
        return None, call_closed
    today = checked.astimezone(ZAGREB).date()
    expired = call_closed or all(
        closing <= checked if isinstance(closing, datetime) else closing < today
        for closing in deadlines
    )
    if len(deadlines) > 1 or separate:
        return None, expired
    closing = deadlines.pop()
    return closing.isoformat().replace("+00:00", "Z"), expired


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


def _record_id(key):
    return hashlib.sha256(f"{SOURCE}|{key}".encode()).hexdigest()[:24]


def _recover_timestamps(rows, previous):
    current = {_record_id(row["key"]) for row in rows if row["kind"] == "programme-overview"}
    missing = (current & RECOVERABLE_IDS) - {item["id"] for item in previous}
    if not missing:
        return previous
    snapshot = data_source.read(SOURCE, RECOVERY_SNAPSHOT, "data.json", [])
    recovered = {
        item["id"]: {key: item[key] for key in ("id", "created_at", "first_seen_at")}
        for item in snapshot if item["id"] in missing and item.get("source") == SOURCE
        and item.get("kind") == "programme-overview"
    }
    if recovered.keys() != missing or any(not item["first_seen_at"] for item in recovered.values()):
        raise ValueError("The verified Croatia snapshot lacks original timestamps")
    print(f"Recovered prior timestamps for {len(recovered)} verified programme identities")
    return [*previous, *recovered.values()]


def _records(rows, previous, checked):
    if not isinstance(previous, list):
        raise ValueError("Previous source data is not a record list")
    existing = {item["id"]: item for item in previous}
    records = {}
    seen = set()
    excluded = 0
    now = datetime.fromisoformat(checked)
    for row in rows:
        keys = [row["key"], *row.get("alternate_keys", [])]
        identities = [_record_id(key) for key in keys]
        matches = {identity for identity in identities if identity in existing}
        if len(matches) > 1:
            raise ValueError("The resolved opportunity matches more than one previous identity")
        record_id = next(iter(matches), identities[0])
        if record_id in seen:
            continue
        seen.add(record_id)
        old = existing.get(record_id, {})
        deadline, expired = None, False
        if row["kind"] == "opportunity":
            deadline, expired = _deadline(row["body"], now)
        if expired and not deadline:
            deadline = old.get("deadline")
        if expired and (not deadline or not matches):
            excluded += 1
            continue
        if not row["title"].strip() or URL_TEXT.fullmatch(row["title"]) or not row["categories"]:
            raise ValueError("Current programme lacks a title or category")
        method = "publisher-archive" if row["published_at"] else "publisher-programme-page"
        record = {
            "id": record_id, "title": row["title"], "url": row["url"],
            "source": SOURCE, "source_url": WEBSITE, "published_at": row["published_at"],
            "summary": _summary(row), "summary_language": "en", "tags": [], "location": None,
            "deadline": deadline, "language": "en", "category": row["categories"][0],
            "categories": row["categories"], "kind": row["kind"], "host_countries": row["hosts"],
            "eligible_countries": [], "publisher_country": "HR",
            "status": "expired" if expired else "open" if deadline else "unknown",
            "classification": {
                "method": method, "status": "classified",
                "evidence": [ATTRIBUTION, row["url"]],
            },
        }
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
            previous = _recover_timestamps(outcome["rows"], previous)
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
    if success:
        outcome["data_revision"] = data_source.commit(SOURCE, baseline, files, date_zone=ZAGREB)
    else:
        outcome["data_revision"] = data_source.commit(SOURCE, baseline, files)
    outcome["stats"]["published" if success else "retained"] = files["metadata.json"]["record_count"]
