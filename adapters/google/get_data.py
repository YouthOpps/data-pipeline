"""Read Google's native student and early-career programme inventory."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from itertools import chain
import json
import re
from urllib.parse import parse_qsl, urljoin, urlsplit
from zoneinfo import ZoneInfo

from common.robots import Blocked

SOURCE = "google"
ORIGIN = "https://www.google.com"
CAREERS = "/about/careers/applications/"
STUDENTS = CAREERS + "buildyourfuture/"
ENTRY = ORIGIN + STUDENTS
SOURCE_URL = "https://buildyourfuture.withgoogle.com/"
HUBS = {
    STUDENTS: "student",
    STUDENTS + "scholarships/": "scholarships",
    STUDENTS + "programs/": "programmes",
    STUDENTS + "apprenticeships/": "apprenticeships",
    CAREERS + "internships": "internships",
    CAREERS + "early-career": "early-career",
}
PROGRAMME_PATH = re.compile(
    rf"{CAREERS}(?:(?:buildyourfuture/)?programs/[a-z0-9-]+|"
    r"buildyourfuture/scholarships/[a-z0-9-]+|"
    r"students/[a-z0-9-]+-internships|[a-z0-9-]+-internships)/?"
)
EXCLUDED = re.compile(r"skill[- ]?bridge|gcareer", re.I)
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
TRACKING_PARAMETERS = frozenset((
    "utm_source", "utm_campaign", "utm_medium", "utm_content", "utm_term",
    "src", "ref",
))
COHORT = re.compile(r"\b(cohort|intake|class of|\d{4})\b", re.I)
MONTH = (r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
         r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|"
         r"Nov(?:ember)?|Dec(?:ember)?")
DATE = re.compile(
    rf"\b(?P<month>{MONTH})\.?\s+(?P<day>\d{{1,2}})"
    r"(?:st|nd|rd|th)?(?:,\s*|\s+)(?P<year>20\d{2})\b", re.I
)
DAY_FIRST = re.compile(rf"\b(?P<day>\d{{1,2}})(?:st|nd|rd|th)?\s+"
                       rf"(?P<month>{MONTH})\.?\s+(?P<year>20\d{{2}})\b", re.I)
DAY_RANGE = re.compile(
    rf"\b(?P<month>{MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\s*[-–—]\s*"
    r"(?P<day>\d{1,2})(?:st|nd|rd|th)?(?:,\s*|\s+)(?P<year>20\d{2})\b", re.I
)
CLOSING = re.compile(
    r"\b(?:applications? (?:deadline|clos(?:e|es|ed|ing)|end(?:s|ed)?|"
    r"due|period|window)|(?:closing|submission|application) date|"
    r"deadline (?:for applications?|to apply)|apply (?:by|before)|"
    r"applications? (?:open|from)|"
    r"applications? (?:for .*? )?(?:close|end)|"
    r"deadline(?=\s*:|\s+(?:at\s+)?(?:on\s+)?\d))\b",
    re.I,
)
OTHER_EVENT = re.compile(
    r";\s+|\b(?:interviews?|offers?|notifications?|onboarding|"
    r"(?:program(?:me)?|cohort) start(?:s| date)?|results|"
    r"decisions?|orientation)\b", re.I
)
COHORT_YEAR = re.compile(
    r"\b(20\d{2})\s+(?:cohort|intake|class)\b|"
    r"\b(?:cohort|intake|class) (?:of )?(20\d{2})\b", re.I
)
CLOSED = re.compile(
    r"\b(?:applications? (?:for [\w -]+? )?(?:(?:are|is) )?"
    r"(?:now |currently )?closed|"
    r"(?:we are|we're) no longer accepting applications)\b", re.I
)
OPEN = re.compile(
    r"\bapplications? (?:are|is) (?:now |currently )?open\b", re.I
)
RESTRICTION = re.compile(
    r"\b(?:no|prohibits?|forbids?|does not permit)\s+(?:the use of\s+)?"
    r"(?:automated (?:access|collection|extraction|scraping)|web scraping|"
    r"scraping of (?:this|our) (?:site|page|content))\b|"
    r"\b(?:automated (?:access|collection|extraction|scraping)|web scraping)"
    r"\s+(?:is|are)\s+(?:strictly\s+)?(?:prohibited|forbidden|not permitted|"
    r"not allowed)\b|\byou (?:must not|may not) "
    r"(?:automatically (?:access|collect)|"
    r"(?:scrape|crawl) (?:this|our) (?:site|page|content))\b|"
    r"\bdo not (?:scrape|crawl) (?:this|our) (?:site|page|content)\b", re.I
)
CHALLENGE = re.compile(
    r"^(?:access denied|request blocked|verify (?:that )?you are human|"
    r"checking your browser|just a moment[. …]*|unusual traffic(?: from .*?)?|"
    r"sign in(?: to continue)?|before you continue to google)[. …]*$", re.I
)
TIME = re.compile(
    r"^\s*(?:at\s+|,\s*|\(\s*)?(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?"
    r"\s*(UTC|GMT|[+-]\d{2}:?\d{2}|P[SD]T|E[SD]T|Pacific Time|Eastern Time)\b",
    re.I,
)
FIXED_ZONES = {"UTC": 0, "GMT": 0, "PST": -8, "PDT": -7, "EST": -5, "EDT": -4}
REGIONAL_ZONES = {
    "PACIFIC TIME": "America/Los_Angeles", "EASTERN TIME": "America/New_York",
}
CALLBACK = re.compile(
    r"AF_initDataCallback\(\{\s*key:\s*['\"]ds:0['\"]\s*,\s*"
    r"hash:\s*['\"][^'\"]+['\"]\s*,\s*data:\s*\[\s*"
)


class _Element:
    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, _Element):
                yield from child.walk()

    def text(self):
        if self.tag in {"script", "style", "noscript", "template", "svg"}:
            return ""
        return " ".join(" ".join(
            child.text() if isinstance(child, _Element) else child
            for child in self.children
        ).split())


class _Document(HTMLParser):
    VOID = frozenset((
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr",
    ))

    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.root = _Element()
        self.stack = [self.root]
        self.feed(markup)
        self.close()

    def handle_starttag(self, tag, attrs):
        element = _Element(tag, attrs)
        self.stack[-1].children.append(element)
        if tag not in self.VOID:
            self.stack.append(element)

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


def _document(markup, inventory):
    document = _Document(markup).root
    outer = document
    _check_access(outer)
    _check_crawler(outer, inventory)
    matches = list(CALLBACK.finditer(markup))
    if matches:
        if len(matches) != 1:
            raise ValueError("Ambiguous Google embedded document")
        payload = markup[matches[0].end():]
        inner, end = json.JSONDecoder().raw_decode(payload)
        boundary = re.match(r"\s*[,\]]", payload[end:])
        if not isinstance(inner, str) or not boundary:
            raise ValueError("Invalid Google native HTML payload")
        if not re.search(r"</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", inner, re.I):
            raise ValueError("Incomplete Google native HTML payload")
        document = _Document(inner).root
        _check_access(document)
        _check_crawler(document, inventory)
    elif not re.search(r"</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", markup, re.I):
        raise ValueError("Incomplete Google programme HTML")
    navigation = []
    for root in (outer, document) if matches else (outer,):
        for node in root.walk():
            if node.tag == "head":
                navigation.extend(node.walk())
    candidates = [node for node in document.walk()
                  if node.tag == "main" or node.attrs.get("role") == "main"]
    if not candidates:
        candidates = [node for node in document.walk() if node.tag == "body"]
    if not candidates:
        raise ValueError("Google programme HTML has no content document")
    main = candidates[0]
    headings = [node.text() for node in main.walk()
                if node.tag == "h1" and node.text()]
    if not headings:
        raise ValueError("Google programme content has no primary heading")
    return main, headings[0], navigation


def _check_access(document):
    if challenge_page(document):
        raise Blocked("Google returned an access or verification interstitial")
    for node in document.walk():
        if node.tag in {"h1", "title", "p", "aside", "div", "section"}:
            if node.tag in {"h1", "title", "p"}:
                policy = node.text()
            else:
                policy = " ".join(child for child in node.children
                                  if isinstance(child, str))
            if RESTRICTION.search(policy) and (
                len(policy.strip()) <= 80 or re.search(
                    r"\b(?:this|our|the) "
                    r"(?:website|site|page|content|services?)\b", policy, re.I
                )
            ):
                raise Blocked("Google page explicitly prohibits "
                              "automated access")


def challenge_page(document):
    if isinstance(document, str):
        document = _Document(document).root
    return any(CHALLENGE.fullmatch(node.text()) for node in document.walk()
               if node.tag in {"h1", "title"})


def _check_directives(value, inventory, meta_agent=None):
    agent = meta_agent or "robots"
    with_argument = {"max-snippet", "max-image-preview", "max-video-preview",
                     "unavailable_after"}
    for item in value.casefold().split(","):
        item = item.strip()
        prefix, colon, content = item.partition(":")
        if colon and prefix.strip() in with_argument:
            continue
        if (colon and meta_agent is None
                and re.fullmatch(r"[a-z][a-z0-9_-]*|\*", prefix.strip())):
            agent, item = prefix.strip(), content.strip()
        if agent not in {"robots", "*", "youthoppsbot", "youthopps"}:
            continue
        if item == "nocrawl":
            raise Blocked("Google explicitly disallows automated crawling "
                          "on this page")
        if inventory and item in {"nofollow", "none"}:
            raise Blocked("Google explicitly disallows following links "
                          "on this inventory page")


def _check_crawler(document, inventory):
    for node in document.walk():
        if node.tag != "meta":
            continue
        name = (node.attrs.get("name") or "").casefold()
        directive = (node.attrs.get("http-equiv") or "").casefold()
        value = node.attrs.get("content") or ""
        if name in {"robots", "youthoppsbot", "youthopps"}:
            _check_directives(value, inventory, meta_agent=name)
        elif directive == "x-robots-tag":
            _check_directives(value, inventory, meta_agent="robots")


def content_path(path):
    """Keep requests and redirects within Google's programme routes."""
    if EXCLUDED.search(path):
        return False
    return path.rstrip("/") in {hub.rstrip("/") for hub in HUBS} or bool(
        PROGRAMME_PATH.fullmatch(path)
    )


