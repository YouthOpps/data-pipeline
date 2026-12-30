"""Actual RTU doctoral awards, mobility grants and postdoctoral calls."""

from datetime import date, datetime, timedelta, timezone
import hashlib
from html.parser import HTMLParser
import re
from zoneinfo import ZoneInfo
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit

from common.data_source import _expiry
from common.robots import Blocked

SOURCE_ID = "lv-riga-technical-university"
SOURCE_URL = (
    "https://www.rtu.lv/en/studies/doctoral-studies/scholarships-and-grants"
)
WEBSITE_URL = "https://www.rtu.lv/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "LV"
PUBLISHER_TYPE = "university"
ATTRIBUTION = "Riga Technical University"
LATEST_DAY = timezone(timedelta(hours=-12))


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class AdapterError(ValueError):
    pass


class Node:
    """Retain publisher structure and text, excluding scripts and navigation."""

    def __init__(self, tag="", attrs=(), parent=None):
        self.tag, self.attrs, self.parent = tag, dict(attrs), parent
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        parts = [x.text() if isinstance(x, Node) else x for x in self.children]
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()


class PublisherHTML(HTMLParser):
    """Read the actual page content and complete outer funding accordions."""

    def __init__(self, document, *, challenge_only=False):
        super().__init__(convert_charrefs=True)
        self.root, self.complete = Node(), False
        self.stack = [self.root]
        self.feed(document)
        blocks = [
            n
            for n in self.root.walk()
            if n.has_class("uce-iframe-content-container")
        ]
        if len(blocks) == 1:
            visible = blocks[0].text()
        else:
            visible = " ".join(
                n.text()
                for n in self.root.walk()
                if n.tag in ("title", "h1", "h2")
            )
            if not visible and len(self.root.text()) <= 2000:
                visible = self.root.text()
        if re.search(
            r"(?i)verify (?:that )?you are human|access denied|request rejected|"
            r"just a moment\.\.\.|/cdn-cgi/challenge-platform/|"
            r"requête non autorisée|impossible d['’]accéder à la page demandée|"
            r"checking your browser|complete (?:the )?(?:captcha|security check)",
            visible,
        ) or "/cdn-cgi/challenge-platform/" in document:
            raise Blocked("Publisher returned a visible access challenge")
        if any(n.tag == "input" and n.attrs.get("type") == "password"
               for n in self.root.walk()):
            raise Blocked("Publisher login required")
        if challenge_only:
            return
        if len(blocks) != 1 or not self.complete:
            raise AdapterError(
                "Incomplete or changed publisher content", "parse"
            )
        self.content = blocks[0]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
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

    def handle_endtag(self, tag):
        if tag == "html":
            self.complete = True
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_data(self, value):
        self.stack[-1].children.append(value)


def required(text, *phrases):
    """Fail rather than publish stale facts after the source changes."""
    for phrase in phrases:
        if phrase.casefold() not in text.casefold():
            raise AdapterError("Funding terms changed: " + phrase, "parse")


def match(text, expression):
    found = re.search(expression, text, re.IGNORECASE)
    if found is None:
        raise AdapterError("Required funding fact is missing", "parse")
    return found


def funding_record(
    title,
    url,
    identity,
    categories,
    eligibility,
    benefits,
    summary,
    evidence,
    kind="programme-overview",
):
    record = make_record(
        title,
        url,
        categories,
        kind=kind,
        method="publisher-funding-terms",
        host_countries=[] if "mobility" in identity else ["LV"],
        evidence=["Funding terms: " + url, *evidence],
    )
    record.update(
        id=hashlib.sha256(f"{SOURCE_ID}|{identity}".encode()).hexdigest()[:24],
        source_record_id=identity,
        attribution=ATTRIBUTION,
        eligibility=eligibility,
        benefits=benefits,
        summary=summary,
    )
    return record


def outer_panels(content):
    for node in content.walk():
        if not node.has_class("collapse-panel"):
            continue
        parent, nested = node.parent, False
        while parent is not content and parent is not None:
            if parent.has_class("collapse-panel"):
                nested = True
                break
            parent = parent.parent
        if not nested:
            yield node


