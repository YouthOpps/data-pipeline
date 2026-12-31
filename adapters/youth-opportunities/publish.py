"""Convert current publisher facts to the YouthOpps catalog and publish them."""

from collections import Counter
from datetime import date, datetime, timedelta, timezone
import re

from common import data_source
from get_data import API, POSTS, SOURCE, WEBSITE, closing, text

# Last publication before the archive transition temporarily omitted calls.
PROVENANCE_REVISION = "1921514f379e85f97c997886d15a3359da952348"

TAXONOMY = {
    "Scholarships": "scholarships", "Masters/Post Graduate": "scholarships",
    "PhD/Post Doctoral": "scholarships", "Undergraduate": "scholarships",
    "Internships": "internships", "Jobs": "jobs", "Voluntary": "volunteering",
    "Fellowships": "fellowships", "Workshops": "training",
    "Summer School/Winter School": "training", "Competitions": "competitions",
    "Awards": "competitions", "Grants": "grants",
}
TIMES = {"created_at",
    "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}


def utc_now():
    now = datetime.now(timezone.utc)
    return now.isoformat(timespec="milliseconds").replace("+00:00", "Z")


MONTHS = ("January February March April May June July August September October "
          "November December").split()
MONTH = "|".join(MONTHS)
ORDINAL = r"(?:st|nd|rd|th)?"
DATE = re.compile(
    rf"\b(?:(?P<day>\d{{1,2}}){ORDINAL}\s+(?P<month>{MONTH})"
    rf"|(?P<month_first>{MONTH})\s+(?P<day_second>\d{{1,2}}){ORDINAL})"
    r",?\s+(?P<year>\d{4})\b", re.I
)
CLOSING = re.compile(
    r"\b(?:application|submission|registration|enrolment|enrollment|nomination)"
    r"\s+(?:deadline|closing date|closes?|ends?)\s*(?:is|on|:|by|at|\s)*$"
    r"|\b(?:apply|register|submit (?:your )?applications?)"
    r"\s+(?:by|before|until)\s*$"
    r"|\bdeadline (?:of|for) applications?\s*(?:is|:)?\s*$"
    r"|\b(?:applications?|nominations?|submissions?)\b.{0,55}"
    r"\b(?:received|submitted) no later than\s*$",
    re.I,
)
CLOSED = re.compile(
    r"\b(?:applications?|submissions?|registration|nominations?) "
    r"(?:are|is|have|has) (?:now |already )?closed\b"
    r"|\bno longer accepting (?:applications|submissions|nominations)\b", re.I
)
INVITATION = re.compile(
    r"\b(?:apply|applicants?|applications?|eligible|eligibilit(?:y|ies)|"
    r"participate|participants?|register|registration|enrol(?:l|ment)?|"
    r"nominate|nominations?|submit|candidates?|admission|join|sign up)\b", re.I
)
EVENT_PERIOD = re.compile(
    rf"\bdate\s*:\s*(?:(?:{MONTH})\s+\d{{1,2}}|\d{{1,2}}(?:\s+(?:{MONTH}))?)"
    rf"\s*[-–—]\s*(?:(?:{MONTH})\s+\d{{1,2}}|\d{{1,2}}(?:\s+(?:{MONTH}))?)"
    r",?\s+(?P<year>\d{4})\b", re.I
)
EVENT_WINDOW = re.compile(
    r"\b(?:event|summit|competition|world cup|festival|conference|workshop|"
    r"symposium|tournament|camp|internship|forum|hackathon|programme)\b"
    r"[^.!?]{0,80}?"
    r"\b(?:will take place|will be held|takes place|is scheduled|will run)\b"
    r"[^.!?]{0,70}?\b(?P<year>\d{4})\b", re.I
)
END_WINDOW = re.compile(
    rf"\b(?:internships? (?:should|must) be completed by|"
    rf"internships?\s*\(\s*(?:{MONTH})\s*[-–—]|time frame throughout|"
    rf"(?:from|starting|beginning|running|between)\s+(?:in\s+)?(?:{MONTH})"
    rf"(?:\s+\d{{4}})?\s+(?:and\s+)?(?:through|to|until|and))"
    rf"\s*(?:(?:{MONTH})\s*[-–—]\s*)?(?:(?:{MONTH})\s+)?(?P<year>\d{{4}})\b",
    re.I
)


def _article_text(row):
    body = row["content"]["rendered"]
    pattern = r"<(script|style)\b[^>]*>.*?</\1>"
    return text(re.sub(pattern, " ", body, flags=re.I | re.S))


def _event_date(value):
    if not value:
        return None
    for pattern in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, pattern).date()
        except ValueError:
            continue
    return None


