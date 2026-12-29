"""Interpret the UC3M calendar and prepare the atomic source update."""

from datetime import date, datetime, time as clock_time
from html.parser import HTMLParser
import re
from zoneinfo import ZoneInfo

from get_data import SOURCE, SOURCE_URL, WEBSITE

MADRID = ZoneInfo("Europe/Madrid")
MONTHS = {
    name: index
    for index, name in enumerate(
        ("January", "February", "March", "April", "May", "June", "July",
         "August", "September", "October", "November", "December"), 1)
}
DATE_PATTERN = (
    r"([1-9]|[12][0-9]|3[01])(?:st|nd|rd|th)? "
    r"(" + "|".join(MONTHS) + r") ([2][0-9]{3})"
)
WINDOW = re.compile(
    DATE_PATTERN + r"\s*(?:until|to|through|[-–—])\s*(?:the )?"
    + DATE_PATTERN, re.I,
)


class AdmissionMaterial(HTMLParser):
    """Collect visible semantic blocks for source-local extraction."""

    BLOCK_TAGS = frozenset(("h1", "h2", "h3", "p", "li", "tr"))
    OMIT_TAGS = frozenset((
        "script", "style", "template", "nav", "footer", "aside"
    ))
    VOID_TAGS = frozenset((
        "area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr",
    ))

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.frames = []
        self.blocks = []
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        hidden = (
            tag in self.OMIT_TAGS or "hidden" in attrs
            or (attrs.get("aria-hidden") or "").casefold() == "true"
            or "display:none" in style or "visibility:hidden" in style
            or (bool(self.frames) and self.frames[-1][1])
        )
        if tag in self.VOID_TAGS:
            if tag == "br" and not hidden:
                self.handle_data(" ")
            return
        if tag in ("td", "th"):
            self.handle_data(" ")
        block = [] if not hidden and tag in self.BLOCK_TAGS else None
        self.frames.append((tag, hidden, block))

    def handle_endtag(self, tag):
        for index in range(len(self.frames) - 1, -1, -1):
            if self.frames[index][0] != tag:
                continue
            frames = self.frames[index:]
            del self.frames[index:]
            for name, hidden, data in reversed(frames):
                if not hidden and data:
                    self.blocks.append((name, " ".join("".join(data).split())))
            break

    def handle_startendtag(self, tag, attrs):
        if tag in self.VOID_TAGS:
            self.handle_starttag(tag, attrs)
        else:
            self.handle_starttag(tag, attrs)
            self.handle_endtag(tag)

    def handle_data(self, value):
        if self.frames and self.frames[-1][1]:
            return
        for _, _, block in self.frames:
            if block is not None:
                block.append(value)


def _date(day, month, year):
    return date(int(year), MONTHS[month.title()], int(day))


def _windows(calendar):
    """Read application ranges independently of introductory sentences."""
    windows = {}
    closed = set()
    application = False
    for tag, text in AdmissionMaterial(calendar).blocks:
        if tag in ("h1", "h2", "h3"):
            application = bool(re.search(
                r"\b(?:application|apply|admission)\b", text, re.I
            ))
        if not application and not re.search(r"\bapplication\b", text, re.I):
            continue
        ranges = list(WINDOW.finditer(text))
        if not ranges and re.search(DATE_PATTERN, text):
            raise ValueError("Incomplete UC3M application dates")
        closure = re.search(
            r"\b(?:applications?|admissions?|period)\s+"
            r"(?:(?:is|are|has|have)\s+)?(?:now\s+)?closed\b", text, re.I
        )
        if closure and len(ranges) != 1:
            raise ValueError("Unresolved UC3M closure scope")
        for match in ranges:
            start = _date(*match.groups()[:3])
            deadline = _date(*match.groups()[3:])
            previous = windows.get(deadline.year)
            if start > deadline or (previous and previous != (start, deadline)):
                raise ValueError("Conflicting UC3M application windows")
            windows[deadline.year] = (start, deadline)
            if closure:
                closed.add(deadline.year)
    if not windows:
        raise ValueError("Missing UC3M application window")
    return windows, closed


