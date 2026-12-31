"""Discover University of Zagreb calls and parse live programme tables."""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import hashlib
from html.parser import HTMLParser
from io import BytesIO
import re
import sys
import unicodedata
import urllib.parse
from importlib import import_module

from common.robots import Blocked

access = import_module("adapters.hr-university-of-zagreb.access")
Unavailable = access.Unavailable

SOURCE_ID = "hr-university-of-zagreb"
SOURCE_URL = (
    "https://www.unizg.hr/studiji-i-studiranje/"
    "upisi-stipendije-priznavanja/stipendije/"
)
WEBSITE_URL = "https://www.unizg.hr/"
LANGUAGE = "hr"
PUBLISHER_COUNTRY = "HR"
PUBLISHER_TYPE = "university"
ATTRIBUTION = (
    "Sveučilište u Zagrebu https://www.unizg.hr/ "
    "and the named programme administrators"
)
ZAGREB = ZoneInfo("Europe/Zagreb")


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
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
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


class AdapterError(Exception):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )

def document_root(text, complete=True):
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|"
        r"checking your browser|verify you are human",
        title,
    ):
        raise Blocked("Publisher access challenge")
    if complete and not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I
    ):
        raise AdapterError("Incomplete public HTML", "parse")
    return root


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


CATALOGUE_URL = (
    WEBSITE_URL + "o-sveucilistu/sveuciliste-jucer-danas-sutra/"
    "osiguravanje-kvalitete/cjelozivotno-obrazovanje/"
    "baza-programa-cjelozivotnog-obrazovanja/"
    "pregled-programa-czo-po-sastavnicama/"
)
RECTORATE_URL = (
    WEBSITE_URL + "o-sveucilistu/dokumenti-i-javnost-informacija/"
    "natjecaji/rektorat-natjecaji/"
)
RESEARCH_URL = (
    WEBSITE_URL + "istrazivanje/istrazivanje-i-inovacije/"
    "financiranje-istrazivanja/otvoreni-natjecaji/"
)
LISTINGS = {
    WEBSITE_URL
    + "nc/suradnja/medunarodna-razmjena/"
    + audience
    + route: category
    for audience, route, category in (
        ("razmjena-studenata/", "natjecaji-za-studente/", "scholarships"),
        (
            "razmjena-studenata/",
            "ostale-mogucnosti-stipendiranja/",
            "scholarships",
        ),
        ("razmjena-studenata/", "medunarodne-ljetne-skole/", "training"),
        (
            "razmjena-sveucilisnih-djelatnika/",
            "natjecaji-za-djelatnike/",
            "grants",
        ),
        (
            "razmjena-sveucilisnih-djelatnika/",
            "ostale-mogucnosti-stipendiranja/",
            "fellowships",
        ),
    )
}
MONTHS = {
    word: month
    for month, word in enumerate(
        (
            "sijecnja",
            "veljace",
            "ozujka",
            "travnja",
            "svibnja",
            "lipnja",
            "srpnja",
            "kolovoza",
            "rujna",
            "listopada",
            "studenog",
            "prosinca",
        ),
        1,
    )
}


MONTHS.update(
    studenoga=11, sijecanj=1, veljaca=2, ozujak=3, travanj=4,
    svibanj=5, lipanj=6, srpanj=7, kolovoz=8, rujan=9,
    listopad=10, studeni=11, prosinac=12,
)


def folded(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.lower())
        if not unicodedata.combining(c)
    )


def resolve_link(base, href):
    """Keep malformed link syntax local to the page that supplied it."""
    if re.search(r"[\x00-\x20\x7f]", href):
        raise AdapterError("Unescaped whitespace or control in publisher URL")
    try:
        return urllib.parse.urljoin(base, href)
    except ValueError:
        raise AdapterError("Malformed publisher link") from None


def public_url(value):
    try:
        parsed = urllib.parse.urlsplit(value)
        if parsed.scheme == "http" and parsed.netloc == "www.unizg.hr":
            parsed = parsed._replace(scheme="https")
        if (
            parsed.scheme != "https"
            or parsed.hostname != "www.unizg.hr"
            or parsed.username
            or parsed.password
            or parsed.port
            or parsed.query
            or re.search(r"[\x00-\x20\x7f]", parsed.path)
            or ".." in urllib.parse.unquote(parsed.path).split("/")
        ):
            raise ValueError()
        allowed = (
            parsed.path == "/robots.txt"
            or parsed.path == urllib.parse.urlsplit(SOURCE_URL).path
            or parsed.path == urllib.parse.urlsplit(RECTORATE_URL).path
            or parsed.path == urllib.parse.urlsplit(RESEARCH_URL).path
            or parsed.path.startswith(
                urllib.parse.urlsplit(CATALOGUE_URL).path
            )
            or parsed.path.startswith("/nc/vijest/article/")
            or any(
                parsed.path.startswith(urllib.parse.urlsplit(u).path)
                for u in LISTINGS
            )
        )
        if not allowed:
            raise ValueError()
    except ValueError:
        raise AdapterError(
            "Unsupported official source route", "access"
        ) from None
    return urllib.parse.urlunsplit(parsed._replace(fragment=""))


def read_html(client, url, inventory=True):
    text, headers = client.get(url, inventory=inventory)
    if "html" not in headers.get("Content-Type", "").lower():
        raise AdapterError("Expected public HTML: " + url, "parse")
    return document_root(text)


def content_blocks(root):
    return nodes(root, class_name="csc-default")


