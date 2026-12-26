"""Read both public AMD career inventories and identify current US vacancies."""

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

SOURCE = "amd"
WEBSITE = "https://careers.amd.com"
ENTRY = WEBSITE + "/students/"
INVENTORIES = {
    "student": "categories=Student%20%2F%20Intern%20%2F%20Temp",
    "graduate": "tags1=Yes",
}
ATS_HOSTS = {
    "careers-amd.icims.com", "globalcampus-amd.icims.com",
    "global-external-amd.icims.com", "canadacareers-amd.icims.com",
}
DEADLINE_FIELDS = (
    "application_deadline", "closing_date", "validThrough", "valid_through",
)
MONTH = (
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
)
DEADLINE = re.compile(
    r"\b(?:(?:application|submission) (?:deadline|closing date)(?: is|:)?|"
    r"applications? (?:will )?(?:close(?:s)?(?: on)?|due(?: on)?|"
    r"(?:are )?accepted (?:until|through))|"
    r"(?:this|the) (?:job )?posting (?:will close|closes) (?:on|at)|"
    r"(?:please )?apply (?:on or before|by|no later than))\s*[:–-]?\s*"
    rf"(\d{{4}}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d))?|"
    rf"{MONTH}\.?\s+\d{{1,2}}(?:st|nd|rd|th)?[,]?\s+\d{{4}})\b"
    r"(?:[,]?\s*(?:at\s+)?(\d{1,2})(?::(\d\d)|\s*(?=[ap]\.?m))"
    r"\s*(a\.?m\.?|p\.?m\.?)?"
    r"(?:\s+(ET|EST|EDT|CT|CST|CDT|MT|MST|MDT|PT|PST|PDT|UTC|"
    r"(?:Eastern|Central|Mountain|Pacific) Time)\b)?)?", re.I,
)
PUBLISHER_DAY = ZoneInfo("America/Los_Angeles")
CLOSING_ZONES = {
    "ET": "America/New_York", "CT": "America/Chicago", "MT": "America/Denver",
    "PT": "America/Los_Angeles", "UTC": "UTC",
    "EASTERN TIME": "America/New_York", "CENTRAL TIME": "America/Chicago",
    "MOUNTAIN TIME": "America/Denver", "PACIFIC TIME": "America/Los_Angeles",
}
FIXED_OFFSETS = {"EST": -5, "EDT": -4, "CST": -6, "CDT": -5,
                 "MST": -7, "MDT": -6, "PST": -8, "PDT": -7}
CLOSED = re.compile(
    r"\b(?:this (?:job|position|vacancy|opening|requisition) "
    r"(?:is no longer (?:available|open)|has (?:been filled|closed))|"
    r"(?:we are |AMD is )?no longer accepting applications|"
    r"the application (?:window|period) (?:has closed|is now closed))\b", re.I,
)
TALENT_POOL = re.compile(
    r"\b(?:not (?:a|an) (?:current|open|active|actual|specific) "
    r"(?:job|position|vacancy|opening)|"
    r"(?:submit|register) (?:your )?interest for future opportunities|"
    r"future opportunities only)\b", re.I,
)
PLACEMENT = re.compile(
    r"\b(?:intern(?:ship)?s?|co[- ]?op(?:erative education)?|student worker)\b",
    re.I,
)
STUDENT_AUDIENCE = re.compile(
    r"\b(?:(?:currently |must be )(?:enrolled|pursuing)|"
    r"current (?:college |university )?students?|"
    r"(?:this|the) (?:internship|co[- ]?op))\b", re.I,
)
GRADUATE_AUDIENCE = re.compile(
    r"\b(?:new (?:college )?grad(?:uate)?s?|recent (?:college )?graduates?|"
    r"entry[- ]level|no (?:prior |previous |work )?experience "
    r"(?:required|necessary))\b", re.I,
)
SENIOR_TITLE = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|fellow|director|architect)\b", re.I,
)
EXPERIENCE = re.compile(
    r"\b(?P<required>minimum(?: of)? |at least |requires? )?"
    r"(?P<years>\d{1,2})(?:\s*\+|\s*(?:–|-|to)\s*\d{1,2})?\s+years?['’]?\s+"
    r"(?:of\s+)?[^.;:\n]{0,80}?\bexperience\b", re.I,
)
DEGREE_ALTERNATIVE = re.compile(
    r"\bor (?:an? )?(?:Ph\.?D\.?|doctorate|master['’]?s degree)(?: in [^.;]+)?"
    r"(?:[.;]|$)", re.I,
)
REQUIRED_SECTION = re.compile(
    r"(?:minimum|basic|required|essential) "
    r"(?:qualifications|requirements|experience)\s*:?", re.I,
)
PREFERRED = re.compile(
    r"\b(?:preferred|desired|a plus|nice to have|ideally|bonus|advantage)\b", re.I,
)