def doctoral_records(content):
    records, seen = [], {}
    for panel in outer_panels(content):
        titles = [n.text() for n in panel.walk() if n.tag == "h6"]
        if not titles:
            raise AdapterError("Funding section has no title", "parse")
        title, text = titles[0], panel.text()
        if title in seen:
            if seen[title] != text:
                raise AdapterError("Conflicting funding section", "parse")
            continue
        seen[title] = text
        if re.search(r"faq|frequently asked", title, re.I):
            continue
        if "erasmus" in title.lower():
            continue
        if re.search(r"tuition.*discount", title, re.I):
            required(text, "self-funded", "not applicable", "RTU employees")
            eligibility = [
                (
                    "Self-funded doctoral students; state-funded places "
                    "and RTU employees excluded."
                ),
                (
                    "Publication and conference criteria depend on "
                    "doctoral year; supervisor and academic approvals "
                    "required."
                ),
            ]
            benefits = ["Full or partial tuition discount, per academic year."]
            summary = (
                "Annual full or partial doctoral tuition discounts for "
                "self-funded students meeting publication, conference and "
                "approval requirements; state-funded places and RTU "
                "employees are excluded. Apply to the faculty dean or "
                "institute/academy director. No exact deadline is "
                "published."
            )
            identity, categories = "doctoral-tuition-discount", [
                "scholarships"
            ]
        elif re.search(r"monthly.*scholarship", title, re.I):
            required(
                text,
                "state-funded",
                "no academic debts",
                "first ten working days",
                "Section 47(1)",
            )
            amount = match(
                text,
                r"monthly scholarship amount.*?is ([\d.,]+) EUR per month",
            )[1]
            eligibility = [
                (
                    "State-funded doctoral students without academic "
                    "debts and with required examinations completed."
                ),
                (
                    "Check the study-start rules and the stated "
                    "Section 47(1) exceptions for later entrants."
                ),
            ]
            benefits = [f"EUR {amount} per month."]
            summary = (
                f"Monthly doctoral scholarship of EUR {amount} for "
                f"qualifying state-funded students without academic "
                f"debts. Later entrants need the stated Higher Education "
                f"Law exceptions. Apply during the first ten working days "
                f"of each semester; no exact calendar deadline is "
                f"supplied."
            )
            identity, categories = "doctoral-monthly-scholarship", [
                "scholarships"
            ]
        elif re.search(r"submitted by|application deadline|apply by", text, re.I):
            notices = list(links(panel, SOURCE_URL, NOTICE_LINK))
            if len(notices) > 1 and "1.1.1.8/1/24/I/007" in text:
                raise AdapterError("Ambiguous doctoral notice links")
            url = notices[0] if notices else SOURCE_URL
            if "1.1.1.8/1/24/I/007" in text:
                records.append(erdf_record(title, text, url))
            elif not notices:
                raise AdapterError("Missing linked doctoral call")
            continue
        elif re.search(r"doctoral.*grant", title, re.I) and "CFLA" not in text:
            required(text, "not been announced", "doctoral student's salary")
            amount = match(
                text, r"approximately ([\d, ]+) EUR per academic year"
            )[1].strip()
            eligibility = [
                "Doctoral students; competition conditions vary by year.",
                (
                    "The publisher explicitly says the grant application "
                    "has not been announced."
                ),
            ]
            salary = match(text, r"~([\d, ]+) EUR must be used")[1].strip()
            research = match(text, r"~([\d, ]+) EUR can be used")[1].strip()
            benefits = [
                f"Approximately EUR {amount} per academic year.",
                (
                    f"Approximately EUR {salary} salary/social security "
                    f"and EUR {research} research/publicity allocation."
                ),
            ]
            summary = (
                f"RTU doctoral grant programme providing approximately "
                f"EUR {amount} annually for salary and research/publicity "
                f"costs. The publisher says applications have not been "
                f"announced; annual competition conditions vary. This is "
                f"a genuine funding programme, not a current open call."
            )
            identity, categories = "rtu-doctoral-grants", ["grants"]
        elif "5.2.1.1.i.0/2/24/I/CFLA/003" in text:
            required(
                text,
                "not been announced",
                "0.5",
                "at least 12 months",
                "5.2.1.1.i.0/2/24/I/CFLA/003",
            )
            amount = match(
                content.text(), r"ANM doctoral grant funds, (\d+) EUR"
            )[1]
            eligibility = [
                "Doctoral grant employment for at least 12 months at 0.5 FTE.",
                (
                    "Applications are explicitly not announced; old FAQ "
                    "dates are not current deadlines."
                ),
            ]
            benefits = [
                (
                    f"EUR {amount} per month for 0.5 FTE including "
                    f"employer social security."
                ),
                "Up to EUR 500 per month for research expenses.",
            ]
            required(text, "500 EUR per month")
            summary = (
                f"Recovery/Resilience doctoral programme: EUR {amount} "
                f"monthly including employer social security for at least "
                f"12 months at 0.5 FTE, plus up to EUR 500 monthly "
                f"research expenses. Applications are not announced; "
                f"historical FAQ dates do not establish a new call."
            )
            identity, categories = "rrm-5.2.1.1.i.0-2-24-I-CFLA-003", [
                "grants"
            ]
        else:
            raise AdapterError("Unreviewed funding section: " + title, "parse")
        records.append(
            funding_record(
                title,
                SOURCE_URL,
                identity,
                categories,
                eligibility,
                benefits,
                summary,
                [title],
            )
        )
    if not records and not any(links(content, SOURCE_URL, NOTICE_LINK)):
        raise AdapterError("No readable doctoral funding sections")
    return records