def application_deadline(text):
    """Only parse an explicit application closing with an explicit year."""
    normalized = " ".join(folded(text).split())
    normalized = re.sub(
        r"rok za prijavu\s*:\s*(?:natjecaj je produzen\s*:\s*)?"
        r"(?:[•–-]\s*)?zakljucno do\s+"
        r"(?:(?:utorka|petka|cetvrtka|ponedjeljka|srijede),?\s+)?",
        "rok za prijavu: ", normalized,
    )
    normalized = re.sub(
        r"natjecaj ostaje otvoren do\s+|prijave se otvaraju [^!?]{0,40}?"
        r"te traju do\s+|rok za slanje potpune prijavne dokumentacije"
        r"[^!?]{0,280}?najkasnije do\s+",
        "rok za prijavu: ", normalized,
    )
    normalized = re.sub(
        r"rok za on-?line prijave\s*:\s*"
        r"|(?:prijavnu dokumentaciju s naznakom natjecaja|"
        r"natjecajnu dokumentaciju) potrebno je do\s+"
        r"|krajnji rok za slanje dokumentacije je\s+"
        r"|krajnji rok za prijavu\s*=\s*",
        "rok za prijavu: ", normalized,
    )
    normalized = re.sub(
        r"rok za prijavu\s*\(datum zaprimanja dokumentacije\)\s*:",
        "rok za prijavu: ", normalized,
    )
    normalized = re.sub(
        r"(rok za prijavu:\s*)(?:ponedjeljka|utorka|srijede|cetvrtka|"
        r"petka|subote|nedjelje|ponedjeljak|utorak|srijeda|cetvrtak|"
        r"petak|subota|nedjelja),?\s*",
        r"\1", normalized,
    )
    normalized = re.sub(
        r"(rok za prijavu:\s*\d)\s+(\d\.)", r"\1\2", normalized
    )
    normalized = re.sub(
        r"(\d{1,2}\.\s*[a-z]+\s*20\d)\s+(\d)\b", r"\1\2", normalized
    )
    normalized = re.sub(
        r"(rok za prijavu:\s*)(?:(?:petka|srijede|utorka|cetvrtka|"
        r"ponedjeljka),?\s*)+", r"\1", normalized
    )
    normalized = re.sub(
        r"zainteresirani kandidati trebaju do (?:kraja dana|zakljucno)"
        r"\s+(?:(?:petka|cetvrtka|srijede|utorka|ponedjeljka),?\s+)?"
        r"|(?:nacin i )?rok za prijavu:\s*[^!?]{0,650}?"
        r"najkasnije do\s+(?:ponedjeljka|utorka|srijede|cetvrtka|petka),?\s+"
        r"|rok za prijavu:\s*[^!?]{0,180}?do najkasnije\s+",
        "rok za prijavu: ", normalized,
    )
    normalized = re.sub(
        r"rok za prijavu (?:za dodjelu stipendija|za studente "
        r"sveucilista u zagrebu|projekata) je\s*"
        r"(?:(?:nedjelja|subota|petak|cetvrtak|srijeda|utorak|"
        r"ponedjeljak)\s+)?",
        "rok za prijavu: ", normalized,
    )
    extension = re.compile(
        r"(?:(?:rok za (?:podnosenje |predaju )?prijav[aeu]"
        r"(?: na natjecaj)?|prijave|natjecaj)\s*[-–:]?\s*"
        r"(?:je\s+|su\s+)?(?:bio\s+)?"
        r"(?:produzen[ei]?|produljen[ei]?)\s*:?\s*(?:je\s+)?"
        r"|(?:produzetak|produljenje) roka\s+)"
        r"(?:(?:do|na|zakljucno s)\s+|(?=\d{1,2}\.))",
    )
    amendments = [
        application_deadline(
            "rok za prijavu: " + normalized[match.end():match.end() + 55]
        )
        for match in extension.finditer(normalized)
    ]
    if amendments:
        return amendments[0] if len(set(amendments)) == 1 else None
    dates = set()
    date = r"(\d{1,2})\.?\s*(\d{1,2}|[a-z]+)[.,]?\s*(\d{4})"
    opening_date = r"\d{1,2}\.\s*[a-z]+\s*\d{4}\s*\.?"
    pattern = (
        r"(?:(?:krajnji\s+)?rok\s+(?:za\s+)?"
        r"(?:(?:podnosenje|predaju|slanje)\s+"
        r"(?:(?:prvih|svih)\s+)?)?"
        r"prijav(?:u|a|e|nih\s+dokumenata)"
        r"(?:\s+(?:na\s+natjecaj|za\s+stipendij[eu]))?"
        r"(?:\s*:\s*|\s+)(?:je\s+)?"
        r"(?:od\s+" + opening_date + r"\s*do\s+)?"
        r"(?:zakljucno\s+(?:s|do)\s+|do\s+|istjece\s+)?"
        r"|natjecaj (?:je )?otvoren do\s+"
        r"|natjecanje traje do\s+"
        r"|prijave(?: za [^.!?]{1,90}?)?(?: i preporuke)?\s+"
        r"moraju biti (?:primljene|zaprimljene)\s+(?:najkasnije\s+)?do\s+"
        r"(?:ponoci\s+)?"
        r"|prijavni obrazac[^.!?]{0,100}?potrebno je poslati"
        r"[^.!?]{0,120}?\b(?:e-mail|email)\s+"
        r"[\w+-]+(?:\.[\w+-]+)*@\s*(?:remove-this\.\s*)?"
        r"[\w-]+(?:\.[\w-]+)+\s+do zakljucno\s+"
        r"|(?:se mogu|mogu se|mozete) prijaviti do\s+"
        r"|prijave (?:na natjecaj )?zaprimaju se zakljucno s\s+"
        r"|rok za dostavu prijava:\s*(?:kandidati|studenti|prijavitelji)"
        r"\s+(?:moraju|trebaju)\s+(?:dostaviti|poslati|predati)\s+"
        r"(?:prijave|prijavu|dokumentaciju)\s+do\s+(?:zakljucno\s+)?"
        r"(?:(?:ponedjeljka|utorka|srijede|cetvrtka|petka),?\s+)?"
        r"|period za (?:preliminarne )?(?:online )?prijave je od\s+"
        r"\d{1,2}\.\s*\d{1,2}\.\s*\d{4}\.?\s*do\s+"
        r"|prijave\s+(?:su\s+)?(?:otvorene|moguce|traju|se zaprimaju)\s+do\s+"
        r"|prijave na natjecaj pocinju [^!?]{0,100}?i traju do\s+"
        r"|prijave za [^!?]{0,180}?traju do\s+"
        r"|prijave\s+(?:su moguce od|zapocinju)\s+"
        + opening_date
        + r"\s*(?:godine\s+)?(?:i traju\s+)?do\s+"
        r"|prijav(?:u|nu dokumentaciju)\b[^.!?]{0,140}?"
        r"najkasnije\s+(?:zakljucno\s+s|do)\s+(?:ponoci\s+)?)"
        r"(?:\d{1,2}\.\s*[a-z]+\s+(?:tj\.|odnosno|ili)\s+)?"
        + date
    )
    for match in re.finditer(pattern, normalized):
        day, month, year = match.groups()
        try:
            number = int(month) if month.isdigit() else MONTHS[month]
            closing = datetime(int(year), number, int(day))
            clock = re.match(
                r"\.?\s*(?:godine\s+)?(?:do|u|\()\s*(\d{1,2})"
                r"(?:[:.](\d{2}))?\s*(?:sati|h\b|sat\b|\))",
                normalized[match.end():],
            )
            if not clock:
                clock = re.match(
                    r"\.?\s*do\s+(\d{1,2}):(\d{2})\s*\(podne\)",
                    normalized[match.end():],
                )
            if clock:
                zone = ZAGREB
                offset = re.match(
                    r"\s*\(gmt\s*([+-]\d{1,2})\)", normalized[match.end():][
                        clock.end():
                    ],
                )
                if offset:
                    zone = timezone(timedelta(hours=int(offset[1])))
                closing = closing.replace(
                    hour=int(clock[1]), minute=int(clock[2] or 0),
                    tzinfo=zone,
                )
                dates.add(closing.isoformat())
            else:
                dates.add(closing.date().isoformat())
        except (ValueError, KeyError):
            continue
    english_months = {
        name: number
        for number, name in enumerate(
            (
                "january",
                "february",
                "march",
                "april",
                "may",
                "june",
                "july",
                "august",
                "september",
                "october",
                "november",
                "december",
            ),
            1,
        )
    }
    for match in re.finditer(
        r"(?:application deadline(?: and registration)?\s*:?\s*"
        r"|applications\s+(?:close|are due)\s+(?:on\s+)?"
        r"|open for applications from [a-z]+ \d{1,2} to )"
        r"([a-z]+) (\d{1,2}),? (\d{4})",
        normalized,
    ):
        month, day, year = match.groups()
        try:
            dates.add(
                datetime(int(year), english_months[month], int(day))
                .date()
                .isoformat()
            )
        except (ValueError, KeyError):
            continue
    for day, month, year in re.findall(
        r"(?:application deadline\s*:?\s*|applications close on\s+)"
        r"(\d{1,2})\s+([a-z]+)\s+(\d{4})", normalized
    ):
        try:
            closing = datetime(int(year), english_months[month], int(day))
            dates.add(closing.date().isoformat())
        except (ValueError, KeyError):
            continue
    return next(iter(dates)) if len(dates) == 1 else None


def material_facts(text):
    """Retain concise live funding and eligibility evidence beyond the lead."""
    normalized = folded(text)
    facts = []
    patterns = (
        (
            "Published funding: ",
            r"\d[\d., ]*\s*(?:eur\b|€)|iznos stipendije|cijena",
        ),
        (
            "Published eligibility: ",
            r"prijaviti se mogu|se mogu prijaviti|pravo prijave|uvjeti|"
            r"prosjek|ects|invaliditet|rok za podnosenje iskaza interesa",
        ),
    )
    for label, pattern in patterns:
        for match in re.finditer(pattern, normalized):
            excerpt = text[
                max(0, match.start() - 100) : match.end() + 180
            ].strip()
            fact = label + excerpt
            if fact not in facts:
                facts.append(fact)
    return facts


CLOSURE = (
    r"\b(?:natjecaj (?:je )?zatvoren|online prijava je zatvorena|"
    r"prijave su zatvorene)\b"
)


def live_record(title, url, category, text, key=None, kind="opportunity"):
    record = make_record(
        title,
        url,
        [category],
        kind=kind,
        method="publisher-html",
        evidence=[ATTRIBUTION, "Live official content: " + url]
        + material_facts(text),
    )
    record["id"] = hashlib.sha256(
        (SOURCE_ID + "|" + (key or url)).encode()
    ).hexdigest()[:24]
    record["summary_language"] = LANGUAGE
    # A short attributed factual extract; never copy an entire notice.
    summary = " ".join(text.split())
    record["summary"] = (
        summary[:480].rsplit(" ", 1)[0] if len(summary) > 480 else summary
    )
    record["deadline"] = application_deadline(text)
    if re.search(CLOSURE, folded(text)):
        record["status"] = "expired"
        record["_closed_by_publisher"] = True
    return record


def parse_courses(root, url):
    programmes = []
    current = None
    for table in nodes(root, "table"):
        for row in nodes(table, "tr"):
            cells = [n.text() for n in nodes(row, "td")]
            if len(cells) >= 2 and folded(cells[0]).replace(
                " ", ""
            ).startswith("nazivprograma"):
                if not cells[1].strip():
                    raise AdapterError(
                        "Empty catalogue programme name", "parse"
                    )
                current = (cells[1], [])
                programmes.append(current)
            elif current is not None and len(cells) == 2:
                if any(
                    word in folded(cells[0])
                    for word in (
                        "trajanje",
                        "jezik",
                        "nacin",
                        "cijena",
                        "ects",
                        "uvjet",
                    )
                ):
                    current[1].append(cells[0] + ": " + cells[1])
    records = []
    for title, facts in programmes:
        record = live_record(
            title,
            url,
            "training",
            "; ".join([title] + facts),
            key=url + "|" + title,
            kind="programme-overview",
        )
        record["deadline"] = None
        records.append(record)
    if not records:
        raise AdapterError("Missing programme table: " + url, "parse")
    return records


