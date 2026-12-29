"""Read both public AMD career inventories and identify current US vacancies."""

from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from common.robots import Blocked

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
GRADUATE = r"(?:new|recent) (?:college |university )?grad(?:uate)?s?"
GRADUATE_TITLE = re.compile(rf"\b(?:{GRADUATE}|entry[- ]level)\b", re.I)
GRADUATE_AUDIENCE = re.compile(
    rf"\b(?:{GRADUATE} (?:are|may be) (?:encouraged|eligible|welcome) "
    r"(?:to apply|for this (?:role|position))|"
    rf"(?:seeking|looking for) (?:an? )?{GRADUATE}|"
    r"entry[- ]level (?:position|role|opportunity)|"
    rf"(?:this|the) (?:role|position|opportunity) (?:is )?"
    rf"(?:(?:designed|intended|open|available) )?for {GRADUATE}|"
    r"no (?:prior |previous |work )?experience (?:required|necessary))\b", re.I,
)
SENIOR_TITLE = re.compile(
    r"\b(?:senior|sr\.?|staff|principal|fellow|director|architect)\b", re.I,
)
EXPERIENCE = re.compile(
    r"\b(?P<required>minimum(?: of)? |at least |requires? |must have )?"
    r"(?P<years>\d{1,2})(?:\s*\+|\s*(?:–|-|to|or)\s*\d{1,2})?"
    r"(?:\s+or more)?\s+years?['’]?\s+"
    r"(?:of\s+)?[^.;:\n]{0,80}?\bexperience\b", re.I,
)
DEGREE = r"(?:Ph\.?D\.?|doctoral|doctorate|master['’]?s|bachelor['’]?s)"
DEGREE_CREDENTIAL = re.compile(rf"\b{DEGREE}\b", re.I)
ALTERNATIVE = re.compile(
    rf"\s+(?:or|and/or)\s+(?=(?:an? )?{DEGREE}\b|\d{{1,2}}\+?\s+years?\b)",
    re.I,
)
DEGREE_ONLY = re.compile(
    rf"(?:an? )?{DEGREE}(?: degree)?(?: in [^.;]+)?[.;]?", re.I,
)
REQUIRED_SECTION = re.compile(
    r"^(?:(?:minimum|basic|required|essential) "
    r"(?:qualifications|requirements|experience)|academic credentials|"
    r"qualifications|requirements)(?:\s*:\s*|$)", re.I,
)
PREFERRED = re.compile(
    r"\b(?:preferred|desired|a plus|nice to have|ideally|bonus|advantage)\b", re.I,
)
REQUIRED_AFTER = re.compile(r"^\W*(?:(?:is|are) )?(?:required|mandatory)\b", re.I)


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


def _page(client, kind, page):
    body, _ = client.get(inventory_url(kind, page), inventory=True)
    document = json.loads(body)
    if not isinstance(document, dict):
        raise ValueError("Expected an AMD JSON object")
    filters = document.get("filter")
    limit = filters.get("displayLimit") if isinstance(filters, dict) else None
    total, rows = document.get("totalCount"), document.get("jobs")
    if (type(total) is not int or total < 0 or document.get("count") != total
            or type(limit) is not int or limit <= 0):
        raise ValueError("Invalid AMD pagination")
    return total, limit, rows


def _jobs(rows, kind, page, total, limit):
    if not isinstance(rows, list) or len(rows) != min(
            limit, max(0, total - (page - 1) * limit)):
        raise ValueError("Incomplete AMD page")
    jobs = {}
    for row in rows:
        job = row.get("data") if isinstance(row, dict) else None
        if not isinstance(job, dict) or not _classified(job, kind):
            raise ValueError("Record outside the AMD filter")
        identifier, url = _identity(job)
        if identifier in jobs and jobs[identifier] != (job, url):
            raise ValueError(f"Conflicting AMD requisition {identifier}")
        jobs[identifier] = (job, url)
    return jobs


