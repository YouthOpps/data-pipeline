"""Collect UCPH scholarship programmes and funded doctoral vacancies."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from html.parser import HTMLParser
import re
from http.client import HTTPException
import ssl
import time
from urllib.error import HTTPError
import urllib.parse
from urllib.request import Request
from xml.etree import ElementTree
from zoneinfo import ZoneInfo
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked


SOURCE_ID = "dk-university-of-copenhagen"
SOURCE_URL = (
    "https://www.ku.dk/studies/admission/"
    "scholarships-for-full-degree-students"
)
WEBSITE_URL = SOURCE_URL
VACANCIES_URL = "https://employment.ku.dk/all-vacancies/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "DK"
PUBLISHER_TYPE = "university"
ATTRIBUTION = "University of Copenhagen"


class AdapterError(ValueError):
    """An incomplete or ambiguous publisher inventory."""


class PublisherStop(RuntimeError):
    """The shared budget cannot accommodate another request."""


@contextmanager
def coverage(failures, route):
    """Defer local failures until independent work is complete."""
    try:
        yield
    except (ValueError, ElementTree.ParseError) as error:
        reason = type(error).__name__
        if isinstance(error, AdapterError):
            reason = str(error)
        failures.append(f"{route}: {reason}")


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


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
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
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


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = {key: value or "" for key, value in attrs}
        self.children = []
        self.closed = False

    def text(self):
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
        node = Node(tag, attrs)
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
                self.stack[index].closed = True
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
            class_name is None or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description)
    return values[0]


def clipped(text, limit=240):
    """Bound factual excerpts at a word boundary without adding HTML."""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def programme(title, fragment, summary, evidence, countries=None):
    record = make_record(
        title,
        SOURCE_URL + "#" + fragment,
        ["scholarships"],
        kind="programme-overview",
        host_countries=["DK"],
        method="official-programme-conditions",
        evidence=evidence,
    )
    record["summary"] = summary
    record["location"] = "University of Copenhagen, Denmark"
    record["eligible_countries"] = countries or []
    return record


# Each reviewed programme is supported by the university's own funding page.
# Conditions are checked against its current paragraph before using own prose.
_FUNDING_PROGRAMMES = {
    "General Sir John Monash Scholarships": (
        "John Monash postgraduate scholarships for Australian citizens",
        "Australian citizens may seek support for taught master's or doctoral "
        "study at leading international universities. UCPH lists this named "
        "postgraduate award, but does not state an amount or current deadline.",
        ["Australian citizens", "master", "doctorates"],
        ["AU"],
        [],
    ),
    "Mackenzie King Open Scholarship": (
        "Mackenzie King Open Scholarship for Canadian graduate students",
        "Canadian students may apply for graduate study in Canada or abroad. "
        "The UCPH programme description directs applicants to the "
        "administrator "
        "for detailed eligibility and dates; no current deadline is stated.",
        ["Canadian students", "graduate studies"],
        ["CA"],
        [],
    ),
    "Becas CONICYT": (
        "CONICYT Becas Chile postgraduate scholarship",
        "Chilean citizens may seek support to start or continue postgraduate "
        "study at highly ranked international universities. The university "
        "page supplies no current application date or award amount.",
        ["Chilean citizens", "post-graduate"],
        ["CL"],
        [],
    ),
    "COLFUTURO loan and scholarship program": (
        "COLFUTURO master's loan with conditional scholarship conversion",
        "Colombian citizens may receive a postgraduate-study loan up to "
        "USD 50,000. A scholarship may cover 50% of the loan subject to "
        "conditions, including returning to Colombia after study and remaining "
        "there for three to five years. This is not an unconditional free "
        "grant; "
        "UCPH gives no current application deadline.",
        ["Colombian citizens", "USD 50,000", "50%", "three to five years"],
        ["CO"],
        ["loan", "conditional scholarship"],
    ),
    "Citadel Capital Scholarship Foundation": (
        "Citadel Capital postgraduate scholarship for Egyptian residents",
        "Egyptian citizens residing in Egypt and younger than 35 may seek "
        "master's-study support abroad in any discipline. Recipients must "
        "return to work in Egypt for at least two years after the programme. "
        "UCPH states no current deadline or monetary amount.",
        ["age of 35", "Egyptian citizen", "residing in Egypt", "two years"],
        ["EG"],
        [],
    ),
    "DAAD Annual Scholarships for Graduates of All Disciplines": (
        "DAAD Annual Scholarships for Graduates of All Disciplines",
        "This named DAAD graduate scholarship supports international study "
        "experience across academic disciplines. UCPH does not publish a "
        "current deadline, amount or nationality condition in this paragraph; "
        "the Germany accordion is not treated as proof of citizenship rules.",
        ["graduates", "all disciplines", "international study"],
        [],
        [],
    ),
    "Friedrich- Ebert-Stiftung (FES)": (
        "Friedrich Ebert Foundation postgraduate scholarships",
        "German citizens pursuing postgraduate study in Germany or at European "
        "universities are described as eligible. Selection considers academic "
        "achievement, social and political involvement, and commitment to "
        "social democratic values. No current application date is published.",
        ["German citizens", "postgraduate", "social and political"],
        ["DE"],
        [],
    ),
    "Inlaks Shivdasani Foundation": (
        "Inlaks Shivdasani postgraduate scholarship",
        "Indian citizens with an undergraduate degree and high achievement may "
        "seek support for postgraduate study at a highly ranked overseas "
        "university. The described award covers tuition, living costs and "
        "one-way travel. UCPH states no current deadline or exact amount.",
        ["Indian citizenship", "undergraduate degree", "one-way travel"],
        ["IN"],
        [],
    ),
    "JN Tata Endowment Loan Scholarships": (
        "J. N. Tata Endowment one-time postgraduate loan scholarship",
        "Indian nationals may apply for a one-time loan scholarship at the "
        "start of full-time postgraduate, PhD or postdoctoral study abroad in "
        "any discipline. This is repayable loan support, not an unconditional "
        "grant. UCPH refers repayment terms and dates to the administrator.",
        [
            "one-time loan",
            "Indian nationals",
            "Postgraduate/Ph.D./Postdoctoral",
        ],
        ["IN"],
        ["repayable loan"],
    ),
    "Lady Meherbai D. Tata Education Trust Scholarships": (
        "Lady Meherbai D. Tata Education Trust scholarship",
        "Female Indian graduates of a recognised Indian university may apply "
        "to continue their education at a recognised institution abroad. "
        "Applications may be made while admission is still pending. UCPH "
        "provides no exact award amount or current application deadline.",
        [
            "female Indian graduates",
            "recognized Indian university",
            "awaiting admission",
        ],
        ["IN"],
        [],
    ),
    "The Indonesian Education Scholarship": (
        "Indonesian Education Scholarship for overseas master's study",
        "Indonesian citizens seeking master's study abroad are described as "
        "eligible, and UCPH is explicitly a listed target university. The "
        "university page directs applicants to the administrator for dates "
        "and further conditions; no current deadline is stated here.",
        ["Indonesian citizens", "Master", "listed target university"],
        ["ID"],
        [],
    ),
    "The CONACYT Mexican Scholarship": (
        "CONACYT Mexican postgraduate scholarship",
        "Mexican citizens may seek the Mexican government's monthly award "
        "for graduate study at an international university. UCPH states "
        "neither a monthly monetary amount nor a current application deadline.",
        ["monthly award", "Mexican citizens", "Mexican government"],
        ["MX"],
        [],
    ),
    "FUNED": (
        "FUNED support for Mexican master's students abroad",
        "Mexican citizens may seek financial support for master's study at "
        "leading international universities. UCPH lists information "
        "technology, "
        "international relations, political science, economics and law among "
        "the subject areas. It does not establish an amount, repayment terms "
        "or current deadline; the support is not asserted to be a free grant.",
        ["Mexican citizens", "Master", "information technology", "law"],
        ["MX"],
        ["funding terms unspecified"],
    ),
    "The Tamim bin Hamad Scholarship": (
        "Tamim bin Hamad overseas scholarship",
        "Qatari citizens may seek Qatar-government scholarship support to "
        "study at a recognised university abroad. UCPH is explicitly on the "
        "approved university list. No award amount or dated current call is "
        "stated on the university page.",
        ["Qatari citizens", "approved universities"],
        ["QA"],
        [],
    ),
    "Global Education Programme": (
        "Global Education Programme postgraduate study funding",
        "The named programme supports full-time overseas postgraduate study "
        "in science, engineering, medicine, education and management. It "
        "covers tuition, travel, insurance, accommodation, meals and "
        "literature. "
        "Recipients must return to Russia and work in their qualification "
        "for at least three years. No nationality rule or current date is "
        "published here; the Russia accordion alone proves neither.",
        ["full-time post-graduate", "three years", "return to Russia"],
        [],
        [],
    ),
    "The Singapore Food Agency (SFA) Postgraduate Scholarships": (
        "Singapore Food Agency postgraduate scholarship",
        "The SFA postgraduate award covers full-term or mid-term master's/PhD "
        "coursework or research at international universities. Listed fields "
        "include agricultural and biological sciences, chemistry, food and "
        "plant science, and toxicology. UCPH provides no award amount, dated "
        "call or explicit citizenship rule; country heading is not "
        "eligibility.",
        ["Master", "PhD", "full-term/mid-term", "Toxicology"],
        [],
        [],
    ),
    "Firstrand Laurie Dippenaar Scholarship": (
        "FirstRand Laurie Dippenaar postgraduate scholarship",
        "South African citizens may seek this named postgraduate scholarship "
        "for study at a recognised university outside South Africa. UCPH "
        "states no current deadline or monetary award amount.",
        ["South African citizens", "postgraduate", "outside of South Africa"],
        ["ZA"],
        [],
    ),
    "The Jean Monnet Scholarship Programme": (
        "Jean Monnet Scholarship Programme for EU-harmonisation study",
        "This programme funds graduate-level academic study connected with "
        "Turkey's EU harmonisation process and the EU acquis. UCPH gives no "
        "current deadline, amount or explicit citizenship rule; the Turkey "
        "accordion is not used to infer applicant nationality.",
        ["graduate level", "EU harmonisation", "EU acquis"],
        [],
        [],
    ),
    "The Aga Khan Foundation": (
        "Aga Khan Foundation postgraduate scholarship programme",
        "Outstanding postgraduate applicants from selected developing "
        "countries who lack other study financing may seek this competitive "
        "award. Support is 50% grant and 50% loan, not a wholly non-repayable "
        "scholarship. UCPH does not identify the complete eligible-country "
        "list or a current application deadline.",
        [
            "select developing countries",
            "no other means",
            "50% grant",
            "50% loan",
        ],
        [],
        ["partial loan"],
    ),
    "Women Techmakers Scholars Program": (
        "Women Techmakers Scholars Program",
        "Applicants identifying as female and studying computer science, "
        "computer engineering or a closely related technical subject are "
        "described as eligible. Selection considers academic performance, "
        "leadership and impact on the women-in-tech community. UCPH supplies "
        "no current application date or award amount.",
        ["identify as female", "computer science", "leadership"],
        [],
        [],
    ),
    "The OFID Scholarship Award": (
        "OFID Scholarship Award for development-related master's study",
        "Students from developing countries pursuing a development-related "
        "master's degree at an internationally recognised university are "
        "described as eligible. The award covers tuition and a monthly "
        "allowance. UCPH supplies no complete country list, monetary amount "
        "or current application date.",
        [
            "developing countries",
            "Master",
            "development related",
            "monthly allowance",
        ],
        [],
        [],
    ),
    "Rotary Scholarship": (
        "Rotary Foundation Global Grants scholarship",
        "Applicants require nomination by a local Rotary club. The source "
        "describes generally rolling applications, with possible local club "
        "deadlines. Club presence in 70 countries is not an applicant-country "
        "list. No exact current deadline or award amount is stated by UCPH.",
        ["Global Grants", "nominated by a local Rotary club", "rolling basis"],
        [],
        [],
    ),
}

# Preserve published legacy IDs through canonical programme URLs. New records
# use their actual linked programme URL, never mutable display headings.
_PROGRAMME_IDENTITIES = {
    (
        "http://www.conicyt.cl/becas-conicyt/sobre-becas-conicyt/"
        "que-es-becas-conicyt/"
    ): "18e34dfa9c34d5f035340372",
    "https://brightsparks.com.sg/profile/sfa/scholarships.php": (
        "b62448b32fe5e62370812d9e"
    ),
    (
        "https://bursaries.firstrand.co.za/Bursary/"
        "FirstRandLaurieDippenaarScholarship"
    ): "1fa24ef224fe662833eadd0e",
    "https://educationglobal.ru/en/general_program_information/": (
        "1b39739bd1f125c2bac9a07b"
    ),
    "https://inlaksfoundation.org/": "7df73f49d959864eec6631fe",
    "https://jeanmonnet.org.tr/en/about-scholarship-programme/": (
        "8002013c16d3a7f6b336dbde"
    ),
    "https://jntataendowment.org/loan-scholarship-process/": (
        "ea6f56fa784d63f3ea50662e"
    ),
    "https://johnmonash.com/": "9df94cc0fdd9691fe5aa352f",
    "https://mkingscholarships.ca/": "b5b27b69a1dfd61cedcde521",
    "https://qalaascholarships.org/index.html": "741fad7c9c8cd4f1aeae2be6",
    (
        "https://scholarships.uq.edu.au/scholarship/"
        "conacyt-mexican-scholarship-program"
    ): "5b834808c3933e6e994a2122",
    "https://the.akdn/en/how-we-work/our-agencies/aga-khan-foundation": (
        "d045d8c8715daad6975fa1e7"
    ),
    "https://www.colfuturo.org/": "4b2ecf6f18ec52b24a440d7f",
    (
        "https://www.daad.de/en/studying-in-germany/scholarships/"
        "daad-scholarships/"
    ): "72dc4bff9f591eaebc61ff98",
    "https://www.fes.de/de/": "e9ef78fb492ef91810d5675e",
    "https://www.funedmx.org/": "29a5c21fefd810cf89c5af19",
    (
        "https://www.mastersportal.com/scholarships/148/"
        "the-tamim-bin-hamad-scholarship.html"
    ): "6df9bc28ec0a9ce5164c5ddb",
    "https://www.rotary.org/en/our-programs/scholarships": (
        "f24444ce3faab8d324c2a7e2"
    ),
    (
        "https://www.tatatrusts.org/our-work/individual-grants-programme/"
        "education-grants"
    ): "b141f7f45a5c6f44191ffd60",
}

_EXCLUDED_FUNDING = {
    "The International Scholarships Program (ISP)": "programme database",
    "Fulbright Commission": "duplicate of the detailed UCPH Fulbright route",
    "The American-Scandinavian Foundation (ASF)": (
        "directory of multiple awards"
    ),
    "Federal Student Loans – Title IV": (
        "UCPH explicitly no longer participates"
    ),
    "Private Lenders": "generic lending and certification advice",
    "Veteran Aid – VA": "UCPH explicitly no longer services this funding",
    "The Gen Foundation": "trust/funder profile without a specific named award",
}


def additional_programmes(main):
    """Cover named programmes on the university page only."""
    sections = [
        n
        for n in nodes(main, "section")
        if n.text().startswith(
            (
                "Scholarships and loans opportunities",
                "Scholarships from external institutions",
            )
        )
    ]
    if len(sections) != 2:
        raise AdapterError("External funding sections changed")
    found = {}
    records = []
    for section in sections:
        items = nodes(section, "div", "accordion-item")
        if not items:
            raise AdapterError("Funding section has no programme blocks")
        for item in items:
            heading = one(nodes(item, "h2"), "funding accordion heading")
            body = one(nodes(item, "div", "accordion-body"), "funding body")
            blocks = []
            if nodes(body, "h3"):
                current = None
                for child in body.walk():
                    if child.tag == "h3":
                        current = [child.text(), [], []]
                        blocks.append(current)
                    elif child.tag == "p" and current is not None:
                        current[1].append(child.text())
                    elif child.tag == "a" and current is not None:
                        current[2].append(child.attrs.get("href", ""))
            else:
                blocks.append([
                    heading.text(), [body.text()],
                    [link.attrs.get("href", "") for link in nodes(body, "a")],
                ])
            for name, paragraphs, links in blocks:
                anchor = heading.attrs.get("id")
                block = (anchor, paragraphs, links)
                if name in found:
                    if found[name] == block:
                        continue
                    raise AdapterError("Repeated funding identity")
                found[name] = block
                if name in _EXCLUDED_FUNDING:
                    continue
                targets = set()
                for link in links:
                    target = urllib.parse.urljoin(SOURCE_URL, link)
                    parsed = urllib.parse.urlsplit(target)
                    if (
                        parsed.scheme not in ("http", "https")
                        or not parsed.hostname
                        or parsed.username
                        or parsed.password
                        or not link.strip()
                    ):
                        raise AdapterError("Invalid funding identity link")
                    targets.add(urllib.parse.urldefrag(target)[0])
                canonical = one(
                    list(targets), "canonical funding programme link"
                )
                if (
                    name in _FUNDING_PROGRAMMES
                    and canonical not in _PROGRAMME_IDENTITIES
                ):
                    raise AdapterError(
                        "Legacy programme canonical identity changed"
                    )
                text = " ".join(paragraphs).strip()
                if not name or len(name) > 300 or len(text) < 20 or not anchor:
                    raise AdapterError("Incomplete named funding block")
                reviewed = _FUNDING_PROGRAMMES.get(name)
                supported = reviewed is not None and all(
                    fact in text for fact in reviewed[2]
                )
                if supported:
                    title, summary, _, countries, tags = reviewed
                else:
                    title = name
                    summary = (
                        "UCPH lists " + name + " among its external funding "
                        "options for prospective students. Consult the official"
                        " university entry for current programme and "
                        "administrator information."
                    )
                    countries, tags = [], []
                record = programme(
                    title,
                    anchor,
                    summary,
                    [
                        "UCPH-published programme identity: " + name,
                        "External administrator; only this university's "
                        "published conditions are collected.",
                        "Application terms are described in the official "
                        "university entry.",
                    ],
                    countries=countries,
                )
                record["id"] = _PROGRAMME_IDENTITIES.get(canonical) or (
                    hashlib.sha256(
                        (SOURCE_ID + "|programme-url|" + canonical).encode()
                    ).hexdigest()[:24]
                )
                record["tags"] = tags
                record["host_countries"] = []
                record["location"] = None
                if not supported:
                    record["classification"]["method"] = (
                        "official-programme-listing"
                    )
                elif "University of Copenhagen" in text:
                    record["host_countries"] = ["DK"]
                    record["location"] = "University of Copenhagen, Denmark"
                elif name == "Mackenzie King Open Scholarship":
                    record["host_countries"] = ["CA"]
                    record["classification"]["evidence"].append(
                        "Canada is an explicit possible study destination; "
                        "other overseas destinations are unspecified."
                    )
                elif name == "Friedrich- Ebert-Stiftung (FES)":
                    record["host_countries"] = ["DE"]
                    record["classification"]["evidence"].append(
                        "Germany is an explicit possible study destination; "
                        "other European destinations are unspecified."
                    )
                records.append(record)
    if not records:
        raise AdapterError("Current named funding inventory is empty")
    return records


def scholarships(root):
    """Keep actual university study awards, not external funding directories."""
    main = one(nodes(root, "main"), "scholarship main content")
    government = one(
        [
            n
            for n in nodes(main, "section")
            if n.text().startswith("Danish government Scholarships")
        ],
        "Danish Government programme",
    )
    text = government.text()
    required = (
        "full tuition fee waivers",
        "basic living expenses for 22 months",
        "automatically",
        "non-EU/EEA",
        "outside the EU, EEA",
        "Switzerland",
        "admitted to a master’s degree programme",
        "time-limited residence permit",
        "rights of Danish citizens",
        "State Educational Grant and Loan Scheme (SU)",
        "§9c",
        "§9m",
        "financial need is not taken into consideration",
        "Each year the University Management will decide which programmes",
        "do not submit an individual application",
    )
    records = [
        programme(
            "UCPH Danish Government Scholarship for MA/MSc admission",
            "danish-government-scholarships",
            "Eligible master's applicants from outside the EU, EEA and "
            "Switzerland are considered automatically for a limited number "
            "of academic-merit scholarships. Awards cover full tuition and "
            "basic living expenses for 22 months. UCPH selects participating "
            "programmes annually; financial need is not a selection factor. "
            "No separate scholarship application or current dated call is "
            "published on this page.",
            [
                "Eligibility: citizenship outside EU, EEA and Switzerland; "
                "UCPH master's admission and a temporary study residence "
                "permit.",
                "Exclusions: Danish-citizen rights, SU eligibility and the "
                "specified Aliens Act section 9c/9m residence exception.",
                "Programme selection is determined annually by University "
                "Management; admission does not guarantee a scholarship.",
                "A recipient must accept by the deadline in their offer; "
                "this is not a public application deadline.",
            ],
        ),
    ]
    fulbright = one(
        [
            n
            for n in nodes(main, "section")
            if n.text().startswith(
                "Fulbright Scholarship for US full-degree master's students"
            )
        ],
        "UCPH Fulbright study programme",
    )
    if not all(term in text for term in required):
        records[0]["summary"] = (
            "UCPH describes Danish government scholarships for prospective "
            "students. Consult the current university conditions."
        )
        records[0]["classification"] = {
            "method": "official-programme-listing",
            "status": "classified",
            "evidence": ["Danish government scholarships listed by UCPH."],
        }
    fulbright_supported = all(
        term in fulbright.text()
        for term in (
            "US students",
            "1-2 semesters",
            "not given to exchange students",
            "tuition fee",
            "letter of affiliation",
        )
    )
    records.append(
        programme(
            "Fulbright scholarship for US full-degree or guest students at "
            "UCPH",
            "fulbright-scholarship",
            "UCPH describes Fulbright support for US students taking a full "
            "master's degree or 1–2 semesters as a guest student; exchange "
            "students "
            "are excluded. Apply separately for the award and UCPH study "
            "place. "
            "Full-degree tuition remains payable. The relevant department "
            "supplies an affiliation letter. No current award deadline or "
            "amount "
            "is published on this university page.",
            [
                "Externally administered Fulbright award; only UCPH-published "
                "study-route conditions are collected, not external provider "
                "data.",
                "UCPH International Education cannot sign affiliation letters.",
            ],
            countries=["US"],
        )
    )
    if not fulbright_supported:
        records[1]["summary"] = (
            "UCPH describes the Fulbright study route. Consult the current "
            "university conditions and external administrator."
        )
        records[1]["eligible_countries"] = []
        records[1]["classification"] = {
            "method": "official-programme-listing",
            "status": "classified",
            "evidence": ["Fulbright study route listed by UCPH."],
        }
    for record in records:
        fragment = urllib.parse.urlsplit(record["url"]).fragment
        if not any(n.attrs.get("id") == fragment for n in nodes(main)):
            raise AdapterError("Programme anchor is missing")
    records.extend(additional_programmes(main))
    return records


def vacancy_rows(root, url, failures):
    """Validate every row of the complete official all-vacancies table."""
    table = one(nodes(root, "table", "vacancies"), "vacancy table")
    if not table.closed:
        failures.append("Truncated vacancy table")
    headers = [cell.text().lower() for cell in nodes(table, "th")]
    if headers != ["title", "faculty", "location", "deadline"]:
        raise AdapterError("Unknown vacancy columns")
    rows = []
    for row in nodes(table, "tr"):
        with coverage(failures, "Vacancy row"):
            cells = nodes(row, "td")
            if not cells:
                if not nodes(row, "th"):
                    raise AdapterError("Empty vacancy row")
                continue
            if len(cells) != 4 or any(
                cell.attrs.get("colspan", "1") != "1"
                or cell.attrs.get("rowspan", "1") != "1" for cell in cells
            ):
                raise AdapterError("Unknown vacancy table layout")
            link = one(nodes(cells[0], "a"), "vacancy detail link")
            target = urllib.parse.urljoin(url, link.attrs.get("href", ""))
            parsed = urllib.parse.urlsplit(target)
            if (
                parsed.scheme != "https"
                or parsed.netloc != "employment.ku.dk"
                or parsed.path != "/all-vacancies/"
                or parsed.fragment
                or not re.fullmatch(r"show=[0-9]+", parsed.query)
            ):
                raise AdapterError("Unreviewed vacancy detail URL")
            try:
                date = datetime.strptime(cells[3].text(), "%d-%m-%Y").date()
            except ValueError as error:
                raise AdapterError("Invalid vacancy calendar date") from error
            if not link.text() or not cells[2].text():
                raise AdapterError("Missing vacancy title or location")
            rows.append(
                (target, link.text(), cells[1].text(), cells[2].text(), date)
            )
    if not rows:
        raise AdapterError("Empty all-vacancies table")
    linked = set()
    for link in nodes(root, "a"):
        with coverage(failures, "Vacancy link"):
            target = urllib.parse.urljoin(url, link.attrs.get("href", ""))
            parts = urllib.parse.urlsplit(target)
            query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
            if "show" in query:
                linked.add(target)
    if linked != {row[0] for row in rows}:
        failures.append("Unmatched vacancy detail links")
    return rows


_MONTHS = (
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
)
_DATE = (
    r"(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:"
    + "|".join(_MONTHS)
    + r")\s+20\d{2}|(?:"
    + "|".join(_MONTHS)
    + r")\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+20\d{2}|"
    + r"\d{1,2}\.\d{1,2}\.20\d{2})"
)


def stated_date(value):
    cleaned = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", value)
    cleaned = cleaned.replace(",", "")
    for pattern in ("%d %B %Y", "%B %d %Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(cleaned, pattern).date()
        except ValueError:
            pass
    raise AdapterError("Unsupported explicit application date")


def application_deadline(body, listing_date):
    """Keep publisher clock/offset; flag competing dates instead of guessing."""
    text = body.text()
    found = []
    for match in re.finditer(
        r"(?:deadline for applications?|application deadline|"
        r"applications?\s+(?:must|should)\s+be\s+"
        r"(?:submitted|received)\s+(?:by|no later than)|"
        r"applications?\s+close(?:s)?\s+on)\s*"
        r"(?:is\s*)?:?\s*(?:(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)"
        r"day,?\s*)?(" + _DATE + ")",
        text,
        re.I,
    ):
        date = stated_date(match[1])
        remainder = text[match.end() : match.end() + 65]
        clock = re.match(
            r"\s*[,;\s]*(?:at\s*)?(\d{1,2})[:.](\d{2})"
            r"\s*(am|pm)?\s*[([]?\s*"
            r"(CET|CEST|GMT\s*\+\s*[12]|UTC)",
            remainder,
            re.I,
        )
        instant = None
        if clock:
            hour, minute = int(clock[1]), int(clock[2])
            meridiem = (clock[3] or "").lower()
            day = date
            if minute > 59:
                raise AdapterError("Invalid explicit deadline minute")
            if meridiem:
                if not 1 <= hour <= 12:
                    raise AdapterError("Invalid explicit 12-hour deadline")
                hour = hour % 12 + (12 if meridiem == "pm" else 0)
            elif hour == 24 and minute == 0:
                # Publisher 24:00 means the end of the stated calendar day.
                day += timedelta(days=1)
                hour = 0
            elif hour > 23:
                raise AdapterError("Invalid explicit deadline hour")
            zone = re.sub(r"\s", "", clock[4].upper())
            offset = {"CET": 1, "CEST": 2, "GMT+1": 1, "GMT+2": 2, "UTC": 0}[
                zone
            ]
            instant = (
                datetime(
                    day.year,
                    day.month,
                    day.day,
                    hour,
                    minute,
                    tzinfo=timezone(timedelta(hours=offset)),
                )
                .astimezone(timezone.utc)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
            )
        found.append((date, instant, clipped(match[0] + remainder, 150)))
    dates = {entry[0] for entry in found}
    evidence = list(dict.fromkeys(entry[2] for entry in found))
    if len(dates | {listing_date}) != 1:
        return (
            None,
            "unknown",
            [
                "Conflicting official listing date: "
                + listing_date.isoformat(),
                *evidence,
            ],
        )
    instants = {entry[1] for entry in found if entry[1] is not None}
    if len(instants) > 1:
        return None, "unknown", ["Conflicting publisher clocks", *evidence]
    deadline = next(iter(instants), listing_date.isoformat())
    if instants:
        expired = datetime.fromisoformat(
            deadline.replace("Z", "+00:00")
        ) < datetime.now(timezone.utc)
    else:
        expired = listing_date < datetime.now(
            ZoneInfo("Europe/Copenhagen")
        ).date()
    return (
        deadline,
        "expired" if expired else "open",
        evidence
        or [
            "Official listing application date: "
            + listing_date.isoformat()
            + "; no supported clock/offset.",
        ],
    )


def vacancy(row, root):
    url, listing_title, faculty, department, date = row
    main = one(nodes(root, "main"), "vacancy main content")
    title = one(nodes(main, "h1"), "vacancy heading").text()
    body = one(nodes(main, "div", "vacancy_details_area"), "vacancy body")
    text = body.text()
    if title != listing_title:
        raise AdapterError("Detail title differs from listing title")
    # Preserve the legacy identity across listing routes and early closures.
    native = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["show"][0]
    legacy_identity = "https://employment.ku.dk/phd/?show=" + native
    identity = hashlib.sha256(
        (SOURCE_ID + "|" + legacy_identity).encode()
    ).hexdigest()[:24]
    deadline, status, dates = application_deadline(body, date)
    if re.search(
        r"\b(?:applications? (?:are|is) (?:now )?closed|"
        r"no longer accepting applications|vacancy (?:is|has been) closed)\b",
        text, re.I
    ):
        now = utc_now()
        return {
            "id": identity,
            "status": "expired",
            "deadline": deadline,
            "last_seen_at": now,
            "last_checked_at": now,
            "updated_at": now,
        }
    if not re.search(
        r"salary|stipend|scholarship|appointment and payment", text, re.I
    ):
        raise AdapterError("Detail lacks verified funding evidence")
    evidence = [
        "Official current PhD listing: " + VACANCIES_URL,
        "Listing faculty: " + faculty,
        *dates,
    ]
    facts = []
    for node in nodes(body):
        if node.tag not in ("p", "li"):
            continue
        paragraph = node.text()
        if (
            re.search(
                r"salary.*(?:starts|approximately)|"
                r"qualifications.*(?:degree|master)|"
                r"(?:must|requires?|required).*degree|"
                r"(?:excellent|fluency|proficiency).*English|"
                r"must not have resided|must not.*doctoral degree",
                paragraph,
                re.I,
            )
            and "tax reductions" not in paragraph
        ):
            facts.append(clipped(paragraph))
    evidence.extend(dict.fromkeys(facts))
    detail_faculties = set(
        re.findall(
            r"Faculty of (?:Science|Health and Medical Sciences|Humanities)",
            text,
            re.I,
        )
    )
    if detail_faculties and faculty.lower() not in {
        value.lower() for value in detail_faculties
    }:
        evidence.append(
            "Faculty discrepancy: detail says "
            + "; ".join(sorted(detail_faculties))
            + "; listing says "
            + faculty
            + "."
        )
    integrated = re.search(r"integrated MSc and PhD programme", text, re.I)
    route = (
        "The notice describes regular and integrated MSc/PhD routes; "
        "their degree and enrolment conditions differ. "
        if integrated
        else "The notice specifies relevant degree and academic requirements. "
    )
    research_assistant = bool(re.search(r"\bresearch assistant\b", title, re.I))
    if research_assistant:
        route = (
            "The initial appointment is as a research assistant; the notice "
            "describes a possible subsequent PhD pathway. "
        )
        if "pending evaluation and mutual agreement" in text:
            evidence.append(
                "Transition to a funded PhD requires evaluation and mutual "
                "agreement; it is not an immediate PhD appointment."
            )
        if "initially for 1 year as Research Assistant" in text:
            evidence.append(
                "The initial research assistant appointment is one year."
            )
    summary = (
        ("Research assistant recruitment at "
         if research_assistant else "Funded doctoral recruitment at ")
        + department
        + ", UCPH. "
        + route
        + "Application is through the official notice; "
        "consult its subject, language and employment conditions."
    )
    if "MSCA" in text and "must not have resided" in text:
        if not all(term in text for term in ("12 months", "3 years")):
            raise AdapterError("Reviewed MSCA mobility limits changed")
        summary += (
            " MSCA mobility: no more than 12 months of main activity "
            "in Denmark during the 3 years before recruitment."
        )
        if "not already in possession of a doctoral degree" in text:
            evidence.append(
                "MSCA: doctoral degree must not already be held on the first "
                "employment day; mobility is assessed at recruitment."
            )
        if "successfully defended their doctoral thesis" in text:
            evidence.append(
                "MSCA: a successfully defended doctorate also excludes "
                "eligibility before formal award."
            )
        if "Short stays as holidays and compulsory military service" in text:
            evidence.append(
                "MSCA mobility exclusions: short holidays, compulsory "
                "military service and Refugee Convention 1951 circumstances, "
                "as stated in the notice."
            )
    if (
        integrated
        and "without such qualifications will not be considered" in text
    ):
        evidence.append(
            "Publisher describes an integrated route but also says "
            "candidates without regular-route qualifications are not "
            "considered; applicants should clarify that inconsistency."
        )
    record = make_record(
        title,
        url,
        ["jobs"] if research_assistant else ["fellowships", "jobs"],
        host_countries=["DK"],
        method=(
            "official-research-assistant-phd-pathway"
            if research_assistant else "official-funded-doctoral-vacancy"
        ),
        evidence=evidence,
    )
    record.update(
        summary=clipped(summary, 600),
        deadline=deadline,
        status=status,
        location=department + ", Denmark",
    )
    record["tags"] = ["PhD", "University of Copenhagen"]
    record["id"] = identity
    return record


DOCTORAL = re.compile(
    r"\b(?:ph[.\s-]*d(?:[.\s-]*(?:students?|stipendiats?|"
    r"fellows?|fellowships?|positions?|scholarships?|candidates?))?"
    r"|doctoral|doctorate|doktorand)\b", re.I
)


def doctoral(title):
    """Include explicit doctoral pathways and exclude senior appointments."""
    if not DOCTORAL.search(title):
        return False
    if not re.search(
        r"\b(?:post[- ]?doc(?:toral)?|professor|lecturer)\b", title, re.I
    ):
        return True
    return bool(re.search(
        r"\b(?:ph[.\s-]*d|doctoral)[.\s-]*(?:students?|stipendiats?|"
        r"fellows?|fellowships?|positions?|scholarships?|candidates?)\b"
        r"|(?:\b(?:and|or|and/or)|/)\s*(?:ph[.\s-]*d|doctoral)\b"
        r"|\b(?:ph[.\s-]*d|doctoral)\s*(?:and|or|and/or|/)\s*"
        r"(?:post[- ]?doc|(?:assistant |associate )?professor|lecturer)",
        title, re.I
    ))


class PublisherBudget(RateLimit):
    """Use one completion-based budget for both university origins."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self):
        super().__init__()
        self.collect_until = float("inf")

    def observe(self, status, headers):
        super().observe(status, headers)
        if (status == 429 and self.strikes > 7
                and _retry_delay(headers.get("Retry-After")) is None):
            delay = 1800 * 2 ** (self.strikes - 1)
            self.retry_at = max(self.retry_at, time.time() + delay)

    def wait(self, inventory):
        now = time.time()
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap
            )
        if self.quota_until > now and not self.starts:
            self.retry_at = max(self.retry_at, now + self.quota_interval)
        try:
            super().wait(inventory)
        except RuntimeError as error:
            raise PublisherStop(str(error)) from error

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.physical_gap = max(self.physical_gap, self.robots_delay)
        self.retry_at = max(
            self.retry_at, now + self.physical_gap,
            now + (self.quota_interval or 0)
        )
        if inventory:
            self.inventory_at = now