def erdf_record(title, text, url):
    required(
        text,
        "1.1.1.8/1/24/I/007",
        "RTU cooperation partners",
        "RIS3",
        "additional employment of at least 30%",
    )
    selection = match(text, r"announced (\w+) selection competition")[1]
    closing = match(text, CLOSING)
    deadline = closing_fields(closing)
    day, clock = deadline["deadline"], deadline["deadline_local_time"]
    amount = match(text, r"grant up to (\d+) EUR per month")[1]
    months = match(text, r"Grant duration: (\d+) - (\d+) months")
    record = funding_record(
        title + " — " + selection + " selection",
        url,
        "erdf-1.1.1.8-1-24-I-007-" + selection,
        ["grants"],
        [
            (
                "Doctoral students at RTU, Liepāja/Rezekne academies or "
                "cooperation partners; RIS3 research."
            ),
            (
                "50% employment plus at least 30% additional employment "
                "at RTU or a project partner."
            ),
        ],
        [
            (
                f"Up to EUR {amount} monthly: EUR 1300 salary/social "
                f"security and EUR 500 research."
            ),
            f"Duration {months[1]}–{months[2]} months.",
        ],
        (
            f"ERDF doctoral {selection} selection for "
            f"RTU/academy/cooperation-partner doctoral researchers in "
            f"RIS3 areas. Up to EUR {amount} monthly for "
            f"{months[1]}–{months[2]} months. Application deadline "
            f"{day} at {clock}."
        ),
        [
            "Project: 1.1.1.8/1/24/I/007",
            "Selection: " + selection,
            "Application deadline: " + closing[0],
        ],
        kind="opportunity",
    )
    required(text, "1300 EUR", "500 EUR")
    record.update(deadline)
    mark_closed(record, text)
    return record


