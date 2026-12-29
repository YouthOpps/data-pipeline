"""Read the complete ANU direct international application calendar."""

from datetime import datetime
from html.parser import HTMLParser
import re
from zoneinfo import ZoneInfo

from common.robots import Blocked

SOURCE = "au-anu-international-admissions"
URL = "https://study.anu.edu.au/apply/international-applications"
CANBERRA = ZoneInfo("Australia/Canberra")
INTAKE = re.compile(r"Semester\s+(\d+),?\s+(\d{4})", re.I)
CLOSING = re.compile(
    r"\bapplications?\b.*?\bclos(?:e|es|ing|ed)\b"
    r"(?:\s+(?:on|the|by|date))*\s*:?\s*(\d{1,2} [A-Za-z]+ \d{4})"
    r"(.*)$",
    re.I,
)
TIME = re.compile(
    r"(?:at\s+)?(\d{1,2}(?::\d{2})?)\s*(am|pm)?"
    r"(?:\s*(AEST|AEDT|UTC|Z|[+-]\d{2}:\d{2}))?",
    re.I,
)


class AdmissionMaterial(HTMLParser):
    """Collect visible semantic blocks for strict source-local extraction."""

    BLOCK_TAGS = frozenset(("h1", "h2", "p", "li", "label"))
    OMIT_TAGS = {"script", "style", "template", "nav", "footer", "aside"}
    VOID_TAGS = frozenset({
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr",
    })

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.frames = []
        self.blocks = []
        self.panels = []
        self.visible = []
        self.robots_directives = []
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        name = (attrs.get("name") or "").casefold()
        if tag == "meta" and name in {"robots", "youthoppsbot"}:
            self.robots_directives.append(attrs.get("content") or "")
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
        block = [] if not hidden and tag in self.BLOCK_TAGS else None
        target = self.frames[-1][3] if self.frames else self.blocks
        classes = (attrs.get("class") or "").split()
        if not hidden and "boxradiobutton" in classes:
            target = []
            self.panels.append(target)
        self.frames.append((tag, hidden, block, target))

    def handle_endtag(self, tag):
        for index in range(len(self.frames) - 1, -1, -1):
            if self.frames[index][0] != tag:
                continue
            frames = self.frames[index:]
            del self.frames[index:]
            for name, hidden, data, target in reversed(frames):
                if not hidden and data:
                    target.append((name, " ".join("".join(data).split())))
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
        if value.strip():
            self.visible.append(" ".join(value.split()))
        for _, _, block, _ in self.frames:
            if block is not None:
                block.append(value)


def _check_scope(page):
    text = " ".join(page.visible)
    if re.search(
        r"(?:scraping|crawling|automated (?:access|collection))"
        r".{0,60}(?:prohibited|forbidden|not permitted|not allowed)",
        text, re.I,
    ):
        raise Blocked("ANU prohibits automated collection")
    if any(re.search(r"\b(?:noindex|none)\b", rule, re.I)
           for rule in page.robots_directives):
        raise Blocked("ANU prohibits indexing this calendar")
    headings = [value for tag, value in page.blocks if tag == "h1"]
    if not any(re.search(r"international.*undergraduate.*postgraduate",
                         heading, re.I) for heading in headings):
        raise ValueError("Missing international admissions heading")
    for term in (
        r"Australian (?:and|or) New Zealand Citizen",
        r"permanent resident", r"permanent humanitarian visa",
        r"UAC", r"Australian Year 12", r"International Baccalaureate", r"NCEA",
        r"additional selection criteria",
    ):
        if not re.search(term, text, re.I):
            raise ValueError("Missing ANU applicant route: " + term)


def _closing(match):
    day, suffix = match.groups()
    value = datetime.strptime(day, "%d %B %Y")
    suffix = suffix.strip(" .,")
    if not suffix:
        return value.date()
    time_match = TIME.fullmatch(suffix)
    if not time_match:
        raise ValueError("Unclear ANU application closing time")
    clock, meridiem, zone = time_match.groups()
    if meridiem:
        if ":" not in clock:
            clock += ":00"
        time_of_day = datetime.strptime(clock + meridiem, "%I:%M%p")
    else:
        time_of_day = datetime.strptime(clock, "%H:%M")
    value = value.replace(hour=time_of_day.hour, minute=time_of_day.minute)
    if zone:
        offsets = {"AEST": "+10:00", "AEDT": "+11:00", "UTC": "Z", "Z": "Z"}
        offset = offsets.get(zone.upper(), zone)
        return datetime.fromisoformat(value.isoformat() + offset)
    return value.replace(tzinfo=CANBERRA)


def _deadline(lines):
    """Use application dates only. Offer acceptance has separate dates."""
    dates = set()
    status = "unknown"
    for line in lines:
        if re.search(r"\bacceptance\b", line, re.I):
            continue
        if re.search(r"applications? (?:are |have )?(?:now )?closed\b",
                     line, re.I):
            status = "closed"
        elif status != "closed" and re.search(
            r"applications? (?:are )?(?:now )?open\b", line, re.I
        ):
            status = "open"
        for match in CLOSING.finditer(line):
            dates.add(_closing(match))
    if not dates and status == "closed":
        return None, status
    if len(dates) != 1:
        raise ValueError("Missing or ambiguous application closing date")
    return dates.pop(), status


def get_data(client):
    """Match the semester chooser to every calendar panel on the same page."""
    document, headers = client.get(URL, inventory=True)
    page = AdmissionMaterial(document)
    page.robots_directives.extend(headers.get_all("X-Robots-Tag", []))
    _check_scope(page)
    choices = set()
    panels = {}
    for tag, value in page.blocks:
        match = INTAKE.fullmatch(value)
        if match and tag == "label":
            choices.add(match.groups())
    for panel in page.panels:
        labels = [INTAKE.fullmatch(value) for tag, value in panel if tag == "p"]
        keys = [match.groups() for match in labels if match]
        if len(keys) != 1 or keys[0] in panels:
            raise ValueError("Missing or duplicate ANU intake panel label")
        panels[keys[0]] = [value for tag, value in panel if tag == "li"]
    if not choices or choices != panels.keys():
        raise ValueError("ANU intake choices and calendar panels differ")
    print(f"Calendar pages: 1, intake panels: {len(panels)}")
    return {key: _deadline(lines) for key, lines in panels.items()}