class UniversityClient(Client):
    """Read error bodies before deciding whether a retry is permitted."""

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except (Blocked, PublisherStop, RecursionError):
            raise
        except RuntimeError as error:
            raise AdapterError(str(error)) from error

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            path = urllib.parse.urlsplit(url).path
            print(f"GET {path} (attempt {attempt + 1})")
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    print(f"{path}: retry after {type(reason).__name__}")
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    encoding = headers.get("Content-Encoding", "").lower()
                    if body.startswith(b"\x1f\x8b") or encoding == "gzip":
                        body = gzip.decompress(body)
            except (HTTPException, OSError, EOFError, zlib.error) as error:
                if path == "/robots.txt" and status in (404, 410):
                    return status, headers, b""
                if status == 429:
                    raise PublisherStop(f"HTTP 429 at {path}") from error
                raise RuntimeError(
                    f"{path}: response failed with {type(error).__name__}"
                ) from error
            finally:
                self.limiter.complete(inventory)
            visible = body.decode("utf-8-sig", "replace")
            if visible.lstrip().startswith("<"):
                try:
                    tree = PublisherHTML(visible).root
                except ValueError as error:
                    if status == 429:
                        raise PublisherStop(f"HTTP 429 at {path}") from error
                    raise
                for node in nodes(tree):
                    if node.tag in ("script", "style", "template"):
                        node.children.clear()
                visible = tree.text()
            if re.search(
                r"verify (?:that )?you are human|complete the captcha|"
                r"checking your browser|just a moment\.\.\.|"
                r"human verification|permission denied|unusual traffic|"
                r"access denied|request (?:blocked|rejected|denied)|"
                r"enable javascript and cookies to continue", visible, re.I
            ):
                raise Blocked(f"Publisher challenge at {path}")
            if attempt and status == 429:
                raise PublisherStop(f"HTTP 429 at {path} — publisher cooldown")
            if attempt or not (status == 429 or 500 <= status < 600):
                return status, headers, body
            print(f"HTTP {status} {path}, retry after publisher wait")