def _scan(client, kind, stats):
    """Finish known pages before retrying isolated gaps once."""
    jobs = {}
    reads = {"kind": kind, "pages": 0, "rows": 0}
    seen_pages = set()
    expected = None
    pending = iter([1])
    gaps = {}
    retry = False
    changed = False
    while True:
        current = next(pending, None)
        if current is None:
            if retry or not gaps or changed:
                break
            retry = True
            pending = iter([page for page, reason in gaps.items()
                            if not reason.startswith("robots.txt disallows ")])
            continue
        try:
            total, limit, rows = _page(client, kind, current)
        except Blocked as error:
            if not str(error).startswith("robots.txt disallows "):
                raise
            gaps[current] = str(error)
            continue
        except (RuntimeError, ValueError) as error:
            if isinstance(error, RuntimeError) and not (
                    str(error).startswith(("HTTP 404 ", "HTTP 408 ", "HTTP 410 ",
                                           "HTTP 500 ", "HTTP 502 ", "HTTP 503 ",
                                           "HTTP 504 "))
                    or str(error).endswith(("failed with TimeoutError",
                                            "failed with ConnectionResetError",
                                            "failed with ConnectionRefusedError",
                                            "failed with RemoteDisconnected",
                                            "failed with IncompleteRead"))):
                raise
            gaps[current] = str(error)
            print(f"AMD {kind} page {current}: {gaps[current]}", flush=True)
            continue
        if expected is None:
            expected = total, limit
            # Later pages get their own retry even if page one needed a retry.
            retry = False
            last_page = (total + limit - 1) // limit
            pending = iter(range(2, last_page + 1))
        elif expected != (total, limit):
            print(f"AMD {kind} pagination changed on page {current}", flush=True)
            changed = True
            continue
        try:
            batch = _jobs(rows, kind, current, total, limit)
        except ValueError as error:
            gaps[current] = str(error)
            print(f"AMD {kind} page {current}: {error}", flush=True)
            continue
        gaps.pop(current, None)
        reads["pages"] += 1
        reads["rows"] += len(rows)
        page_ids = frozenset(batch)
        if page_ids in seen_pages or any(
                jobs[key] != batch[key] for key in jobs.keys() & batch.keys()):
            print(f"AMD {kind} inventory changed on page {current}", flush=True)
            changed = True
        seen_pages.add(page_ids)
        jobs.update(batch)
    if changed and not any(reason.startswith("robots.txt disallows ")
                           for reason in gaps.values()):
        stats.setdefault("discarded_scans", []).append(reads)
        return None, {}
    if gaps:
        stats.setdefault("incomplete_scans", []).append(reads)
    else:
        stats["pages"][kind] = reads["pages"]
        stats["rows"] += reads["rows"]
        stats["totals"][kind] = expected[0]
    return jobs, gaps


def _inventory(client, stats):
    jobs = {}
    missing = []
    prohibited = []
    for kind in INVENTORIES:
        batch, gaps = _scan(client, kind, stats)
        if batch is None:
            batch, gaps = _scan(client, kind, stats)
        if batch is None:
            missing.append(f"AMD {kind} inventory changed twice")
            continue
        for page, reason in gaps.items():
            message = f"AMD {kind} page {page}: {reason}"
            if reason.startswith("robots.txt disallows "):
                prohibited.append(message)
            else:
                missing.append(message)
        for identifier, entry in batch.items():
            jobs.setdefault(identifier, {})[kind] = entry
    if prohibited:
        raise Blocked("; ".join(prohibited + missing))
    if missing:
        raise ValueError("; ".join(missing))
    return jobs


def _public(job, identifier):
    meta = job["meta_data"].get("icims")
    listed = (job.get("searchable"), job.get("applyable"),
              meta.get("jps_is_public") if isinstance(meta, dict) else None)
    if any(value is False for value in listed) or job.get("internal") is True:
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


def _requirement_years(line, required, senior):
    """Use the highest standalone requirement and only split explicit routes."""
    first = EXPERIENCE.search(line)
    if not first:
        return None
    if not (required or first["required"] or
            REQUIRED_AFTER.match(line[first.end():]) or
            (senior and re.fullmatch(r"[–• -]*", line[:first.start()]))):
        return None
    # Split after a complete experience condition to retain numeric ranges such
    # as "one or two years" within the same route.
    routes = []
    start = 0
    for alternative in ALTERNATIVE.finditer(line, first.end()):
        routes.append(line[start:alternative.start()])
        start = alternative.end()
    routes.append(line[start:])
    minimums = []
    for route in routes:
        years = []
        for match in EXPERIENCE.finditer(route):
            prefix = route[:match.start()]
            if re.search(r"\b(?:up to|less than|under|no more than)\s*$",
                         prefix, re.I):
                years.append(0)
            else:
                years.append(int(match["years"]))
        if years:
            minimums.append(max(years))
        elif DEGREE_ONLY.fullmatch(route.strip()) and not re.search(
                r"\b(?:experience|professional|industry)\b", route, re.I):
            minimums.append(0)
        else:
            return None
    return min(minimums)


def _qualifications(description, native, senior):
    """Track cumulative requirements and factual academic qualifications."""
    minimums = []
    degree = False
    for text, initial in ((description, ""), (native, "required")):
        section = initial
        merged = re.sub(r"\b(or|and/or)\s*\n\s*|\n\s*((?:or|and/or)\b)\s*",
                        lambda match: f" {match[1] or match[2]} ", text, flags=re.I)
        for line in merged.splitlines():
            heading = REQUIRED_SECTION.match(line)
            if heading:
                section = "required"
                line = line[heading.end():]
            elif PREFERRED.search(line) and line.endswith(":"):
                section = "preferred"
            elif line.endswith(":"):
                section = ""
            required = section == "required"
            for clause in re.split(r";|\.\s+(?=[A-Z])", line):
                optional = PREFERRED.search(clause)
                if (required and not optional and
                        DEGREE_CREDENTIAL.search(clause)):
                    degree = True
                if section == "preferred" or optional:
                    first = EXPERIENCE.search(clause)
                    if not first or not REQUIRED_AFTER.match(
                            clause[first.end():]):
                        continue
                minimum = _requirement_years(clause, required, senior)
                if minimum is not None:
                    minimums.append(minimum)
    return max(minimums, default=None), degree


