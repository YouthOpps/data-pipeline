"""Collect Fulbright Bulgaria grants, applicant tracks and training."""

from collections import deque
from datetime import datetime, timedelta, timezone
import json
from html.parser import HTMLParser
import re
import time
from urllib.parse import urljoin, urlsplit, urlunsplit
from zoneinfo import ZoneInfo

from common import rate_limit
from common.robots import Blocked

SOURCE_ID = "bg-fulbright-bulgaria"
SOURCE_URL = "https://www.fulbright.bg/en/research-grants-for-bulgarians/"
WEBSITE_URL = "https://www.fulbright.bg/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "BG"
PUBLISHER_TYPE = "government"
ATTRIBUTION = (
    "Fulbright Bulgaria — Bulgarian-American Commission for "
    "Educational Exchange"
)

SOFIA = ZoneInfo("Europe/Sofia")
UNKNOWN_ZONE = timezone(timedelta(hours=-12))


class AdapterError(RuntimeError):
    """A required field or traversal could not be verified."""


PAGES = {
    "agile": (
        "https://www.fulbright.bg/en/"
        "agile-certified-practitioner-pmi-acp-training/"
    ),
    "alumni": "https://www.fulbright.bg/en/alumni-grants/",
    "conferences": "https://www.fulbright.bg/en/conferences-events/",
    "court": "https://www.fulbright.bg/sofijski-rajonen-sad/",
    "digital2020": (
        "https://www.fulbright.bg/en/digital-presence-online-conference/"
    ),
    "doctoral": "https://www.fulbright.bg/en/non-degree-research-programs-bg/",
    "entry": "https://www.fulbright.bg/en/research-grants-for-bulgarians/",
    "eta-host": "https://www.fulbright.bg/programa-za-uchiteli-po-anglijski/",
    "eta": "https://www.fulbright.bg/en/english-teaching-assistantship/",
    "fis2019": (
        "https://www.fulbright.bg/en/fulbright-international-seminar-2019/"
    ),
    "fis2021": (
        "https://www.fulbright.bg/en/fulbright-international-seminar-2021/"
    ),
    "fis2022-review": "https://www.fulbright.bg/en/fis-2022-round-up/",
    "fis2022": (
        "https://www.fulbright.bg/en/fulbright-international-seminar-2022/"
    ),
    "ftea": "https://www.fulbright.bg/en/grants-for-teachers/",
    "graduate-bg": "https://www.fulbright.bg/en/graduate-students-bg/",
    "graduate-us": "https://www.fulbright.bg/en/graduate-students-usa-3/",
    "home": "https://www.fulbright.bg/en/",
    "humphrey": "https://www.fulbright.bg/en/hubert-humphrey/",
    "incoming": "https://www.fulbright.bg/en/grants-for-us-citizens/",
    "info-sessions": (
        "https://www.fulbright.bg/en/info-sessions-scholar-phd-grants/"
    ),
    "journalists": "https://www.fulbright.bg/zhurnalisti/",
    "law": "https://www.fulbright.bg/en/pravo/",
    "leaders": "https://www.fulbright.bg/en/fulbright-bulgarian-leaders/",
    "math": "https://www.fulbright.bg/en/math-scholars/",
    "mba-alias": "https://www.fulbright.bg/en/biznes-administraciq/",
    "media2023": "https://www.fulbright.bg/en/eta-medialit-seminar-2023/",
    "news": "https://www.fulbright.bg/en/news-and-events/",
    "ngo": "https://www.fulbright.bg/npo-research/",
    "open2023": "https://www.fulbright.bg/en/open-lectures-2023/",
    "open2024": "https://www.fulbright.bg/en/open-lectures-2024/",
    "other": "https://www.fulbright.bg/en/other/",
    "outgoing": "https://www.fulbright.bg/en/grants-for-bulgarian-citizens/",
    "pmp": (
        "https://www.fulbright.bg/en/project-management-professional-pmp-capm/"
    ),
    "scholar-us": (
        "https://www.fulbright.bg/en/grants-for-us-scholars-and-professionals/"
    ),
    "scholar": "https://www.fulbright.bg/en/visiting-scholar-grants-research/",
    "schuman": "https://www.fulbright.bg/en/fulbright-schuman/",
    "specialist": "https://www.fulbright.bg/en/fulbright-specialist-program/",
    "thanks": "https://www.fulbright.bg/en/thanks-to-scandinavia/",
    "opportunity-funds": (
        "https://www.fulbright.bg/en/opportunity-program-bulgaria/"
    ),
    "group-advising": (
        "https://www.fulbright.bg/en/"
        "educationusa-virtual-group-advising-program/"
    ),
}