def page(client, url, inventory=False):
    document, _ = client.get(url, inventory=inventory)
    return PublisherHTML(document).root


def get_data(budget):
    """Read both inventories before checking individual doctoral notices."""
    failures = []
    clients = {}
    for url in (SOURCE_URL, VACANCIES_URL):
        client = UniversityClient(url)
        client.limiter = budget
        with coverage(failures, client.host + "/robots.txt"):
            client.check_robots(client.check_access())
            clients[url] = client
    records = []
    if SOURCE_URL in clients:
        with coverage(failures, SOURCE_URL):
            awards = page(clients[SOURCE_URL], SOURCE_URL, inventory=True)
            records = scholarships(awards)
    profiles = len(records)
    print(f"Programme profiles: {profiles}")
    jobs = clients.get(VACANCIES_URL)
    rows = vacancy_catalog(jobs, failures) if jobs else []
    for row in rows:
        if not doctoral(row[1]):
            continue
        print(f"Doctoral notice: {row[0]}")
        with coverage(failures, row[0]):
            detail = page(jobs, row[0])
            records.append(vacancy(row, detail))
    if failures:
        for failure in failures:
            print(failure)
        raise AdapterError(f"Incomplete collection: {len(failures)} gaps")
    print(f"Doctoral notices before expiry: {len(records) - profiles}")
    return records