def current_scholarship(root):
    block = one(
        [n for n in content_blocks(root) if nodes(n, "h1")],
        "scholarship content",
    )
    # Retain the same section for both the HTML and its linked documents.
    current = Node()
    for node in block.walk():
        if node.tag in ("h2", "h3") and re.search(
            r"arhiv|prethodn|ranij|proslih", folded(node.text())
        ):
            break
        if node.tag in ("h1", "h2", "h3", "p", "li", "a"):
            current.children.append(node)
    return current


def parse_scholarships(block):
    heading = one(nodes(block, "h1"), "scholarship title").text()
    sections = []
    for node in block.walk():
        if node.tag in ("h2", "h3") and re.search(
            r"arhiv|prethodn|ranij|proslih", folded(node.text())
        ):
            break
        if node.tag in ("p", "li", "h2", "h3"):
            sections.append(node.text())
    current = " ".join(sections) or block.text()
    categories = {}
    for link in nodes(block, "a"):
        if link.text() not in current:
            continue
        match = re.match(r"([A-Z])\.\s*(stipendije\b.+)", link.text(), re.I)
        if match:
            categories.setdefault(match[1].upper(), match[2])
    if not categories:
        if not heading or not re.search(r"prijav", folded(current)):
            raise AdapterError("Scholarship call missing", "parse")
        return [live_record(heading, SOURCE_URL, "scholarships", current)]
    records = []
    for code, title in categories.items():
        record = live_record(
            title,
            SOURCE_URL,
            "scholarships",
            heading + ". " + title,
            key=SOURCE_URL + "|category-" + code,
        )
        record["classification"]["evidence"].extend(material_facts(current))
        record["deadline"] = suboffer_deadline(current)
        if "konacni rezultati natjecaja" in folded(current):
            record["status"] = "expired"
            record["_closed_by_publisher"] = True
        records.append(record)
    return records


def vacancy_deadline(text):
    """Use the cited Gazette date and the stated application window."""
    normalized = folded(text)
    gazette = re.search(
        r"\bnn,?\s*(?:br\.?|broj)?\s*\d+(?:\s*/\s*\d+)?"
        r"[.,]*\s*od\s*(\d{1,2})\.\s*(\d{1,2}|[a-z]+)\.?\s*(20\d{2})",
        normalized,
    )
    duration = re.search(
        r"rok za podnosenje prijave[^.]{0,100}?(\d{1,2}) dana od objave"
        r" natjecaja u narodnim novinama",
        normalized,
    )
    if not gazette or not duration:
        return None
    day, month, year = gazette.groups()
    try:
        month = int(month) if month.isdigit() else MONTHS[month]
        start = datetime(int(year), month, int(day)).date()
    except (ValueError, KeyError):
        return None
    return (start + timedelta(days=int(duration[1]))).isoformat()


def parse_vacancies(root):
    records = []
    for block in content_blocks(root):
        text = block.text()
        match = re.search(
            r"za popunu\s+(?:[–-]\s*)?"
            r"(?:(?:slobodnog|znanstveno-nastavnog)\s+)*"
            r"radnog mjesta\s+(.+?)(?=\s*,?\s*(?:na |neodređeno|"
            r"određeno|u punom|Stručni uvjeti))",
            text,
            re.I,
        )
        if not match:
            continue
        anchor = block.attrs.get("id", "")
        if not re.fullmatch(r"c\d+", anchor):
            raise AdapterError("Vacancy has no stable section anchor", "parse")
        title = match[1].strip(" ,.")
        records.append(
            live_record(
                title,
                RECTORATE_URL + "#" + anchor,
                "jobs",
                text[text.index(match[0]) :],
            )
        )
        records[-1]["deadline"] = (
            vacancy_deadline(text) or records[-1]["deadline"]
        )
    if not records:
        raise AdapterError("Rectorate vacancies not found", "parse")
    return records


def parse_research(root, sections):
    candidates = []
    keys = {}
    for block in content_blocks(root):
        headings = [
            node for node in block.walk() if node.tag in ("h1", "h2", "h3")
        ]
        if not headings:
            continue
        title = headings[0].text()
        if not re.search(r"poziv|natjecaj", folded(title)):
            continue
        text = block.text()
        if not re.search(r"prijav|iskaz interesa", folded(text)):
            continue
        anchor = block.attrs.get("id", "")
        if not re.fullmatch(r"c\d+", anchor):
            raise AdapterError("Research call lacks a stable anchor", "parse")
        year = re.search(r"\b20\d{2}\b", text)
        key = "UNIC" + year[0] if "UNIC" in text and year else anchor
        candidates.append((title, text, anchor, key))
        keys[key] = keys.get(key, 0) + 1
    records = []
    for title, text, anchor, key in candidates:
        if keys[key] > 1:
            key = anchor
        records.append(
            live_record(
                title,
                RESEARCH_URL,
                "grants",
                text,
                key=RESEARCH_URL + "|" + key,
                kind="institutional-grant",
            )
        )
        sections[anchor] = records[-1]
    if not records:
        raise AdapterError("Research call inventory missing", "parse")
    return records


def discover_calls(client, seed, category, errors):
    """Reconcile a moving archive with one complete, paced rescan."""
    cards, gaps, changed = scan_calls(client, seed, category)
    if gaps or not changed:
        errors.extend(gaps)
        return cards
    print("Pagination changed", seed)
    current, gaps, changed = scan_calls(client, seed, category)
    if not gaps and not changed:
        return current
    errors.extend(gaps or [seed])
    cards.update(current)
    return cards


def scan_calls(client, seed, category):
    pending, seen, cards = [seed], set(), {}
    listed_urls = set()
    advertised_total = None
    changed = False
    gaps = []
    delayed = []
    while pending or delayed:
        if pending:
            url = pending.pop(0)
            if url in seen:
                continue
            seen.add(url)
        else:
            url = delayed.pop(0)
            client.delayed.add(url)
            print("Rechecking listing", url)
        try:
            root = read_html(client, url)
        except (Unavailable, AdapterError, ValueError) as error:
            print("Unavailable listing", url, error)
            if isinstance(error, access.Interrupted) and url not in client.delayed:
                delayed.append(url)
                continue
            gaps.append(url)
            continue
        items = nodes(root, class_name="news-list-item")
        if not items:
            print("Missing call listing", url)
            gaps.append(url)
        for item in items:
            links = [
                n for n in nodes(item, "a") if n.text() and n.text() != "više"
            ]
            targets = set()
            for link in links:
                try:
                    if not link.attrs.get("href"):
                        raise AdapterError("Missing card URL")
                    target = public_url(resolve_link(url, link.attrs["href"]))
                    targets.add((target, link.text()))
                except AdapterError as error:
                    print("Incomplete card", url, error)
                    gaps.append(url)
            if len(targets) != 1:
                print("Missing or conflicting card links", url)
                gaps.append(url)
            for target, title in sorted(targets):
                listed_urls.add(target)
                if re.search(
                    r"^(?:rezultati|konacni rezultati|obavijest o rezultatima|"
                    r"najava natjecaja|online info sesije|"
                    r"informacije vezane uz natjecaj)",
                    folded(title),
                ):
                    continue
                cards[target] = (title, category)
        for box in nodes(root, class_name="tx-ttnews-browsebox"):
            total = re.search(r"od ukupno\s+(\d+)", box.text())
            if total:
                if advertised_total is not None and advertised_total != int(
                    total[1]
                ):
                    changed = True
                advertised_total = int(total[1])
            for link in nodes(box, "a"):
                try:
                    target = public_url(
                        resolve_link(url, link.attrs.get("href") or "")
                    )
                except AdapterError as error:
                    print("Incomplete pagination link", url, error)
                    gaps.append(url)
                    continue
                if (
                    target.startswith(seed)
                    and target not in seen
                    and target not in pending
                ):
                    pending.append(target)
    if advertised_total is not None and len(listed_urls) != advertised_total:
        changed = True
    print(
        f"Listing {seed}: {len(seen)} pages, {len(listed_urls)} identities",
        file=sys.stderr,
    )
    return cards, gaps, changed


def notice_blocks(content):
    """Keep paragraph/list boundaries; attachments are not HTML suboffers."""
    result = []
    for node in content.walk():
        if node.tag not in ("p", "li", "h2", "h3", "h4"):
            continue
        if any(
            child is not node and child.tag in ("p", "li")
            for child in node.walk()
        ):
            continue
        text = node.text()
        if re.match(r"privitci\s*:", folded(text)):
            break
        if text:
            result.append((node, text))
    return result