def _target(url, href):
    try:
        return urlsplit(urljoin(url, href))
    except ValueError:
        return None


def _links(document, url, links, malformed, gaps):
    english = {("hl", "en"), ("hl", "en-US")}
    for node in document.walk():
        href = node.attrs.get("href")
        if node.tag != "a" or not href:
            continue
        target = _target(url, href)
        if target is None:
            gaps.append(f"Malformed Google link at {urlsplit(url).path}")
            continue
        if target.scheme != "https" or target.netloc != "www.google.com":
            continue
        key = target.path.rstrip("/")
        if not PROGRAMME_PATH.fullmatch(key):
            if content_path(target.path) and not CONTROL.search(href):
                links.setdefault(key, (target.path, False))
            continue
        if not PROGRAMME_PATH.fullmatch(target.path) or CONTROL.search(href):
            malformed.add(key)
            continue
        excluded = bool(EXCLUDED.search(key) or EXCLUDED.search(node.text()))
        if not excluded:
            parameters = parse_qsl(target.query, keep_blank_values=True)
            if any(parameter not in TRACKING_PARAMETERS
                   and (parameter, value) not in english
                   for parameter, value in parameters):
                gaps.append(f"Unrecognized Google link parameters at {key}")
                continue
        previous = links.setdefault(key, (target.path, excluded))
        if previous[1] != excluded:
            gaps.append(f"Conflicting Google programme scope at {key}")
            if not excluded:
                links[key] = (target.path, excluded)