def _record(start, deadline, checked):
    closing = datetime.combine(deadline, clock_time(23, 59, 59), MADRID)
    if deadline < checked.date():
        status = "expired"
    else:
        status = "open" if start <= checked.date() else "unknown"
    return {
        "id": f"{SOURCE}-early-admission-{deadline.year}",
        "title": "UC3M international undergraduate early admission",
        "url": SOURCE_URL,
        "source_url": SOURCE_URL,
        "kind": "opportunity",
        "category": "other",
        "categories": ["other"],
        "language": "en",
        "publisher_country": "ES",
        "source": SOURCE,
        "location": "Madrid, Spain",
        "host_countries": ["ES"],
        "eligible_countries": [],
        "published_at": None,
        "deadline": closing.isoformat(),
        "status": status,
        "tags": ["university admissions", "undergraduate study",
                 "international students"],
        "summary": (
            "Early entry to eligible UC3M bachelor’s and dual degrees for "
            "students from non-Spanish secondary education systems. Equivalent "
            "secondary qualifications, a strong academic record and B2 in the "
            "teaching language are required. Some education systems also have "
            "an overseas residence condition. The 4U Alliance and "
            "international dual degrees are excluded. Individual degrees "
            "may close ahead of "
            "the final deadline."
        ),
    }


def format_records(pages, previous, observed_at):
    """Keep the original discovery and change times on identical refreshes."""
    calendar, eligibility = pages
    text = " ".join(value for _, value in
                    AdmissionMaterial(eligibility).blocks).casefold()
    if not all(re.search(pattern, text) for pattern in (
        r"\b(?:non-spanish|other than spanish)\b",
        r"\bequivalen", r"\bacademic\b", r"\bb2\b",
        r"not live in spain|residen\w* outside spain",
        r"(?:except|exclud\w*).{0,100}\b4u\b", r"international dual",
    )):
        raise ValueError("Incomplete UC3M eligibility or degree exclusions")
    now = observed_at.isoformat()
    checked = observed_at.astimezone(MADRID)
    old = {item["id"]: item for item in previous}
    timestamps = {
        "created_at", "updated_at", "first_seen_at", "last_seen_at",
        "last_checked_at",
    }
    records = []
    windows, closed = _windows(calendar)
    for year, (start, deadline) in windows.items():
        if year in closed and deadline >= checked.date():
            continue
        record = _record(start, deadline, checked)
        prior = old.get(record["id"], {})
        if record["status"] == "expired" and not prior:
            continue
        content = {k: v for k, v in prior.items() if k not in timestamps}
        changed = content != record
        record.update(
            created_at=prior.get("created_at", now),
            updated_at=now if changed else prior.get("updated_at", now),
            first_seen_at=prior.get("first_seen_at", now),
            last_seen_at=now,
            last_checked_at=now,
        )
        records.append(record)
    print(f"Windows {len(windows)}, excluded {len(windows) - len(records)}, "
          f"submitted {len(records)}")
    return records


def publish(baseline, previous, records, state, message, attempt, timing):
    """Publish only a complete pair or failure metadata for an existing pair."""
    from common import data_source

    success = state == "success"
    if not success and not baseline["files"]:
        return
    metadata = dict(
        source=SOURCE, source_url=SOURCE_URL, website_url=WEBSITE,
        publisher_country="ES", publisher_type="university", language="en",
        display_name="Universidad Carlos III de Madrid",
        status="success" if success else "fail", state=state,
        message=message, last_attempt_at=attempt,
        last_success_at=attempt if success else previous["last_success_at"],
        last_checked_at=attempt, timing=timing,
        record_count=len(records) if success else previous["record_count"],
        error=None if success else message,
    )
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = records
        revision = data_source.commit(SOURCE, baseline, files, date_zone=MADRID)
        print(f"Published {revision}, records {files['metadata.json']['record_count']}")
    else:
        print("Published metadata", data_source.commit(SOURCE, baseline, files))