def _application_date(body):
    dates = set()
    for match in DATE.finditer(body):
        if not CLOSING.search(body[max(0, match.start() - 90):match.start()]):
            continue
        month = match["month"] or match["month_first"]
        day = int(match["day"] or match["day_second"])
        try:
            number = MONTHS.index(month.title()) + 1
            dates.add(date(int(match["year"]), number, day))
        except ValueError:
            continue
    if len(dates) == 1:
        return dates.pop()
    return None


def _deadline(row):
    closing_time = closing(row)
    if closing_time:
        value = closing_time.isoformat(timespec="milliseconds")
        return value.replace("+00:00", "Z")
    day = _application_date(_article_text(row))
    return day.isoformat() if day else None


CYCLE = re.compile(
    r"\b(?:deadlines? for signing up for the|fellowships will be awarded in|"
    r"internships? should be completed by \w+|"
    r"applications? (?:are|were) open for the|"
    r"call for applications to the|seeking nominations for its\s+[“\"]?|"
    r"projects? (?:will|must|should) be implemented during \w+[-–]\w+|"
    r"starting in either \w+|deadlines? (?:are|is) from \w+ to \w+|"
    r"\b(?:conference|summit|forum|workshop|symposium|"
    r"internship program(?:me)?|fellowship programme|competition|contest)"
    r"\s*\(?|"
    r"\b(?:applications?|admissions?|registration|enrolment|enrollment)"
    r"\s+(?:for|in|open in|open for|close in)\s+(?:the\s+)?|"
    r"successful candidates will be announced (?:mid[- ]?)?\w+|"
    r"commence the degree program in|courses for|"
    r"(?:apply (?:at )?)?any time before \d{1,2}(?:st|nd|rd|th)? \w+)"
    r"\s*(?P<year>\d{4})\b", re.I
)
APPLICATION_YEAR = "elapsed titled application cycle"
APPLICATION_DATE = (
    rf"(?:(?:{MONTH})(?:\s+\d{{1,2}}{ORDINAL})?,?\s+|"
    rf"\d{{1,2}}{ORDINAL}\s+(?:{MONTH}),?\s+|"
    r"(?:spring|summer|autumn|fall|winter)\s+)?"
)
APPLICATION_PERIOD = re.compile(
    r"\b(?:applications?|admissions?|registration|enrolment|enrollment|"
    r"intake|apply|application deadline|application window|"
    r"application period|deadline for applications?)"
    r"(?: (?:are|is|have been|has been))?(?: now)?"
    r"(?: (?:open|opens?|starts?|extended|reopened|accepted|due|close[sd]?))?"
    r"(?: (?:for|in|on|until|by|to|through|from))?(?: the )?[:\s]*"
    rf"{APPLICATION_DATE}(?P<year>\d{{4}})\b"
    r"(?:\s*(?:[-–—/&]|or|and|to)\s*(?P<end>\d{4}|\d{2})\b)?",
    re.I,
)
APPLICATION_OPEN = re.compile(
    r"\b(?P<year>\d{4}) applications? (?:are|is) (?:now )?open\b",
    re.I,
)
APPLICATION_EXTENSION = re.compile(
    r"\bapplications? for \d{4} (?:(?:have|has) been |(?:are|is) )?"
    r"extended (?:until|to) "
    rf"{APPLICATION_DATE}(?P<year>\d{{4}})\b",
    re.I,
)
TITLE_PERIOD = re.compile(
    r"\b(?:(?P<application>applications? for)|(?:for )?academic year|"
    r"(?:spring|summer|autumn|fall|winter)"
    r"(?: (?:volunteer )?(?:programme|program|internship|round|cohort))?)"
    r"\s+(?P<year>\d{4})\b",
    re.I,
)
CONTINUATION = re.compile(
    r"\b(?:rolling (?:admissions|applications|basis)|"
    r"applications? (?:are )?accepted year.round|"
    r"applications? (?:are|remain) open (?:throughout|all) the year|"
    r"applications? (?:are|is) open year.round|"
    r"no (?:application )?deadline|apply anytime|"
    r"continuous ongoing|any cohort throughout the year)\b", re.I
)
REOPENED = re.compile(
    r"\b(?:applications?|registration|submissions?) "
    r"(?:have|has|are|is) (?:now )?reopened\b",
    re.I,
)
RELATIVE_ROUND = re.compile(
    r"\b(?:new|next|upcoming) (?P<round>cohort|round|cycle|edition|intake)\b"
    r"(?:"
    rf"(?:\s+of\s+[^.!?;]{{1,60}}?)?"
    r"(?:\s+(?:will be held|takes place|will take place|starts?|"
    r"(?P<opens>opens?|will open|(?:are|is) (?:now )?open)))?"
    rf"\s+(?:(?:in|for|on)\s+)?(?:(?:{MONTH})\s+)?(?P<year>\d{{4}})\b)?",
    re.I,
)