def _next_page(document, head_links, url, gaps):
    current = urlsplit(url)
    candidates = set()
    for node in chain(head_links, document.walk()):
        href = node.attrs.get("href")
        if node.tag not in {"a", "link"}:
            continue
        rel = (node.attrs.get("rel") or "").casefold().split()
        label = (node.attrs.get("aria-label") or "").casefold()
        if "next" not in rel and label != "next page":
            continue
        target = _target(url, href) if href else None
        if (target is None or CONTROL.search(href)
                or target.scheme != "https"
                or target.netloc != "www.google.com"
                or target.path.rstrip("/") != current.path.rstrip("/")
                or target.path.endswith("//")
                or not target.query or not target.query.isascii()
                or " " in target.query):
            gaps.append(f"Unexpected Google inventory navigation "
                        f"at {current.path}")
            continue
        candidates.add(f"{target.path}?{target.query}")
    if len(candidates) > 1:
        raise ValueError(f"Multiple Google next pages at {current.path}")
    return next(iter(candidates), None)


def _page(client, path, stats, gaps, inventory=False):
    route = urlsplit(path).path
    try:
        markup, headers = client.get(ORIGIN + path, inventory=inventory)
    except Blocked:
        raise
    except RuntimeError as error:
        message = str(error)
        if not inventory and message in (f"HTTP 404 at {route}",
                                         f"HTTP 410 at {route}"):
            stats["gone_details"] += 1
            return None
        # Only defer page failures. Cooldowns and request limits stop the run.
        if message == "Publisher redirect limit exceeded":
            message = f"{route}: {message}"
        elif not (re.match(r"HTTP (?:404|408|410|5\d\d) at /", message)
                or re.fullmatch(r"/\S+ failed with \w+", message)):
            raise
        gaps.append(message)
        return None
    try:
        for value in headers.get_all("X-Robots-Tag", []):
            _check_directives(value, inventory)
        document, title, head_links = _document(markup, inventory)
    except Blocked as error:
        raise Blocked(f"{error} at {route}") from error
    stats["inventory_pages" if inventory else "detail_pages"] += 1
    return document, title, head_links