class _JobText(HTMLParser):
    """Keep job requirement lines distinct from optional qualifications."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "div", "h2", "h3", "h4", "li", "p"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.handle_starttag(tag, [])

    def handle_data(self, data):
        self.parts.append(data)


def _text(value):
    if not isinstance(value, str):
        return ""
    parser = _JobText()
    parser.feed(unescape(value))
    parser.close()
    return "\n".join(
        " ".join(line.split()) for line in "".join(parser.parts).splitlines()
        if line.strip()
    )


def inventory_url(kind, page):
    return f"{WEBSITE}/api/jobs?page={page}&{INVENTORIES[kind]}&internal=false"


def _identity(job):
    identifier = job.get("req_id")
    if type(identifier) is int:
        identifier = str(identifier)
    metadata = job.get("meta_data")
    url = metadata.get("canonical_url") if isinstance(metadata, dict) else None
    if not isinstance(identifier, str) or not re.fullmatch(
            r"[1-9][0-9]*", identifier):
        raise ValueError("Invalid AMD requisition identifier")
    if job.get("slug") != identifier or job.get("client_code") != SOURCE:
        raise ValueError(f"Conflicting AMD publisher identity for {identifier}")
    parts = urlsplit(url) if isinstance(url, str) else None
    if (not parts or parts.scheme != "https" or
            parts.netloc != "careers.amd.com" or
            parts.path != f"/jobs/{identifier}" or
            parts.query not in ("", "lang=en-us") or parts.fragment):
        raise ValueError(f"No matching public AMD job URL for {identifier}")
    return identifier, url


def _classified(job, kind):
    if kind == "graduate":
        tags = job.get("tags1")
        return isinstance(tags, list) and "Yes" in tags
    categories = job.get("categories")
    return isinstance(categories, list) and any(
        isinstance(category, dict)
        and category.get("name") == "Student / Intern / Temp"
        for category in categories
    )


def _inventory(client, stats):
    jobs = {}
    for kind in INVENTORIES:
        first_total, first_limit, page = None, None, 1
        seen = set()
        while first_total is None or len(seen) < first_total:
            body, _ = client.get(inventory_url(kind, page), inventory=True)
            document = json.loads(body)
            if not isinstance(document, dict):
                raise ValueError(f"AMD {kind} inventory returned no JSON object")
            filters = document.get("filter")
            limit = (
                filters.get("displayLimit") if isinstance(filters, dict) else None
            )
            total, rows = document.get("totalCount"), document.get("jobs")
            if (type(total) is not int or total < 0 or
                    document.get("count") != total or type(limit) is not int or
                    limit <= 0 or not isinstance(rows, list)):
                raise ValueError(f"Invalid AMD {kind} pagination on page {page}")
            if first_total is None:
                first_total, first_limit = total, limit
                stats["totals"][kind] = total
            if ((total, limit) != (first_total, first_limit) or
                    len(rows) != min(limit, total - len(seen))):
                raise ValueError(f"Incomplete or changed AMD {kind} page {page}")
            stats["pages"][kind] += 1
            stats["rows"] += len(rows)
            for row in rows:
                job = row.get("data") if isinstance(row, dict) else None
                if not isinstance(job, dict) or not _classified(job, kind):
                    raise ValueError(f"Record outside the AMD {kind} filter")
                identifier, url = _identity(job)
                if identifier in seen:
                    raise ValueError(f"AMD {kind} repeated requisition {identifier}")
                seen.add(identifier)
                jobs.setdefault(identifier, {})[kind] = (job, url)
            page += 1
    return jobs


def _public(job, identifier):
    meta = job["meta_data"].get("icims")
    listed = (job.get("searchable"), job.get("applyable"),
              meta.get("jps_is_public") if isinstance(meta, dict) else None)
    status = job.get("status")
    if any(value is False for value in listed) or job.get("internal") is True or (
            isinstance(status, str) and status.lower() in {
                "closed", "expired", "filled", "withdrawn", "cancelled", "canceled",
            }):
        return False
    if (not all(value is True for value in listed) or
            job.get("internal") is not False or
            str(job.get("language")).lower() != "en-us"):
        raise ValueError(f"No AMD public application status for {identifier}")
    url = job.get("apply_url")
    action = urlsplit(url) if isinstance(url, str) else None
    if (not action or action.scheme != "https" or
            action.netloc not in ATS_HOSTS or
            action.path != f"/jobs/{identifier}/login"):
        raise ValueError(f"No matching AMD application for {identifier}")
    return True


def _us_locations(job, identifier):
    locations = [job]
    if job.get("multipleLocations") is True:
        additional = job.get("additionalLocations") or job.get("locations")
        if additional:
            if not isinstance(additional, list) or not all(
                    isinstance(item, dict) for item in additional):
                raise ValueError(f"Invalid AMD locations for {identifier}")
            locations.extend(additional)
        elif job.get("country_code") != "US":
            raise ValueError(f"Unknown additional AMD locations for {identifier}")
    united_states = set()
    for location in locations:
        code, country = location.get("country_code"), location.get("country")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}", code):
            raise ValueError(f"Invalid AMD country code for {identifier}")
        if not isinstance(country, str) or not country.strip() or (
                (code == "US") != (country.strip() == "United States")):
            raise ValueError(f"Conflicting AMD country facts for {identifier}")
        if code == "US":
            places = [location.get("city"), location.get("state")]
            if any(value is not None and not isinstance(value, str)
                   for value in places):
                raise ValueError(f"Invalid AMD US location for {identifier}")
            locality = [place.strip() for place in places if place and place.strip()]
            united_states.add(", ".join(locality + ["United States"]))
    return sorted(united_states)


def _experienced_only(title, description, qualifications):
    eligibility = "\n".join((description, qualifications))
    if GRADUATE_AUDIENCE.search(title) or GRADUATE_AUDIENCE.search(eligibility):
        return False
    minimums, section = [], ""
    senior = SENIOR_TITLE.search(title)
    for line in eligibility.splitlines():
        if REQUIRED_SECTION.fullmatch(line):
            section = "required"
        elif PREFERRED.search(line) and line.endswith(":"):
            section = "preferred"
        elif line.endswith(":"):
            section = ""
        if section == "preferred" or PREFERRED.search(line):
            continue
        for match in EXPERIENCE.finditer(line):
            prefix = line[:match.start()]
            if re.search(r"\b(?:up to|less than|under|no more than)\s*$",
                         prefix, re.I):
                continue
            alternative = DEGREE_ALTERNATIVE.search(line, match.end())
            if alternative and not EXPERIENCE.search(alternative[0]):
                return False
            if (match["required"] or section == "required" or
                    (senior and re.fullmatch(r"[–• -]*", prefix))):
                minimums.append(int(match["years"]))
    # Look at the least demanding documented route, including degree alternatives.
    return bool(minimums) and min(minimums) >= 5


def _parse_date(value, identifier):
    if not isinstance(value, str):
        raise ValueError(f"AMD requisition {identifier} has an invalid date")
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return date.fromisoformat(value)
    if "T" in value:
        parsed = datetime.fromisoformat(value)
        if parsed.utcoffset() is not None:
            return parsed.astimezone(timezone.utc)
    cleaned = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    cleaned = cleaned.replace(".", "").replace(",", "")
    try:
        normalized = cleaned[:3] + cleaned[cleaned.index(" "):]
        return datetime.strptime(normalized, "%b %d %Y").date()
    except (ValueError, IndexError):
        raise ValueError(f"Unrecognized AMD date for {identifier}") from None


def _deadline(job, description, identifier):
    native = {_parse_date(job[field], identifier) for field in DEADLINE_FIELDS
              if job.get(field) not in (None, "")}
    if len(native) > 1:
        raise ValueError(f"Conflicting AMD closing dates for {identifier}")
    if native:
        return native.pop()
    closing = set()
    for value, hour, minute, meridiem, label in DEADLINE.findall(description):
        parsed = _parse_date(value, identifier)
        if hour and not isinstance(parsed, datetime):
            label = label.upper()
            zone = PUBLISHER_DAY
            if label in FIXED_OFFSETS:
                zone = timezone(timedelta(hours=FIXED_OFFSETS[label]))
            elif label:
                zone = ZoneInfo(CLOSING_ZONES[label])
            hour = int(hour)
            if meridiem:
                if not 1 <= hour <= 12:
                    raise ValueError(f"Invalid AMD closing hour for {identifier}")
                hour = hour % 12 + (12 if meridiem.lower().startswith("p") else 0)
            clock = time(hour, int(minute or 0))
            parsed = datetime.combine(parsed, clock, zone).astimezone(timezone.utc)
        closing.add(parsed)
    if len(closing) > 1:
        raise ValueError(f"Multiple AMD application deadlines for {identifier}")
    return closing.pop() if closing else None


def _record(job, url, kinds, identifier):
    if not _public(job, identifier):
        return None, "closed_or_not_public"
    locations = _us_locations(job, identifier)
    if not locations:
        return None, "outside_us"
    title = job.get("title")
    description = _text(job.get("description"))
    if not isinstance(title, str) or not title.strip() or not description:
        raise ValueError(f"Missing AMD US job facts for {identifier}")
    title = " ".join(title.split())
    if CLOSED.search(description):
        return None, "closed_or_not_public"
    pool_title = re.search(
        r"\b(?:talent pool|talent community|expression of interest)\b",
        title, re.I,
    )
    if pool_title or TALENT_POOL.search(title) or TALENT_POOL.search(description):
        return None, "talent_pool"
    employment = _text(job.get("employment_type"))
    qualifications = _text(job.get("qualifications"))
    student = "student" in kinds and (
        PLACEMENT.search(title)
        or (employment != "Student / Intern / Temp"
            and PLACEMENT.search(employment))
        or STUDENT_AUDIENCE.search(description)
        or STUDENT_AUDIENCE.search(qualifications)
    )
    if not student and "graduate" not in kinds:
        return None, "temporary_without_student_scope"
    if _experienced_only(title, description, qualifications):
        return None, "experienced_only"
    deadline = _deadline(job, description, identifier)
    posted = job.get("posted_date")
    published = _parse_date(posted, identifier) if posted else None
    inventory = "student and internship" if student else "new-graduate"
    summary = f"AMD lists this US role in its {inventory} inventory."
    if employment:
        summary += f" Employment type listed by AMD: {employment}."
    summary += " Check AMD for application requirements and work authorization."
    if len(summary.encode("utf-16-le")) > 1200:
        raise ValueError(f"Invalid AMD employment label for {identifier}")
    return {
        "id": "amd-" + identifier, "url": url, "title": title, "category": (
            "internships" if student else "jobs"
        ), "location": " / ".join(locations), "summary": summary,
        "deadline": _iso_date(deadline), "published_at": _iso_date(published),
    }, None


def _iso_date(value):
    return value.isoformat().replace("+00:00", "Z") if value else None


def get_data(client, stats):
    """Traverse every native page and deduplicate by AMD requisition number."""
    jobs = _inventory(client, stats)
    stats["unique_requisitions"] = len(jobs)
    exclusions = Counter()
    records = []
    for identifier, entries in jobs.items():
        assessed = [_record(job, url, entries, identifier)
                    for job, url in entries.values()]
        if any(result != assessed[0] for result in assessed[1:]):
            raise ValueError(f"Conflicting AMD inventory results for {identifier}")
        record, reason = assessed[0]
        if reason:
            exclusions[reason] += 1
        else:
            records.append(record)
    stats["excluded"] = dict(exclusions)
    return records
