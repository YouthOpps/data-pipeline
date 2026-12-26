"""Read the faculty's official single-page first-year master's inventory."""

from datetime import date, datetime, time, timedelta, timezone
from html.parser import HTMLParser
import re
import unicodedata
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from common.robots import Blocked

SOURCE = "fr-universite-de-strasbourg-m1-admissions"
ENTRY = "https://mathinfo.unistra.fr/en/admissions/admissions/"
WEBSITE = "https://mathinfo.unistra.fr/"
PUBLISHER = "Université de Strasbourg"
ATTRIBUTION = "Source: Université de Strasbourg, Faculty of Mathematics and Computer Science"
PROGRAMMES = {
    "ME195": ("Mathematics and Applications", ("mathematiques et applications",
                                              "mathematics and applications")),
    "ME197": ("Actuarial Science", ("actuariat", "actuarial science")),
    "ME192": ("Computer Science", ("informatique", "computer science")),
}
MASTER_HOSTS = {"www.monmaster.gouv.fr", "monmaster.gouv.fr"}
NATIVE_ROOT = "/fr/formations/master-MAS/"
NATIVE_PATH = re.compile(r"^/fr/formations/master-MAS/([^/]+)-(ME\d+)\.html/?$", re.I)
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
SECOND_YEAR = re.compile(
    r"\b(?:deuxi[eè]me\s+ann[eé]e\s+(?:de\s+)?master|"
    r"(?:second|2nd)\s+year\s+of\s+(?:the\s+)?master|"
    r"master\s+(?:2|M2)|M2\s+(?:admissions?|candidatures?))\b", re.I
)
CALENDAR = re.compile(
    r"\b(?:calendrier\s+(?:des\s+)?commissions\s+p[ée]dagogiques|"
    r"admissions?\s+calendar|(?:academic|pedagogical)\s+committee\s+(?:calendar|schedule)|"
    r"calendrier\s+(?:des\s+)?candidatures)\b", re.I
)
ACADEMIC_LABEL = re.compile(r"\b(?:academic year|année universitaire|intake|rentrée)\b", re.I)
FEE_CONTEXT = re.compile(
    r"\b(?:fees?|tuition|CVEC|student and campus life contribution|"
    r"droits d['’]inscription|contribution de vie étudiante et de campus)\b", re.I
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
                section = {
                    "id": attrs.get("id"), "index": len(self.sections),
                    "ancestors": tuple(parent["index"] for parent in sections),
                    "text": [], "blocks": [], "headings": [], "links": [],
                    "own_blocks": [], "own_links": [],
                }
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
                    if tag.startswith("h") and len(tag) == 2:
                        section["headings"].append(block)
                if sections:
                    sections[-1]["own_blocks"].append(block)
            if main and tag == "a" and attrs.get("href"):
                link = []
                for section in sections:
                    section["links"].append((attrs["href"], link))
                if sections:
                    sections[-1]["own_links"].append((attrs["href"], link))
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


def _catalogue_link(href):
    route = urlsplit(urljoin(ENTRY, href))
    path = route.path.casefold()
    return (route.scheme in {"http", "https"} and route.hostname == "formations.unistra.fr"
            and not route.username and not route.password
            and (path.startswith(NATIVE_ROOT.casefold())
                 or path == NATIVE_ROOT.casefold().rstrip("/")))


def _native_link(href):
    if not _catalogue_link(href):
        return None
    route = urlsplit(urljoin(ENTRY, href))
    match = NATIVE_PATH.fullmatch(route.path)
    if not match:
        raise ValueError("An advertised master's catalogue link has an unreadable native ID")
    return match[2].upper(), match[1]


def _scope(sections, known_id, predicate):
    # The historic article ID remains useful but never substitutes for content.
    candidates = [s for s in sections if predicate(s)]
    historic = [s for s in candidates if s["id"] == known_id]
    if len(historic) > 1:
        raise ValueError(f"Duplicated admissions section {known_id}")
    if not candidates:
        raise ValueError(f"No readable admissions section for {known_id}")
    if known_id != "c59289":
        # The production page now labels its 2027–2028 committee schedule
        # directly in English. A particular Mon Master link is not necessary
        # to identify that native calendar announcement.
        labelled = [s for s in candidates
                    if any(CALENDAR.search(clean(b)) for b in s["blocks"])]
        if not labelled:
            return historic[0] if historic else min(
                candidates, key=lambda section: len(clean(section["text"]))
            )
        # Keep each independently visible calendar section, rather than a
        # broad wrapper, so conflicting edition headings cannot be omitted.
        verified = [
            s for s in labelled
            if any(CALENDAR.search(clean(b)) for b in s["own_blocks"])
            or not any(s["index"] in child["ancestors"] for child in labelled)
        ]
        for section in historic:
            if section not in verified:
                verified.append(section)
        selected = min(verified, key=lambda s: (s["id"] != known_id, len(clean(s["text"]))))
        return {
            **selected,
            "blocks": [block for s in verified for block in s["blocks"]],
        }

    # Do not let a broad ancestor that also wraps M2 supply additional native
    # links. Independent visible M1 regions must reconcile even when the
    # historical ID is still present.
    candidates = [s for s in candidates
                  if not any(SECOND_YEAR.search(clean(h)) for h in s["headings"])]
    verified = [
        s for s in candidates
        if not any(s["index"] in child["ancestors"] for child in candidates)
        or s["id"] == known_id
        or (any(FIRST_YEAR.search(clean(b)) for b in s["own_blocks"])
            and any(_catalogue_link(href) for href, _ in s["own_links"]))
    ]
    if not verified:
        raise ValueError("No verified first-year programme inventory outside mixed-year sections")
    inventories = [(s, _programme_inventory(s)) for s in verified]
    union = {}
    for _, inventory in inventories:
        for native, name in inventory.items():
            if native in union and union[native] != name:
                raise ValueError("Conflicting programme labels across first-year regions")
            union[native] = name
    complete = [s for s, inventory in inventories if inventory == union]
    if not complete:
        raise ValueError("First-year application regions contain disjoint programme links")
    selected = min(complete, key=lambda s: (s["id"] != known_id, len(clean(s["text"]))))
    # Include evidence from the other independently verified M1 regions so a
    # contradictory intake or candidate cutoff cannot disappear with the layout.
    return {
        **selected,
        "text": [clean(s["text"]) + " " for s in verified],
        "blocks": [block for s in verified for block in s["blocks"]],
    }


def _academic_year(calendar, application):
    def pairs(text):
        years = set()
        for match in YEAR_PAIR.finditer(text):
            start = int(match[1])
            end = int(match[2]) if len(match[2]) == 4 else start // 100 * 100 + int(match[2])
            if end == start + 1:
                years.add(start)
        return years

    evidence = set()
    for scope, is_calendar in ((calendar, True), (application, False)):
        blocks = [clean(block) for block in scope["blocks"] if clean(block)]
        explicit = set()
        for index, value in enumerate(blocks):
            first_year = FIRST_YEAR.search(value)
            calendar_heading = is_calendar and CALENDAR.search(value)
            if FEE_CONTEXT.search(value) and not (first_year or calendar_heading):
                # Native fees and CVEC statements describe a different
                # academic year, not the first-year admissions intake.
                continue
            if not (first_year or calendar_heading or ACADEMIC_LABEL.search(value)):
                continue
            labelled_years = {int(match[1]) for match in INTAKE.finditer(value)} | pairs(value)
            explicit.update(labelled_years)
            if (not labelled_years and (calendar_heading or ACADEMIC_LABEL.search(value))
                    and index + 1 < len(blocks) and YEAR_PAIR.fullmatch(blocks[index + 1])):
                explicit.update(pairs(blocks[index + 1]))
        if len(explicit) > 1:
            raise ValueError("Multiple academic intakes in one verified source section")
        evidence.update(explicit)
    if len(evidence) > 1:
        raise ValueError("Application and calendar academic intakes disagree")
    if not evidence:
        raise ValueError("Missing or unreadable academic intake in the admissions calendar")
    return evidence.pop()


def _normalized_name(value):
    ascii_text = "".join(
        char for char in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(char)
    )
    return " ".join(re.findall(r"[a-z0-9]+", ascii_text))


def _generic_name(label):
    return bool(re.fullmatch(
        r"(?:master(?: 1| m1)?|(?:voir|see|view) (?:la )?(?:fiche|programme|program)|"
        r"en savoir plus|learn more|read more|plus d informations|"
        r"fiche (?:de formation|du master|de la mention)|site (?:web|internet))?", label
    ))


def _known_name(native, slug, label):
    name, aliases = PROGRAMMES[native]
    slug = _normalized_name(slug)
    label = _normalized_name(label)
    # Native slug and any actual programme label must describe the reviewed
    # programme; the stable code alone cannot establish the historical name.
    def includes(value, names):
        return any(re.search(rf"\b{re.escape(alias)}\b", value) for alias in names)

    others = [alias for code, (_, names) in PROGRAMMES.items()
              if code != native for alias in names]
    if not includes(slug, aliases) or includes(slug, others):
        raise ValueError("A known native programme code has a contradictory catalogue slug")
    if includes(label, others) or (not includes(label, aliases) and not _generic_name(label)):
        raise ValueError("A known native programme code has a contradictory link label")
    return name


def _programme_inventory(section):
    programmes = {}
    for href, fragments in section["links"]:
        identity = _native_link(href)
        if not identity:
            continue
        native, slug = identity
        label = clean(fragments)
        if native in PROGRAMMES:
            name = _known_name(native, slug, label)
        else:
            name = re.sub(r"^master\s*(?:[-:–—]\s*)?", "", label, flags=re.I)
            if (_generic_name(_normalized_name(label)) or not name
                    or not re.search(r"[A-Za-zÀ-ÖØ-öø-ÿ]{3}", name)):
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
            and any(_catalogue_link(href) for href, _ in s["links"]),
        )
        calendar = _scope(
            parser.sections, "c47978",
            lambda s: any(CALENDAR.search(clean(block)) for block in s["blocks"])
            or any(_mon_master(href, calendar=True) for href, _ in s["links"]),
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