def _date(match, block):
    month, day, year = (
        match.group(field) for field in ("month", "day", "year")
    )
    parsed = datetime.strptime(f"{month[:3]} {day} {year}", "%b %d %Y")
    clock = TIME.search(block[match.end():])
    if not clock:
        return parsed.date().isoformat()
    hour, minute, meridiem, zone = clock.groups()
    hour = int(hour)
    if meridiem:
        if not 1 <= hour <= 12:
            raise ValueError("Invalid programme closing time")
        hour = hour % 12 + (12 if meridiem.lower().startswith("p") else 0)
    zone = zone.upper()
    if zone in REGIONAL_ZONES:
        offset = ZoneInfo(REGIONAL_ZONES[zone])
    elif zone in FIXED_ZONES:
        offset = timezone(timedelta(hours=FIXED_ZONES[zone]))
    else:
        offset = datetime.strptime(zone, "%z").tzinfo
    closing = parsed.replace(hour=hour, minute=int(minute or 0), tzinfo=offset)
    return closing.isoformat()


def _dates(clause):
    dates = set()
    try:
        for pattern in (DATE, DAY_FIRST, DAY_RANGE):
            matches = pattern.finditer(clause)
            dates.update(_date(match, clause) for match in matches)
        for match in re.finditer(
            r"\b20\d{2}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?"
            r"(?:Z|[+-]\d{2}:\d{2}))?\b", clause
        ):
            parsed = datetime.fromisoformat(match.group())
            dates.add(parsed.isoformat() if parsed.tzinfo
                      else parsed.date().isoformat())
    except ValueError:
        return set()
    return dates


def _deadline(path, blocks):
    candidates = set()
    for block in blocks:
        cues = list(CLOSING.finditer(block))
        for index, cue in enumerate(cues):
            end = (cues[index + 1].start() if index + 1 < len(cues)
                   else len(block))
            clause = OTHER_EVENT.split(block[cue.end():end], maxsplit=1)[0]
            dates = _dates(clause)
            preceding = block[:cue.start()]
            if not dates and index == 0 and not OTHER_EVENT.search(preceding):
                dates = _dates(preceding)
            span = re.search(
                r"\b(?:through|until|to)\b|[–—]|\s-\s|"
                r"(?<![\d-])\d{1,2}-\d{1,2}\b(?!-\d)", clause, re.I
            )
            opens = bool(re.search(r"\b(?:open|from)\b", cue.group(), re.I))
            if len(dates) == 1 and (not opens or span):
                candidates.update(dates)
            elif len(dates) == 2 and span:
                candidates.add(max(dates))
    known = REVIEWED.get(path, (None, None, (), None, ()))[3]
    if known and not candidates:
        month, day, year = known
        legacy = f"{year:04d}-{month:02d}-{day:02d}"
        for block in blocks:
            if (CLOSING.search(block)
                    or re.search(r"\bapply|applications?\b", block, re.I)):
                candidates.update(value for value in _dates(block)
                                  if value[:10] == legacy)
    if len(candidates) > 1:
        instants = {value[:10] for value in candidates if "T" in value}
        candidates.difference_update(instants)
    return next(iter(candidates)) if len(candidates) == 1 else None


def _blocks(document):
    blocks = []
    tags = {"p", "li", "td", "dd", "div", "article", "section",
            "h2", "h3", "h4"}
    for node in document.walk():
        if node.tag in tags:
            value = node.text()
            if 12 <= len(value) <= 460:
                blocks.append(value)
    return list(dict.fromkeys(blocks))


def _matches(text, patterns):
    return all(re.search(pattern, text, re.I) for pattern in patterns)


def _tracks(document):
    """Count the actual filter entries, including cards hidden by the widget."""
    result_attrs = ("data-glue-filter-result", "data-glue-filter-result-ids")
    controls = {"input", "select", "option", "button"}
    cards = {
        node.text() for node in document.walk()
        if (any(key in node.attrs for key in result_attrs)
            or "glue-filter__result" in (node.attrs.get("class") or "").split())
        and node.text() and node.tag not in controls
    }
    if len(cards) > 1:
        return len(cards)
    for attribute in ("data-country", "data-region", "data-location"):
        cards = {
            node.text() for node in document.walk()
            if node.attrs.get(attribute) and node.tag not in controls
            and any(child.tag in {"h2", "h3", "h4"} for child in node.walk())
        }
        if len(cards) > 1:
            return len(cards)
    country = re.compile(r"(?:United States|France|Ireland|Switzerland|"
                         r"United Kingdom|India|Brazil)", re.I)
    headings = {
        node.text() for node in document.walk() if
        node.tag in {"h2", "h3", "h4"} and country.search(node.text())
        and not country.fullmatch(node.text())
    }
    return len(headings)