def suboffer_deadline(text):
    """Normalize explicit track-closing clauses, not event/handoff dates."""
    text = folded(text)
    text = re.sub(
        r"rok za (?:online )?prijavu\s*(?:\([^)]*\))?\s*:",
        "rok za prijavu: ",
        text,
    )
    text = re.sub(
        r"(:\s*)(?:ponedjeljak|utorak|srijeda|cetvrtak|"
        r"petak|subota|nedjelja),?\s*",
        r"\1",
        text,
    )
    text = re.sub(
        r"prijave za [^!?]{0,200}?traju do\s+",
        "rok za prijavu: ",
        text,
    )
    text = re.sub(
        r"kandidati se mogu prijaviti online do zakljucno\s+"
        r"|rok za slanje prijavne dokumentacije[^.]*? je\s+",
        "rok za prijavu: ",
        text,
    )
    candidate = re.search(
        r"rok za prijavu:\s*(\d{1,2}\.\s*[a-z]+\s*\d{4}"
        r"\.?\s*(?:do\s+\d{1,2}\s+sati)?)", text
    )
    if candidate and "za kandidate" in text:
        return application_deadline("rok za prijavu: " + candidate[1])
    explicit = re.findall(
        r"rok za prijavu:\s*(\d{1,2}\.\s*\d{1,2}\.\s*20\d{2})",
        text,
    )
    if explicit and len(set(explicit)) == 1:
        return application_deadline("rok za prijavu: " + explicit[0])
    return application_deadline(text)


def suboffer_record(
    title, url, category, label, key, facts, kind="opportunity"
):
    record = live_record(
        title + " - " + label,
        url,
        category,
        facts,
        key=url + "|" + key,
        kind=kind,
    )
    record["deadline"] = record["deadline"] or suboffer_deadline(facts)
    return record


def parse_suboffers(content, title, url, category):
    """Extract independently described offers from current HTML structure."""
    blocks = notice_blocks(content)
    heading = folded(title)
    records = []
    if "akademsku mobilnost" in heading:
        shared = [text for _, text in blocks if text != title]
        for _, text in blocks:
            match = re.match(r"([a-z])\)\s*(.+)", text)
            if not match:
                continue
            code, label = match.groups()
            incoming = "dolazne mobilnosti" in folded(label)
            facts = [text]
            for other in sorted(
                shared, key=lambda text: not suboffer_deadline(text)
            ):
                norm = folded(other)
                if re.match(r"[a-z]\)", other) or other == text:
                    continue
                if not re.search(r"mobilnosti|kandidati|prijav", norm):
                    continue
                if norm.startswith("za sastavnice") or re.search(
                    r"\bsastavnice\s+(?:vrse rangiranje|salju|dostavljaju)\b",
                    norm,
                ):
                    continue
                if "stavkama" in norm:
                    sentences = re.split(
                        r"(?<=\.)\s+(?=[A-Z])|,?\s+dok\s+", other
                    )
                    facts.extend(
                        sentence
                        for sentence in sentences
                        if code in re.findall(r"\b([a-z])\)", sentence)
                    )
                elif not incoming or not re.search(
                    r"kandidati|online|rok", norm
                ):
                    facts.append(other)
            records.append(
                suboffer_record(
                    title,
                    url,
                    "grants",
                    label,
                    code,
                    " ".join(facts),
                    kind="institutional-grant" if incoming else "opportunity",
                )
            )
        return records
    if "erasmus" in heading and "nenastavnog" in heading:
        activity_list = False
        activities = []
        deadlines = {"outgoing": [], "incoming": []}
        direction = None
        for node, text in blocks:
            norm = folded(text)
            if norm == "za aktivnosti:":
                activity_list = True
                continue
            if activity_list and node.tag == "li":
                activities.append(text)
                continue
            activity_list = False
            if "za odlazno osoblje" in norm:
                direction = "outgoing"
            elif "za dolazno nenastavno osoblje" in norm:
                direction = "incoming"
            if direction and re.search(r"rok|prijav", norm):
                deadlines[direction].append(text)
            if norm.startswith("nekoliko novina"):
                direction = None
        for text in activities:
            label, _, participants = text.partition("(")
            norm = folded(label)
            key = {
                "poucavanje": "outgoing-STA",
                "osposobljavanje": "outgoing-STT",
            }.get(norm.strip(), "activity-" + folded(label.strip()))
            outgoing = text
            if "te nenastavno osoblje iz tvrtki" in participants:
                outgoing = (
                    text.split(" te nenastavno osoblje iz tvrtki")[0] + ")"
                )
                incoming = (
                    "nenastavno osoblje iz tvrtki"
                    + participants.split("nenastavno osoblje iz tvrtki", 1)[1]
                ).rstrip("). ")
                records.append(
                    suboffer_record(
                        title,
                        url,
                        "grants",
                        label.strip() + " - " + incoming,
                        "incoming-company-teaching",
                        " ".join(
                            [label.strip() + " - " + incoming]
                            + deadlines["incoming"]
                        ),
                    )
                )
            records.append(
                suboffer_record(
                    title,
                    url,
                    (
                        "training"
                        if norm.strip() == "osposobljavanje"
                        else "grants"
                    ),
                    label.strip(),
                    key,
                    " ".join([outgoing] + deadlines["outgoing"]),
                )
            )
        return records
    if "istrazivackog boravka" in heading:
        offers = [
            text
            for _, text in blocks
            if re.match(r"\d+ stipendij[ae] za:", folded(text))
        ]
        common = [
            text
            for _, text in blocks
            if text not in offers
            and re.match(r"stipendije su otvorene|rok za prijav", folded(text))
        ]
        for text in offers:
            norm = folded(text)
            key = (
                "postdoc"
                if "poslijedoktorand" in norm
                else (
                    "PhD"
                    if "doktorand" in norm
                    else folded(text.split(":", 1)[-1])
                )
            )
            records.append(
                suboffer_record(
                    title,
                    url,
                    "fellowships",
                    text.split(":", 1)[-1].strip(" -"),
                    key,
                    " ".join([text] + common),
                )
            )
        return records
    if "azrieli" in heading:
        for _, text in blocks:
            norm = folded(text)
            if not norm.startswith("prijave za ") or "traju do" not in norm:
                continue
            label = text[: norm.index("traju do")].strip()
            cycle = re.search(r"\b(20\d{2})\.?/\s*(20\d{2}|\d{2})", norm)
            season = re.search(r"\b(proljece|jesen)\s+(20\d{2})", norm)
            if "poslijedoktorske" in norm and cycle:
                key = "postdoc" + cycle[1] + "-" + cycle[2][-2:]
            elif "doktorske" in norm and season:
                key = (
                    "PhD-"
                    + {"proljece": "Spring", "jesen": "Fall"}[season[1]]
                    + season[2]
                )
            else:
                key = folded(label)
            records.append(
                suboffer_record(title, url, "fellowships", label, key, text)
            )
        return records
    if "taiwan" in heading or "tajvan" in heading:
        sections = []
        for node, text in blocks:
            if "scholarship" in folded(text) and (
                text.split(":", 1)[0].isupper()
                or node.tag in ("h2", "h3", "h4")
            ):
                sections.append((text, []))
            elif sections:
                sections[-1][1].append(text)
        for label, facts in sections:
            norm = folded(label)
            key = (
                "Taiwan-HES"
                if norm.startswith("huayu enrichment scholarship")
                else (
                    "Taiwan-degree"
                    if norm.startswith("taiwan scholarship")
                    and "full degree" in norm
                    else norm
                )
            )
            records.append(
                suboffer_record(
                    title,
                    url,
                    "scholarships",
                    label,
                    key,
                    " ".join([label] + facts),
                )
            )
        if not records:
            for index, (_, line) in enumerate(blocks):
                if not re.match(r"\d+ (?:godisnje|stipendije)", folded(line)):
                    continue
                facts = []
                for _, other in blocks[index:]:
                    facts.append(other)
                    if application_deadline(other):
                        break
                if "degree programme" in folded(line):
                    key, label = "Taiwan-degree", "Degree Programme"
                elif "mandarinski" in folded(line):
                    key, label = "Taiwan-HES", "Huayu Enrichment Scholarship"
                else:
                    continue
                records.append(suboffer_record(
                    title, url, "scholarships", label, key, " ".join(facts)
                ))
        return records
    if "summer school" in heading or "ljetna skola" in heading:
        aliases = {
            "deep tech & business case": "Deep-Tech-Business",
            "machine learning": "Machine-Learning",
            "authentic leadership & human-centered "
            "innovation (design thinking)": "Authentic-Leadership",
            "empowering sustainability: transformative "
            "pathways in consumption": "Empowering-Sustainability",
        }
        event_months = set(MONTHS) | set(
            "sijecanj veljaca ozujak travanj svibanj lipanj srpanj "
            "kolovoz rujan listopad studeni prosinac".split()
        )
        shared_periods = [
            text
            for _, text in blocks
            if re.fullmatch(r"[A-Za-zčćđšžČĆĐŠŽ]+\s+20\d{2}\.?", text)
            and folded(text.split()[0]) in event_months
        ]
        shared_courses = False
        for node, text in blocks:
            parts = re.split(r"\s+[–-]\s+", text, maxsplit=1)
            if (
                node.tag == "li"
                and re.fullmatch(r".+\s+summer school", text, re.I)
                and not re.search(r"https?://|^više:", text, re.I)
            ):
                records.append(
                    suboffer_record(
                        title,
                        url,
                        category,
                        text,
                        "course-" + folded(text),
                        " ".join([text] + shared_periods),
                        kind="programme-overview",
                    )
                )
                shared_courses = True
                continue
            if (
                node.tag != "li"
                or len(parts) != 2
                or not re.search(r"\b20\d{2}\b", parts[1])
            ):
                continue
            label = parts[0]
            if not re.search(r"[a-z]{3}", folded(label)) or re.match(
                r"\d", label
            ):
                continue
            records.append(
                suboffer_record(
                    title,
                    url,
                    category,
                    label,
                    aliases.get(folded(label), "course-" + folded(label)),
                    text,
                    kind="programme-overview",
                )
            )
        if shared_courses:
            records.append(
                live_record(
                    title,
                    url,
                    category,
                    " ".join(text for _, text in blocks),
                    kind="programme-overview",
                )
            )
            # A single course's closing does not define the overview.
            records[-1]["deadline"] = None
        return records
    return records