def _past_windows(body, title, today, event_end, internship, evidence, named):
    """Keep ambiguous cycles when another window may still be current."""
    if not named and event_end and event_end >= today:
        evidence.append("current event end")
        return None
    windows = []
    for source in (title, body):
        if REOPENED.search(source):
            evidence.append("reopened applications")
            return None
        for match in RELATIVE_ROUND.finditer(source):
            opening = match["round"].lower() == "intake" and match["opens"]
            if not match["year"] or (named and not opening):
                # A direct invitation can follow a closed cycle.
                prefix = source[max(0, match.start() - 60):match.start()]
                invited = re.search(
                    r"\b(?:(?:apply|register|sign up|join)(?: now)?|"
                    r"applications? (?:are|is) (?:now )?open) "
                    r"(?:for|to|in) (?:the )?$", prefix, re.I
                )
                if not invited and re.search(r"\bapplications? for (?:the )?$",
                                             prefix, re.I):
                    invited = match["opens"] or re.match(
                        r" (?:are|is) (?:now )?open\b", source[match.end():], re.I
                    )
                if not invited:
                    continue
                if not match["year"]:
                    evidence.append("renewed intake")
                    return None
            windows.append((int(match["year"]), "elapsed application cycle"))
        if named:
            for pattern in (APPLICATION_OPEN, APPLICATION_EXTENSION):
                for match in pattern.finditer(source):
                    windows.append((int(match["year"]), "elapsed application cycle"))
            for match in APPLICATION_PERIOD.finditer(source):
                year = int(match["year"])
                end = match["end"]
                if end:
                    year = (int(end) if len(end) == 4
                            else year + (int(end) - year) % 100)
                windows.append((year, "elapsed application cycle"))
    if named:
        latest = max((year for year, _ in windows), default=0)
        if latest >= today.year:
            evidence.append("later application cycle" if latest > today.year
                            else "current application cycle")
            return None
        return APPLICATION_YEAR
    periods = list(TITLE_PERIOD.finditer(title))
    if internship or re.search(
            r"\b(?:internships?|intern|placement|call|programme|program)\b",
            title, re.I):
        periods.extend(re.finditer(rf"\b(?:{MONTH})\s+(?P<year>\d{{4}})\b",
                                   title, re.I))
    if periods:
        # A range or alternative can extend the named period into a later year.
        years = re.findall(r"\b\d{4}\b", title)
        if any(int(year) >= today.year for year in years):
            evidence.append("current or later title year")
            return None
        for match in periods:
            year = int(match["year"])
            short_end = re.match(r"\s*[-–—/]\s*(\d{2})\b", title[match.end():])
            if short_end:
                year += (int(short_end[1]) - year) % 100
            elif re.search(r"\bwinter\b", match[0], re.I):
                # Winter can run into the following calendar year.
                year += 1
                if year >= today.year:
                    continue
            windows.append((year, "elapsed title period"))
    for pattern in (EVENT_PERIOD, EVENT_WINDOW):
        for match in pattern.finditer(body):
            windows.append((int(match["year"]), "elapsed event"))
    if re.search(r"\bworld cup\b", title, re.I):
        pattern = r"\bworld cup\b.{0,35}\b(\d{4})\W+will take place\b"
        for match in re.finditer(pattern, body, re.I):
            windows.append((int(match[1]), "elapsed event"))
    if internship:
        for match in END_WINDOW.finditer(body):
            windows.append((int(match["year"]), "elapsed internship"))
    for match in CYCLE.finditer(body):
        windows.append((int(match["year"]), "elapsed application cycle"))
    if any(year >= today.year for year, _ in windows):
        evidence.append("current or later dated window")
        return None
    if not windows and not event_end:
        return None
    # Generic availability cannot extend a completed event or placement.
    reasons = {reason for _, reason in windows}
    bounded = (event_end is not None or "elapsed event" in reasons
               or (internship and "elapsed title period" in reasons)
               or "elapsed internship" in reasons)
    if not bounded and (CONTINUATION.search(body) or CONTINUATION.search(title)):
        return None
    if re.search(r"\b(?:membership|join the .{1,60} association)\b",
                 title, re.I):
        return None
    # A later intake may use a different wording from the past cycle.
    years = re.finditer(r"\b(?:19|20)\d\d\b", body)
    for match in years:
        if int(match.group()) < today.year:
            continue
        nearby = body[max(0, match.start() - 40):match.end() + 40]
        if re.search(
                r"\b(?:intake|cycle|cohort|edition|session|registration|"
                r"applications?|deadline|enrolment|enrollment|event|"
                r"conference|summit|fellowship|internship|programme|"
                r"program|apply|round|academic year|semester|placement|"
                r"intern|mentors?|call|spring|summer|autumn|fall|winter|"
                r"extended until|rescheduled)\b",
                nearby, re.I):
            evidence.append("current or later year in article context")
            return None
    if event_end:
        return "elapsed event"
    return windows[0][1]


