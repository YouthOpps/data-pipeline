"""Read the official MSc International Management registration calendar."""

from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from common.robots import Blocked

SOURCE = "at-klagenfurt-msc-international-management"
ENTRY = "https://www.aau.at/en/studien/master-international-management/"
WEBSITE = "https://www.aau.at/en/"
PUBLISHER = "University of Klagenfurt"

REGISTRATION = re.compile(
    r"\bregistration(?:\s+(?:period|dates?))?\s+(?:for|of)\s+"
    r"(?:the\s+)?special\s+admission\s+procedure\b", re.I
)
COHORT = re.compile(r"\bnon[-\s]*EU\b|\bnon[-\s]*EEA\b", re.I)
DATE = r"(?:\d{1,2}\.\d{1,2}\.20\d{2}|\d{1,2}\s+[A-Za-z]+\s+20\d{2})"
RANGE = re.compile(rf"({DATE})\s*(?:to|until|[-–—])\s*({DATE})", re.I)
CLOCK = re.compile(
    r"^\s*\(?\s*(?:at\s+)?(\d{1,2}:\d{2})\s*(?:hours?|hrs?|h)?\s*"
    r"\(?\s*(CEST|CET)\b", re.I
)
RESTRICTION = re.compile(
    r"\b(?:automated\s+(?:access|requests?)|web scraping|crawling)\s+"
    r"(?:of\s+(?:this|our)\s+(?:website|site)\s+)?(?:is|are)\s+"
    r"(?:strictly\s+)?(?:prohibited|forbidden|not\s+permitted|not\s+allowed)\b",
    re.I,
)
COHORTS = {"general", "non-eu-eea"}
PEOPLE = r"(?:[-\s]+(?:applicants?|citizens?|students?|nationals?))?"
EARLY_LABEL = (
    rf"(?:non[-\s]*EU(?:[-\s]*(?:/|or)\s*(?:non[-\s]*)?EEA)?"
    rf"|non[-\s]*EEA){PEOPLE}"
)
GENERAL_LABEL = rf"(?:general|EU\s*/\s*EEA){PEOPLE}"
ALL_LABEL = r"(?:all applicants|both (?:applicant groups|groups|cohorts))"
GROUP_LABEL = rf"(?:{EARLY_LABEL}|{GENERAL_LABEL}|{ALL_LABEL})"
END = (r"(?:(?:(?:is|are|has been|have been)\s+)?"
       r"(?:now\s+|currently\s+)?closed|(?:has|have)\s+ended)")