TRACKS = [
    {
        "track": "graduate-study",
        "key": "graduate-bg",
        "title": "Fulbright graduate study grants for Bulgarians",
        "categories": ["scholarships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "doctoral-research",
        "key": "doctoral",
        "title": "Fulbright doctoral research grants",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "visiting-scholar",
        "key": "scholar",
        "title": "Fulbright visiting scholar grants",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "bulgarian-leaders",
        "key": "leaders",
        "title": "Fulbright Bulgarian Leaders awards",
        "categories": ["scholarships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "humphrey-fellowship",
        "key": "humphrey",
        "title": "Hubert H. Humphrey fellowships",
        "categories": ["fellowships", "training"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "thanks-to-scandinavia",
        "key": "thanks",
        "title": "Thanks to Scandinavia graduate awards",
        "categories": ["scholarships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "fordham-law",
        "key": "law",
        "title": "Fulbright–Fordham law tuition scholarship",
        "categories": ["scholarships"],
        "hosts": ["US"],
        "kind": "programme-overview",
        "language": "bg",
    },
    {
        "track": "mathematics-research",
        "key": "math",
        "title": "Fulbright mathematics research scholarship",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "court-internship",
        "key": "court",
        "title": "Fulbright Sofia Regional Court overseas internship",
        "categories": ["internships"],
        "hosts": ["US"],
        "kind": "programme-overview",
        "language": "bg",
    },
    {
        "track": "teacher-excellence-achievement",
        "key": "ftea",
        "title": "Fulbright Teaching Excellence and Achievement",
        "categories": ["training", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "schuman-pre-doctoral",
        "key": "schuman",
        "title": "Fulbright-Schuman predoctoral awards",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "schuman-postdoctoral",
        "key": "schuman",
        "title": "Fulbright-Schuman postdoctoral awards",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "schuman-innovation",
        "key": "schuman",
        "title": "Fulbright-Schuman Innovation awards",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "schuman-international-educator",
        "key": "schuman",
        "title": "Fulbright-Schuman international educator awards",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "english-teaching-assistant",
        "key": "eta",
        "title": "Fulbright/ABF English Teaching Assistantship",
        "categories": ["fellowships", "training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "eta-host-institution",
        "key": "eta-host",
        "title": "Fulbright/ABF English assistant host-institution programme",
        "categories": ["grants", "training"],
        "hosts": ["BG"],
        "kind": "institutional-grant",
        "language": "bg",
    },
    {
        "track": "us-graduate-study",
        "key": "graduate-us",
        "title": "Fulbright US graduate study/research",
        "categories": ["scholarships", "grants"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "us-graduate-bg-romania",
        "key": "graduate-us",
        "title": "Fulbright Bulgaria–Romania graduate award",
        "categories": ["scholarships", "grants"],
        "hosts": ["BG", "RO"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "us-graduate-bg-greece",
        "key": "graduate-us",
        "title": "Fulbright Bulgaria–Greece graduate award",
        "categories": ["scholarships", "grants"],
        "hosts": ["BG", "GR"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "us-graduate-archaeology",
        "key": "graduate-us",
        "title": "Fulbright/Balkan Heritage archaeology award",
        "categories": ["scholarships", "grants", "training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "us-scholar-core",
        "key": "scholar-us",
        "title": "Fulbright US scholar and professional grants",
        "categories": ["grants", "fellowships"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "us-scholar-flex",
        "key": "scholar-us",
        "title": "Fulbright US scholar Flex grants",
        "categories": ["grants", "fellowships"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "specialist-host-project",
        "key": "specialist",
        "title": "Fulbright Specialist institutional host projects",
        "categories": ["grants", "training"],
        "hosts": ["BG"],
        "kind": "institutional-grant",
        "language": "en",
    },
    {
        "track": "specialist-us-professional",
        "key": "specialist",
        "title": "Fulbright Specialist US professional assignment overview",
        "categories": ["fellowships", "training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "alumni-travel",
        "key": "alumni",
        "title": "Fulbright Bulgaria alumni travel awards",
        "categories": ["grants"],
        "hosts": [],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "alumni-publication",
        "key": "alumni",
        "title": "Fulbright Bulgaria alumni publication awards",
        "categories": ["grants"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "alumni-open-project",
        "key": "alumni",
        "title": "Fulbright Bulgaria alumni open project awards",
        "categories": ["grants"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "pmp-course-2026-september",
        "key": "pmp",
        "title": "PMP/CAPM course — September/October 2026 edition",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "pmp-course-2026-october",
        "key": "pmp",
        "title": "PMP/CAPM course — October/November 2026 edition",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "agile-course-2023-october",
        "key": "agile",
        "title": "PMI-ACP preparation — October 2023 completed edition",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "agile-course-2024-february",
        "key": "agile",
        "title": "PMI-ACP preparation — February 2024 fully booked edition",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "civil-society-research",
        "key": "ngo",
        "title": "Fulbright civil-society research grants",
        "categories": ["grants", "fellowships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "bg",
    },
    {
        "track": "oklahoma-mba",
        "key": "mba-alias",
        "title": "Fulbright/University of Oklahoma MBA",
        "categories": ["scholarships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "journalist-training",
        "key": "journalists",
        "title": "Fulbright explanatory-journalism training overview",
        "categories": ["training", "fellowships"],
        "hosts": ["US"],
        "kind": "programme-overview",
        "language": "bg",
    },
    {
        "track": "international-seminar-2021",
        "key": "fis2021",
        "title": "Fulbright International Seminar 2021",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "international-seminar-2022",
        "key": "fis2022",
        "title": "Fulbright International Seminar 2022",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "programme-overview",
        "language": "en",
    },
    {
        "track": "international-seminar-2019",
        "key": "fis2019",
        "title": "Fulbright International Seminar 2019",
        "categories": ["training"],
        "hosts": ["BG"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "opportunity-funds",
        "key": "opportunity-funds",
        "title": "Opportunity Funds Bulgaria application-preparation awards",
        "categories": ["grants", "scholarships"],
        "hosts": ["US"],
        "kind": "opportunity",
        "language": "en",
    },
    {
        "track": "educationusa-group-advising",
        "key": "group-advising",
        "title": "EducationUSA virtual group advising programme",
        "categories": ["training"],
        "hosts": [],
        "kind": "programme-overview",
        "language": "en",
    },
]


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def has(self, name):
        return name in self.attrs.get("class", "").split()

    def text(self):
        if self.tag in ("script", "style", "noscript", "template"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class PublisherHTML(HTMLParser):
    """Small structural parser retaining the publisher's content boundaries."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, [(k, v or "") for k, v in attrs])
        self.stack[-1].children.append(node)
        if tag not in (
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ):
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag=None, class_name=None):
    return [
        n
        for n in node.walk()
        if (tag is None or n.tag == tag)
        and (
            class_name is None
            or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description)
    return values[0]


def article(root):
    for match in (
        lambda node: node.attrs.get("id") == "main-content",
        lambda node: node.tag == "main" or node.attrs.get("role") == "main",
        lambda node: node.has("entry-content"),
    ):
        candidates = [node for node in root.walk() if match(node)]
        if candidates:
            return one(candidates, "public Fulbright Bulgaria article")
    raise AdapterError("Missing programme body")


def script_links(root, url, bad):
    """Read inert Divi navigation JSON without executing JavaScript."""
    result = {}
    for script in nodes(root, "script"):
        text = "".join(c for c in script.children if isinstance(c, str))
        matches = re.findall(
            r"(?:var |let |const )?et_link_options_data\s*=\s*(\[.*?\]);",
            text, re.S
        )
        for match in matches:
            try:
                options = json.loads(match)
            except ValueError:
                record_gap(url, "Invalid Divi navigation JSON", bad)
                continue
            if not isinstance(options, list):
                record_gap(url, "Invalid Divi navigation options", bad)
                continue
            for option in options:
                if not isinstance(option, dict):
                    record_gap(url, "Invalid Divi navigation entry", bad)
                    continue
                name, target = option.get("class"), option.get("url")
                if not isinstance(name, str) or not isinstance(target, str):
                    record_gap(url, "Incomplete Divi navigation entry", bad)
                    continue
                targets = result.setdefault(name, set())
                if targets and target not in targets:
                    record_gap(url, "Ambiguous Divi navigation entry", bad)
                targets.add(target)
    return result


def modules(root):
    """Yield distinct content blocks, retaining their source order."""
    body = article(root)
    blocks = [
        n
        for n in nodes(body, "div")
        if n.has("et_pb_module")
        and not any(
            c in n.attrs.get("class", "").split()
            for c in (
                "et_pb_accordion",
                "et_pb_slider",
                "et_pb_team_member",
                "et_pb_testimonial",
                "et_pb_gallery",
                "et_pb_image",
                "et_pb_video",
                "et_pb_code",
                "et_pb_blog",
            )
        )
    ]
    if blocks:
        return blocks
    return nodes(body, "section") or [body]


def primary(root):
    """Exclude related-programme sidebars from this programme's own facts."""
    text = article(root).text()
    return re.split(
        r"Other [Gg]rants|Other [Ss]cholarships|Други стипендии",
        text,
        maxsplit=1,
    )[0]


def amount(value):
    return f'{int(re.sub(r"[^0-9]", "", value)):,}'


_MONTHS = {
    name.lower(): number
    for number, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        1,
    )
}


_MONTHS.update({name[:3]: month for name, month in _MONTHS.items()})
_MONTHS.update(dict(zip(
    "януари февруари март април май юни юли август септември октомври "
    "ноември декември".split(), range(1, 13)
)))
_MONTHS["sept"] = 9
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_DATE = (
    rf"(?:{_DAY}\s+(?:{_MONTH})\.?|(?:{_MONTH})\.?\s+{_DAY})"
    r"\s*,?\s*20\d{2}\b|20\d{2}-\d\d-\d\d\b|\d{1,2}\.\d{1,2}\.20\d{2}\b"
)
_TIME = (
    r"(?:\s*(?:at|,|в|до)?\s*(\d{1,2}:\d\d(?:\s*[ap]\.?m\.?)?)"
    r"(?:\s*(?:ч\.?|hours?))?(?:\s*\(?"
    r"(EET|EEST|UTC(?:[+-]\d{1,2}(?::?\d\d)?)?|GMT|Sofia(?: time)?|"
    r"Bulgarian time|местно време|българско време)"
    r"(?![\w:+-])\)?)?)?"
)
_CLOSING = (
    r"(?:application|submission|registration|competition|grant|"
    r"full application|proposal|nomination for applications)\s+deadlines?"
    r"|deadlines?\s+(?:for|to)\s+(?:submitting\s+)?"
    r"(?:full\s+|participant\s+)?(?:applications?|proposals?|registration|"
    r"apply)"
    r"|(?:applications?|submissions?|registration)\s+(?:close[sd]?|"
    r"must be (?:sent|received|submitted)|are due|due)"
    r"|(?:apply|submit (?:your )?applications?)\s+(?:by|until)"
    r"|срок(?:ът)?\s+за\s+(?:кандидатстване|подаване|регистрация)"
    r"|краен срок|кандидатстване до"
)


def calendar_day(value):
    """Parse only complete calendar dates with an explicit year."""
    value = value.lower().strip()
    if re.fullmatch(r"20\d{2}-\d\d-\d\d", value):
        return datetime.fromisoformat(value).date()
    if re.fullmatch(r"\d{1,2}\.\d{1,2}\.20\d{2}", value):
        return datetime.strptime(value, "%d.%m.%Y").date()
    month = re.search(_MONTH, value)[0]
    day, year = re.findall(r"\d+", value)
    return datetime(int(year), _MONTHS[month], int(day)).date()


def closing_value(day, hour, zone, local):
    """Keep unknown-zone dates as dates and only assign supported offsets."""
    date = calendar_day(day)
    if not hour or not zone and not local:
        return date.isoformat()
    value = re.sub(r"[.\s]", "", hour.upper())
    fmt = "%I:%M%p" if value.endswith(("AM", "PM")) else "%H:%M"
    clock = datetime.strptime(value, fmt).time()
    if not zone or zone.lower() in (
        "sofia", "sofia time", "bulgarian time", "местно време",
        "българско време",
    ):
        offset = SOFIA
    elif zone.upper() in ("UTC", "GMT"):
        offset = timezone.utc
    elif zone.upper() in ("EET", "EEST"):
        offset = timezone(timedelta(hours=2 if zone.upper() == "EET" else 3))
    else:
        raw = zone[3:].replace(":", "")
        if len(raw) <= 3:
            raw += "00"
        minutes = int(raw[1:-2]) * 60 + int(raw[-2:])
        offset = timezone(timedelta(minutes=minutes if raw[0] == "+"
                                    else -minutes))
    return datetime.combine(date, clock, offset).isoformat().replace(
        "+00:00", "Z"
    )


def deadline_for(key, text):
    """Read application slots only. Event, interview and degree dates differ."""
    labels = _CLOSING
    if key == "alumni":
        labels += r"|next submission deadline"
    suffix = (
        r"(?:\s+(?:for\s+(?:the\s+)?academic(?:\s+year)?\s+20\d{2}[-–]"
        r"\d{2,4}"
        r"|for\s+the\s+20\d{2}[-–]\d{2,4}\s+cycle|has been extended"
        r"|is|was|by|until|on|to|до|е))*\s*[:–-]?\s*"
    )
    patterns = [rf"(?:{labels}){suffix}({_DATE}){_TIME}"]
    if key == "thanks":
        patterns.append(rf"\bdeadline\s*:\s*({_DATE}){_TIME}")
    if key in {"ftea", "opportunity-funds", "dynamic", "pmp", "agile"}:
        patterns.append(rf"({_DATE}){_TIME}\s*[-–:]?\s*(?:{_CLOSING})")
    if key == "opportunity-funds":
        patterns.append(rf"after the\s+({_DATE}){_TIME}\s*,?\s*deadline")
    values = set()
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            day, hour, zone = match.groups()
            local = bool(re.search(
                r"\b(?:Sofia|Bulgarian|local) time\b|българско време",
                match[0], re.I
            ))
            values.add(closing_value(day, hour, zone, local))
    if len(values) > 1:
        specific = {value for value in values if "T" in value}
        if len(specific) == 1 and next(iter(specific))[:10] in values:
            values.remove(next(iter(specific))[:10])
    if len(values) > 1:
        raise AdapterError("Conflicting application dates")
    return next(iter(values), None)


def expired(deadline, now):
    if not deadline:
        return False
    if "T" in deadline:
        return now >= datetime.fromisoformat(deadline)
    return now.astimezone(UNKNOWN_ZONE).date() > calendar_day(deadline)


_CLOSED = re.compile(
    r"\b(?:competition|call|applications?|registration|application period)"
    r"(?:\s+for\s+[^.!?]{1,70})?\s+(?:is|are|has|have)\s+"
    r"(?:(?:now|currently|been|already)\s+)*(?:closed|ended|expired)\b"
    r"|(?:no longer|not(?: currently| now| be)?) accepting applications"
    r"|applications? closed\b"
    r"|(?:конкурсът|приемът)\s+е\s+(?:затворен|приключил)"
    r"|кандидатстването\s+приключи",
    re.I,
)

_OPEN = re.compile(
    r"\b(?:applications?|competition|call|registration)\s+(?:are|is)\s+"
    r"(?:(?:now|currently)\s+)?(?:open|reopened)\b(?!\s+to\b)|"
    r"\b(?:applications?|competition|call)\s+(?:has|have)\s+reopened\b"
    r"|\b(?:are|is)\s+(?:(?:now|currently)\s+)?accepting applications\b"
    r"|отворен конкурс|приемът е отворен отново",
    re.I,
)


def explicit_closure(text):
    return _CLOSED.search(text)


def latest_notice(text, today=None):
    """Resolve announcements in source order within one applicant scope."""
    if today is None:
        today = datetime.now(SOFIA).date()
    state = None
    for notice in re.finditer(f"{_CLOSED.pattern}|{_OPEN.pattern}", text, re.I):
        if _CLOSED.fullmatch(notice[0]):
            state = "closed"
            continue
        before = text[:notice.start()]
        after = text[notice.end():]
        if re.search(r"\b(?:not|never|no longer|before|when|if|once|whether)"
                     r"\s+(?:\w+\s+){0,3}$",
                     before, re.I):
            continue
        if re.match(r"\s+(?:soon|next (?:year|month|week))\b", after, re.I):
            continue
        start = re.match(
            rf"\s+(?:starting|from|on|as of|in)\s+"
            rf"(?:({_DATE})|({_MONTH})\.?\s+(20\d{{2}})\b)", after, re.I
        )
        if start:
            if start[1] and calendar_day(start[1]) > today:
                continue
            if start[2] and (int(start[3]), _MONTHS[start[2].lower()]) > (
                    today.year, today.month):
                continue
        state = "open"
    return state


def closed_programme(root, text, deadline, now):
    """Only close the currently identified programme, not an earlier round."""
    if expired(deadline, now):
        return "deadline"
    leading = " ".join(item.text() for item in modules(root)[:5])
    today = now.astimezone(SOFIA).date()
    return "closed" if currently_closed(leading or text[:650], text, today) else None


def currently_closed(banner, text, today=None):
    """A closure in the leading notice can be superseded within its scope."""
    return bool(explicit_closure(banner)) and latest_notice(text, today) == "closed"


def programme_year(text):
    years = set(re.findall(
        r"\b(?:AY|academic(?: year)?)\s+(20\d{2})[-–](\d{2})\b",
        text, re.I,
    ))
    if len(years) == 1:
        start, end = years.pop()
        return f"{start}–{end}"
    return None


TRACK_SECTIONS = {
    "us-graduate-study": r"study\s*/\s*research award",
    "us-graduate-bg-romania": r"Bulgaria\s*[-–/]\s*Romania",
    "us-graduate-bg-greece": r"Bulgaria\s*[-–/]\s*Greece",
    "us-graduate-archaeology": r"archaeology\s*/\s*history",
    "schuman-pre-doctoral": r"\(?pre\)?[- ]?doctoral",
    "schuman-postdoctoral": r"post[- ]?doctoral",
    "schuman-innovation": r"innovation award",
    "schuman-international-educator": r"international educator",
    "us-scholar-core": r"annual awards?",
    "us-scholar-flex": r"flex awards?",
    "specialist-host-project": r"application process.*host institutions?",
    "specialist-us-professional": r"individuals.*specialists?",
    "alumni-travel": r"travel award",
    "alumni-publication": r"publication award",
    "alumni-open-project": r"open alumni awards?",
}


def section(root, label):
    """Match the relevant heading or its associated disclosure."""
    items = modules(root)
    results = []
    for index, item in enumerate(items):
        headings = [node.text() for node in item.walk()
                    if node.tag in ("h1", "h2", "h3", "h4", "h5")]
        if not any(re.search(label, heading, re.I) for heading in headings):
            continue
        text = item.text()
        if index + 1 < len(items) and items[index + 1].has("et_pb_toggle"):
            text += " " + items[index + 1].text()
        results.append(text)
    return " ".join(dict.fromkeys(results))


def applicant_countries(key, track, own, text):
    """Use passport conditions only, never venue, affiliation or origin."""
    if key in {"journalists", "opportunity-funds", "eta-host"}:
        return []
    if track == "specialist-host-project":
        return []
    if track == "specialist-us-professional":
        text = own
    if key == "alumni" and re.search(
        r"Bulgarian or U\.?S\.? citizens who are alumni", text, re.I
    ):
        return ["BG", "US"]
    if re.search(r"recognized refugees?|recognised refugees?", text, re.I):
        return []
    if key in {"graduate-us", "scholar-us", "eta", "specialist"}:
        if re.search(
            r"(?:not|non[- ]|no)\s*(?:be\s+)?(?:a\s+)?U\.?S\.? citizens?"
            r"|U\.?S\.? citizens? (?:are|is) (?:not eligible|excluded)",
            text, re.I,
        ):
            return []
        if re.search(
            r"(?:applicants?|candidates?)\s+(?:must be|are required to be)"
            r"\s+(?:a\s+)?U\.?S\.? citizens?"
            r"|(?:^|[.!?:])\s*be\s+a\s+U\.?S\.? citizen"
            r"|U\.?S\.? or dual \(Bulgarian, European\) citizens"
            r"|U\.?S\.? citizenship (?:is )?required",
            text, re.I,
        ):
            return ["US"]
    if key in {"graduate-bg", "doctoral", "scholar", "thanks", "mba-alias",
               "humphrey", "ngo", "math", "leaders", "ftea"}:
        if re.search(
            r"(?:not|non[- ]|no)\s*(?:be\s+)?Bulgarian citizens?"
            r"|Bulgarian citizens? (?:are|is) (?:not eligible|excluded)"
            r"|без българско гражданство", text, re.I,
        ):
            return []
        if re.search(
            r"(?:must have|must possess|require(?:d)?|eligibility requirements)"
            r"[^.]{0,100}Bulgarian citizenship|must be Bulgarian citizens"
            r"|(?:^|[.!?:])\s*be Bulgarian citizens"
            r"|(?:притежават|имат|изисква се)\s+българско гражданство",
            text, re.I,
        ):
            return ["BG"]
    return []


def benefit(text, pattern, label):
    """Use only the requested allowance, never a different track's amount."""
    values = {amount(match[1]) for match in re.finditer(pattern, text, re.I)}
    if len(values) > 1:
        raise AdapterError("Ambiguous " + label)
    return next(iter(values), None)


def scholar_summary(root, track, own):
    benefits = section(root, r"grant benefits|award allowances|funding")
    if track == "us-scholar-flex":
        stipend = benefit(
            benefits, r"(?:for )?Flex grants?\s*[:–-]?\s*"
            r"(?:USD\s*|\$\s*)([\d,]+)\s*(?:per month|monthly)",
            "Flex stipend",
        )
        travel = benefit(
            benefits, r"Flex grants?\s*[:–-]?\s*travel allowance"
            r"\s*(?:of|:)?\s*(?:USD\s*|\$\s*)([\d,]+)",
            "Flex travel",
        )
        facts = ["Teaching, research or professional work in Bulgaria."]
        if re.search(r"two (?:short )?segments", own, re.I):
            facts.append("The award covers two visits.")
        if travel:
            facts.append(f"Travel support totals USD {travel} for all visits.")
        if re.search(r"Flex grants?.{0,70}dependent benefits.{0,30}"
                     r"(?:not|unavailable)", benefits, re.I):
            facts.append("Dependent benefits are unavailable.")
    else:
        stipend = benefit(
            benefits, r"award allowances?\s*[:–-]?\s*"
            r"(?:USD\s*|\$\s*)([\d,]+)\s*(?:per month|monthly)",
            "core stipend",
        )
        pair = re.search(
            r"travel allowance\s*(?:of|:)?\s*(?:USD\s*|\$\s*)([\d,]+)"
            r"\s*(?:and|,)\s*relocation allowance\s*(?:of|:)?\s*"
            r"(?:USD\s*|\$\s*)([\d,]+)", benefits, re.I,
        )
        travel = relocation = None
        if pair and not re.search(
                r"\bFlex\b[^.!?]*$", benefits[:pair.start()], re.I):
            travel, relocation = amount(pair[1]), amount(pair[2])
        facts = ["Teaching, research or professional work in Bulgaria."]
        if travel:
            facts.append(f"Travel allowance of USD {travel}.")
        if relocation:
            facts.append(f"Relocation allowance of USD {relocation}.")
    if stipend:
        facts.append(f"Monthly maintenance of USD {stipend}.")
    return " ".join(facts)


def funds_summary(root):
    eligibility = section(root, r"student eligibility|who can apply")
    costs = section(root, r"allowable costs|eligible expenses|funding")
    cap = benefit(
        costs, r"(?:maximum of|up to|maximum|cap of)\s*"
        r"(?:USD\s*|\$\s*)([\d,]+)", "Opportunity Funds cap",
    )
    facts = ["Preparation and application costs for US university study."]
    if cap:
        facts.append(f"Up to USD {cap} per student.")
    grades = re.search(r"(\d+)(?:th|st|nd|rd)?\s*(?:or|to|[-–])\s*"
                       r"(\d+)(?:th|st|nd|rd)?\s+grade", eligibility, re.I)
    if grades:
        facts.append(f"Students in grades {grades[1]}–{grades[2]}.")
    if re.search(r"full.time.*Bulgarian (?:high )?schools", eligibility, re.I):
        facts.append("Full-time enrolment at a Bulgarian school is required.")
    if (re.search(
            r"(?:citizen of,?\s+or\s+(?:officially\s+)?recogni[sz]ed refugee"
            r"\s+in Bulgaria|Bulgarian citizens?\s+or\s+"
            r"(?:officially\s+)?recogni[sz]ed refugees?)",
            eligibility, re.I,
        ) and not re.search(r"\b(?:not|no|excluding|ineligible)\b[^.!?]*"
                            r"\b(?:citizen|refugee)", eligibility, re.I)):
        facts.append("Bulgarian citizens and recognised refugees may apply.")
    if re.search(r"U\.?S\.? citizens and permanent residents.{0,60}"
                 r"(?:not eligible|excluded)", eligibility, re.I):
        facts.append("US citizens and permanent residents are excluded.")
    if re.search(r"financial need|financial hardship", eligibility, re.I):
        facts.append("Applicants must demonstrate financial need.")
    if re.search(r"does not guarantee|no guarantee", primary(root), re.I):
        facts.append("Admission and financial aid are not guaranteed.")
    return " ".join(facts)


def graduate_summary(root, track, own):
    benefits = section(root, r"grant benefits|award benefits")
    stipend = benefit(
        benefits, r"monthly stipend\s*[-–:]?\s*(?:USD\s*|\$\s*)"
        r"([\d, ]+)\s*(?:per month|monthly)", "graduate stipend",
    )
    facts = [{
        "us-graduate-study": "Fulbright study or research in Bulgaria.",
        "us-graduate-bg-romania": "Joint research in Bulgaria and Romania.",
        "us-graduate-bg-greece": "Joint research in Bulgaria and Greece.",
        "us-graduate-archaeology": "Archaeology or history in Bulgaria.",
    }[track]]
    duration = re.search(r"(\d+)\s+months", own, re.I)
    if duration:
        facts.append(f"Duration of {duration[1]} months.")
    if stipend:
        facts.append(f"Monthly stipend of USD {stipend}.")
    return " ".join(facts)


def assistant_summary(root):
    benefits = section(root, r"grant benefits|allowances")
    facts = ["English teaching in Bulgarian schools or universities."]
    for name, label in (
        ("Monthly stipend", "monthly"),
        ("Round-trip air travel allowance", "for travel"),
        ("Relocation and incidentals allowance", "for relocation"),
        ("Bulgarian language", "for language support"),
    ):
        value = benefit(benefits, name + r"\s*[-–:]?\s*(?:USD\s*|\$\s*)"
                        r"([\d,]+)", name)
        if value:
            facts.append(f"USD {value} {label}.")
    if re.search(r"housing.*free of charge", benefits, re.I):
        facts.append("The host provides free housing.")
    if re.search(r"utility bills", benefits, re.I):
        facts.append("Participants pay utilities.")
    return " ".join(facts)


def specialist_summary(root, track, own):
    parameters = section(root, r"program(?:me)? parameters|duration")
    days = re.search(r"(\d+)\s*(?:to|[-–])\s*(\d+)\s+days", parameters, re.I)
    if track == "specialist-us-professional":
        facts = ["US professionals may apply for the Specialist roster."]
        if re.search(r"match|approval|placement", own, re.I):
            facts.append("Roster admission does not guarantee a project.")
    else:
        facts = ["Institutions host US specialists for education projects."]
        costs = section(root, r"cost shar.*host ins(?:ti|i)tutions?")
        if re.search(r"lodging.*meals.*transportation", costs, re.I):
            facts.append("Hosts fund lodging, meals and local travel.")
        if re.search(r"international travel.*honorarium", costs, re.I):
            facts.append("Federal support covers travel and an honorarium.")
    if days:
        facts.append(f"Projects last {days[1]}–{days[2]} days.")
    return " ".join(facts)


def summary_for(profile, root, own, text):
    """Distinguish programme facts from generic FAQs and related awards."""
    key, track = profile["key"], profile["track"]
    if key == "graduate-us":
        summary = graduate_summary(root, track, own)
        if re.search(r"this content has been archived", text, re.I):
            summary += " The publisher marks this overview as archived."
        return summary
    if key == "scholar-us":
        return scholar_summary(root, track, own)
    if key == "specialist":
        return specialist_summary(root, track, own)
    if key == "eta":
        summary = assistant_summary(root)
        if re.search(r"U\.?S\.? or dual", text, re.I):
            summary += " Confirm dual citizenship eligibility with Fulbright."
        return summary
    if key == "opportunity-funds":
        return funds_summary(root)
    if key == "group-advising":
        joining = section(root, r"who can join|eligibility|participation")
        grades = re.search(r"grades?\s*(\d+)\s*[-–]\s*(\d+)", joining, re.I)
        facts = ["Virtual group advising for US college applications."]
        if grades:
            facts.append(f"Open to students in grades {grades[1]}–{grades[2]}.")
        if re.search(r"once per week|weekly", joining, re.I):
            facts.append("Participants meet weekly.")
        if re.search(r"no guarantees?|does not guarantee", text, re.I):
            facts.append("Admission is not guaranteed.")
        return " ".join(facts)
    facts = []
    benefits = section(root, r"grant covers?|grant benefits|funding|allowances"
                       r"|what does the .* grant cover")
    if key == "graduate-bg":
        facts.append("Funding for degree study in the US.")
        cap = benefit(benefits, r"up to\s*(?:USD\s*|\$\s*)([\d,]+)"
                      r"\s*(?:toward|for) tuition", "graduate cap")
        if cap:
            facts.append(f"Up to USD {cap} for tuition and living costs.")
    elif key in {"doctoral", "scholar"}:
        if key == "doctoral":
            facts.append("Nondegree research in the US for doctoral students.")
        else:
            facts.append("Research or lecturing in the US for scholars.")
        duration = re.search(r"(\d+)\s*(?:to|[-–])\s*(\d+)\s+months",
                             benefits if key == "scholar" else text, re.I)
        if duration:
            facts.append(f"Duration of {duration[1]}–{duration[2]} months.")
        stipend = re.search(
            r"(?:USD\s*|\$\s*)([\d, ]+)\s*[-–]\s*"
            r"(?:USD\s*|\$\s*)([\d, ]+)", benefits, re.I,
        )
        if stipend and re.search(r"monthly|per month", benefits, re.I):
            low, high = amount(stipend[1]), amount(stipend[2])
            facts.append(f"Monthly maintenance of USD {low}–{high}.")
        if re.search(r"invitation letter|letter of invitation", text, re.I):
            facts.append("A US host invitation is required.")
        if re.search(r"health insurance", benefits, re.I):
            facts.append("Health coverage is included.")
    elif key == "leaders":
        facts.append("Funding for graduate study at US universities.")
        cap = benefit(text, r"grants? (?:offer|provide) up to "
                      r"(?:USD\s*|\$\s*)([\d,]+)", "Leaders cap")
        if cap:
            facts.append(f"Up to USD {cap}.")
        if re.search(r"return to Bulgaria for three years", text, re.I):
            facts.append("Recipients must return to Bulgaria for three years.")
    elif key == "humphrey":
        facts.append("US leadership development for mid-career professionals.")
        if re.search(r"full.time professional experience", text, re.I):
            facts.append("Full-time professional experience is required.")
    elif key == "thanks":
        facts.append("US graduate study through Thanks to Scandinavia.")
    elif key == "law":
        facts.append("Tuition assistance for a Fordham Law LLM in New York.")
        rate = benefit(text, r"(\d+)\s*%\s*от (?:таксата|учебната такса)",
                       "Fordham tuition share")
        if rate:
            facts.append(f"Covers {rate}% of tuition.")
        if re.search(r"бакалавър", text, re.I):
            facts.append("Applicants need a bachelor’s degree.")
    elif key == "math":
        facts.append("Mathematics research in the US.")
        cap = benefit(benefits, r"monthly maintenance allowance of "
                      r"(?:USD\s*|\$\s*)([\d,]+)", "mathematics stipend")
        if cap:
            facts.append(f"Monthly maintenance of USD {cap}.")
    elif key == "court":
        facts.append("US placement for Sofia Regional Court interns.")
        if re.search(r"двумесечен стаж", text, re.I):
            facts.append("The placement lasts two months.")
        if re.search(r"пътуване.*издръжка.*виза", text, re.I):
            facts.append("Travel, maintenance and visa costs are supported.")
    elif key == "ftea":
        facts.append("Professional development in the US for teachers.")
        criteria = section(root, r"eligibility|applicant requirements")
        if re.search(r"secondary.level teachers", criteria, re.I):
            facts.append("For secondary-school teachers.")
        score = re.search(r"(?:TOEFL|iBT)[^\d]{0,40}(\d+)", criteria, re.I)
        if score:
            facts.append(f"TOEFL score requirement of {score[1]}.")
    elif key == "schuman":
        facts.append({
            "schuman-pre-doctoral": "Predoctoral US research on EU–US policy.",
            "schuman-postdoctoral": "Postdoctoral US research or lecturing.",
            "schuman-innovation": "US research on policy and technology.",
            "schuman-international-educator": (
                "US research for international-education professionals."
            ),
        }[track])
        if re.search(r"letter of affiliation", own, re.I):
            facts.append("A host affiliation is required.")
    elif key == "eta-host":
        facts.append("Bulgarian institutions host English teaching assistants.")
        hours = re.search(r"между (\d+) и (\d+) часа", text, re.I)
        if hours:
            facts.append(f"Teaching commitment of {hours[1]}–{hours[2]} hours "
                         "per week.")
        if re.search(r"безплатно жилище", text, re.I):
            facts.append("Hosts provide free housing.")
    elif key == "alumni":
        facts.append("Project support for Fulbright Bulgaria alumni.")
        limit = benefit(own or text, r"(?:€|EUR\s*)([\d,]+)\s*per project",
                        "alumni project cap")
        if limit:
            facts.append(f"Up to EUR {limit} per project.")
    elif key == "ngo":
        facts.append("US research for leaders of Bulgarian nonprofit groups.")
        stipend = re.search(r"издръжка в размер на ([\d ]+)\s*[–-]\s*"
                            r"([\d ]+) щатски долара", text, re.I)
        if stipend:
            low, high = amount(stipend[1]), amount(stipend[2])
            facts.append(f"Monthly maintenance of USD {low}–{high}.")
    elif key == "mba-alias":
        facts.append("Funding for the University of Oklahoma MBA programme.")
    elif key == "journalists":
        facts.append("US training for practicing journalists.")
        criteria = section(root, r"критерии за подбор|изисквания")
        level = re.search(r"\b([A-C][12])\b", criteria, re.I)
        if level:
            facts.append(f"English proficiency at {level[1]} level.")
        if re.search(r"една година професионален", criteria, re.I):
            facts.append("At least one year of professional experience.")
    elif key.startswith("fis"):
        facts.append("Fulbright International Seminar in Bulgaria.")
    else:
        raise AdapterError("Unknown programme mapping")
    return " ".join(facts)


ROUTE_ALIASES = {
    "/en/visiting-scholar-grants-bg/": "scholar",
    "/en/graduate-students-usa/": "graduate-us",
    "/en/sofijski-rajonen-sad/": "court",
    "/en/media-literacy-for-teachers/": "ftea",
    "/en/opportunity-fund-bulgaria/": "opportunity-funds",
    "/en/konkurs-opportunity-funds-bulgaria/": "opportunity-funds",
    "/alumni-grants/": "alumni",
}
INVENTORIES = ("home", "entry", "outgoing", "incoming", "other",
               "news", "conferences")
PROGRAMMES = {item["key"] for item in TRACKS}
CATALOGUE = {urlsplit(url).path: key for key, url in PAGES.items()}
CATALOGUE.update(ROUTE_ALIASES)
REPORTS = {"open2023", "open2024", "media2023", "digital2020",
           "fis2022-review", "info-sessions"}
NON_PROGRAMME = {
    "/en/advisory-services/", "/en/alumni-achievements/", "/en/about-us/",
    "/en/grantees/", "/en/contacts/", "/en/resources-for-us-grantees/",
    "/stipendianti/", "/en/fulbright-bulgarian-nominees-2026-27/",
    "/en/orientation-for-us-grantees/",
    "/en/wrap-up-seminar-for-us-grantees-2022/",
}
CALL = re.compile(
    r"\b(?:call for (?:applications?|proposals?|participants?)|apply now|"
    r"applications? (?:are )?(?:now )?open|accepting applications?|"
    r"applications? (?:deadline|close)|registration (?:is )?(?:now )?open|"
    r"submit (?:an?|your) application|apply (?:by|until)|"
    r"open competition|apply for (?:the |a )?)"
    r"|кандидатствайте|отворен конкурс|срок за кандидатстване",
    re.I,
)
PROPOSAL = re.compile(
    r"\b(?:grants?|scholarships?|fellowships?|internships?|awards?|"
    r"competition|training|courses?|seminars?|advising|opportunit(?:y|ies))\b"
    r"|стипенди|обучен|конкурс|стаж|семинар",
    re.I,
)
EXCLUDED = re.compile(
    r"(?:^|/)(?:privacy(?:-policy)?|terms(?:-of-use)?|cookie-policy|"
    r"contacts?|about-us|grantees|alumni-achievements|wp-admin|wp-json|"
    r"wp-content|wp-includes|login|author|tag|category|feed|attachment|"
    r"apply|application-form|registration-form|donate|donations?|gallery|"
    r"политика|условия)(?:/|$)|\.(?:pdf|zip|jpg|png|docx?|xlsx?)$",
    re.I,
)


def public_path(url):
    """Allow only public HTML paths and ordinary listing pagination."""
    parts = urlsplit(url)
    return (
        parts.scheme == "https" and parts.netloc == "www.fulbright.bg"
        and re.fullmatch(r"/[a-zA-Z0-9_/-]+", parts.path)
        and not EXCLUDED.search(parts.path)
        and not parts.fragment
        and (not parts.query or re.fullmatch(
            r"et_blog(?:=1)?|(?:paged|page)=\d+", parts.query
        ))
    )


def canonical_link(url, href):
    if not href.strip():
        return None
    try:
        parts = urlsplit(urljoin(url, href.strip()))
    except ValueError:
        return None
    if (parts.scheme != "https"
            or parts.netloc not in {"www.fulbright.bg", "fulbright.bg"}):
        return None
    path = parts.path.rstrip("/") + "/"
    target = urlunsplit(("https", "www.fulbright.bg", path, parts.query, ""))
    if not public_path(target):
        return None
    alias = CATALOGUE.get(path)
    return PAGES[alias] if alias and not parts.query else target


def page_number(url, key):
    """Identify aliases of the same listing cursor, including page one."""
    parts = urlsplit(url)
    base = urlsplit(PAGES[key]).path
    if parts.path == base:
        match = re.fullmatch(r"(?:paged|page)=(\d+)", parts.query)
        number = int(match[1]) if match else 1
    else:
        match = re.fullmatch(re.escape(base) + r"page/(\d+)/", parts.path)
        if not match or parts.query.startswith(("page=", "paged=")):
            raise AdapterError("Pagination outside listing")
        number = int(match[1])
    if number < 1:
        raise AdapterError("Invalid listing cursor")
    return number


def pages_from(root, url, key, bad):
    """Follow numbered and forward links within this listing only."""
    current = page_number(url, key)
    targets = {}
    for node in root.walk():
        if node.tag not in {"a", "link"}:
            continue
        rel = node.attrs.get("rel", "").lower().split()
        heading = node.text().strip(" «»‹›←→")
        if ("prev" in rel or node.has("prev") or node.has("previous")
                or re.fullmatch(r"newer (?:entries|posts)|previous page|"
                                r"предишна страница", heading, re.I)):
            continue
        forward = ("next" in rel or node.has("next")
                   or re.fullmatch(
                       r"older (?:entries|posts)|next page|следваща страница",
                       heading, re.I,
                   ))
        numbered = node.has("page-numbers") and heading.isdecimal()
        if not forward and not numbered:
            continue
        href = node.attrs.get("href", "")
        if not href and not forward and node.has("current"):
            continue
        target = canonical_link(url, href)
        try:
            if not target:
                raise AdapterError("Unsupported pagination link")
            number = page_number(target, key)
            if forward and number != current + 1:
                raise AdapterError("Repeated or skipped forward cursor")
            if numbered and number != int(heading):
                raise AdapterError("Inconsistent numbered page")
        except (AdapterError, ValueError) as error:
            page_failure(url, error, bad)
            continue
        if number > current:
            if forward or number not in targets:
                targets[number] = target
    return targets


def links_from(root, url, key, bad):
    """Discover relevant calls from navigation and call-bearing news cards."""
    links = set()
    body = article(root)
    if key in {"news", "conferences"}:
        cards = (nodes(body, "article", "et_pb_post")
                 or nodes(body, "article") or nodes(body, "div", "et_pb_post"))
        if not cards:
            raise AdapterError("Missing listing cards")
        for card in cards:
            headings = [node for node in card.walk()
                        if node.tag in ("h2", "h3", "h4")]
            candidates = [link for heading in headings
                          for link in nodes(heading, "a")]
            if not candidates:
                candidates = nodes(card, "a")
            label = card.text()
            title = headings[0].text() if headings else ""
            if re.search(r"\b(?:nominees|awardees|winners|recap|report|"
                         r"alumni news|orientation|information session|"
                         r"info session)\b", title, re.I):
                continue
            if (key == "news" and not card.has("category-grants")
                    and not CALL.search(label)
                    and not re.search(_CLOSING, label, re.I)
                    and not PROPOSAL.search(title)):
                continue
            if not candidates:
                record_gap(url, "Missing listing card destination", bad)
                continue
            href = candidates[0].attrs.get("href", "")
            links.add((href, label))
    else:
        configured = script_links(root, url, bad)
        for item in modules(root):
            for anchor in nodes(item, "a"):
                label = anchor.text()
                if re.fullmatch(r"read more|learn more|more info|", label,
                                re.I):
                    label = item.text()
                links.add((anchor.attrs.get("href", ""), label))
            if item.has("et_clickable"):
                for name in item.attrs.get("class", "").split():
                    for target in configured.get(name, ()):
                        links.add((target, item.text()))
        menus = [*nodes(root, "nav"), *nodes(root, "ul", "menu")]
        for container in [body, *menus]:
            for anchor in nodes(container, "a"):
                links.add((anchor.attrs.get("href", ""), anchor.text()))
    for href, label in sorted(links):
        selected = key in {"news", "conferences"}
        if not href or href.startswith(("#", "mailto:", "tel:")):
            if selected:
                record_gap(url, "Missing public listing destination", bad)
            continue
        target = canonical_link(url, href)
        if not target:
            if selected:
                record_gap(url, "Unsupported listing destination", bad)
            continue
        path = urlsplit(target).path
        if path in NON_PROGRAMME:
            continue
        if target == url or urlsplit(target).query:
            if selected:
                record_gap(url, "Invalid listing card destination", bad)
            continue
        mapped = CATALOGUE.get(path)
        if mapped in INVENTORIES or re.search(r"/page/\d+/$", path):
            if selected:
                record_gap(url, "Listing card points to an inventory", bad)
            continue
        if selected or mapped in PROGRAMMES or mapped in REPORTS:
            yield target
        elif CALL.search(label) or (key in INVENTORIES and PROPOSAL.search(
                label + " " + path.replace("-", " ")
        )):
            yield target


def check_policy(root, path):
    """Stop only on an explicit restriction on this collection."""
    text = root.text()
    if re.search(
        r"(?:automated (?:access|collection|requests?|scraping|crawling)|"
        r"web scraping|scraping of (?:this|the) (?:site|website))"
        r"\s+(?:is|are)\s+(?:strictly\s+)?(?:prohibited|forbidden|"
        r"not permitted|not allowed)|"
        r"(?:do not|must not|may not)\s+(?:scrape|crawl) this (?:site|website)"
        r"|(?:prohibit(?:ed)?|forbid(?:den)?|not allow(?:ed)?)\s+"
        r"(?:the use of )?(?:automated (?:access|requests?|collection)|"
        r"web crawlers?|scraping)|"
        r"(?:забранен[оиа]?|не (?:се допуска|е разрешено))\s+"
        r"(?:е\s+)?(?:автоматизирано(?:то)?|автоматично(?:то)?)\s+"
        r"(?:събиране|извличане|обхождане|заявки|достъп)|"
        r"автоматизиран[аои](?:то|ят|те)?\s+"
        r"(?:събиране|извличане|обхождане|заявки|достъп)"
        r"(?: на данни)?\s+(?:е|са)\s+забранен[оиа]?",
        text, re.I,
    ):
        raise Blocked(f"Publisher prohibits automated collection at {path}")


def read_page(client, url, inventory, stats):
    document, headers = client.get(url, inventory=inventory)
    path = urlsplit(url).path
    if headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
        raise AdapterError("Unexpected content type at " + path)
    root = PublisherHTML(document).root
    check_policy(root, path)
    if not re.search(r"</body\s*>.*?</html\s*>", document, re.I | re.S):
        raise AdapterError("Incomplete HTML at " + path)
    stats["inventory_pages" if inventory else "detail_pages"] += 1
    return root


def api_programme(client, api, url, stats):
    """Use a published page only when the advertised API confirms its URL."""
    if api not in {WEBSITE_URL + "wp-json/", WEBSITE_URL + "en/wp-json/"}:
        return None
    slug = urlsplit(url).path.strip("/").split("/")[-1]
    endpoint = api + "wp/v2/pages?slug=" + slug
    for target in (api, endpoint):
        try:
            client.rules.check(target)
        except Blocked:
            return None
        try:
            text, headers = client.get(target, inventory=target == api)
        except RuntimeError as error:
            if str(error).startswith(("HTTP 404 at ", "HTTP 410 at ")):
                return None
            raise
        if headers.get_content_type() != "application/json":
            return None
        data = json.loads(text)
        if target == api:
            stats["inventory_pages"] += 1
            if not isinstance(data, dict) or not isinstance(data.get("routes"), dict):
                raise AdapterError("Invalid WordPress route index")
            route = data["routes"].get("/wp/v2/pages", {})
            if not isinstance(route, dict) or not isinstance(
                    route.get("endpoints", []), list):
                raise AdapterError("Invalid WordPress page endpoints")
            endpoints = route.get("endpoints", [])
            if any(not isinstance(item, dict)
                   or not isinstance(item.get("args", {}), dict)
                   or not isinstance(item.get("methods", []), list)
                   for item in endpoints):
                raise AdapterError("Invalid WordPress route arguments")
            if not any("slug" in item.get("args", {}) and
                       "GET" in item.get("methods", [])
                       for item in endpoints):
                return None
    stats["detail_pages"] += 1
    if not isinstance(data, list) or len(data) != 1:
        return None
    page = data[0]
    if not isinstance(page, dict) or not isinstance(page.get("link"), str):
        raise AdapterError("Invalid WordPress page")
    if (page.get("status") != "publish" or page.get("slug") != slug
            or canonical_link(url, page.get("link", "")) != url):
        return None
    content = page.get("content", {})
    if not isinstance(content, dict) or not isinstance(
            content.get("rendered"), str):
        raise AdapterError("Invalid WordPress page content")
    if content.get("protected") or not content.get("rendered"):
        return None
    root = PublisherHTML("<main>" + content["rendered"] + "</main>").root
    check_policy(root, urlsplit(url).path)
    text = primary(root)
    if "[et_pb_" in text:
        clean = re.sub(r"\[/?et_pb_\w+\b[^\]]*\]", " ", content["rendered"])
        root = PublisherHTML("<main>" + clean + "</main>").root
        text = primary(root)
    if (not text or "[et_pb_" in text or not PROPOSAL.search(text)
            or not (CALL.search(text) or explicit_closure(text)
                    or re.search(_CLOSING, text, re.I))):
        return None
    if (url == PAGES["leaders"] and not re.search(
            r"Bulgarian Leaders|graduate study|graduate degree", text, re.I)):
        return None
    print("WordPress programme", urlsplit(url).path, flush=True)
    return root


def record_gap(url, reason, bad):
    """Keep local coverage gaps until all independent routes are checked."""
    print("Unresolved page", urlsplit(url).path, reason, flush=True)
    bad.setdefault(url, reason)


def page_failure(url, error, bad):
    """Continue only for local failures. Propagate publisher-wide stops."""
    if isinstance(error, (Blocked, rate_limit.CollectionStopped)):
        raise error
    if str(error).startswith((
            "HTTP 429 at ", "Publisher requests deferred until ")):
        raise error
    reason = (str(error) if isinstance(error, RuntimeError)
              else type(error).__name__)
    record_gap(url, reason, bad)


def get_data(client, stats, prior, records, window):
    """Traverse all listings and accumulate verified tracks by identity."""
    pending = deque((PAGES[key], key) for key in INVENTORIES)
    conflicts = set()
    discovered = set()
    bad = {}
    cursors = {(key, 1) for key in INVENTORIES}
    listing_cards = {}
    api = None
    while pending:
        window.check()
        url, key = pending.popleft()
        try:
            root = read_page(client, url, True, stats)
        except (RuntimeError, ValueError, LookupError, TypeError) as error:
            page_failure(url, error, bad)
            continue
        window.check()
        if key == "home":
            api = next((node.attrs.get("href") for node in nodes(root, "link")
                        if "https://api.w.org/" in node.attrs.get("rel", "")), None)
        try:
            targets = pages_from(root, url, key, bad)
        except (ValueError, LookupError, AdapterError) as error:
            page_failure(url, error, bad)
            targets = {}
        window.check()
        for number, target in sorted(targets.items()):
            if (key, number) not in cursors:
                cursors.add((key, number))
                pending.append((target, key))
        try:
            routes = set(links_from(root, url, key, bad))
            if key not in {"news", "conferences"} and not routes:
                raise AdapterError("Unreadable programme directory")
            if key in {"news", "conferences"}:
                cards = listing_cards.setdefault(key, set())
                if routes and routes <= cards:
                    record_gap(url, "Repeated listing contents", bad)
                cards.update(routes)
            discovered.update(routes)
        except (AdapterError, ValueError, LookupError, TypeError) as error:
            page_failure(url, error, bad)
    for key in INVENTORIES:
        window.check()
        numbers = {n for listing, n in cursors if listing == key}
        if len(numbers) != max(numbers):
            record_gap(PAGES[key], "Missing listing page", bad)
    # Direct official programme pages can remain current after a menu change.
    direct = {PAGES[key] for key in PROGRAMMES if not key.startswith("fis")}
    for record in prior:
        window.check()
        target = canonical_link(WEBSITE_URL, record["url"])
        if not target:
            record_gap(WEBSITE_URL, "Unsupported previous programme route",
                       bad)
            continue
        direct.add(target)
    queued = discovered | direct
    pending = deque(sorted(queued))
    removed = set()
    deferred = {}
    while pending or deferred:
        window.check()
        if not pending:
            target = next(iter(deferred))
            client.limiter.retry_at = max(client.limiter.retry_at,
                                          deferred[target])
            pending.append(target)
        url = pending.popleft()
        client.deferred_retry = url in deferred
        key = CATALOGUE.get(urlsplit(url).path, "dynamic")
        try:
            root = None
            if key == "leaders" and url in discovered and url not in deferred:
                root = api_programme(client, api, url, stats)
            if root is None:
                root = read_page(client, url, False, stats)
        except (RuntimeError, ValueError, LookupError, TypeError) as error:
            if str(error).startswith(("HTTP 500 at ", "HTTP 502 at ",
                                      "HTTP 503 at ", "HTTP 504 at ")):
                if url not in deferred:
                    deferred[url] = time.time() + 120
                    print("Deferred detail", urlsplit(url).path, flush=True)
                    continue
                del deferred[url]
                try:
                    root = (api_programme(client, api, url, stats)
                            if key != "leaders" else None)
                except (RuntimeError, ValueError, LookupError,
                        TypeError) as fallback_error:
                    page_failure(url, fallback_error, bad)
                    continue
                if root is None:
                    page_failure(url, error, bad)
                    continue
            elif (url not in discovered and str(error) in {
                    f"HTTP 404 at {urlsplit(url).path}",
                    f"HTTP 410 at {urlsplit(url).path}"}):
                removed.add(url)
                deferred.pop(url, None)
                continue
            else:
                deferred.pop(url, None)
                page_failure(url, error, bad)
                continue
        deferred.pop(url, None)
        try:
            window.check()
            extract_tracks(key, url, root, records, conflicts, window)
        except (AdapterError, ValueError, LookupError, TypeError) as error:
            page_failure(url, error, bad)
        window.check()
        try:
            for target in links_from(root, url, key, bad):
                discovered.add(target)
                if target not in queued:
                    queued.add(target)
                    pending.append(target)
        except (AdapterError, ValueError, LookupError, TypeError) as error:
            page_failure(url, error, bad)
    for url in sorted(removed):
        window.check()
        if url in discovered:
            record_gap(url, "Linked programme unavailable", bad)
            continue
        print("Unlinked programme removed", urlsplit(url).path, flush=True)
    if bad:
        url, reason = next(iter(bad.items()))
        path = urlsplit(url).path
        raise AdapterError(
            f"Incomplete scan on {len(bad)} pages, {path}: {reason}"
        )
    if not records:
        raise AdapterError("Empty Fulbright Bulgaria inventory")
    return list(records.values())


def course_schedule_end(card):
    """Read the last actual calendar day from a complete explicit schedule."""
    match = re.search(r"\b\d+\s+days?\s*[:–-]?\s*(.+?\b20\d{2})\b",
                      card, re.I)
    if not match:
        return None
    if not match:
        return None
    schedule = match[1]
    years = re.findall(r"\b20\d{2}\b", schedule)
    if len(years) != 1:
        return None
    year = int(years[0])
    body = schedule[: schedule.rfind(years[0])].strip(" ,")
    months = {**_MONTHS, "sept": 9}
    months.update({key[:3]: value for key, value in _MONTHS.items()})
    names = "|".join(sorted(months, key=len, reverse=True))
    # A month-only edition remains eligible throughout its stated month.
    if re.fullmatch(names, body, re.I):
        month = months[body.lower()]
        return (year, month), match[0]
    dates = []
    rest = body
    for part in list(
        re.finditer(
            r"\b(" + names + r")\.?\s+(\d{1,2}(?:\s*[-–,]\s*\d{1,2})*)",
            body,
            re.I,
        )
    ):
        try:
            dates.extend(
                datetime(year, months[part[1].lower()], int(day)).date()
                for day in re.findall(r"\d+", part[2])
            )
        except (ValueError, KeyError):
            return None
        rest = rest.replace(part[0], "", 1)
    if not dates:
        part = re.fullmatch(
            r"(\d{1,2}(?:\s*[-–,]\s*\d{1,2})*)\s+(" + names + r")\.?",
            body,
            re.I,
        )
        if not part:
            return None
        try:
            dates = [
                datetime(year, months[part[2].lower()], int(day)).date()
                for day in re.findall(r"\d+", part[1])
            ]
        except (ValueError, KeyError):
            return None
        rest = ""
    if rest.strip(" ,"):
        return None
    return max(dates), match[0]


def course_rows(key, url, root, now):
    """Match each real edition to its own fee and schedule."""
    items = modules(root)
    cards = [(index, item.text()) for index, item in enumerate(items)
             if item.has("et_pb_blurb")
             and re.search(r"\b(?:PMP|CAPM|PMI.ACP|training|course)\b",
                           item.text(), re.I)
             and re.search(r"\b20\d{2}\b", item.text())]
    if not cards:
        cards = [(index, item.text()) for index, item in enumerate(items)
                 if re.search(r"\b\d+\s+days?\s*[:–-]?\s*\w+", item.text(),
                              re.I) and re.search(r"\b20\d{2}\b", item.text())]
    if not cards:
        raise AdapterError("Missing course edition cards")
    failed = False
    for index, text in cards:
        try:
            yield course_row(key, url, items, index, text, now)
        except (AdapterError, ValueError, LookupError, TypeError):
            failed = True
    if failed:
        raise AdapterError("Unreadable course edition")


def course_row(key, url, items, index, text, now):
    schedule = course_schedule_end(text)
    if not schedule:
        raise AdapterError("Unreadable course schedule")
    end, period = schedule
    month = re.search(_MONTH, period, re.I)[0].lower()
    month = datetime(2000, _MONTHS[month], 1).strftime("%B").lower()
    year = end[0] if isinstance(end, tuple) else end.year
    identity = f"{key}-course-{year}-{month}"
    title = "PMP/CAPM" if key == "pmp" else "PMI-ACP"
    profile = next((p for p in TRACKS if p["track"] == identity), None)
    if not profile:
        profile = {
            "track": identity, "key": key,
            "title": f"{title} training — {month.title()} {year}",
            "categories": ["training"], "hosts": ["BG"],
            "kind": "opportunity", "language": "en",
        }
    following = items[index + 1].text() if index + 1 < len(items) else ""
    label = following.strip(" .!")
    today = now.astimezone(SOFIA).date()
    ended = (end < (today.year, today.month) if isinstance(end, tuple)
             else end < today)
    if (ended
            or currently_closed(text, text, today)
            or re.search(r"\b(?:fully booked|sold out|cancelled)\b|"
                         r"(?:course|edition|training) (?:is |was |"
                         r"has been )?completed\b", text, re.I)
            or re.fullmatch(r"fully booked|completed|sold out|cancelled|"
                            r"registration is closed", label, re.I)):
        return {"track": identity, "excluded": "ended edition",
               "deadline": deadline_for(key, text)}
    deadline = deadline_for(key, text)
    if expired(deadline, now):
        return {"track": identity, "excluded": "deadline",
               "deadline": deadline}
    fee = benefit(text, r"(?:€|EUR\s*)([\d,]+)", "course fee")
    facts = [f"{title} preparation in Sofia. {period}."]
    if fee:
        facts.append(f"Edition fee of EUR {fee}.")
        if re.search(r"VAT (?:incl|included)|incl(?:uding)?\.? VAT",
                     text, re.I):
            facts.append("VAT is included.")
        elif re.search(r"VAT excl|excluding VAT", text, re.I):
            facts.append("VAT is additional.")
    return row(profile, url, " ".join(facts), deadline, [], text, today)


def row(profile, url, summary, deadline, countries, text, today=None):
    title = profile["title"]
    year = programme_year(text)
    if year and year not in title:
        title += " " + year
    if profile["key"] == "opportunity-funds":
        year = re.search(r"\b(20\d{2})\s+Opportunity Funds\b", text, re.I)
        if year:
            title += " " + year[1]
    return {
        "track": profile["track"], "url": url, "title": title,
        "summary": summary, "deadline": deadline, "eligible": countries,
        "categories": profile["categories"], "hosts": profile["hosts"],
        "kind": profile["kind"], "language": profile["language"],
        "status": "open" if latest_notice(text, today) == "open" else "unknown",
    }


def seminar_ended(root, text, now):
    heading = " ".join(n.text() for n in nodes(article(root), "h1"))
    year = re.search(r"Fulbright International Seminar\s+(20\d{2})",
                     heading, re.I)
    if not year or int(year[1]) >= now.astimezone(SOFIA).year:
        return False
    if re.search(r"took place|we hosted|was held|round.up", text, re.I):
        return True
    return bool(re.search(rf"participate in the\s+{year[1]}\s+FIS", text, re.I)
                and re.search(rf"\bFIS\s+{year[1]}\s+enables", text, re.I))


def applicant_sections(key, root, profiles, text):
    """Keep each heading and its disclosure separate from shared notices."""
    if len(profiles) == 1:
        return text, {}
    labels = {p["track"]: TRACK_SECTIONS[p["track"]] for p in profiles}
    scopes = {}
    shared = []
    items = modules(root)
    if key == "alumni":
        # The next submission slot belongs to the whole numbered list.
        parts = re.split(r"(\b(?:the\s+)?next submission deadline\b)",
                         text, flags=re.I)
        shared.append(" ".join(parts[1:]))
        numbered = re.split(r"(?<!\d)\d+\)\s+(?=[A-Z])", parts[0])
        if len(numbered) > 1:
            shared.append(numbered[0])
            for item in numbered[1:]:
                title = re.match(r"[A-Za-z][A-Za-z &/-]{1,60}?"
                                 r"(?:award|grant)s?\b", item, re.I)
                if not title:
                    raise AdapterError("Unrecognised numbered alumni award")
                track = award_track(key, title[0], item, labels, profiles)
                if not track or track in scopes:
                    raise AdapterError("Ambiguous alumni award")
                scopes[track] = item
            return " ".join(shared), scopes
        shared.clear()

    for index, item in enumerate(items):
        if (item.has("et_pb_toggle") and index
                and items[index - 1].has("et_pb_blurb")):
            continue
        block = item.text()
        if (index + 1 < len(items) and item.has("et_pb_blurb")
                and items[index + 1].has("et_pb_toggle")):
            block += " " + items[index + 1].text()
        tracks = set()
        for node in item.walk():
            if node.tag not in ("h2", "h3", "h4", "h5"):
                continue
            track = award_track(key, node.text(), block, labels, profiles)
            if track:
                tracks.add(track)
        if len(tracks) > 1:
            raise AdapterError("Mixed applicant sections")
        if tracks:
            track = tracks.pop()
            scopes[track] = scopes.get(track, "") + " " + block
        else:
            shared.append(block)
    if not scopes:
        raise AdapterError("Missing applicant sections")
    return " ".join(shared), scopes


def award_track(key, title, block, labels, profiles):
    """Only award headings with applicant evidence can introduce variants."""
    if re.search(r"amounts?|benefits?|allowances?|funding|eligibility|"
                 r"requirements?|how to apply|grants? for (?:US|Bulgarian)"
                 r" citizens", title, re.I):
        return None
    matches = [name for name, label in labels.items()
               if re.search(label, title, re.I)]
    if len(matches) > 1:
        raise AdapterError("Ambiguous applicant heading")
    if matches:
        return matches[0]
    if (key in {"schuman", "scholar-us", "graduate-us", "alumni"}
            and re.search(r"\b(?:awards?|grants?)\b", title, re.I)
            and not re.search(r"grant for scholars in mathematics", title, re.I)
            and (CALL.search(block) or re.search(_CLOSING, block, re.I)
                 or re.search(r"\b(?:applicants?|candidates?)\s+"
                              r"(?:must|may|should|can|are eligible)\b",
                              block, re.I))):
        return add_variant(key, title, profiles)
    return None


def add_variant(key, title, profiles):
    """Use a stable variant key derived from the programme and award name."""
    name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not name or len(name) > 85:
        raise AdapterError("Unrecognised applicant section")
    identity = f"{key}-{name}"
    if not any(item["track"] == identity for item in profiles):
        profiles.append({
            "track": identity, "key": key, "title": title,
            "categories": ["grants"], "hosts": [],
            "kind": "opportunity", "language": "en",
        })
    return identity


def known_rows(key, url, root, now):
    text = primary(root)
    if key in {"pmp", "agile"}:
        yield from course_rows(key, url, root, now)
        return
    profiles = [track for track in TRACKS if track["key"] == key]
    if not text:
        raise AdapterError("Missing programme content")
    shared, scopes = applicant_sections(key, root, profiles, text)
    common_deadline = deadline_for(key, shared)
    if key == "thanks" and not common_deadline:
        for item in modules(root):
            if re.match(r"^deadline\s*:", item.text(), re.I):
                common_deadline = deadline_for(key, item.text())
                break
        if not common_deadline:
            common_deadline = deadline_for(key, section(root, r"^deadline:?$"))
    reason = closed_programme(root, shared, common_deadline, now)
    today = now.astimezone(SOFIA).date()
    if scopes:
        reason = None
        if currently_closed(shared[:650], shared, today):
            reason = "closed"
    if key.startswith("fis") and seminar_ended(root, text, now):
        reason = "past seminar"
    failed = False
    for profile in profiles:
        try:
            yield applicant_row(profile, url, root, text, shared, scopes,
                                common_deadline, reason, today, now)
        except (AdapterError, ValueError, LookupError, TypeError) as error:
            failed = True
            print("Invalid applicant track", profile["track"],
                  type(error).__name__)
    if failed:
        raise AdapterError("Unreadable applicant track")


def applicant_row(profile, url, root, text, shared, scopes, common_deadline,
                  reason, today, now):
    key = profile["key"]
    track = profile["track"]
    label = TRACK_SECTIONS.get(track)
    own = scopes.get(track, "")
    if reason and not own:
        return {"track": track, "excluded": reason,
               "deadline": common_deadline,
               "period": programme_year(shared)}
    if label and not own:
        return {"track": track, "excluded": "removed track"}
    own_deadline = deadline_for(key, own)
    deadline = own_deadline or common_deadline
    reason_for_track = reason
    if reason == "closed" and own and not currently_closed(
            shared[:650], shared + " " + own, today):
        reason_for_track = None
        if not own_deadline and expired(deadline, now):
            deadline = None
    if expired(deadline, now):
        return {"track": track, "excluded": "deadline", "deadline": deadline,
                "period": programme_year(own or shared)}
    if reason_for_track or currently_closed(own, own, today):
        return {"track": track,
               "excluded": reason_for_track or "track closure",
               "deadline": deadline,
               "period": programme_year(own or shared)}
    if not label and own:
        summary = "An applicant track offered by Fulbright Bulgaria."
        if key == "alumni":
            summary = "Project support for Fulbright Bulgaria alumni."
    else:
        summary = summary_for(profile, root, own, text)
    countries = applicant_countries(key, track, own, shared + " " + own)
    return row(profile, url, summary, deadline, countries, own or shared, today)


def dynamic_row(url, root, now):
    """Require a genuine applicant call and a named programme on the leaf."""
    text = primary(root)
    heading = nodes(article(root), "h1")
    if not heading:
        heading = nodes(article(root), "h2")
    title = heading[0].text() if heading else ""
    if not text:
        raise AdapterError("Missing programme content")
    if (not CALL.search(text) and not re.search(_CLOSING, text, re.I)
            and not explicit_closure(text)):
        return None
    if not title:
        raise AdapterError("Missing programme heading")
    deadline = deadline_for("dynamic", text)
    identity = "call-" + urlsplit(url).path.strip("/").replace("/", "-")
    reason = closed_programme(root, text, deadline, now)
    if reason:
        return {"track": identity, "excluded": reason, "deadline": deadline,
                "period": programme_year(text)}
    if re.search(r"nominees|awardees|winners|recap|report|alumni news|"
                 r"orientation|information session|info session", title, re.I):
        return None
    category = "other"
    for pattern, kind in (
        (r"internship|стаж", "internships"),
        (r"scholarship|стипенди", "scholarships"),
        (r"fellowship", "fellowships"),
        (r"grant|funding|award", "grants"),
        (r"seminar|course|training|обучен|семинар", "training"),
        (r"competition|конкурс", "competitions"),
    ):
        if re.search(pattern, title, re.I):
            category = kind
            break
    lang = "bg" if re.search(r"[А-Яа-я]", title) else "en"
    profile = {
        "track": identity, "key": "dynamic", "title": title,
        "categories": [category], "hosts": [],
        "kind": "opportunity", "language": lang,
    }
    facts = ["Fulbright Bulgaria publishes the application requirements."]
    if re.search(r"students?|студенти", text[:600], re.I):
        facts.append("The announcement addresses students.")
    if re.search(r"researchers?|изследователи", text[:600], re.I):
        facts.append("The announcement addresses researchers.")
    return row(profile, url, " ".join(facts), deadline, [], text,
               now.astimezone(SOFIA).date())


def extract_tracks(key, url, root, records, conflicts, window):
    """Keep independent tracks even if a later section cannot be parsed."""
    now = datetime.now(timezone.utc)
    if key in PROGRAMMES:
        rows = known_rows(key, url, root, now)
    else:
        extra = dynamic_row(url, root, now)
        rows = [extra] if extra else []
    conflict = False
    for item in rows:
        window.check()
        identity = item["track"]
        if identity in conflicts:
            continue
        if identity in records and records[identity] != item:
            conflicts.add(identity)
            del records[identity]
            conflict = True
            continue
        records[identity] = item
    if conflict:
        raise AdapterError("Conflicting applicant tracks")