def postdoc_record(content, url):
    text = content.text()
    required(
        text,
        "Latvian or foreign researchers",
        "doctoral degree not more than 10 years",
    )
    closing = match(
        text,
        (
            "deadline to prepare an application.*?is ([A-Za-z]+ \\d{1,2}, "
            "\\d{4}) (\\d{1,2}:\\d{2} [AP]M) \\(EET\\)"
        ),
    )
    local = datetime.strptime(
        closing[1] + " " + closing[2], "%B %d, %Y %I:%M %p"
    )
    deadline = local.isoformat(timespec="seconds") + "+02:00"
    access = match(
        text,
        (
            "deadline for the request access.*?is ([A-Za-z]+ \\d{1,2}, "
            "\\d{4}) (\\d{1,2}:\\d{2} [AP]M) \\(EET\\)"
        ),
    )
    round_number = match(text, r"regulations of the (\d+)(?:st|nd|rd|th) call")[1]
    cap = match(text, r"funding for a research application is EUR ([\d ]+)")[
        1
    ].strip()
    salary = match(text, r"gross salary EUR ([\d ]+) per month")[1].strip()
    required(text, "EUR 1000 per month", "710 euros", "24 months")
    record = funding_record(
        "RTU postdoctoral research grant — selection " + round_number,
        url,
        "postdoctoral-1.1.1.9-selection-" + round_number,
        ["fellowships", "grants"],
        [
            (
                "Latvian or foreign researchers with a doctoral degree "
                "obtained no more than 10 years before the selection "
                "deadline."
            ),
            (
                "Research in the stated RTU priority/RIS3 areas; "
                "application prepared in Latvian in POSTDOC."
            ),
        ],
        [
            f"Maximum EUR {cap} for up to 24 months.",
            (
                f"Gross monthly salary EUR {salary}, including taxes; EUR "
                f"1000 monthly unit costs and possible EUR 710 relocation "
                f"payment."
            ),
        ],
        (
            f"RTU postdoctoral selection {round_number}: Latvian or "
            f"foreign researchers within ten years of their doctorate; "
            f"priority research areas. Up to EUR {cap} for 24 months, "
            f"salary EUR {salary} monthly plus unit costs and possible "
            f"relocation support. Application deadline {closing[1]} "
            f"{closing[2]} EET; the earlier access-request milestone is "
            f"not the application deadline."
        ),
        ["Application: " + closing[0], "System-access request: " + access[0]],
        kind="opportunity",
    )
    record.update(
        deadline=deadline,
        deadline_timezone="EET",
        deadline_precision="minute",
        access_request_deadline_source=access[0],
    )
    record["status"] = (
        "open"
        if datetime.fromisoformat(deadline) > datetime.now(timezone.utc)
        else "expired"
    )
    mark_closed(record, text)
    return record


def state_record(content, url):
    text = content.text()
    required(
        text,
        "acceptance letter",
        "signed an agreement with Latvia",
        "completed at least one academic year",
    )
    year = match(text, r"for the (\d{4}/\d{4}) academic year")[1]
    record = funding_record(
        "Latvian State Scholarship via RTU — " + year,
        url,
        "latvian-state-scholarship-" + year,
        ["scholarships"],
        [
            (
                "Foreign students, researchers or teaching staff from the "
                "publisher-linked bilateral/reciprocal eligible "
                "countries; no complete country list is provided on this "
                "RTU page."
            ),
            (
                "Bachelor/first-level applicants need at least one "
                "completed academic year; RTU acceptance letter and "
                "stated admission process required."
            ),
        ],
        [
            (
                "Latvian state funding for study, research or "
                "summer-school participation at Latvian higher education "
                "institutions."
            )
        ],
        (
            f"Latvian State Scholarship {year} through RTU for qualifying "
            f"foreign applicants from bilateral/reciprocal countries. RTU "
            "acceptance documentation is required. Check the programme "
            "for the applicable application window."
        ),
        ["Academic year: " + year, "RTU acceptance letter required."],
    )
    # An academic year alone cannot date a call. Ignore historical windows.
    for closing in re.finditer(CLOSING, text, re.I):
        fields = closing_fields(closing)
        if fields["deadline"][:4] == year[:4]:
            if record["deadline"] and record["deadline"] != fields["deadline"]:
                raise AdapterError("Conflicting state scholarship deadlines")
            record.update(fields)
    mark_closed(record, text)
    return record