def _parse_date(value, identifier):
    if not isinstance(value, str):
        raise ValueError(f"AMD requisition {identifier} has an invalid date")
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return date.fromisoformat(value)
    if re.match(r"\d{4}-\d\d-\d\dT", value):
        parsed = datetime.fromisoformat(value)
        if parsed.utcoffset() is not None:
            return parsed
    cleaned = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", value, flags=re.I)
    cleaned = cleaned.replace(".", "").replace(",", "")
    try:
        normalized = cleaned[:3] + cleaned[cleaned.index(" "):]
        return datetime.strptime(normalized, "%b %d %Y").date()
    except (ValueError, IndexError):
        raise ValueError(f"Unrecognized AMD date for {identifier}") from None


def _deadline(job, description, identifier):
    dates = [_parse_date(job[field], identifier) for field in DEADLINE_FIELDS
             if job.get(field) not in (None, "")]
    for value, hour, minute, meridiem, label in DEADLINE.findall(description):
        parsed = _parse_date(value, identifier)
        if hour and label and not isinstance(parsed, datetime):
            label = label.upper()
            if label in FIXED_OFFSETS:
                zone = timezone(timedelta(hours=FIXED_OFFSETS[label]))
            else:
                zone = ZoneInfo(CLOSING_ZONES[label])
            hour = int(hour)
            if meridiem:
                if not 1 <= hour <= 12:
                    raise ValueError(f"Invalid AMD closing hour for {identifier}")
                hour = hour % 12 + (12 if meridiem.lower().startswith("p") else 0)
            clock = time(hour, int(minute or 0))
            parsed = datetime.combine(parsed, clock, zone)
        dates.append(parsed)
    timed = [value for value in dates if isinstance(value, datetime)]
    days = {value for value in dates if not isinstance(value, datetime)}
    if len(set(timed)) > 1 or len(days) > 1 or (
            timed and days and days.isdisjoint(value.date() for value in timed)):
        raise ValueError(f"Multiple AMD application deadlines for {identifier}")
    return timed[0] if timed else next(iter(days), None)


def _record(job, url, kinds, identifier):
    description = _text(job.get("description"))
    status = job.get("status")
    closed = (isinstance(status, str) and status.lower() in {
        "closed", "expired", "filled", "withdrawn", "cancelled", "canceled",
    }) or bool(CLOSED.search(description))
    if closed or not _public(job, identifier):
        deadline = _deadline(job, description, identifier)
        if deadline or closed:
            return {"id": "amd-" + identifier, "deadline": _iso_date(deadline),
                    "closed": True}, "closed_or_not_public"
        return None, "closed_or_not_public"
    locations = _us_locations(job, identifier)
    if not locations:
        return None, "outside_us"
    title = job.get("title")
    if not isinstance(title, str) or not title.strip() or not description:
        raise ValueError(f"Missing AMD US job facts for {identifier}")
    title = " ".join(title.split())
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
    years, degree = _qualifications(
        description, qualifications, SENIOR_TITLE.search(title)
    )
    if years is not None and years >= 5:
        return None, "experienced_only"
    deadline = _deadline(job, description, identifier)
    posted = job.get("posted_date")
    published = _parse_date(posted, identifier) if posted else None
    inventory = "student and internship" if student else "new-graduate"
    summary = f"AMD lists this US role in its {inventory} inventory."
    evidence = "student_role" if student else "graduate_filter_only"
    if not student and (
            GRADUATE_TITLE.search(title) or GRADUATE_AUDIENCE.search(description)
            or GRADUATE_AUDIENCE.search(qualifications)
            or (years is not None and years <= 2) or (degree and years is None)):
        evidence = "graduate_qualifications"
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
    }, evidence


def _iso_date(value):
    if isinstance(value, datetime):
        value = value.astimezone(timezone.utc)
    return value.isoformat().replace("+00:00", "Z") if value else None


def get_data(client, stats):
    """Traverse every native page and deduplicate by AMD requisition number."""
    jobs = _inventory(client, stats)
    stats["unique_requisitions"] = len(jobs)
    exclusions = Counter()
    evidence = Counter()
    native_only = []
    records = []
    for identifier, entries in jobs.items():
        assessed = [_record(job, url, entries, identifier)
                    for job, url in entries.values()]
        if any(result != assessed[0] for result in assessed[1:]):
            raise ValueError(f"Conflicting AMD inventory results for {identifier}")
        record, reason = assessed[0]
        if record is None or record.get("closed"):
            exclusions[reason] += 1
            if record:
                records.append(record)
        else:
            records.append(record)
            evidence[reason] += 1
            if reason == "graduate_filter_only" and len(native_only) < 12:
                native_only.append(identifier)
    stats["excluded"] = dict(exclusions)
    stats["scope_evidence"] = dict(evidence)
    if native_only:
        stats["graduate_filter_only_sample"] = native_only
    return records
