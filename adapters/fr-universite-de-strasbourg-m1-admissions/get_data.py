"""Read the faculty's official single-page first-year master's inventory."""

from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from common.robots import Blocked

SOURCE = "fr-universite-de-strasbourg-m1-admissions"
ENTRY = "https://mathinfo.unistra.fr/en/admissions/admissions/"
WEBSITE = "https://mathinfo.unistra.fr/"
PUBLISHER = "Université de Strasbourg"
ATTRIBUTION = "Source: Université de Strasbourg, Faculty of Mathematics and Computer Science"
PROGRAMMES = {
    "ME195": "Mathematics and Applications",
    "ME197": "Actuarial Science",
    "ME192": "Computer Science",
}
MASTER_HOSTS = {"www.monmaster.gouv.fr", "monmaster.gouv.fr"}
NATIVE_PATH = re.compile(r"^/fr/formations/master-MAS/[^/]+-(ME\d+)\.html/?$", re.I)
YEAR_PAIR = re.compile(r"(?<!\d)(20\d{2})\s*[-–—/−]\s*(20\d{2}|\d{2})(?!\d)")
INTAKE = re.compile(
    r"\b(?:rentrée(?:\s+universitaire)?|academic year|année universitaire|"
    r"intake(?: year)?)\s*[:–-]?\s*(20\d{2})\b",
    re.I,
)
FIRST_YEAR = re.compile(
    r"\b(?:premi[eè]re\s+ann[eé]e\s+(?:de\s+)?master|"
    r"(?:first|1st)\s+year\s+of\s+(?:the\s+)?master|"
    r"master\s+(?:1|M1)|M1\s+(?:admissions?|candidatures?))\b", re.I
)
CALENDAR = re.compile(
    r"\b(?:calendrier\s+(?:des\s+)?commissions\s+p[ée]dagogiques|"
    r"admissions?\s+calendar|academic\s+committee\s+calendar|"
    r"calendrier\s+(?:des\s+)?candidatures)\b", re.I
)
RESTRICTION = re.compile(
    r"\b(?:(?:automated (?:access|collection|requests?)|web scraping|crawling)"
    r"\s+(?:of (?:this|our) (?:website|site)\s+)?(?:is|are)\s+"
    r"(?:strictly\s+)?(?:prohibited|forbidden|not permitted|not allowed)|"
    r"(?:collecte|extraction|accès) automatisé\w*\s+(?:est|sont)\s+"
    r"(?:strictement\s+)?interdit\w*)\b", re.I
)
CHALLENGE = re.compile(
    r"^(?:security check|access denied|request blocked|verify (?:that )?you are human|"
    r"checking your browser|just a moment[.!…]*|human verification)$", re.I
)
CLOSURE = re.compile(
    r"^(?:the\s+)?(?:applications|admissions)\s+(?:for|to)\s+"
    r"(?:the\s+)?(?:first|1st)\s+year\s+of\s+(?:the\s+)?master(?:'s)?"
    r"(?:\s+programmes?)?\s+(?:are|have)\s+(?:now\s+)?"
    r"(?:closed|ended)[.!]?$|"
    r"^(?:les\s+)?candidatures\s+(?:en|pour la)\s+premi[eè]re\s+ann[eé]e\s+"
    r"de\s+master\s+sont\s+(?:désormais\s+)?(?:closes|fermées|terminées)[.!]?$",
    re.I,
)
# Only explicitly M1-wide deadlines apply to these broadly scoped records. A
# Mon Master or Études en France route-specific date is not a universal cutoff.
DEADLINE = re.compile(
    r"^(?:deadline for (?:all )?applications (?:to|for) (?:the )?"
    r"(?:first|1st) year of (?:the )?master(?:'s)?(?: programmes?)?|"
    r"date limite (?:de candidature|des candidatures) (?:en|pour la) "
    r"premi[eè]re ann[eé]e de master)\s*[:–-]?\s*(.+)$", re.I
)
PARIS = ZoneInfo("Europe/Paris")
MONTHS = {
    name: index for index, names in enumerate((
        "january janvier", "february février fevrier", "march mars",
        "april avril", "may mai", "june juin", "july juillet", "august août aout",
        "september septembre", "october octobre", "november novembre",
        "december décembre decembre",
    ), 1) for name in names.split()
}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
HIDDEN = {"aside", "footer", "form", "nav", "script", "style", "svg", "template",
          "noscript"}