def mobility_record(content, url, route):
    text = content.text()
    identity = "mobility-" + route
    title = "RTU Erasmus+ " + route.replace("-", " ")
    categories = ["scholarships"]
    window = None
    if route == "staff-europe":
        categories = ["grants", "training"]
        required(
            text,
            "5 (five) working days",
            "March",
            "June",
            "September",
            "December",
            "grant is not paid for travel days",
        )
        eligibility = [
            (
                "RTU teaching or administrative staff; teaching/training "
                "mobility, not a conference-only trip."
            ),
            (
                "Annual application months: March, June, September and "
                "December; no exact deadline is stated."
            ),
        ]
        benefits = [
            (
                "Travel support and subsistence grant for at most five "
                "working days; no grant for nonworking travel days."
            )
        ]
        summary = (
            "RTU Erasmus+ teaching/training mobility grant for eligible "
            "staff, with travel support and up to five working days of "
            "funded activity. Conference-only training is unsupported; "
            "nonworking travel days are not funded. Apply in March, June, "
            "September or December; no exact current deadline is stated."
        )
    else:
        if "traineeship" in route:
            categories.append("internships")
        grade = match(text, r"(?:average|grade).{0,80}?([0-9][.,][0-9]+)")[1]
        window = match(text, r"([A-Za-z]+ \d{1,2} and [A-Za-z]+ \d{1,2})")[1]
        required(text, "academic debts", "partly cover")
        world = identity.endswith("world")
        eligibility = [
            (
                f"RTU students without academic debts; weighted average "
                f"at least {grade} and the stated language/mobility "
                f"objective requirements."
            ),
            (
                "At least bachelor semester three; master's students."
                if world
                else (
                    "At least bachelor semester three or master's "
                    "semester two."
                )
            ),
        ]
        benefits = [
            (
                "Mobility scholarship partly covers extra overseas "
                "living/mobility costs; additional funding may be needed."
            )
        ]
        if "traineeship" in identity:
            required(
                text,
                "academic leave",
                "600",
                "Only then the scholarship can be provided",
            )
            eligibility += [
                (
                    "Academic leave excludes the Erasmus scholarship; a "
                    "receiving host must be secured for payment."
                ),
                (
                    "Employer pay above EUR 600/month excludes Latvian "
                    "state co-financing only, not the whole Erasmus grant."
                ),
            ]
            benefits += [
                (
                    "Student traineeship duration: minimum two months, up "
                    "to twelve months at one study level; doctoral short "
                    "mobility has separate published terms."
                )
            ]
            summary = (
                f"RTU Europe traineeship scholarship: average at least "
                f"{grade}, bachelor semester three or master semester "
                f"two, no academic debts or academic leave, language "
                f"requirements and receiving host. Costs are partly "
                f"funded. Recurring deadlines: {window}, without a "
                f"supplied year. Employer pay over EUR 600 excludes "
                f"Latvian co-financing only."
            )
        else:
            benefits += [
                (
                    "Study duration: three to twelve months."
                    if world
                    else (
                        "Study duration: two to twelve months; doctoral "
                        "short mobility is separately described."
                    )
                )
            ]
            summary = (
                f"RTU Erasmus+ {'World' if world else 'Europe'} study "
                f"scholarship: average at least {grade}, bachelor "
                f"semester three or "
                f"{'master enrolment' if world else 'master semester two'}, "
                f"no academic debts, stated language and study "
                f"requirements. Funding covers part of extra mobility "
                f"costs. Recurring deadlines: {window}; no calendar year "
                f"or exact current opening is invented."
            )
    return funding_record(
        title,
        url,
        identity,
        categories,
        eligibility,
        benefits,
        summary,
        [
            "Application window: "
            + (window or "March/June/September/December"),
            "Distinct publisher application and funding route.",
        ],
    )


NOTICE_LINK = r"erdf|doctoral.grant|/news/|/af-news/|call for applications|competition|announcement"
CLOSING = (
    r"(?:application deadline|apply by|submit(?:ted)? by|deadline for applications)"
    r"\s*(?:is|:)?\s*(?P<day>[A-Za-z]+ \d{1,2},? \d{4}|\d{1,2} [A-Za-z]+ \d{4}|\d{4}-\d{2}-\d{2})"
    r"(?:\s*(?:at|,)?\s*(?P<clock>\d{1,2}[:.]\d{2})(?:\s*(?P<ampm>AM|PM))?"
    r"\s*\(?(?P<zone>Riga(?: time)?|Latvia(?:n)? time|Europe/Riga|EEST|EET|"
    r"(?:UTC|GMT)?\s*[+-]\d{1,2}(?::?\d{2})?|UTC|GMT|Z)?\)?)?"
)