def ended_cycle(title):
    """Use an explicit edition or cycle, never the card publication date."""
    text = folded(title)
    today = datetime.now(ZAGREB).date()
    years = re.findall(r"\b20\d{2}\b", text)
    if not years or max(map(int, years)) >= today.year:
        return False
    if re.search(
        r"\b(?:akademsku mobilnost|kraci posjet|stipendij\w*|"
        r"ljetn\w* skol\w*|summer (?:school|university|academy|session)|"
        r"festival|fellowship|nagrad\w*|strucn\w* praks\w*|"
        r"seed fund|diplomski studij|journey)\b",
        text,
    ) and re.search(
        r"(?:\b(?:u|za)\s+20\d{2}\.?\s*(?:g\.|godin\w*)|"
        r"\b20\d{2}\.?(?:\s*[-/]\s*(?:20)?\d{2}\.?)?\s*\)?$)",
        text,
    ):
        short = re.search(r"\b(20\d{2})\.?\s*[-/]\s*(\d{2})\b", text)
        return not short or int(short[1][:2] + short[2]) < today.year
    match = re.search(
        r"(?:ak\.?\s*god\.?|akademsk[a-z]+ godin[a-z]+|"
        r"zimski semestar|ljetni semestar)\s*"
        r"(20\d{2})\.?\s*/\s*(20\d{2}|\d{2})\b",
        text,
    )
    if not match:
        return False
    start, end = match.groups()
    if len(end) == 2:
        end = start[:2] + end
    return int(end) == int(start) + 1 and int(end) < today.year


def course_end(text, title=""):
    """Read delivery dates only from an attendance clause or schedule."""
    normalized = " ".join(folded(text).split())
    heading = " ".join(folded(title).split())
    months = {
        "sijecanj": 1, "veljaca": 2, "ozujak": 3, "travanj": 4,
        "svibanj": 5, "lipanj": 6, "srpanj": 7, "kolovoz": 8,
        "rujan": 9, "listopad": 10, "studeni": 11, "prosinac": 12,
    }
    dates = []
    for match in re.finditer(
        r"(?:(?:od\s+)?\d{1,2}\.\s*(?:[a-z]+\s*)?(?:do|[–-])\s*"
        r"(?P<day>\d{1,2})\.\s*)?"
        r"(?P<month>[a-z]+)\s+(?P<year>20\d{2})\b"
        r"|od\s+\d{1,2}\.\s*\d{1,2}\.\s*20\d{2}\.?\s*do\s*"
        r"(?P<end_day>\d{1,2})\.\s*(?P<end_month>\d{1,2})\.\s*"
        r"(?P<end_year>20\d{2})\b",
        normalized,
    ):
        month = match["month"]
        if month and month not in months and month not in MONTHS:
            continue
        lead = normalized[max(0, match.start() - 150):match.start()]
        direct = heading and lead.rstrip().endswith(heading)
        if heading and match["day"] and heading in normalized[:match.start()]:
            intro = normalized[:match.start()].rsplit(heading, 1)[-1]
            direct = direct or bool(re.fullmatch(
                r"\s*(?:[a-z]+[- ]?){1,6}\s*\([a-z]+\)\s*", intro
            ))
        # A range can consume "od" as part of its opening date.
        period = r"\bu razdoblju(?:\s+od)?\s*$"
        delivery = re.search(
            r"(?:odrzav|odrzat|odrzati|organizir|termin|datumi|"
            r"pohadan|izvod|odvij|trajanju|ostvariti se|"
            r"(?:sudjelov\w*|organizir\w*|edukacij\w*)"
            r"[^.!?]{0,65}" + period + r"|"
            r"ljetn[a-z]* skol[a-z]*|summer school|summer program|"
            r"winter school|tecaj|radionic|course dates|attendance|"
            r"programi|program traje|u ciklusima|"
            r"program uzivo|sesije|akademija|summer academy|"
            r"winter university|winter course|summer program|"
            r"ljetn[a-z]* program|ljetn[a-z]* skol[a-z]*|"
            r"zimske tecajeve|programa:|course w\d|ispita je|"
            r"online\s*[–-]\s*(?:od\s*)?|ljetn[a-z]* skol[a-z]*\s*[\"“])"
            r"[^!?]{0,110}$", lead
        )
        following = normalized[match.end():match.end() + 55]
        if match["end_day"]:
            delivery = re.search(
                r"(?:odrz\w*|odvij\w*|izvod\w*|pohad\w*|attendance|"
                r"course dates|program traje|ostvariti se|"
                r"organizir\w*[^.!?]{0,40}\b(?:skol\w*|tecaj\w*|course))"
                r"[^.!?]{0,60}$", lead
            )
            if not delivery:
                continue
        if match["end_day"] or re.search(period, lead):
            clause = re.split(r"[.!?]", lead)[-1]
            if re.search(
                r"prijav|registrac|upis|rok|deadline|application|registration",
                clause,
            ):
                continue
        if not (delivery or direct or re.match(
            r"\.?\s*odrzat ce se\b|"
            r"\.?\s*organizir[a-z]*\s+(?:ljetn|zimsk|tecaj|"
            r"[“\"]?kosovo international summer academy)", following
        )):
            continue
        # A new delivery clause can follow a registration statement.
        exclusions = list(re.finditer(
            r"prijav|registrac|objav|rok|deadline|application|"
            r"registration|published|upis|popust|kotizacij", lead
        ))
        if exclusions and (
            not delivery or exclusions[-1].start() > delivery.start()
        ):
            continue
        if match["end_day"]:
            try:
                end = datetime(
                    int(match["end_year"]), int(match["end_month"]),
                    int(match["end_day"]),
                ).date()
            except ValueError:
                continue
            dates.append(end)
            continue
        if not match["day"] and month not in months:
            if not re.search(
                r"(?:odrzavanja ispita je\s*\d{1,2}\.|"
                r"(?:do|i|tijekom|u|od)\s+(?:kraja|pocetka)?)\s*$", lead
            ):
                continue
        number = months.get(month) or MONTHS[month]
        year = int(match["year"])
        if match["day"]:
            try:
                end = datetime(year, number, int(match["day"])).date()
            except ValueError:
                continue
        else:
            end = datetime(year, number, 1).date()
            end = (end.replace(day=28) + timedelta(days=4)).replace(day=1)
            end -= timedelta(days=1)
        dates.append(end)
    # A year alone bounds delivery only when it dates the actual schools.
    for year in re.findall(
        r"\borganizir\w*\s+(?:\w+\s+)?(?:ljetn\w*|zimsk\w*)\s+"
        r"skol\w*\s+u\s+(20\d{2})\.\s*godini\b", normalized
    ):
        dates.append(datetime(int(year), 12, 31).date())
    return max(dates, default=None)


def mobility_end(text):
    """A fixed mobility period is an eligibility bound, not a deadline."""
    normalized = folded(text)
    ends = set()
    for match in re.finditer(
        r"zavrsetak mobilnosti je najkasnije\s+"
        r"(\d{1,2})\.\s*([a-z]+)\s*(20\d{2})", normalized
    ):
        day, month, year = match.groups()
        if month in MONTHS:
            ends.add(datetime(int(year), MONTHS[month], int(day)).date())
    for match in re.finditer(
        r"razdoblje mobilnosti od \d{1,2}\.\d{1,2}\.\d{4}\.?\s*"
        r"do\s*(\d{1,2}\.\d{1,2}\.\d{4})"
        r"|produzeno je razdoblje u kojem se mogu odraditi mobilnosti"
        r":\s*zakljucno do\s*(\d{1,2}\.\d{1,2}\.\d{4})",
        normalized,
    ):
        value = match[1] or match[2]
        ends.add(datetime.strptime(value, "%d.%m.%Y").date())
    return max(ends).isoformat() if ends else None