BLOCKS = {"h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "dt", "dd"}
KNOWN_SECTIONS = {"c59289", "c47979", "c47978"}


def clean(fragments):
    return " ".join("".join(fragments).split())


class AdmissionsHTML(HTMLParser):
    """Read visible main content, semantic sections and native programme links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.canonical = []
        self.directives = []
        self.main_count = 0
        self.headings = []
        self.titles = []
        self.sections = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        parent = self.stack[-1][1:] if self.stack else (False, False, [], None, None, None)
        hidden, main, sections, heading, block, link = parent
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        hidden = (hidden or tag in HIDDEN or "hidden" in attrs
                  or (attrs.get("aria-hidden") or "").casefold() == "true"
                  or "display:none" in style or "visibility:hidden" in style)
        if tag == "link" and "canonical" in (attrs.get("rel") or "").casefold().split():
            self.canonical.append(attrs.get("href"))
        if tag == "meta" and (attrs.get("name") or "").casefold() in {
            "robots", "youthoppsbot", "youthopps"
        }:
            self.directives.append(attrs.get("content") or "")
        if not hidden:
            main_root = tag == "main" or attrs.get("id") == "main"
            if main_root and not main:
                self.main_count += 1
            main = main or main_root
            if main and (tag in {"article", "section"} or attrs.get("id") in KNOWN_SECTIONS):
                section = {"id": attrs.get("id"), "text": [], "blocks": [], "links": []}
                self.sections.append(section)
                sections = [*sections, section]
            if tag == "h1":
                heading = []
                self.headings.append(heading)
            if tag == "title":
                heading = []
                self.titles.append(heading)
            if main and tag in BLOCKS:
                block = []
                for section in sections:
                    section["blocks"].append(block)
            if main and tag == "a" and attrs.get("href"):
                link = []
                for section in sections:
                    section["links"].append((attrs["href"], link))
            if tag in BLOCKS | {"br", "div", "article", "section"}:
                for section in sections:
                    section["text"].append(" ")
                if tag == "br" and block is not None:
                    block.append(" ")
        if tag not in VOID:
            self.stack.append((tag, hidden, main, sections, heading, block, link))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                if tag in BLOCKS | {"div", "section", "article"}:
                    for section in self.stack[index][3]:
                        section["text"].append(" ")
                del self.stack[index:]
                break

    def handle_data(self, text):
        if not self.stack:
            return
        _, hidden, main, sections, heading, block, link = self.stack[-1]
        if hidden:
            return
        if heading is not None:
            heading.append(text)
        if main:
            for section in sections:
                section["text"].append(text)
            if block is not None:
                block.append(text)
            if link is not None:
                link.append(text)


def check_challenge(document):
    """Recognize a visible explicit challenge before a document-type check."""
    if CHALLENGE.fullmatch(document.strip()):
        raise Blocked("Publisher human verification replaced the expected response")
    if document.lstrip().startswith("<"):
        page = AdmissionsHTML()
        page.feed(document)
        page.close()
        if any(CHALLENGE.fullmatch(clean(parts)) for parts in page.headings + page.titles):
            raise Blocked("Publisher human verification replaced the expected response")


def denies_indexing(values, headers=False):
    for value in values:
        applies = True
        for part in value.casefold().split(","):
            directive = part.strip()
            if headers and ":" in directive:
                name, _, content = directive.partition(":")
                if name.strip() in {"max-snippet", "max-video-preview",
                                    "max-image-preview", "unavailable_after"}:
                    continue
                applies = name.strip() in {"*", "youthoppsbot", "youthopps", "robots"}
                directive = content.strip()
            if applies and re.search(r"\b(?:noindex|none)\b", directive):
                return True
    return False


def _mon_master(href, calendar=False):
    route = urlsplit(urljoin(ENTRY, href))
    return (route.scheme == "https" and route.netloc in MASTER_HOSTS
            and (not calendar or route.path.rstrip("/") == "/calendrier"))


def _native_link(href):
    route = urlsplit(urljoin(ENTRY, href))
    if route.scheme == "https" and route.netloc == "formations.unistra.fr":
        match = NATIVE_PATH.fullmatch(route.path)
        if match:
            return match[1].upper()
    return None


def _scope(sections, known_id, predicate):
    # The historic article ID remains useful but never substitutes for content.
    candidates = [s for s in sections if s["id"] == known_id and predicate(s)]
    if len(candidates) > 1:
        raise ValueError(f"Duplicated admissions section {known_id}")
    if candidates:
        return candidates[0]
    candidates = [s for s in sections if predicate(s)]
    if not candidates:
        raise ValueError(f"No readable admissions section for {known_id}")
    # Fallback when the publisher changes its article IDs: use a narrow scope
    # only if it represents the complete inventory among semantic candidates.
    if known_id == "c59289":
        union = {_native_link(href) for s in candidates for href, _ in s["links"]}
        union.discard(None)
        candidates = [s for s in candidates
                      if {_native_link(href) for href, _ in s["links"]} >= union]
        if not candidates:
            raise ValueError("First-year application regions contain disjoint programme links")
    else:
        calendared = [s for s in candidates if CALENDAR.search(clean(s["text"]))
                      or YEAR_PAIR.search(clean(s["text"])) or INTAKE.search(clean(s["text"]))]
        candidates = calendared or candidates
    return min(candidates, key=lambda section: len(clean(section["text"])))


def _academic_year(calendar, application):
    def pairs(text):
        years = set()
        for match in YEAR_PAIR.finditer(text):
            start = int(match[1])
            end = int(match[2]) if len(match[2]) == 4 else start // 100 * 100 + int(match[2])
            if end == start + 1:
                years.add(start)
        return years

    for scope in (calendar, application):
        text = clean(scope["text"])
        explicit = {int(match[1]) for match in INTAKE.finditer(text)} | pairs(text)
        if len(explicit) == 1:
            return explicit.pop()
        if len(explicit) > 1:
            raise ValueError("Multiple academic intakes in one verified source section")
    raise ValueError("Missing or unreadable academic intake in the admissions calendar")


def _programme_inventory(section):
    programmes = {}
    for href, fragments in section["links"]:
        native = _native_link(href)
        if not native:
            continue
        name = PROGRAMMES.get(native)
        if not name:
            name = re.sub(r"^master\s*(?:[-:–—]\s*)?", "", clean(fragments), flags=re.I)
            if not name or not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]{3}", name):
                raise ValueError("Unreadable first-year programme name")
        if native in programmes and programmes[native] != name:
            raise ValueError("Conflicting native programme names")
        programmes[native] = name
    if not programmes:
        raise ValueError("The first-year programme inventory is missing")
    return programmes


def _deadline_day(value):
    for pattern in (r"(20\d{2})-(\d{1,2})-(\d{1,2})",
                    r"(\d{1,2})[./](\d{1,2})[./](20\d{2})"):
        match = re.fullmatch(pattern, value)
        if match:
            fields = list(map(int, match.groups()))
            if len(match[1]) != 4:
                fields.reverse()
            return date(*fields)
    match = re.fullmatch(r"(\d{1,2})\s+([A-Za-zÀ-ÖØ-öø-ÿ]+)\s+(20\d{2})", value)
    if match and match[2].casefold() in MONTHS:
        return date(int(match[3]), MONTHS[match[2].casefold()], int(match[1]))
    raise ValueError("Explicit first-year candidate deadline is unreadable")


def _deadline(value):
    value = re.sub(r"^(?:on|le)\s+", "", value.strip().rstrip("."), flags=re.I)
    clock = re.fullmatch(
        r"(.+?)\s+(?:(?:at|à)\s+)?(\d{1,2})(?::|h)(\d{2})\s*"
        r"(CET|CEST|UTC|Paris time|heure de Paris)?", value, re.I
    )
    if not clock:
        return _deadline_day(value).isoformat()
    day = _deadline_day(clock[1])
    local = datetime.combine(day, time(int(clock[2]), int(clock[3])), PARIS)
    zone = (clock[4] or "").casefold()
    if zone == "utc":
        local = local.replace(tzinfo=timezone.utc)
    elif zone in {"cet", "cest"}:
        offset = timedelta(hours=1 if zone == "cet" else 2)
        local = local.replace(tzinfo=timezone(offset))
    return local.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _diagnose(sections, headings):
    print(f"Visible admissions headings: {len(headings)}; semantic regions: {len(sections)}",
          flush=True)
    for heading in headings[:3]:
        print("Page heading:", heading[:90], flush=True)
    seen = set()
    for section in sections:
        if len(seen) >= 8:
            break
        for block in section["blocks"]:
            text = clean(block)
            if (text not in seen and len(seen) < 8 and
                    (CALENDAR.search(text) or INTAKE.search(text)
                     or YEAR_PAIR.search(text) or FIRST_YEAR.search(text))):
                safe = re.sub(r"https?://\S+|\S+@\S+|[A-Za-z0-9_=-]{24,}",
                              "[redacted]", text)
                print("Calendar structure:", safe[:120], flush=True)
                seen.add(text)


def _extract(document):
    parser = AdmissionsHTML()
    parser.feed(document)
    parser.close()
    headings = [clean(items) for items in parser.headings]
    titles = [clean(items) for items in parser.titles]
    if any(CHALLENGE.fullmatch(text) for text in headings + titles):
        raise Blocked("Publisher human verification replaced the admissions page")
    if not re.search(r"</body>\s*</html>\s*$", document, re.I):
        raise ValueError("Incomplete Strasbourg admissions document")
    if denies_indexing(parser.directives):
        raise Blocked("The admissions page declines indexing")
    if any(url is None or urljoin(ENTRY, url).rstrip("/") != ENTRY.rstrip("/")
           for url in parser.canonical):
        raise ValueError("Unexpected admissions canonical route")
    if parser.main_count != 1 or not any(re.search(r"\badmissions?\b", h, re.I) for h in headings):
        _diagnose(parser.sections, headings)
        raise ValueError("Official Strasbourg admissions page identity is unreadable")
    if any(RESTRICTION.search(clean(s["text"])) for s in parser.sections):
        raise Blocked("Explicit automated-use restriction on the admissions page")
    try:
        application = _scope(
            parser.sections, "c59289",
            lambda s: FIRST_YEAR.search(clean(s["text"]))
            and any(_mon_master(href) for href, _ in s["links"])
            and any(_native_link(href) for href, _ in s["links"]),
        )
        calendar = _scope(
            parser.sections, "c47978",
            lambda s: any(_mon_master(href, calendar=True) for href, _ in s["links"]),
        )
        programmes = _programme_inventory(application)
        year = _academic_year(calendar, application)
        deadlines = set()
        closed = False
        for section in (application, calendar):
            for fragments in section["blocks"]:
                text = clean(fragments)
                closed |= bool(CLOSURE.fullmatch(text))
                match = DEADLINE.fullmatch(text)
                if match:
                    deadlines.add(_deadline(match[1]))
        if len(deadlines) > 1:
            raise ValueError("Conflicting first-year candidate deadline announcements")
    except ValueError:
        _diagnose(parser.sections, headings)
        raise
    print(f"Scanned 1 admissions page; {len(programmes)} native first-year programmes; "
          f"academic intake {year}-{year + 1}; candidate deadline "
          f"{next(iter(deadlines), 'not stated for all applicants')}.", flush=True)
    return [{"native": native, "name": name, "year": year,
             "deadline": next(iter(deadlines), None), "closed": closed}
            for native, name in sorted(programmes.items())]


def get_data(client):
    """Collect all native M1 programme links in the verified public source scope."""
    document, headers = client.get(ENTRY, inventory=True)
    if denies_indexing(headers.get_all("X-Robots-Tag", []), headers=True):
        raise Blocked("The admissions response declines indexing")
    if headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
        check_challenge(document)
        raise ValueError("Unexpected admissions document type")
    return _extract(document)