def exclusion(row, title, now, today, deadline, evidence, named):
    """Check invitation periods separately from application deadlines."""
    body = _article_text(row)
    closed = list(CLOSED.finditer(body))
    if closed:
        later = body[closed[-1].end():]
        current_round = any(
            int(match["year"]) >= today.year
            for pattern in (APPLICATION_OPEN, APPLICATION_EXTENSION)
            for match in pattern.finditer(later)
        )
        if not (REOPENED.search(later) or current_round):
            return "explicitly closed"
    if deadline and _end(deadline) <= now:
        return "elapsed application deadline"
    if (not INVITATION.search(body) and not row.get("apply-link")
            and not re.search(
                r"\b(?:seeks to enlist|seeks to recruit|is hiring|"
                r"is seeking candidates)\b", body, re.I)):
        return "no invitation"
    if not deadline:
        end = _event_date(row.get("end_date"))
        internship = ("Internships" in row["category_names"] or bool(
            re.search(r"\b(?:internships?|intern)\b", title, re.I)
        ))
        return _past_windows(body, title, today, end, internship, evidence, named)
    evidence.append("current application deadline")
    return None


def _summary(row, category, location, deadline):
    body = _article_text(row)
    facts = []
    if location:
        facts.append(f"Location: {location}.")
    if deadline:
        facts.append(f"Applications close {deadline[:10]}.")
    if re.search(r"\b(?:online|virtual) "
                 r"(?:course|workshop|conference|class|training)\b",
                 text(row["title"]["rendered"]), re.I):
        facts.append("The programme is offered online.")
    if not deadline and re.search(
            r"\b(?:no deadline|no application deadline)\b", body, re.I):
        facts.append("The publisher specifies no application deadline.")
    regions = re.search(r"\bEligible Regions\s*:?\s*(.{1,120}?)"
                        r"(?=Application Process|Further Queries|$)",
                        body, re.I)
    if regions:
        facts.append(f"Eligible regions: {regions.group(1).strip(' .')}.")
    if not facts:
        facts.append(f"Youth Opportunities lists this call under {category}.")
    encoded = " ".join(facts).encode("utf-16-le")
    return encoded[:1200].decode("utf-16-le", "ignore")


def _end(value):
    """Compare publisher periods at their actual closing instants."""
    end = datetime.fromisoformat(value)
    if end.tzinfo is None:
        end = end.replace(tzinfo=data_source.LATEST_DAY) + timedelta(days=1)
    return end


def _records(outcome, previous, checked, gaps):
    rows = outcome["rows"]
    existing = {item["id"].replace(SOURCE + ":", SOURCE + "-", 1): item
                for item in previous}
    records = []
    excluded = Counter()
    now = datetime.fromisoformat(checked)
    today = now.astimezone(data_source.LATEST_DAY).date()
    for native_id in outcome["removed"]:
        key = f"{SOURCE}-{native_id}"
        if key in existing:
            records.append({"id": key, "status": "closed"})
    for native_id in outcome["elapsed"]:
        key = SOURCE + "-" + native_id
        old = existing.get(key)
        if not old:
            continue
        prior = old.get("deadline")
        if prior and _end(prior) > now:
            gaps.append(f"Earlier archive deadline for {key}")
            continue
        records.append({"id": key, "status": "expired"})
    for row in rows:
        key = SOURCE + "-" + str(row["id"])
        try:
            record = _record(row, existing.get(key, {}), checked, now, today,
                             excluded)
            if record:
                records.append(record)
        except Exception as error:
            gaps.append(f"{key}: {type(error).__name__}")
    if outcome["state"] != "success" or gaps:
        verified = []
        for record in records:
            if record["status"] == "closed":
                verified.append(record)
                continue
            key = record["id"]
            prior = existing.get(key, {}).get("deadline")
            deadline = record.get("deadline")
            if prior and _end(prior) > now and (
                    not deadline or _end(deadline) < _end(prior)):
                gaps.append(f"Unconfirmed earlier period for {key}")
                continue
            verified.append(record)
        records = verified
    print(f"Checked {len(rows)} candidates, exclusions: {dict(excluded)}")
    return sorted(records, key=lambda item: item["id"])