def closing_fields(closing):
    value = closing["day"].replace(",", "")
    fmt = ("%Y-%m-%d" if "-" in value else
           "%d %B %Y" if value[0].isdigit() else "%B %d %Y")
    day = datetime.strptime(value, fmt).date()
    clock, zone = closing["clock"], closing["zone"]
    fields = dict(deadline=day.isoformat(), deadline_precision="date",
                  deadline_local_time=None, deadline_timezone=zone)
    if not clock:
        return fields
    clock = clock.replace(".", ":")
    if closing["ampm"]:
        clock = datetime.strptime(clock + closing["ampm"], "%I:%M%p").strftime("%H:%M")
    local = datetime.combine(day, datetime.strptime(clock, "%H:%M").time())
    fields["deadline_local_time"] = local.strftime("%H:%M")
    if zone:
        name = zone.strip().upper()
        if "RIGA" in name or "LATVIA" in name:
            local = local.replace(tzinfo=ZoneInfo("Europe/Riga"))
        else:
            offset = {"EET": "+02:00", "EEST": "+03:00", "Z": "+00:00",
                      "UTC": "+00:00", "GMT": "+00:00"}.get(name, name)
            offset = re.sub(r"^(UTC|GMT)\s*", "", offset)
            parts = re.fullmatch(r"([+-])(\d{1,2})(?::?(\d{2}))?", offset)
            if not parts:
                raise AdapterError("Invalid closing offset")
            local = datetime.fromisoformat(
                f"{local.isoformat()}{parts[1]}{int(parts[2]):02d}:{parts[3] or '00'}"
            )
        fields.update(deadline=local.isoformat(), deadline_precision="minute")
    return fields


def mark_closed(record, text):
    # Only the closing statement attached to this call can close it early.
    closing = re.search(CLOSING, text, re.I)
    scope = text[closing.end():].lstrip(" .;:") if closing else text.strip()
    if re.match(r"(?:this )?(?:applications? (?:are |have )?(?:closed|ended)|"
                r"competition (?:is |has been )?closed|no longer accepting applications)"
                r"(?:[.!;]|$)", scope, re.I):
        record["status"] = "expired"
    elif record["deadline"] and (
            record["status"] != "expired"
            or re.match(r"applications? (?:have |are )?reopened\b", scope, re.I)):
        record["status"] = "expired" if deadline_elapsed(record) else "open"


def check_doctoral_notice(call, notice):
    fields = closing_fields(match(notice.text(), CLOSING))
    if (call["deadline"][:10] != fields["deadline"][:10]
            or call["deadline_local_time"] != fields["deadline_local_time"]):
        raise AdapterError("Doctoral call notices disagree")
    if fields["deadline_timezone"]:
        if call["deadline_timezone"] and datetime.fromisoformat(call["deadline"]) != (
                datetime.fromisoformat(fields["deadline"])):
            raise AdapterError("Doctoral closing instants disagree")
        call.update(fields)
    mark_closed(call, notice.text())