CLOSED = re.compile(
    rf"^(?:the\s+)?(?:(?P<prefix>{GROUP_LABEL})\s*:?\s+)?"
    rf"(?:registration(?: period)?|applications?)"
    rf"(?:\s+for\s+(?P<subject>{GROUP_LABEL}))?\s+{END}"
    rf"(?:\s+for\s+(?P<suffix>{GROUP_LABEL}))?[.!]?$", re.I
)
LABEL_CLOSED = re.compile(rf"^({GROUP_LABEL})\s*:\s*{END}[.!]?$", re.I)
BARE_CLOSED = re.compile(rf"^{END}[.!]?$", re.I)
HIDDEN = {"script", "style", "nav", "footer", "template", "noscript"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
HEADINGS = {f"h{n}" for n in range(1, 7)}
BLOCKS = HEADINGS | {"p", "li", "dt", "dd", "td", "th", "blockquote"}


class SecurityCheck(Blocked):
    """The official programme response is a publisher security challenge."""


def canonical_text(fragments):
    return " ".join("".join(fragments).split())


class AdmissionCalendar(HTMLParser):
    """Read visible programme headings and content independently of CSS layout."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.titles = []
        self.document_titles = []
        self.headings = []
        self.hidden_h1 = 0
        self.main_roots = 0
        self.rows = []
        self.index_directives = []
        self.canonical_urls = []
        self.fallback = None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        parent_hidden, parent_main, fragments, title = (
            self.stack[-1][1:] if self.stack else (False, False, None, None)
        )
        hidden = (parent_hidden or tag in HIDDEN or "hidden" in attrs
                  or (attrs.get("aria-hidden") or "").casefold() == "true"
                  or "display:none" in style or "visibility:hidden" in style)
        main = parent_main or tag == "main" or attrs.get("id") == "main"
        if main and not parent_main and not hidden:
            self.main_roots += 1
        if tag == "h1" and hidden:
            self.hidden_h1 += 1
        if tag == "meta" and (attrs.get("name") or "").casefold() in {
            "robots", "youthoppsbot", "youthopp"
        }:
            self.index_directives.append(attrs.get("content") or "")
        if tag == "link" and "canonical" in (attrs.get("rel") or "").casefold().split():
            self.canonical_urls.append(attrs.get("href"))
        if not hidden:
            if tag in BLOCKS:
                self.fallback = None
                if main and fragments is None:
                    fragments = []
                    self.rows.append((tag, fragments))
            if tag in HEADINGS:
                title = []
                self.headings.append((tag, main, title))
                if tag == "h1":
                    self.titles.append(title)
            elif tag == "title":
                title = []
                self.document_titles.append(title)
            if tag == "br":
                for current in (fragments, title, self.fallback):
                    if current is not None:
                        current.append(" ")
            if tag in {"div", "section", "article"} and fragments is None:
                self.fallback = None
        if tag not in VOID:
            self.stack.append((tag, hidden, main, fragments, title))

    def handle_endtag(self, tag):
        if tag in BLOCKS or tag in {"div", "section", "article"}:
            self.fallback = None
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, text):
        if not self.stack:
            return
        _, hidden, main, fragments, title = self.stack[-1]
        if hidden:
            return
        if title is not None:
            title.append(text)
        if fragments is not None:
            fragments.append(text)
        elif main:
            if self.fallback is None and text.strip():
                self.fallback = []
                self.rows.append(("text", self.fallback))
            if self.fallback is not None:
                self.fallback.append(text)


def denies_indexing(directives, headers=False):
    for value in directives:
        applies = True
        for part in value.casefold().split(","):
            directive = part.strip()
            if headers and ":" in directive:
                name, _, content = directive.partition(":")
                if name.strip() in {"max-snippet", "max-video-preview",
                                    "max-image-preview", "unavailable_after"}:
                    continue
                applies = name.strip() in {"*", "youthoppsbot", "youthopp", "robots"}
                directive = content.strip()
            if applies and re.search(r"\b(?:noindex|none)\b", directive):
                return True
    return False


def _registration_scopes(rows):
    for index, (tag, text) in enumerate(rows):
        heading = REGISTRATION.search(text)
        if not heading:
            continue
        prefix = text[:heading.start()].strip(" :")
        remainder = text[heading.end():].strip(" :")
        if prefix and prefix.casefold() != "the":
            remainder = f"{prefix} registration {remainder}" if remainder else prefix
        scope = [(tag, remainder)]
        level = int(tag[1]) if tag in HEADINGS else 7
        for next_tag, next_text in rows[index + 1:]:
            if REGISTRATION.search(next_text):
                break
            if next_tag in HEADINGS:
                related = (
                    RANGE.search(next_text) or COHORT.search(next_text)
                    or re.match(DATE, next_text, re.I)
                    or _label_groups(next_text.rstrip(" :"))
                    or CLOSED.fullmatch(next_text) or LABEL_CLOSED.fullmatch(next_text)
                    or BARE_CLOSED.fullmatch(next_text)
                )
                general_heading = re.search(r"\b(?:general|all applicants|EU/EEA)\b",
                                            next_text, re.I)
                if not related and (int(next_tag[1]) <= level or not general_heading):
                    break
            scope.append((next_tag, next_text))
        yield scope


def _read_date(value):
    fmt = "%d.%m.%Y" if "." in value else "%d %B %Y"
    return datetime.strptime(value, fmt).date()


def _is_early(label):
    return bool(COHORT.search(label) and not re.search(
        r"\b(?:except|excluding)\b", label, re.I
    ))


def _label_groups(label):
    label = re.sub(r"\s+registration(?: period)?$", "", label, flags=re.I)
    if re.fullmatch(EARLY_LABEL, label, re.I):
        return {"non-eu-eea"}
    if re.fullmatch(GENERAL_LABEL, label, re.I):
        return {"general"}
    if re.fullmatch(ALL_LABEL, label, re.I):
        return COHORTS
    return set()


def _closed_groups(scope):
    groups = set()
    for index, (_, text) in enumerate(scope):
        # The first row contains the text following the verified registration
        # heading. A bare status elsewhere needs an immediately associated label.
        statements = [text, f"registration {text}"] if index == 0 else [text]
        for statement in statements:
            closure = CLOSED.fullmatch(statement)
            if closure:
                affected = COHORTS.copy()
                for label in closure.groups():
                    if label:
                        affected &= _label_groups(label)
                groups.update(affected)
        labeled = LABEL_CLOSED.fullmatch(text)
        if labeled:
            groups.update(_label_groups(labeled[1]))
        if BARE_CLOSED.fullmatch(text):
            if index == 0 or (index == 1 and not scope[0][1]):
                groups.update(COHORTS)
            elif index:
                groups.update(_label_groups(scope[index - 1][1].rstrip(" :")))
    return groups


def _read_scope(scope, closed):
    text = "\n".join(value for _, value in scope)
    matches = list(RANGE.finditer(text))
    if any(
        not any(window.start() <= token.start() and token.end() <= window.end()
                for window in matches)
        for token in re.finditer(DATE, text, re.I)
    ):
        raise ValueError("A published registration date presentation was unreadable")
    last = 0
    for index, match in enumerate(matches):
        opening, deadline = map(_read_date, match.groups())
        if opening > deadline:
            raise ValueError("Invalid registration date range")
        label = text[last:match.start()]
        limit = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        suffix = text[match.end():limit]
        # An immediately following parenthetical cohort (without a colon/range)
        # may label this window. A prefix before the next date labels that next
        # window instead, as in the university's published non-EU/EEA wording.
        after = re.match(r"^\s*\(([^():\n]{1,120})\)", suffix)
        group = "non-eu-eea" if (
            _is_early(label) or (after and _is_early(after[1]))
        ) else "general"
        clock = CLOCK.match(suffix)
        clock_label = None
        zone = None
        if clock:
            clock_label = datetime.strptime(clock[1], "%H:%M").strftime("%H:%M")
            zone = clock[2].upper()
        yield {
            "year": opening.year, "group": group,
            "opening": opening.isoformat(), "deadline": deadline.isoformat(),
            "clock": clock_label, "zone": zone, "closed": group in closed,
        }
        last = match.end() + (after.end() if after and _is_early(after[1]) else 0)


def _diagnose(rows, scopes):
    """Bounded public calendar structure, not the complete publisher document."""
    print(f"Registration sections found: {len(scopes)}", flush=True)
    candidates = [
        text for tag, text in rows
        if tag in HEADINGS and re.search(r"registration|admission|enrolment|calendar", text, re.I)
    ]
    for text in candidates[:8]:
        print("Calendar heading:", _safe(text), flush=True)
    for index, scope in enumerate(scopes[:4], 1):
        for _, text in scope[:6]:
            if (re.search(DATE, text) or COHORT.search(text)
                    or re.search(r"\b(?:closed|ended)\b", text, re.I)):
                print(f"Calendar section {index}:", _safe(text), flush=True)


def _safe(text):
    text = re.sub(r"https?://\S+|\S+@\S+|[A-Za-z0-9_=-]{24,}", "[redacted]", text)
    return text[:160]


def _diagnose_page(parser, titles, scopes):
    """Report bounded programme identity evidence without the response body."""
    print(f"Page identity: {len(titles)} visible H1s, {parser.hidden_h1} hidden H1s, "
          f"{parser.main_roots} visible main regions, {len(scopes)} registration sections, "
          f"{len(parser.canonical_urls)} canonical links", flush=True)
    for fragments in parser.document_titles[:2]:
        print("Document title:", _safe(canonical_text(fragments)), flush=True)
    for title in titles[:4]:
        print("Programme heading:", _safe(title), flush=True)
    candidates = [
        (tag, main, canonical_text(fragments))
        for tag, main, fragments in parser.headings if tag != "h1"
    ]
    relevant = re.compile(r"international\s+management|registration|admission|"
                          r"enrolment|calendar|master|security check", re.I)
    # Relevant programme or admission headings first, then a short sample of H2/H3.
    candidates.sort(key=lambda heading: not bool(relevant.search(heading[2])))
    for tag, main, title in [row for row in candidates
                             if row[0] in {"h2", "h3"} or relevant.search(row[2])][:8]:
        print(f"Visible {tag} ({'main' if main else 'outside main'}):",
              _safe(title), flush=True)
    for href in parser.canonical_urls[:3]:
        if not href:
            print("Canonical route: missing", flush=True)
            continue
        try:
            route = urlsplit(urljoin(ENTRY, href))
            print("Canonical route:", _safe(route.hostname or "unknown host"),
                  _safe(route.path), flush=True)
        except ValueError:
            print("Canonical route: unreadable", flush=True)


def _extract(document):
    parser = AdmissionCalendar()
    parser.feed(document)
    parser.close()
    if denies_indexing(parser.index_directives):
        raise Blocked("The programme page declines indexing")
    titles = [canonical_text(value) for value in parser.titles]
    rows = [(tag, canonical_text(text)) for tag, text in parser.rows]
    scopes = list(_registration_scopes(rows))
    if not any(re.search(r"international\s+management", title, re.I)
               and re.search(r"\b(?:master|msc)", title, re.I) for title in titles):
        _diagnose_page(parser, titles, scopes)
        if any(re.fullmatch(r"security check", title, re.I) for title in titles):
            # The normal Action observed this interstitial in place of the
            # programme page despite HTTP 200. It is not a calendar change.
            raise SecurityCheck("Publisher security check replaced the programme page")
        raise ValueError("The MSc International Management heading is missing")
    canonical = urlsplit(ENTRY)
    for href in parser.canonical_urls:
        if not href:
            raise ValueError("The programme canonical link is unreadable")
        actual = urlsplit(urljoin(ENTRY, href))
        if (actual.scheme, actual.netloc, actual.path.rstrip("/")) != (
            canonical.scheme, canonical.netloc, canonical.path.rstrip("/")
        ):
            raise ValueError("Unexpected programme canonical route")
    if any(RESTRICTION.search(text) for _, text in rows):
        raise Blocked("Explicit automated-use restriction on the programme page")
    try:
        by_key = {}
        closed_without_dates = set()
        for scope in scopes:
            closed = _closed_groups(scope)
            windows = list(_read_scope(scope, closed))
            if not windows:
                closed_without_dates.update(closed)
            for window in windows:
                key = (window["year"], window["group"])
                old = by_key.get(key)
                if old:
                    if (old["opening"], old["deadline"]) != (
                        window["opening"], window["deadline"]
                    ):
                        raise ValueError("Published registration presentations disagree")
                    if old["clock"] and window["clock"] and (
                        old["clock"], old["zone"]
                    ) != (window["clock"], window["zone"]):
                        raise ValueError("Published registration closing times disagree")
                    old["clock"] = old["clock"] or window["clock"]
                    old["zone"] = old["zone"] or window["zone"]
                    old["closed"] |= window["closed"]
                else:
                    by_key[key] = window
        years = {year for year, _ in by_key}
        if not years and closed_without_dates != COHORTS:
            raise ValueError("No readable special-admission registration windows")
        if any(group in closed_without_dates and not window["closed"]
               for (_, group), window in by_key.items()):
            raise ValueError("Published registration dates and closure presentations disagree")
        for year in years:
            general = by_key.get((year, "general"))
            early = by_key.get((year, "non-eu-eea"))
            if not general or not early:
                raise ValueError("Required general and non-EU/EEA windows are incomplete")
            if early["deadline"] > general["deadline"]:
                raise ValueError("The earlier non-EU/EEA deadline contradicts the general window")
            earlier = early["deadline"] < general["deadline"]
            general["earlier"] = early["earlier"] = earlier
    except ValueError:
        _diagnose(rows, scopes)
        raise
    print(f"Scanned 1 programme page, {len(scopes)} registration sections, "
          f"{len(by_key)} distinct cohort windows.", flush=True)
    return [by_key[key] for key in sorted(by_key)]


def get_data(client):
    """Collect all visible registration windows from the permitted programme."""
    document, headers = client.get(ENTRY, inventory=True)
    if headers.get_content_type() not in {"text/html", "application/xhtml+xml"}:
        raise ValueError("Unexpected admissions document type")
    if denies_indexing(headers.get_all("X-Robots-Tag", []), headers=True):
        raise Blocked("The programme response declines indexing")
    if not re.search(r"</html\s*>", document, re.I):
        raise ValueError("The programme HTML document is incomplete")
    return _extract(document)