def _availability(path, blocks, deadline):
    announcements = [block for block in blocks if OPEN.search(block)]
    closures = [block for block in blocks if CLOSED.search(block)]
    if path == STUDENTS + "apprenticeships" or announcements:
        return "unknown"
    if not closures:
        return "unknown"
    if path == CAREERS + "programs/apm" and any(
        re.search(r"\b(?:Bengaluru|London|EMEA)\b", block, re.I)
        for block in blocks
    ) and not any(re.search(r"\ball (?:apm )?(?:roles|tracks|locations)\b",
                            block, re.I) for block in closures):
        return "unknown"
    cohort_years = {match[1] or match[2] for block in blocks
                    for match in COHORT_YEAR.finditer(block)}
    mixed_lsi = path.endswith("/lsi") and deadline and any(
        COHORT.search(block) for block in closures
    ) and (len(cohort_years) > 1 or any(
        re.search(r"\b20\d{2}\s+(?:program(?:me)?\s+)?(?:schedule|timeline)",
                  block, re.I) for block in blocks
    ))
    return "unknown" if mixed_lsi or len(cohort_years) > 1 else "expired"


def _category(path, title):
    if "/scholarships/" in path:
        return ["scholarships"]
    if "internship" in path or re.search(r"\binternship\b", title, re.I):
        return ["internships"]
    if re.search(r"\b(fellowship|mentorship|training|academy)\b", title, re.I):
        return ["training"]
    return ["jobs"]


def _record(path, fetched, title, document, stats):
    blocks = _blocks(document)
    text = " ".join([title, document.text()])
    if not blocks or len(text) < 150:
        raise ValueError(f"Unreadable substantive Google programme at {path}")
    profile = REVIEWED.get(path)
    pattern = IDENTITY_HEADINGS.get(path)
    if pattern and not re.search(pattern, title, re.I):
        raise ValueError(f"Unexpected Google programme identity at {path}")
    categories = list(profile[2]) if profile else _category(path, title)
    rules = profile[4] if profile else COMMON_FACTS
    facts = [fact for patterns, fact in rules if _matches(text, patterns)]
    if profile and not facts:
        facts = [fact for patterns, fact in COMMON_FACTS
                 if _matches(text, patterns)]
    deadline = _deadline(path, blocks)
    status = _availability(path, blocks, deadline)
    if path == STUDENTS + "apprenticeships":
        tracks = _tracks(document)
        stats["apprenticeship_cards"] = tracks
        if not tracks:
            raise ValueError("Unreadable Google apprenticeship track inventory")
        facts.append(f"Google lists {tracks} apprenticeship tracks "
                     "in this overview.")
    if deadline:
        facts.append(f"Google lists {deadline} as an application closing date.")
    if status == "expired":
        facts.append("Google marks applications closed.")
    if not facts:
        raise ValueError(f"No programme-specific facts could be read at {path}")
    if path.endswith("/googleireland") and _iie_evidence(document, text):
        facts.append("Google delegates complete eligibility to IIE. "
                     "Check its link for details.")
    elif status == "unknown":
        facts.append("Check the official programme page for current "
                     "availability and detailed eligibility.")
    countries = [code for code, pattern in (profile[1] if profile else ())
                 if re.search(pattern, text, re.I)]
    if path.endswith("/spark") and re.search(r"Spark at Google", text, re.I):
        title = "Spark at Google"
    if path.endswith("/apmm") and re.search(
        r"\bAssociate Product Marketing Manager\b", text, re.I
    ):
        title = "Google Associate Product Marketing Manager Program"
    return {
        "url": ORIGIN + (profile[0] if profile else fetched), "title": title,
        "categories": categories, "host_countries": countries,
        "summary": " ".join(facts), "deadline": deadline, "status": status,
    }


def _iie_evidence(document, text):
    if re.search(r"\bIIE\b|Institute of International Education", text, re.I):
        return True
    for node in document.walk():
        if node.tag == "a":
            target = _target(ENTRY, node.attrs.get("href") or "")
            host = target.hostname if target else None
            if host and (host == "iie.org" or host.endswith(".iie.org")):
                return True
    return False