def parse_call(root, url, category):
    content = one(
        [n for n in nodes(root, class_name="single-news") if nodes(n, "h1")],
        "call detail",
    )
    titles = nodes(content, "h1")
    if not titles or not titles[0].text():
        raise AdapterError("Missing call title: " + url)
    title = titles[0].text()
    text = content.text()
    if not text.partition(title)[2].strip() and not nodes(content, "a"):
        raise AdapterError("Incomplete call detail: " + url, "parse")
    if "strucn" in folded(title) and "praks" in folded(title):
        category = "internships"
    elif "stipend" in folded(title):
        category = "scholarships"
    offers = parse_suboffers(content, title, url, category)
    if offers:
        if all(r["kind"] == "programme-overview" for r in offers):
            shared = [
                sentence for node, line in notice_blocks(content)
                if node.tag == "p"
                for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", line)
                if re.search(
                    r"\b(?:za sve (?:tecajeve|programe|skole|ljetne skole)|"
                    r"for all (?:courses|programmes|programs|schools))\b",
                    folded(sentence),
                )
            ]
            common = application_deadline(" ".join(shared))
            for offer in offers:
                if not offer["deadline"]:
                    offer["deadline"] = common
        # A single common staff closing applies to all listed activities.
        if "nenastavnog" in folded(title) and "erasmus" in folded(title):
            common = application_deadline(text)
            if common and not re.search(
                r"za dolazno|za odlazno", folded(text)
            ):
                for offer in offers:
                    if not offer["deadline"]:
                        offer["deadline"] = common
        return offers
    paragraphs = [n.text() for n in nodes(content, "p") if len(n.text()) > 60]
    summary = " ".join(paragraphs[:2]) or text
    record = live_record(title, url, category, text)
    record["summary"] = (
        summary[:480].rsplit(" ", 1)[0] if len(summary) > 480 else summary
    )
    tracks = []
    if re.search(r"\bSMS\s*[-(]", text):
        tracks.append(("SMS", "scholarships"))
    if re.search(r"\bSMT\s*[-(]", text):
        tracks.append(("SMT", "internships"))
    if not tracks and "erasmus" in folded(title):
        if "strucn" in folded(title) and "praks" in folded(title):
            tracks = [("SMT", "internships")]
        elif "studijski boravak" in folded(
            title
        ) and "drzave clanice" in folded(title):
            tracks = [("SMS", "scholarships")]
    if "kombinirane intenzivne programe" in folded(title):
        tracks = [("BIP", "grants")]
    records = []
    for code, track_category in tracks:
        track = dict(record)
        # Document review adds evidence independently for each track.
        classification = record["classification"]
        track["classification"] = dict(
            classification, evidence=classification["evidence"].copy()
        )
        track["id"] = hashlib.sha256(
            (SOURCE_ID + "|" + url + "|" + code).encode()
        ).hexdigest()[:24]
        track["category"] = track_category
        track["categories"] = [track_category]
        track["summary"] = code + ": " + record["summary"]
        records.append(track)
    return records or [record]


def call_documents(root, url, records, errors):
    """Check linked calls and amendments for unresolved terms."""
    if not records:
        return
    for link in nodes(root, "a"):
        href = link.attrs.get("href") or ""
        filename = re.split(r"[?#]", href, maxsplit=1)[0].rsplit("/", 1)[-1]
        if not filename.lower().endswith(".pdf"):
            continue
        label = folded(link.text() + " " + filename)
        amendment = re.search(r"produlj|produz|izmjen|isprav|dopun", label)
        if not amendment and (
            not re.search(
                r"natjecaj|poziv|call for|application deadline|announcement|"
                r"subsidy|scholarship|stipendij", label
            )
        ):
            continue
        if re.search(
            r"obrazac|izjava|rezultati|odluka o dodjeli|razdioba|"
            r"odluka o raspisu|upute za|pravilnik|potvrda|popis sastavnica|"
            r"dokazna dokumentacija|pojasnjenje mogucnosti|"
            r"procedure i kriteriji|odluka o kriterijima|odluka senata|"
            r"upute uz|informacijski letak|^letak |popis partner|"
            r"odluka o (?:natjecaju|drugom krugu|cetvrtom krugu|trecem krugu)|"
            r"odluka o sedmom krugu|odluka o raspisivanju|odluka o raspisu|"
            r"popis visokoskolskih|nadopuna popisa",
            label,
        ):
            continue
        try:
            target = resolve_link(url, href)
        except AdapterError:
            print("Malformed document link", url)
            errors.extend(record["url"] for record in records)
            continue
        if target.startswith("http://www.unizg.hr/"):
            target = "https://" + target[7:]
        if not target.startswith(WEBSITE_URL):
            continue
        yield target, label, bool(amendment)


def queue_documents(queue, root, url, records, errors):
    documents = list(call_documents(root, url, records, errors))
    has_amendment = any(amendment for _, _, amendment in documents)
    today = datetime.now(ZAGREB).date().isoformat()
    for target, label, amendment in documents:
        named = [r for r in records if folded(r["title"]) in label]
        if len(records) > 1 and url == SOURCE_URL:
            named = [r for r in records
                     if folded(r["title"].rsplit(". ", 1)[-1]) in label]
            if not named and re.search(r"kategorij|stipendije za", label):
                continue
        scoped = named or records
        # A revised schedule may restore eligibility while the original
        # call remains the only source of the application deadline.
        if not amendment and all(
            r["deadline"] or r["status"] == "expired"
            or (
                not has_amendment
                and (r.get("_edition_ended") or r.get("_course_end", today) < today)
            )
            for r in scoped
        ):
            continue
        ids = [r["id"] for r in scoped]
        queue.append((target, label, amendment, ids))


def queue_programmes(queue, root, url, records, errors):
    by_title = {r["title"]: r for r in records}
    for table in nodes(root, "table"):
        programme = None
        for row in nodes(table, "tr"):
            cells = nodes(row, "td")
            if len(cells) >= 2 and folded(cells[0].text()).replace(
                " ", ""
            ).startswith("nazivprograma"):
                programme = by_title.get(cells[1].text())
            if programme:
                queue_documents(queue, row, url, [programme], errors)


def queue_sections(queue, root, url, sections, errors):
    for block in content_blocks(root):
        anchor = block.attrs.get("id")
        if not anchor:
            continue
        if anchor in sections:
            queue_documents(queue, block, url, [sections[anchor]], errors)


def document_track(record, label, text):
    track = re.match(r"(SMS|SMT|BIP):", record["summary"])
    if not track:
        return False
    terms = folded(text)
    shared = (
        "studijsk" in terms and "strucn" in terms
        and "kratku mobilnost" in terms
        and not re.search(r"\b(?:sms|smt)\b", label)
    )
    return shared or re.search(
        rf"(?<![a-z]){track[1].lower()}(?![a-z])", label
    )


def amendment_date(text):
    """Use a stated issue date, never the deadline or link order."""
    dates = set()
    for day, month, year in re.findall(
        r"\b(?:datum (?:objave|odluke|izdavanja|potpisa)|"
        r"objavljeno|published|issued|signed|"
        r"(?:u )?zagrebu|zagreb)"
        r"\s*[:,]?\s*(?:dana\s+)?"
        r"(\d{1,2})\.\s*(\d{1,2}|[a-z]+)\.?\s*(20\d{2})",
        folded(text),
    ):
        try:
            number = int(month) if month.isdigit() else MONTHS[month]
            dates.add(datetime(int(year), number, int(day)).date())
        except (ValueError, KeyError):
            continue
    return next(iter(dates)) if len(dates) == 1 else None


def amended_deadline(changes):
    """Resolve conflicting deadlines by the publisher's dated decisions."""
    deadlines = {deadline for _, deadline in changes}
    if len(deadlines) == 1:
        return next(iter(deadlines))
    if all(issued for issued, _ in changes):
        latest = max(issued for issued, _ in changes)
        current = {
            deadline for issued, deadline in changes if issued == latest
        }
        if len(current) == 1:
            return next(iter(current))
    raise AdapterError(
        "Conflicting amendments without a unique latest decision"
    )