def check_feed(client, url, rows):
    """Compare native IDs only. RSS item hostnames are not usable links."""
    document, _ = client.get(url, inventory=True)
    items = ElementTree.fromstring(document).findall("./channel/item")
    ids = {}
    for item in items:
        query = urllib.parse.urlsplit(item.findtext("link", "")).query
        match = re.fullmatch(r"show=([0-9]+)", query)
        if not match:
            raise AdapterError("Invalid RSS vacancy identifier")
        evidence = ElementTree.tostring(item, encoding="unicode").strip()
        if ids.setdefault(match[1], evidence) != evidence:
            raise AdapterError("Conflicting RSS vacancy identifier")
    if ids.keys() != {url.split("show=")[1] for url in rows}:
        raise AdapterError("Vacancy table and RSS identifiers differ")
    print(f"RSS matched {len(ids)} vacancy IDs")


def vacancy_catalog(client, failures):
    """Read the entire server table and any publisher-provided pages."""
    pending = [VACANCIES_URL]
    visited = set()
    rows = {}
    feed = None
    while pending:
        url = pending.pop(0)
        visited.add(url)
        root = None
        with coverage(failures, "Vacancy page " + str(len(visited))):
            root = page(client, url, inventory=True)
            batch = vacancy_rows(root, url, failures)
            print(f"Vacancy page {len(visited)}: {len(batch)} rows")
            for row in batch:
                if rows.setdefault(row[0], row) != row:
                    failures.append("Conflicting vacancy " + row[0])
                    if doctoral(row[1]):
                        rows[row[0]] = row
        if root is None:
            continue
        for node in nodes(root):
            if node.tag not in ("link", "a", "button"):
                continue
            if (node.attrs.get("aria-disabled") == "true"
                    or "disabled" in node.attrs):
                continue
            relation = node.attrs.get("rel", "").lower().split()
            href = node.attrs.get("href", "")
            try:
                target = urllib.parse.urljoin(url, href)
                parts = urllib.parse.urlsplit(target)
            except ValueError:
                failures.append("Malformed vacancy link")
                continue
            if ("alternate" in relation
                    and node.attrs.get("type") == "application/rss+xml"
                    and url == VACANCIES_URL):
                if not href or (feed and target != feed):
                    failures.append("Ambiguous vacancy feed")
                    continue
                feed = target
                continue
            label = node.attrs.get("aria-label", node.text()).lower()
            next_page = "next" in relation or label in (
                "next", "next page", "›", "»"
            )
            query = urllib.parse.parse_qs(parts.query)
            numbered = label.isdecimal() and parts.path == "/all-vacancies/"
            if not next_page and not numbered and (
                parts.path != "/all-vacancies/"
                or not query.keys() & {"page", "offset", "start"}
            ):
                continue
            if (not href or parts.path != "/all-vacancies/"
                    or parts.fragment or "show" in query
                    or parts.scheme != "https"
                    or parts.netloc != "employment.ku.dk"):
                failures.append("Unexpected vacancy pagination")
                continue
            if next_page and target in visited:
                failures.append("Repeated vacancy page")
            if target not in visited and target not in pending:
                pending.append(target)
    if feed:
        with coverage(failures, "Vacancy RSS"):
            check_feed(client, feed, rows)
    return list(rows.values())