def get_data(client, stats):
    """Exhaust Google's public native hubs and supported programme details."""
    details = {path: profile[0] for path, profile in REVIEWED.items()}
    rows, gaps = [], []
    stats["gone_details"] = 0
    counts = Counter()
    malformed, inventory_keys = set(), set()
    for path, name in HUBS.items():
        if name == "apprenticeships":
            details.pop(path.rstrip("/"), None)
        page = path
        visited, links = set(), {}
        try:
            while page:
                if page in visited:
                    raise ValueError(f"Google {name} repeated a page")
                visited.add(page)
                result = _page(client, page, stats, gaps, inventory=True)
                if result is None:
                    break
                document, title, head_links = result
                if name != "apprenticeships":
                    _links(document, ORIGIN + page, links, malformed, gaps)
                next_page = _next_page(document, head_links, ORIGIN + page, gaps)
                if name == "apprenticeships":
                    if page != path:
                        raise ValueError("Unexpected apprenticeship pagination")
                    try:
                        rows.append(_record(path.rstrip("/"), path, title,
                                            document, stats))
                    except ValueError as error:
                        gaps.append(f"{path}: {error}")
                page = next_page
        except ValueError as error:
            gaps.append(f"{urlsplit(page).path}: {error}")
        inventory_keys.update(links)
        if name == "student":
            required = [hub.rstrip("/") for hub in HUBS
                        if hub.startswith(STUDENTS) and hub != STUDENTS]
            if not all(hub in links for hub in required):
                gaps.append("Google student navigation is incomplete")
        if name != "apprenticeships":
            for key, (target_path, excluded) in links.items():
                if not PROGRAMME_PATH.fullmatch(key):
                    continue
                if excluded:
                    stats["excluded_scope"] += 1
                    continue
                details.setdefault(key, target_path)
                counts[name] += 1
        directory = name in {
            "scholarships", "programmes", "internships", "early-career",
        }
        if directory and not counts[name]:
            gaps.append(f"Google {name} programme links are unreadable")
    for key in sorted(malformed - inventory_keys):
        gaps.append(f"Malformed Google programme link at {key}")
    stats["inventory_links"] = dict(counts)
    for key, path in details.items():
        try:
            result = _page(client, path, stats, gaps)
            if result is not None:
                document, title, _ = result
                rows.append(_record(key, path, title, document, stats))
        except ValueError as error:
            gaps.append(f"{path}: {error}")
    stats["records_read"] = len(rows)
    if gaps:
        stats["coverage_gaps"] = len(gaps)
        raise ValueError(f"Incomplete Google inventory: {gaps[0]}")
    return rows


# Preserve canonical legacy paths. Each editorial claim needs current evidence
# from its own detail page; unrelated wording and page layout can change.
US = ("US", r"\bU\.\s*S\.(?=\W|$)|\b(?:United States|USA|Sunnyvale|(?-i:US))\b")
IDENTITY_HEADINGS = {
    STUDENTS + "programs/summer-of-code": r"summer of code",
    STUDENTS + "programs/googlestudentambassador": r"student ambassador",
    CAREERS + "programs/aicareercatalyst": r"career catalyst",
    STUDENTS + "programs/americas-sales-associate": r"sales associate",
    CAREERS + "programs/apm": r"product manager|\bapm\b",
    CAREERS + "programs/spark": r"your future starts here|\bspark\b",
    STUDENTS + "programs/genesis": r"genesis",
    STUDENTS + "programs/lsi": r"legal summer institute|\blsi\b",
    STUDENTS + "programs/emea-lsi": r"legal summer institute|\blsi\b",
    CAREERS + "programs/apmm": (
        r"connect users to the magic|product marketing|\bapmm\b"
    ),
    STUDENTS + "scholarships/googleireland": (
        r"google ireland|ireland scholarship"
    ),
    STUDENTS + "apprenticeships": r"apprenticeship",
    CAREERS + "students/engineering-and-technical-internships": (
        r"technical internship|engineering internship"
    ),
    CAREERS + "research-internships": r"research internship",
    CAREERS + "students/business-internships": r"business internship",
}
COMMON_FACTS = (
    ((r"\bmentor",), "The programme includes mentorship."),
    ((r"\btraining\b",), "Google describes a training component."),
    ((r"\brotation",), "The programme involves rotating assignments."),
    ((r"\bundergraduate",),
     "Google identifies undergraduates among the intended participants."),
    ((r"\b(?:recent|new) graduates?\b",),
     "Google identifies recent graduates among the intended participants."),
    ((r"\b(?:stipend|financial award)\b",),
     "The programme provides financial support."),
    ((r"\b(?:work (?:authori[sz]ation|eligibility)|right to work)\b",),
     "Work eligibility is part of the published requirements."),
)