def read_documents(client, queue):
    """Recheck missing documents once after all independent URLs."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    seen = {}
    failures = {}
    pending = dict.fromkeys(item[0] for item in queue)
    for delayed in (False, True):
        for target in pending:
            if delayed:
                print("Rechecking attachment",
                      urllib.parse.urlsplit(target).path)
                client.delayed.add(target)
            try:
                reader = PdfReader(BytesIO(client.pdf(target)))
                text = " ".join(page.extract_text() for page in reader.pages)
                if not text.strip():
                    raise Unavailable("Unreadable PDF")
            except (PdfReadError, UnicodeError, Unavailable, ValueError) as error:
                failures[target] = error
                continue
            except RuntimeError as error:
                # The origin or budget is closed. Keep earlier verified PDFs.
                for url, *_ in queue:
                    if url not in seen:
                        failures.setdefault(url, error)
                return seen, failures, error
            seen[target] = text
            failures.pop(target, None)
        pending = failures.copy()
    return seen, failures, None


def bilateral_scope(group, label, clause, scope_only=False):
    """Require scope in the same clause as the change."""
    label = folded(label).replace("_", " ")
    terms = folded(clause)
    shared = (
        r"\b(?:za sva sveucilista|za sve partnerske ustanove|"
        r"for all (?:universities|partner institutions))\b"
    )
    link_matches = []
    names = {}
    for offer in group.values():
        name = folded(offer["title"].rsplit(" - ", 1)[-1])
        if not name or name in names:
            return []
        names[name] = offer
        if name and name in label:
            link_matches.append(offer)
    if re.search(shared, terms):
        if scope_only and not re.fullmatch(shared, terms.rstrip(" :")):
            return []
        if link_matches or any(name in terms for name in names):
            return []
        return list(group.values())
    if not names or re.search(shared, label):
        return []
    choices = "|".join(re.escape(name) for name in sorted(
        names, key=len, reverse=True
    ))
    first = re.search(
        rf"(?:^|\b(?:za|for)\s+)({choices})\b", terms
    )
    if not first:
        return []
    matches = [names[first[1]]]
    tail = terms[first.end():]
    while separator := re.match(r"\s*(?:,\s*)?(?:and|i|te)\s+|\s*,\s*", tail):
        tail = tail[separator.end():]
        following = re.match(rf"({choices})\b", tail)
        if not following or names[following[1]] in matches:
            return []
        matches.append(names[following[1]])
        tail = tail[following.end():]
    if scope_only and (first.start() or tail.strip(" :")):
        return []
    if link_matches and set(r["id"] for r in link_matches) != {
        r["id"] for r in matches
    }:
        return []
    return matches


def bilateral_changes(group, label, text):
    """Keep distinct decisions separate and fail closed on ambiguous terms."""
    if re.search(
        r"\b(?:except\w*|exclud\w*|other than|apart from|"
        r"osim|izuzev\w*|iskljucuj\w*|iznim\w*|ne odnosi se)\b",
        folded(text + " " + label),
    ):
        return None
    changes = []
    timing = (
        r"\b(?:application deadlines?|applications (?:close|are due)|"
        r"rok(?:a|ovi)? za (?:podnosenje |predaju |slanje )?prijav\w*|"
        r"prijave (?:traju|su otvorene)|zavrsetak mobilnosti|"
        r"razdoblje mobilnosti|produzeno je razdoblje|"
        r"produljenje roka|produzetak roka)\b"
    )
    # Match boundaries on folded text, but retain the original PDF wording.
    normalized = folded(text)
    action = rf"(?:{timing}|{CLOSURE})".replace(" ", r"\s+")
    decision = r"(?:(?:za|for)\s+[^.!?;\n]+?[ \t]+)?" + action
    dated_sentence = r"(?:(?:za|for)\s+[^.!?;]+?\s+)?" + action
    line_decision = r"(?:(?:za|for)\s+[^.!?;\n]+?\s+)?" + action
    boundaries = re.finditer(
        r"(?<=[!?;])\s+|(?<!\d)\.\s+|"
        r"(?<=\d{4}\.)\s+(?=" + dated_sentence + r")|"
        r"(?<=\d{4})[ \t]+(?=" + decision + r")|"
        r"\n+\s*(?=" + line_decision + r")",
        normalized,
    )
    clauses = []
    start = 0
    for boundary in boundaries:
        prefix = " ".join(normalized[start:boundary.start()].split())
        if (re.search(timing, prefix)
                and re.match(r"(?:za|for)\b", normalized[boundary.end():])
                and not bilateral_scope(group, label, prefix)):
            continue
        if "\n" in boundary[0] and bilateral_scope(
            group, label, prefix, scope_only=True
        ):
            continue
        clauses.append((start, boundary.start()))
        start = boundary.end()
    clauses.append((start, len(normalized)))
    # Decomposed accents can change character offsets during folding.
    if len(normalized) != len(text):
        offsets = [
            index for index, character in enumerate(text)
            for _ in folded(character)
        ] + [len(text)]
        clauses = [(offsets[a], offsets[b]) for a, b in clauses]
    for start, end in clauses:
        clause = " ".join(text[start:end].split())
        normalized = folded(clause)
        deadline = application_deadline(clause)
        mobility = mobility_end(clause)
        closed = re.search(CLOSURE, normalized)
        signals = re.findall(timing, normalized)
        if (len(signals) > 1 or (signals and not (deadline or mobility))
                or (closed and (deadline or mobility))):
            return None
        if not (deadline or mobility or closed):
            continue
        offers = bilateral_scope(group, label, clause)
        if not offers:
            return None
        changes.extend((offer, clause) for offer in offers)
    return changes


def document_terms(client, records, queue, errors, verified, stopped=None):
    """Verify each independent offer group even when other PDFs fail."""
    if stopped:
        seen = {}
        failures = {url: stopped for url, *_ in queue}
    else:
        seen, failures, stopped = read_documents(client, queue)
    print(f"Read {len(seen)} distinct call documents")
    invalid = set(errors)
    groups = {}
    linked = {key for _, _, _, ids in queue if len(ids) > 1 for key in ids}
    for record in records:
        key = record["id"]
        scope = record["url"] if key in linked else key
        groups.setdefault(scope, []).append(record)
    for group in groups.values():
        url = group[0]["url"]
        if url in invalid:
            continue
        ids = {record["id"] for record in group}
        references = [
            item for item in queue if ids.intersection(item[3])
        ]
        try:
            verified.extend(
                apply_documents(group, references, seen, failures, errors)
            )
        except (AdapterError, ValueError, KeyError) as error:
            print("Incomplete terms", urllib.parse.urlsplit(url).path, error)
            errors.append(url)
    return stopped


def apply_documents(records, queue, seen, failures, errors):
    separate = {}
    amendments = {}
    schedules = {}
    mobility_dates = {}
    unmatched = {}
    queue = sorted(queue, key=lambda item: (item[2], item[0], item[1]))
    records = parse_inventory(records)
    by_id = {r["id"]: r for r in records}
    for target, label, amendment, ids in queue:
        offers = [by_id[key] for key in ids]
        if target in failures:
            continue
        text = seen[target]
        deadline = application_deadline(text)
        mobility = mobility_end(text) if amendment else None
        scoped = None
        if len(offers) == 1 and "/bilaterala/" in target.lower():
            original = offers[0]
            if "studentsku razmjenu" in folded(original["title"]):
                # Each host/semester call has its own terms and closing date.
                key = original["id"]
                title = label.rsplit(" ", 1)[0].replace("_", " ")
                if not amendment:
                    offer = live_record(
                        original["title"] + " - " + title,
                        target, original["category"], text,
                    )
                    if original["status"] == "expired":
                        offer["status"] = "expired"
                    for field in (
                        "_closed_by_publisher", "_mobility_end",
                        "_edition_ended", "_course_end",
                    ):
                        if field in original:
                            offer[field] = original[field]
                    group = separate.setdefault(key, {})
                    if target in group:
                        if group[target]["title"] != offer["title"]:
                            raise AdapterError("Conflicting bilateral titles")
                        continue
                    group[target] = offer
                    by_id[offer["id"]] = offer
                    offers = [offer]
                elif key in separate:
                    scoped = bilateral_changes(separate[key], label, text)
                    if scoped is None or (not scoped and (deadline or mobility)):
                        unmatched[target] = (key, deadline, mobility)
                        scoped = []
        issued = amendment_date(text) if amendment else None
        if scoped is None:
            scoped = [(offer, text) for offer in offers]
        for record, clause in scoped:
            if clause != text:
                deadline = application_deadline(clause)
                mobility = mobility_end(clause)
            elif len(offers) > 1 and record["url"] != SOURCE_URL:
                name = folded(record["title"].rsplit(" - ", 1)[-1])
                if (name not in label and name not in folded(text)
                        and not document_track(record, label, text)):
                    continue
            if re.search(CLOSURE, folded(clause)):
                record["status"] = "expired"
                record["_closed_by_publisher"] = True
            if deadline and amendment:
                changes = amendments.setdefault(record["id"], [])
                changes.append((issued, deadline, target))
            elif deadline and not record["deadline"]:
                record["deadline"] = deadline
            if mobility:
                mobility_dates.setdefault(record["id"], []).append(
                    (issued, mobility, target)
                )
            elif amendment and (
                "_course_end" in record or "_edition_ended" in record
            ):
                end = course_end(clause)
                if end:
                    schedules.setdefault(record["id"], []).append(
                        (issued, end.isoformat(), target)
                    )
            if deadline or amendment or record["status"] == "expired":
                evidence = record["classification"]["evidence"]
                reference = "Official terms: " + target
                if reference not in evidence:
                    evidence.append(reference)
                    evidence.extend(material_facts(clause))
    now = datetime.now(ZAGREB)
    today = now.date().isoformat()
    unresolved = set()
    conflicts = set()
    excluded = set()
    for field, decisions in (
        ("deadline", amendments), ("_mobility_end", mobility_dates),
        ("_course_end", schedules),
    ):
        for key, changes in decisions.items():
            try:
                by_id[key][field] = amended_deadline(
                    [(issued, value) for issued, value, _ in changes]
                )
            except AdapterError:
                conflicts.add(key)
                excluded.add(key)
                for issued, value, target in changes:
                    unresolved.add(target)
                    print("Conflicting amendment",
                          urllib.parse.urlsplit(target).path, "record", key,
                          field, value, "issued", issued)
    for target, (key, deadline, mobility) in unmatched.items():
        path = urllib.parse.urlsplit(target).path
        parent = urllib.parse.urlsplit(by_id[key]["url"]).path
        print("Unmatched bilateral timing amendment", path, "record", key,
              "parent", parent, "deadline", deadline, "mobility end", mobility)
        unresolved.add(target)
        excluded.add(key)
    for target, _, amendment, ids in queue:
        if target not in failures:
            continue
        error = failures[target]
        path = urllib.parse.urlsplit(target).path
        for key in ids:
            record = by_id[key]
            deadline = record.get("deadline")
            end = record.get("_mobility_end")
            closed = record.get("_closed_by_publisher")
            historical = (
                isinstance(error, access.Missing)
                and key not in conflicts
                and key not in separate
                and (not end or end < today)
                and (closed or (end and not record.get("_shared_mobility")))
                and (not deadline or (
                    deadline < today if len(deadline) == 10
                    else datetime.fromisoformat(deadline) < now
                ))
            )
            if not historical:
                unresolved.add(target)
                excluded.add(key)
            parent = urllib.parse.urlsplit(record["url"]).path
            print(
                "Historical attachment" if historical else "Incomplete attachment",
                path, str(error) if isinstance(error, access.Missing)
                else type(error).__name__,
                "amendment" if amendment else "call",
                "record", key, "parent", parent, "deadline", deadline,
                "closed", bool(closed), "mobility end", end,
                "edition ended", bool(record.get("_edition_ended")),
            )
    if unresolved:
        path = urllib.parse.urlsplit(min(unresolved)).path
        print(f"{len(unresolved)} unresolved documents: {path}")
        errors.extend(sorted(unresolved))
    records = [r for r in records if r["id"] not in excluded]
    if separate:
        records = [r for r in records if r["id"] not in separate]
        for key, group in separate.items():
            if key not in excluded:
                records.extend(
                    r for r in group.values() if r["id"] not in excluded
                )
    for record in records:
        record.pop("_closed_by_publisher", None)
        record.pop("_shared_mobility", None)
        mobility = record.pop("_mobility_end", None)
        end = record.pop("_course_end", None)
        edition_ended = record.pop("_edition_ended", False)
        if record["id"] in schedules or record["id"] in mobility_dates:
            edition_ended = False
        if edition_ended or (end and end < today) or (
            mobility and mobility < today
        ):
            record["status"] = "expired"
    return parse_inventory(records)


def get_data(client, records, documents, errors, progress, window):
    try:
        root = read_html(client, SOURCE_URL)
        current = current_scholarship(root)
        offers = parse_scholarships(current)
        queue_documents(documents, current, SOURCE_URL, offers, errors)
        records.extend(offers)
    except (Unavailable, AdapterError, ValueError) as error:
        print("Incomplete scholarship hub", error)
        errors.append(SOURCE_URL)
    try:
        root = read_html(client, CATALOGUE_URL)
    except (Unavailable, AdapterError, ValueError) as error:
        print("Incomplete faculty directory", error)
        root = Node()
    faculties = set()
    for block in content_blocks(root):
        for link in nodes(block, "a"):
            try:
                href = link.attrs.get("href") or ""
                target = resolve_link(CATALOGUE_URL, href)
                if target.startswith(CATALOGUE_URL):
                    faculty = public_url(target)
                    if faculty != CATALOGUE_URL:
                        faculties.add(faculty)
            except AdapterError as error:
                print("Incomplete faculty link", CATALOGUE_URL, error)
                errors.append(CATALOGUE_URL)
    if not faculties:
        print("Empty faculty catalogue")
        errors.append(CATALOGUE_URL)
    for url in sorted(faculties):
        try:
            root = read_html(client, url)
            programmes = parse_courses(root, url)
            queue_programmes(documents, root, url, programmes, errors)
            records.extend(programmes)
        except (Unavailable, AdapterError, ValueError) as error:
            print("Incomplete faculty", url, error)
            errors.append(url)
    for url in (RECTORATE_URL, RESEARCH_URL):
        try:
            root = read_html(client, url)
            sections = {}
            if url == RESEARCH_URL:
                offers = parse_research(root, sections)
            else:
                offers = parse_vacancies(root)
                sections = {r["url"].split("#")[-1]: r for r in offers}
            queue_sections(documents, root, url, sections, errors)
            records.extend(offers)
        except (Unavailable, AdapterError, ValueError) as error:
            print("Incomplete inventory", url, error)
            errors.append(url)
    calls = {}
    for seed, category in LISTINGS.items():
        cards = discover_calls(client, seed, category, errors)
        for url, item in cards.items():
            calls.setdefault(url, item)
    # Rotate the rediscovered queue after the last completed notice. A
    # missing cursor never excludes a URL, and full scans still visit all.
    cursor = progress.get("resume") or ""
    if not isinstance(cursor, str):
        cursor = ""
    notices = sorted(calls, key=lambda url: (url <= cursor, url))
    print(
        f"Discovered {len(faculties)} faculty pages and {len(calls)} notices",
        file=sys.stderr,
    )
    delayed = collect_notices(
        client, {url: calls[url] for url in notices}, records, documents,
        errors, progress, window,
    )
    if delayed:
        print(f"Rechecking {len(delayed)} interrupted notices")
        client.delayed.update(delayed)
        collect_notices(
            client, delayed, records, documents, errors, progress, window
        )
    print(f"Queued {len(documents)} document references")


def collect_notices(client, calls, records, documents, errors, progress, window):
    """Keep transient misses for one paced read after independent notices."""
    delayed = {}
    for url, (_, category) in calls.items():
        # Allow one normal paced read per queued PDF before taking more work.
        reserve = len({item[0] for item in documents}) * max(
            client.limiter.physical_gap, client.limiter.robots_delay,
            client.limiter.quota_interval or 0,
        )
        if window.remaining() <= reserve + 90:
            errors.append(url)
            print("Stopping notice collection for document review")
            errors.extend(delayed)
            return {}
        window.check()
        try:
            root = read_html(client, url, False)
            offers = parse_call(root, url, category)
            content = one(
                [n for n in nodes(root, class_name="single-news")
                 if nodes(n, "h1")], "call detail"
            )
            heading = folded(nodes(content, "h1")[0].text())
            if re.match(
                r"online savjetovanje|najava (?:objave|raspisa)", heading
            ):
                if url not in client.delayed:
                    progress["resume"] = url
                continue
            body = content.text()
            mobility = mobility_end(body)
            ended = False
            if mobility:
                for offer in offers:
                    offer["_mobility_end"] = mobility
                    if len(offers) > 1:
                        offer["_shared_mobility"] = True
            edition_ended = ended_cycle(heading)
            if category in ("training", "internships") or re.search(
                r"(?:odrz\w*|odvij\w*|izvod\w*|pohad\w*|organizir\w*|"
                r"tecaj\w*)[^.!?]{0,60}\bod \d{1,2}\."
                r"|(?:sudjelov\w*|organizir\w*|edukacij\w*)"
                r"[^.!?]{0,65}\bu razdoblju od \d{1,2}\."
                r"|\bod \d{1,2}\.\s*do \d{1,2}\.\s*[a-z]+\s*"
                r"20\d{2}\.\s*odrzat ce se\b", folded(body)
            ):
                end = course_end(body, heading)
                for offer in offers:
                    if end:
                        offer["_course_end"] = end.isoformat()
                    if edition_ended:
                        offer["_edition_ended"] = True
            else:
                ended = edition_ended
            cycle = re.search(
                r"\b(?:stipendij\w*|studij\w*|razmjen\w*|mobilnost\w*)"
                r"[^.!?]{0,80}\b((?:akademsk\w+ godin\w+|ak\. god\.)"
                r"\s*20\d{2}\.?\s*/\s*(?:20)?\d{2})\b",
                folded(body),
            )
            if cycle and not re.search(
                r"\b20\d{2}\b", folded(body)[cycle.end():]
            ):
                ended = ended or ended_cycle(cycle[1])
            if ended:
                for offer in offers:
                    offer["_edition_ended"] = True
            queue_documents(documents, content, url, offers, errors)
            records.extend(offers)
            if url not in client.delayed:
                progress["resume"] = url
        except (Unavailable, AdapterError, ValueError) as error:
            print("Incomplete notice", url, error)
            if isinstance(error, access.Interrupted) and url not in client.delayed:
                delayed[url] = calls[url]
            else:
                errors.append(url)
    return delayed


def parse_inventory(records):
    unique = {}
    temporal = {
        "created_at", "updated_at", "first_seen_at",
        "last_seen_at", "last_checked_at",
    }
    for record in records:
        before = unique.get(record["id"])
        if before is not None and any(
            before.get(key) != record.get(key)
            for key in before.keys() | record.keys() if key not in temporal
        ):
            raise AdapterError("Conflicting publisher identities", "validate")
        unique.setdefault(record["id"], record)
    return list(unique.values())