def make_record(
    title,
    url,
    categories,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    now = utc_now()
    return {
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": LANGUAGE,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }


def canonical_url(url):
    """Strip tracking only, preserving publisher-supplied query identities."""
    parts = urlsplit(url)
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_")
             and key.lower() not in ("fbclid", "gclid", "msclkid")]
    return parts._replace(query=urlencode(sorted(query)), fragment="").geturl()


def links(node, base, pattern):
    """Follow official English HTML links, excluding policy and login routes."""
    seen = set()
    for anchor in node.walk():
        href = anchor.attrs.get("href")
        if anchor.tag != "a" or not href:
            continue
        url = canonical_url(urljoin(base, href))
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != urlsplit(WEBSITE_URL).netloc:
            continue
        path = parts.path.lower()
        if (not path.startswith("/en/") or path.endswith((".pdf", ".docx", ".zip"))
                or re.search(r"privacy|cookies|policy|login|sign.in|terms", path)):
            continue
        if url not in seen and re.search(pattern, path + " " + anchor.text(), re.I):
            seen.add(url)
            yield url


def route_for(url, content):
    text = urlsplit(url).path.lower()
    if not re.search(r"staff|traineeship|partner.countries|study", text):
        text = " ".join(n.text() for n in content.walk() if n.tag in ("h1", "h2")).lower()
    if "staff" in text:
        return "staff-europe"
    if "traineeship" in text:
        return "traineeship-europe"
    if "partner countries" in text or "partner-countries" in text:
        return "study-world"
    if "study" in text:
        return "study-europe"
    raise AdapterError("Unidentified mobility route")


def notice_identity(text, url):
    identifier = re.search(
        r"\b(?:call|competition|selection)\s+(?:id|number|no\.?|reference)\s*[:#]?\s*"
        r"([a-z0-9][a-z0-9./_-]*)", text, re.I
    )
    key = identifier[1].rstrip(".").casefold() if identifier else canonical_url(url)
    return "doctoral-notice-" + hashlib.sha256(key.encode()).hexdigest()[:24]


def doctoral_notice(content, url):
    """Use the actual notice for a selection outside the known ERDF programme."""
    text = content.text()
    title = next((node.text() for node in content.walk() if node.tag in ("h1", "h2")), "")
    eligibility = match(text, r"(?:doctoral students?|PhD students?|doctoral candidates?)[^.]{0,250}")[0]
    benefit = match(text, r"(?:grant|scholarship|funding|stipend)[^.]{0,250}(?:EUR|€)[^.]{0,80}")[0]
    closing = match(text, CLOSING)
    if not title or not re.search(r"apply|submit|application", text, re.I):
        raise AdapterError("Incomplete doctoral call")
    record = funding_record(
        title, url, notice_identity(text, url),
        ["grants"], [eligibility], [benefit],
        f"{eligibility}. {benefit}. {closing[0]}"[:600], [closing[0]], kind="opportunity",
    )
    record.update(closing_fields(closing))
    mark_closed(record, text)
    return record


def deadline_elapsed(call):
    return bool(call.get("deadline")) and _expiry(
        call, datetime.now(timezone.utc), LATEST_DAY
    )[0]


def read_notices(client, content, rows, gaps):
    """Finish independent notices even when one has a recoverable gap."""
    calls = {row["url"]: row for row in rows if row["kind"] == "opportunity"}
    targets = dict.fromkeys(calls)
    for anchor in content.walk():
        if anchor.tag != "a":
            continue
        parent = anchor.parent
        while parent and not parent.has_class("collapse-panel"):
            parent = parent.parent
        if parent and any(re.search(r"faq|frequently asked", n.text(), re.I)
                          for n in parent.walk() if n.tag == "h6"):
            continue
        targets.update(dict.fromkeys(links(anchor, SOURCE_URL, NOTICE_LINK)))
    for url in targets:
        call = calls.get(url)
        try:
            if url == SOURCE_URL:
                if not deadline_elapsed(call):
                    raise AdapterError("Missing linked doctoral notice")
                continue
            try:
                notice = PublisherHTML(client.get(url)[0]).content
            except MissingPage:
                if not call or not deadline_elapsed(call):
                    raise
                call["url"] = SOURCE_URL
                call["classification"]["evidence"][0] = "Funding terms: " + SOURCE_URL
                continue
            if call:
                check_doctoral_notice(call, notice)
            else:
                rows.append(doctoral_notice(notice, url))
        except (ValueError, PageError) as error:
            print("Notice gap", urlsplit(url).path, type(error).__name__)
            gaps.append(urlsplit(url).path)


def get_data(client, previous=()):
    """Discover linked funding routes and continue after independent page gaps."""
    pending = {SOURCE_URL: "doctoral"}
    visited, records, gaps, families = set(), {}, [], set()
    advertised, resolved = set(), set()
    while pending:
        url = next(iter(pending))
        family = pending.pop(url)
        if url in visited:
            continue
        visited.add(url)
        try:
            page = PublisherHTML(client.get(url, inventory=True)[0])
            for anchor in page.root.walk():
                if anchor.tag != "a":
                    continue
                targets = links(anchor, url, r"scholarship|post.doctor|mobility|outgoing.exchange")
                target = next(targets, None)
                if not target:
                    continue
                path = urlsplit(target).path.lower()
                label = anchor.text().lower()
                if "post-doc" in path:
                    pending.setdefault(target, "postdoc" if re.search(r"aid|grant", path) else "index")
                elif "scholarship" in path and "/studies/" in path and "doctoral" not in path:
                    pending.setdefault(target, "state")
                elif "outgoing-exchange" in path or "mobility" in path:
                    if re.search(r"staff|traineeship|partner.countries|study", path + " " + label):
                        advertised.add(target)
                        pending.setdefault(target, "mobility")
                    else:
                        pending.setdefault(target, "index")
            for anchor in page.root.walk():
                if anchor.tag == "a" and "next" in (anchor.attrs.get("rel") or "").split():
                    targets = list(links(anchor, url, r"."))
                    if not targets:
                        gaps.append("Unreadable inventory continuation")
                    for target in targets:
                        if target in visited:
                            gaps.append("Repeated inventory continuation")
                        pending.setdefault(target, family)

            if family == "index":
                continue
            content = page.content
            if family == "doctoral":
                try:
                    rows = doctoral_records(content)
                except ValueError as error:
                    print("Doctoral panel gap", type(error).__name__)
                    gaps.append(urlsplit(url).path)
                    rows = []
                read_notices(client, content, rows, gaps)
                if not rows:
                    gaps.append("No readable doctoral funding evidence")
            elif family == "postdoc":
                rows = [postdoc_record(content, url)]
            elif family == "state":
                rows = [state_record(content, url)]
            else:
                rows = [mobility_record(content, url, route_for(url, content))]
            for row in rows:
                if row["source_record_id"].startswith("doctoral-notice-"):
                    aliases = [item for item in previous
                               if item.get("source_record_id", "").startswith("doctoral-notice-")
                               and canonical_url(item["url"]) == canonical_url(row["url"])
                               and item["title"] == row["title"]]
                    if len(aliases) > 1:
                        raise AdapterError("Ambiguous doctoral notice identity")
                    if aliases:
                        row.update(id=aliases[0]["id"], source_record_id=aliases[0]["source_record_id"])
                old = records.get(row["id"])
                if old and any(old[key] != row[key] for key in
                               ("deadline", "title", "summary", "eligibility", "benefits")):
                    raise AdapterError("Conflicting funding identity")
                records[row["id"]] = row
            if family == "mobility":
                resolved.add(url)
            families.add(family)
        except (ValueError, PageError) as error:
            print("Coverage gap", urlsplit(url).path, type(error).__name__)
            gaps.append(urlsplit(url).path)
    print("Inventory pages", len(visited), "distinct awards", len(records),
          "mobility routes", len(resolved), "of", len(advertised))
    missing = {"doctoral", "state", "postdoc", "mobility"} - families
    gaps.extend(urlsplit(url).path for url in advertised - resolved)
    for old in previous:
        identity = old.get("source_record_id", "")
        if (identity.startswith(("mobility-", "doctoral-", "rtu-doctoral-", "rrm-", "erdf-"))
                and old["id"] not in records and old.get("status") != "expired"
                and not deadline_elapsed(old)):
            gaps.append("Unverified withdrawal: " + identity)
    if not records:
        gaps.append("No readable awards")
    if missing or gaps:
        raise AdapterError(f"Incomplete funding inventory: {sorted(missing)}, {gaps}")
    return list(records.values())


class PageError(RuntimeError):
    """One unavailable page, independent of the publisher's access status."""


class MissingPage(PageError):
    """The publisher confirmed the page is absent."""