REVIEWED = {
    STUDENTS + "programs/summer-of-code": (
        STUDENTS + "programs/summer-of-code/", (), ("training", "grants"),
        (3, 31, 2026), (
            (
                (r"open.source", r"mentor"),
                "Google Summer of Code pairs new open-source contributors "
                "with mentors on coding projects.",
            ),
            (
                (r"stipend", r"evaluation"),
                "Participants can earn a stipend by passing project "
                "evaluations.",
            ),
            ((r"\b18\b", r"\b(?:eligible to work|work eligib)", r"embargo"),
             "Google sets age, work eligibility and residence requirements."),
        ),
    ),
    STUDENTS + "programs/googlestudentambassador": (
        STUDENTS + "programs/googlestudentambassador", (US,), ("jobs",), None, (
            (
                (r"student", r"campus", r"\bAI\b"),
                "Student ambassadors introduce Google AI products and "
                "activities to peers on campus.",
            ),
            (
                (r"\bpaid\b|\bcompensat", r"remote"),
                "Google describes paid, remote work alongside campus "
                "activities.",
            ),
            (
                (r"(?:college|university)", r"student", r"event"),
                "College students can review Google's campus involvement and "
                "event experience criteria.",
            ),
        ),
    ),
    CAREERS + "programs/aicareercatalyst": (
        CAREERS + "programs/aicareercatalyst", (US,), ("jobs",), None, (
            (
                (
                    r"software engineer",
                    r"\bAI\b",
                    r"infrastructure",
                    r"rotation",
                ),
                "This early-career software engineering programme covers AI "
                "and infrastructure through rotating assignments.",
            ),
            (
                (r"\b13.month", r"mentor", r"full.time"),
                "Google describes 13 months of development, mentorship and a "
                "subsequent full-time team placement.",
            ),
        ),
    ),
    STUDENTS + "programs/americas-sales-associate": (
        STUDENTS + "programs/americas-sales-associate/", (US,), ("jobs",),
        None, (
            ((r"sales", r"rotat", r"(?:two|2) years?", r"mentor"),
             "The sales programme offers two years of rotating assignments "
             "and mentorship."),
            (
                (r"account manage", r"analy"),
                "Google describes account management and analytical routes.",
            ),
            (
                (
                    r"(?:degree|bachelor)",
                    r"equivalent practical experience",
                    r"(?:one|1) year",
                ),
                "The listed routes call for a degree or equivalent "
                "experience and at least one year of relevant work.",
            ),
        ),
    ),
    CAREERS + "programs/apm": (
        CAREERS + "programs/apm/", (
            US, ("GB", r"\b(?:London|United Kingdom)\b"),
            ("DE", r"\b(?:Germany|Munich)\b"),
            ("CH", r"\b(?:Switzerland|Z[üu]rich)\b"),
            ("JP", r"\b(?:Japan|Tokyo)\b"), ("IN", r"\b(?:India|Bengaluru)\b"),
        ),
        ("jobs", "internships"), None, (
            (
                (r"product manage", r"rotat", r"graduate"),
                "Google's graduate product-management programme includes "
                "rotating team assignments.",
            ),
            (
                (r"(?:two|2)\s+(?:one|1)[ -]year", r"mentor"),
                "Graduates complete two one-year rotations and receive "
                "mentorship.",
            ),
            (
                (
                    r"\b12\s*[- ]?weeks?\b",
                    r"intern",
                    r"\b12\s+months?\b",
                ),
                "An internship lasts 12 weeks, with a graduation requirement "
                "tied to the 12 months after the internship.",
            ),
        ),
    ),
    CAREERS + "programs/spark": (
        CAREERS + "programs/spark/", (US, ("MX", r"\bMexico(?: City)?\b")),
        ("jobs",), None, (
            (
                (r"\bspark\b", r"digital marketing", r"sales"),
                "Spark trains early-career staff in digital marketing and "
                "sales.",
            ),
            (
                (r"(?:three|3).months?", r"train", r"mentor"),
                "Google describes three months of initial training and "
                "ongoing mentorship.",
            ),
            (
                (
                    r"small.business",
                    r"sales experience (?:is )?not required|"
                    r"no prior sales experience",
                ),
                "Participants advise small businesses. Google says previous "
                "sales experience is optional.",
            ),
        ),
    ),
    STUDENTS + "programs/genesis": (
        STUDENTS + "programs/genesis", (
            US, ("IE", r"\b(?:Ireland|Dublin)\b"), ("SG", r"\bSingapore\b"),
        ), ("jobs",), None, (
            (
                (r"finance", r"rotation", r"mentor"),
                "Genesis Finance combines rotating finance work, training "
                "and mentorship.",
            ),
            (
                (r"(?:four|4)\s+(?:six|6)[ -]month",),
                "Google describes four assignments of six months each.",
            ),
            ((r"\bwork authori[sz]ation\b|"
              r"\b(?:legally )?authori[sz]ed to work\b",),
             "Applicants need work authorisation in their chosen location."),
        ),
    ),
    STUDENTS + "programs/lsi": (
        STUDENTS + "programs/lsi/", (US,), ("internships",), (1, 11, 2027), (
            (
                (r"law firm", r"(?:paid|compensat)", r"google", r"week"),
                "The US institute combines paid work at a partner law firm "
                "with a week at Google.",
            ),
            (
                (r"\bABA\b", r"law school", r"transcript"),
                "Google lists law school accreditation and supporting "
                "application materials such as transcripts.",
            ),
            (
                (r"2027", r"2028", r"2029"),
                "The page refers to several cohorts and graduation years. "
                "Verify which eligibility statements apply.",
            ),
        ),
    ),
    STUDENTS + "programs/emea-lsi": (
        STUDENTS + "programs/emea-lsi/", (), ("internships",), None, (
            (
                (r"law firm", r"(?:paid|compensat)", r"google", r"week"),
                "The EMEA institute combines paid work at a partner law firm "
                "with a learning week at Google.",
            ),
            (
                (
                    r"law student|law graduate|apprentice",
                    r"local language",
                    r"english",
                ),
                "Google describes law-related eligibility and English and "
                "local-language requirements.",
            ),
            (
                (r"mentor", r"(?:six|6).months?"),
                "Google also describes six months of mentorship.",
            ),
        ),
    ),
    CAREERS + "programs/apmm": (
        CAREERS + "programs/apmm/", (), ("jobs",), None, (
            (
                (
                    r"product marketing",
                    r"mentor",
                    r"(?:two|2) roles?|rotat",
                ),
                "Google's associate programme develops product marketers "
                "through multiple assignments and mentorship.",
            ),
            (
                (r"(?:home|own) country", r"visa sponsorship"),
                "Google explains home-country placement and visa sponsorship "
                "requirements.",
            ),
            (
                (r"market", r"creativ", r"leadership"),
                "Google looks for a mix of marketing interest, creative "
                "thinking and leadership.",
            ),
        ),
    ),
    STUDENTS + "scholarships/googleireland": (
        STUDENTS + "scholarships/googleireland/", (("IE", r"\bIreland\b"),),
        ("scholarships",), (10, 5, 2026), (
            ((r"5[,.\s]?000", r"€|\bEUR\b|euros?",
              r"(?:two|2) (?:consecutive )?years?"),
             "Google lists an award of EUR 5,000 annually for two years."),
            (
                (
                    r"undergraduate",
                    r"computer science",
                    r"leadership",
                    r"academic",
                ),
                "Google describes undergraduate computer-science study, "
                "leadership and academic background in its selection "
                "information.",
            ),
            (
                (r"women.*encouraged to apply|encourag.*women.*apply",),
                "Google encourages women to apply.",
            ),
        ),
    ),
    STUDENTS + "apprenticeships": (
        STUDENTS + "apprenticeships/", (
            US, ("FR", r"\bFrance\b"), ("IE", r"\bIreland\b"),
            ("CH", r"\bSwitzerland\b"),
            ("GB", r"\b(?:England|United Kingdom)\b"),
            ("IN", r"\bIndia\b"), ("BR", r"\bBrazil\b"),
        ), ("jobs", "training"), None, (
            (
                (r"\bpaid\b|\bcompensat", r"train", r"benefits"),
                "Google apprenticeships combine paid work, training and "
                "benefits.",
            ),
            (
                (
                    r"(?:work (?:authori[sz]ation|eligibility)|"
                    r"right to work|eligible to work)",
                    r"(?:local language|language fluency)",
                ),
                "Google lists local work rights and language requirements.",
            ),
            (
                (r"\b40\s*hours?", r"bachelor", r"experience"),
                "The US overview lists a 40-hour workweek and restrictions "
                "involving degrees and prior experience.",
            ),
        ),
    ),
    CAREERS + "students/engineering-and-technical-internships": (
        CAREERS + "students/engineering-and-technical-internships/", (),
        ("internships",), None, (
            (
                (r"software", r"mechanical", r"hardware"),
                "Google describes several technical routes, including "
                "software, mechanical engineering and hardware.",
            ),
            (
                (r"\bundergraduate", r"graduate|phd", r"degree"),
                "The overview identifies different degree and enrolment "
                "requirements by role.",
            ),
            (
                (r"\bcompensat|\bpaid\b", r"benefits", r"mentor"),
                "Google describes compensation, benefits and mentorship for "
                "interns.",
            ),
        ),
    ),
    CAREERS + "research-internships": (
        CAREERS + "research-internships/", (), ("internships",), None, (
            (
                (r"final.year|last year", r"\bph\.?d\b", r"research"),
                "The research internship route lets final-year PhD students "
                "work with Google researchers.",
            ),
            (
                (
                    r"student researcher",
                    r"research priorit|research project",
                    r"location|duration",
                ),
                "Google also describes a separate Student Researcher route "
                "with project-specific terms.",
            ),
            (
                (r"\bcompensat|\bpaid\b", r"benefits", r"mentor"),
                "Google describes compensation, benefits and mentorship for "
                "interns.",
            ),
        ),
    ),
    CAREERS + "students/business-internships": (
        CAREERS + "students/business-internships/", (),
        ("internships",), None, (
            (
                (
                    r"\bMBA\b",
                    r"legal internship|law student",
                    r"business internship",
                ),
                "The overview describes business routes for university "
                "students, an MBA route and legal internships.",
            ),
            ((r"currently enroll", r"\bMBA\b", r"law student|law degree"),
             "Google gives enrolment requirements for its MBA and legal "
             "tracks."),
            (
                (r"\bcompensat|\bpaid\b", r"benefits", r"mentor"),
                "Google describes compensation, benefits and mentorship for "
                "interns.",
            ),
        ),
    ),
}