def _record(row, old, checked, now, today, excluded):
    native_id = str(row["id"])
    record_id = SOURCE + "-" + native_id
    title = text(row["title"]["rendered"])
    deadline = _deadline(row)
    evidence = []
    named = any(match["application"] and int(match["year"]) < today.year
                for match in TITLE_PERIOD.finditer(title))
    reason = exclusion(row, title, now, today, deadline, evidence, named)
    if reason:
        excluded[reason] += 1
        if not old or reason == "no invitation":
            return None
        if reason == "explicitly closed":
            return {"id": record_id, "status": "closed", "deadline": deadline}
        if reason == "elapsed application deadline":
            return {"id": record_id, "status": "expired", "deadline": deadline}
        if old.get("deadline") and _end(old["deadline"]) > now:
            raise ValueError("Conflicting application period")
        return {"id": record_id, "status": "closed"}
    status = "open" if deadline else "unknown"
    tags = row["category_names"]
    mapped = (TAXONOMY[tag] for tag in tags if tag in TAXONOMY)
    categories = list(dict.fromkeys(mapped))
    if not categories:
        categories = ["other"]
    location = text(row.get("location") or row.get("region")) or None
    published = datetime.fromisoformat(row["date_gmt"])
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    published = published.astimezone(timezone.utc)
    record = {
        "id": record_id, "title": title,
        "url": row["link"],
        "source": SOURCE, "source_url": POSTS, "publisher_country": "BD",
        "language": "en", "kind": "opportunity",
        "published_at": published.isoformat().replace("+00:00", "Z"),
        "summary": _summary(row, tags[0] if tags else "opportunities",
                            location, deadline),
        "tags": tags, "category": categories[0], "categories": categories,
        "host_countries": [], "eligible_countries": [],
        "location": location,
        "deadline": deadline, "status": status,
        "classification": {
            "method": "publisher-wordpress-archive-and-article",
            "status": "classified",
            "evidence": [POSTS, API + "posts/" + native_id],
        },
    }
    previous_content = {k: v for k, v in old.items() if k not in TIMES}
    same = record == previous_content
    record.update(created_at=old.get("created_at", checked),
                  first_seen_at=old.get("first_seen_at", checked),
                  updated_at=(old.get("updated_at", checked)
                              if same else checked),
                  last_checked_at=checked, last_seen_at=checked)
    return record


def publish(outcome):
    baseline = outcome["baseline"] or data_source.snapshot(SOURCE)
    old = outcome["previous"]
    if not old and baseline["files"]:
        old = data_source.read(SOURCE, baseline, "metadata.json", {})
    checked = utc_now()
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    gaps = []
    records = _records(outcome, previous, checked, gaps)
    if gaps:
        detail = f"{len(gaps)} formatting gaps: {gaps[0]}"
        if outcome["state"] == "success":
            outcome.update(state="partial", stage="format", error=detail)
        else:
            outcome["error"] = f"{outcome['error']}; {detail}"[:250]
    success = outcome["state"] == "success"
    if outcome["state"] == "partial" and not records:
        outcome["state"] = "failed"
    count = len(records)
    files = {"data.json": records}
    metadata = {
        "display_name": "Youth Opportunities",
        "attribution": "Youth Opportunities",
        "source": SOURCE, "source_url": POSTS, "website_url": WEBSITE,
        "language": "en",
        "publisher_country": "BD", "publisher_type": "aggregator",
        "inventory_scope": "complete-publisher-wordpress-opportunities",
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "record_count": count,
        "message": (f"Refresh retained {count} records" if success
                    else "Incomplete refresh: " + outcome["error"]),
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
        metadata["source_url"] = old.get("source_url", POSTS)
        metadata["inventory_scope"] = old.get(
            "inventory_scope", metadata["inventory_scope"]
        )
    if not outcome["timing"]:
        for key in ("retry_at", "strikes", "rate_limit_strikes",
                    "physical_gap", "inventory_gap", "inventory_at",
                    "quota_interval",
                    "quota_until"):
            if key in old:
                metadata[key] = old[key]
    metadata.update(outcome["timing"])
    if metadata.get("strikes"):
        metadata["rate_limit_strikes"] = metadata["strikes"]
    files["metadata.json"] = metadata
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY,
        history_revision=PROVENANCE_REVISION if records else None,
        partial=not success,
    )
    if revision:
        count = files["metadata.json"]["record_count"]
        outcome["record_count"] = count
        print(f"Published {count} records at data-source revision {revision}")
