"""Collect the complete public Volkswagen AG German inventory and English aliases."""

from html.parser import HTMLParser
import re
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit

from common.robots import Blocked

SOURCE = "volkswagen-group"
CAREER_TERMS = "https://www.volkswagen-karriere.de/de/nutzungsbedingungen.html"
PORTAL_TERMS = "https://jobs.volkswagen-group.com/content/Nutzungsbedingungen/?locale=de_DE"

# Official native search routes established by the original German and English
# career pages; the independent terms inputs are not used to discover links.
LISTINGS = {
    "de": ("https://jobs.volkswagen-group.com/Volkswagen/search/"
           "?searchby=location&createNewAlert=false&q=&locationsearch=&geolocation="
           "&optionsFacetsDD_city=&optionsFacetsDD_facility=Volkswagen+AG"
           "&optionsFacetsDD_department=&optionsFacetsDD_customfield2="
           "&optionsFacetsDD_shifttype=&optionsFacetsDD_customfield3=&locale=de_DE"),
    "en": ("https://jobs.volkswagen-group.com/Volkswagen/search/"
           "?searchby=location&createNewAlert=false&q=&locationsearch=&geolocation="
           "&optionsFacetsDD_location=&optionsFacetsDD_facility=Volkswagen+AG"
           "&optionsFacetsDD_department=&optionsFacetsDD_customfield2="
           "&optionsFacetsDD_shifttype=&optionsFacetsDD_customfield3=&locale=en_US"),
}


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        attrs = list(attrs)
        self.attrs = dict(attrs)
        self.duplicate_attrs = len(self.attrs) != len(attrs)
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
            or class_name in (n.attrs.get("class") or "").split()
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


LEVEL_CATEGORIES = {
    "Auszubildende": ("training", ["training", "jobs"]),
    "Dual Studierende": ("training", ["training", "jobs"]),
    "Praktikanten": ("internships", ["internships"]),
    "Studierende": ("jobs", ["jobs"]),
    "Doktoranden": ("jobs", ["jobs", "training"]),
    "Berufseinsteigende": ("jobs", ["jobs"]),
    "Referendare": ("training", ["training", "internships"]),
}


_EXCLUDED_LEVELS = {"Berufserfahrene", "Führungskräfte & Management"}


_ENGLISH_LEVELS = {
    "Interns": "Praktikanten",
    "PhD students": "Doktoranden",
    "Entry Level": "Berufseinsteigende",
    "Professionals": "Berufserfahrene",
}


def unique_property(root, key):
    values = {
        n.text()
        for n in nodes(root)
        if n.attrs.get("data-careersite-propertyid") == key
    }
    if len(values) != 1 or not next(iter(values)):
        raise AdapterError(
            "Missing or conflicting native job field: " + key, "parse"
        )
    return values.pop()


def literal_url(base, href):
    if not href or re.search(r"[\s\\\x00-\x1f\x7f#]|%(?![0-9a-fA-F]{2})", href):
        raise AdapterError("Invalid Volkswagen link")
    try:
        url = urljoin(base, href)
        parsed = urlsplit(url)
    except ValueError as error:
        raise AdapterError("Malformed Volkswagen link") from error
    if (
        parsed.scheme != "https"
        or parsed.netloc != "jobs.volkswagen-group.com"
        or any(part in {".", ".."} for part in unquote(parsed.path).split("/"))
    ):
        raise AdapterError("Off-route Volkswagen link")
    return url, parsed


def listing_route(base, href, locale):
    """Follow literal pagination links within the advertised AG partition."""
    url, parsed = literal_url(base, href)
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    query = dict(pairs)
    if (
        parsed.path != "/Volkswagen/search/"
        or parsed.fragment
        or len(pairs) != len(query)
        or query.get("optionsFacetsDD_facility") != "Volkswagen AG"
        or query.get("q", "")
        or any(value for key, value in pairs
               if key.startswith("optionsFacetsDD_")
               and key != "optionsFacetsDD_facility")
        or query.get("locale", locale) != locale
        or not re.fullmatch(r"[0-9]+", query.get("startrow", ""))
    ):
        raise AdapterError("Changed Volkswagen AG pagination route")
    if "locale" not in query:
        url += "&locale=" + locale
    try:
        return url, int(query["startrow"])
    except ValueError as error:
        raise AdapterError("Invalid Volkswagen pagination offset") from error


def listing_span(root, language):
    expression = (
        r"Ergebnisse (\d+) [–-] (\d+) von (\d+) Seite (\d+) von (\d+)"
        if language == "de"
        else r"Results (\d+) [–-] (\d+) of (\d+) Page (\d+) of (\d+)"
    )
    try:
        spans = {
            tuple(map(int, match))
            for match in re.findall(expression, root.text())
        }
    except ValueError as error:
        raise AdapterError("Invalid Volkswagen AG page range") from error
    if not spans and not nodes(root, "tr", "data-row"):
        empty = (r"Keine (?:passenden )?(?:Stellen|Ergebnisse) gefunden"
                 if language == "de" else r"No (?:matching )?(?:jobs|results) found")
        if re.search(empty, root.text(), re.I):
            return 0, 0, 0, 0, 0
    if len(spans) != 1:
        raise AdapterError("Missing complete advertised Volkswagen AG census")
    first, last, total, page, pages = spans.pop()
    if total == 0 and not nodes(root, "tr", "data-row") and first == last == 0:
        return 0, 0, 0, 0, 0
    if (
        not 1 <= first <= last <= total
        or not 1 <= page <= pages
        or (page == 1 and first != 1)
        or (page == pages and last != total)
    ):
        raise AdapterError("Invalid Volkswagen AG page range", "parse")
    return first, last, total, page, pages


def listing_card(row, url, language, gaps):
    anchors = nodes(row, "a", "jobTitle-link")
    links = set()
    for anchor in anchors:
        href = anchor.attrs.get("href")
        try:
            detail, parsed = literal_url(url, href)
        except AdapterError as error:
            gaps.append(f"{language} card: {error}")
            continue
        title = anchor.text().replace("\xad", "")
        path = unquote(parsed.path)
        if (
            anchor.duplicate_attrs
            or not re.fullmatch(
                r"/Volkswagen/job/[^/]+/[1-9][0-9]*/", parsed.path
            )
            or re.search(r"[\\\x00-\x1f\x7f]", path)
            or path.count("/") != parsed.path.count("/")
            or "?" in href
            or not title.strip()
        ):
            gaps.append("Invalid literal Volkswagen AG detail route")
            continue
        links.add((detail, title))
    detail, title = one(list(links), "native individual job link")
    company = one(nodes(row, "td", "colFacility"), "company cell").text()
    location = one(nodes(row, "td", "colLocation"), "location cell").text()
    if company != "Volkswagen AG" or not re.fullmatch(
        r"DE|.+, DE, \d{5}(?: \+\d+ weitere …)?", location
    ):
        raise AdapterError("Advertised Volkswagen AG partition changed")
    return detail, {"title": title, "location": location, "language": language}


def discover_listing(client, seed, language, gaps):
    locale = "de_DE" if language == "de" else "en_US"
    pending = {0: seed}
    visited = set()
    inventory = {}
    expected_total = None
    expected_pages = None
    ranges = {}
    while pending:
        offset = min(pending)
        url = pending.pop(offset)
        visited.add(offset)
        root = read_document(client, url, gaps, inventory=True)
        if root is None:
            continue
        try:
            first, last, total, page, pages = listing_span(root, language)
        except AdapterError as error:
            gaps.append(f"{language} offset {offset}: {error}")
            total = None

        for anchor in nodes(root, "a"):
            href = anchor.attrs.get("href") or ""
            if "startrow=" not in href:
                continue
            try:
                if anchor.duplicate_attrs:
                    raise AdapterError("Ambiguous Volkswagen pagination link")
                route, target = listing_route(url, href, locale)
            except AdapterError as error:
                gaps.append(f"{language} offset {offset}: {error}")
                continue
            if total is not None and target >= total:
                gaps.append("Pagination exceeds current census")
            elif target not in visited:
                previous = pending.setdefault(target, route)
                if previous != route:
                    gaps.append("Conflicting native pagination routes")

        rows = set()
        for row in nodes(root, "tr", "data-row"):
            try:
                detail, listing = listing_card(row, url, language, gaps)
            except AdapterError as error:
                gaps.append(f"{language} offset {offset}: {error}")
                continue
            if inventory.setdefault(detail, listing) != listing:
                path = urlsplit(detail).path
                gaps.append(f"Conflicting Volkswagen listing at {path}")
            rows.add(detail)

        if total is None:
            continue
        if total == 0 and offset == 0:
            print(f"{language}: explicit empty native census", flush=True)
            expected_total = expected_pages = 0
            continue
        if first != offset + 1 or len(rows) != last - first + 1:
            gaps.append(f"Incomplete {language} listing at offset {offset}")
        if expected_total is None:
            expected_total, expected_pages = total, pages
        if total != expected_total or pages != expected_pages or page in ranges:
            gaps.append("Volkswagen AG current inventory changed mid-scan")
        ranges[page] = first, last

    if expected_pages is None or len(ranges) != expected_pages:
        gaps.append(f"Incomplete {language} page inventory")
    end = 0
    for number, (page, (first, last)) in enumerate(sorted(ranges.items()), 1):
        if page != number or first != end + 1:
            gaps.append("Noncontiguous Volkswagen AG page ranges")
        end = last
    if end != expected_total or len(inventory) != expected_total:
        gaps.append("Incomplete current Volkswagen AG pagination")
    return inventory, len(visited)


def description_sections(description):
    """Retain qualification, document and benefit boundaries."""
    sections = {}
    current = ""

    def events(node):
        if node.tag in {"h1", "h2", "h3", "p", "li"}:
            yield node.tag, node.text()
            return
        for child in node.children:
            if isinstance(child, Node):
                yield from events(child)

    for tag, text in events(description):
        text = text.replace("\xad", "")
        if (
            tag.startswith("h")
            or text == "Das bieten wir"
            or text.startswith("Folgende Dokumente sind")
            or text.startswith("Folgende Unterlagen sind")
        ):
            current = text
        elif text:
            sections.setdefault(current, []).append(text)
    return sections


def _expired_notice(root):
    notices = (
        "Der Veröffentlichungszeitraum für diese Position ist "
        "bereits abgelaufen.",
        "The posting for this position has already expired.",
    )
    return any(notice in root.text() for notice in notices)


def parse_detail(root, url, listing):
    """Bind factual listings to the native JobID, never the postal slug."""
    if _expired_notice(root):
        if any(
            node.attrs.get("data-careersite-propertyid") == "customfield1"
            or node.attrs.get("itemprop") == "description"
            for node in nodes(root)
        ):
            raise AdapterError(
                "Conflicting native posting-expiry notice", "parse"
            )
        return None
    identity = unique_property(root, "customfield1")
    title = unique_property(root, "title").replace("\xad", "")
    company = unique_property(root, "facility")
    level = unique_property(root, "customfield2")
    canonical = {
        n.attrs.get("href")
        for n in nodes(root, "link")
        if n.attrs.get("rel") == "canonical"
    }
    if (
        not re.fullmatch(r"[1-9][0-9]*", identity)
        or company != "Volkswagen AG"
        or not title
        or title != listing["title"].replace("\xad", "")
        or canonical != {url}
    ):
        raise AdapterError(
            "Conflicting Volkswagen AG native job identity", "parse"
        )
    if listing["language"] == "en":
        if level not in _ENGLISH_LEVELS:
            raise AdapterError(
                "Unknown native English career level: " + level, "parse"
            )
        level = _ENGLISH_LEVELS[level]
    if level in _EXCLUDED_LEVELS:
        # Non-youth posts are read and identity/level verified, not published.
        # Their location cardinality is not an eligible-record prerequisite.
        print(f"Excluded native JobID {identity}: {level}", flush=True)
        return {
            "identity": identity,
            "excluded": True,
            "url": url,
            "level": level,
        }
    if level not in LEVEL_CATEGORIES:
        raise AdapterError(
            "Unreviewed Volkswagen AG career level: " + level, "parse"
        )
    location = unique_property(root, "location")
    raw_addresses = [
        n.attrs.get("content")
        for n in nodes(root, "meta")
        if n.attrs.get("itemprop") == "streetAddress"
    ]
    addresses = set(raw_addresses)
    valid_addresses = {
        item for item in addresses
        if isinstance(item, str) and re.fullmatch(r"DE|.+, DE, \d{5}", item)
    }
    advertised = listing["location"]
    truncation = re.fullmatch(r"(.+, DE, \d{5}) \+(\d+) weitere …", advertised)
    first = truncation[1] if truncation else advertised
    try:
        expected = int(truncation[2]) + 1 if truncation else 1
    except ValueError as error:
        raise AdapterError("Invalid native location count") from error
    locations = (
        re.findall(r"[^,]+, DE, \d{5}", location)
        if location != "DE"
        else ["DE"]
    )
    displayed = {value.strip() for value in locations}
    # Keep every existing eligible-record location scope and completeness
    # condition. Diagnose the live mismatch without logging response prose.
    reason = None
    if not addresses or valid_addresses != addresses:
        reason = "Native Volkswagen AG work locations changed scope"
    elif truncation and (first not in addresses or len(addresses) != expected):
        reason = "Incomplete native multi-location opportunity"
    elif not truncation and addresses != {advertised}:
        reason = "Native location contradicts listing"
    elif displayed != addresses:
        reason = "Native location fields disagree"
    if reason:
        normalized = {" ".join(value.split()).casefold() for value in valid_addresses}
        print(
            f"Eligible location mismatch for native JobID {identity} ({level}): "
            f"advertised_first={first[:100]!r}, advertised_total={expected}, "
            f"native_meta_elements={len(raw_addresses)}, native_unique={len(addresses)}, "
            f"valid_native_unique={len(valid_addresses)}, "
            f"duplicate_meta_elements={len(raw_addresses) - len(addresses)}, "
            f"normalized_variants={len(valid_addresses) - len(normalized)}, "
            f"advertised_first_present={first in addresses}, "
            f"displayed_unique={len(displayed)}, displayed_matches_meta={displayed == addresses}, "
            f"native_location_sample={[value[:100] for value in sorted(valid_addresses)[:6]]!r}",
            flush=True,
        )
        raise AdapterError(reason)
    location = "; ".join(value.strip() for value in locations)
    descriptions = [
        n for n in nodes(root) if n.attrs.get("itemprop") == "description"
    ]
    if not descriptions or len({node.text() for node in descriptions}) != 1:
        raise AdapterError(
            "Conflicting native individual descriptions", "parse"
        )
    description = descriptions[0]
    if not description.text():
        raise AdapterError("Empty native job description", "parse")
    return {
        "identity": identity,
        "excluded": False,
        "url": url,
        "level": level,
        "title": title,
        "location": location,
        "language": listing["language"],
        "sections": description_sections(description),
        "description_text": description.text().replace("\xad", ""),
    }


def _read_html(client, url, inventory=None):
    """Read a permitted HTML page; retry one transient server failure."""
    for attempt in range(2):
        try:
            body, headers = client.get(url, inventory=bool(inventory))
            break
        except RuntimeError as error:
            if isinstance(error, Blocked) or attempt or not re.match(
                r"HTTP (?:500|502|503|504) at ", str(error)
            ):
                raise
    root = PublisherHTML(body).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|"
        r"checking your browser|verify you are human",
        title,
    ):
        raise Blocked("Publisher access challenge")
    # Check restrictions before a malformed response can become a local gap.
    # Terms are read for policy only, without indexing or following links.
    if inventory is not None:
        forbidden = "nofollow" if inventory else "noindex"
        if _directives(root, headers) & {"none", forbidden}:
            if inventory or not _expired_notice(root):
                path = urlsplit(url).path
                raise Blocked(f"Publisher {forbidden} directive at {path}")
    content_type = headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
    if content_type not in {"text/html", "application/xhtml+xml"}:
        raise AdapterError("Unexpected Volkswagen AG document format")
    if not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", body, re.I
    ):
        raise AdapterError("Incomplete public HTML", "parse")
    return root


def _directives(root, headers):
    """Read directives applicable to this crawler, not unrelated bot groups."""
    directives = set()
    for meta in nodes(root, "meta"):
        name = (meta.attrs.get("name") or "").lower()
        if name in {"robots", "youthoppsbot", "youthopp"}:
            content = (meta.attrs.get("content") or "").lower()
            directives.update(re.findall(r"[a-z]+", content))
    for header in headers.get_all("X-Robots-Tag", []):
        # A scoped directive applies only to its named product.
        active = True
        for clause in header.lower().split(","):
            match = re.match(r"\s*([a-z0-9_-]+)\s*:\s*(.*)", clause)
            if match and match[1] not in {
                "max-snippet", "max-image-preview", "max-video-preview", "unavailable_after"
            }:
                active = match[1] in {"youthoppsbot", "youthopp", "robots"}
                clause = match[2]
            if active:
                directives.update(re.findall(r"[a-z]+", clause))
    return directives


def read_document(client, url, gaps, inventory=False):
    try:
        return _read_html(client, url, inventory)
    except Blocked:
        raise
    except (AdapterError, UnicodeError) as error:
        gaps.append(f"{urlsplit(url).path}: {error}")
        return None
    except ValueError as error:
        if str(error) not in {
            "Unexpected publisher redirect origin", "Invalid IPv6 URL"
        }:
            raise
        gaps.append(f"{urlsplit(url).path}: invalid publisher redirect")
        return None
    except RuntimeError as error:
        message = str(error)
        if not inventory and message == f"HTTP 410 at {urlsplit(url).path}":
            return None
        if not (
            message == "Publisher redirect limit exceeded"
            or re.match(r"HTTP (?:404|410|500|502|503|504) at ", message)
            or re.fullmatch(r"/\S+ failed with \w+", message)
        ):
            raise
        gaps.append(message)
        print(f"Unresolved {urlsplit(url).path}: {message}", flush=True)
        return None


def read_terms(client, url):
    """Honor explicit applicable use restrictions, without pinning legal prose."""
    root = _read_html(client, url)
    if url == CAREER_TERMS:
        article = one(nodes(root, "main"), "career terms article")
    else:
        article = one(
            [node for node in root.walk() if node.attrs.get("id") == "content"],
            "job portal terms article",
        )
    text = article.text()
    if not text or not re.search(r"Nutzungsbedingungen", root.text(), re.I):
        raise AdapterError("Unreadable Volkswagen AG terms article")
    # These are known noncommercial factual catalogue routes. The existing
    # restriction on commercial systematic use is not a general crawler ban.
    # Do not publish the legal text or follow links from the nofollow page.
    automation = (r"automatisiert\w*|maschinell\w*|scrap\w*|crawler\w*|"
                  r"bot[s]?\b|systematisch\w*|text[ -](?:and|und)[ -]data[ -]mining")
    refusal = (r"unzulässig|untersagt|verboten|nicht gestattet|nicht erlaubt|"
               r"nur mit (?:vorheriger )?(?:zustimmung|genehmigung|erlaubnis)|"
               r"prohibited|not permitted|not allowed|without (?:prior )?consent")
    # Exempt only an affirmative commercial-use subject and its own
    # restriction. A bare "commercial" word, a negated qualifier or a
    # coordinated independent automated-use prohibition is not an exemption.
    commercial_only = re.compile(
        r"\b(?:eine|die|jede)\s+(?:gewerbliche|kommerzielle)\s*,?\s*"
        r"systematische\s+nutzung"
        r"(?:\s+(?:der|dieser|von)\s+(?:webseiten?|websites?|internetseiten?)"
        r"(?:\s+(?:der|von)\s+volkswagen(?:\s+ag)?)?)?"
        r"\s+ist\s+ohne\s+(?:(?:vorherige|schriftliche|ausdrückliche)\s+)*"
        r"(?:zustimmung|genehmigung|erlaubnis)"
        r"(?:\s+(?:der|von)\s+volkswagen(?:\s+ag)?)?"
        r"\s+(?:unzulässig|untersagt|verboten|nicht gestattet|nicht erlaubt)\b",
        re.I,
    )
    for clause in re.split(r"(?<=[.!?;])\s+", text):
        if not (re.search(automation, clause, re.I) and re.search(refusal, clause, re.I)):
            continue
        # Only formatting punctuation or article numbering may surround the
        # complete scoped restriction; any substantive remainder defeats it.
        isolated = re.sub(r"^\s*(?:§\s*)?\d+(?:\.\d+)*[.)]?\s+", "", clause)
        isolated = isolated.strip(" \t\n.!?;")
        if commercial_only.fullmatch(isolated):
            continue
        raise Blocked(f"Explicit automated-use restriction at {urlsplit(url).path}")
    print(f"Read current public terms at {client.host}", flush=True)


def read_details(client, listings, gaps, withdrawn):
    for url, listing in listings.items():
        previous_gaps = len(gaps)
        root = read_document(client, url, gaps)
        if len(gaps) != previous_gaps:
            continue
        try:
            profile = (
                parse_detail(root, url, listing) if root is not None else None
            )
        except AdapterError as error:
            gaps.append(f"{urlsplit(url).path}: {error}")
            continue
        if profile is None:
            withdrawn.add(url)
        else:
            yield url, profile


def get_data(client):
    """Read every native listing and detail; deduplicate English aliases by JobID."""
    gaps = []
    german, german_pages = discover_listing(client, LISTINGS["de"], "de", gaps)
    english, english_pages = discover_listing(client, LISTINGS["en"], "en", gaps)
    profiles = {}
    excluded = {}
    withdrawn = set()
    for _, profile in read_details(client, german, gaps, withdrawn):
        identity = profile["identity"]
        if identity in profiles or identity in excluded:
            gaps.append(f"Conflicting native JobID {identity}")
            continue
        if profile["excluded"]:
            excluded[identity] = profile["level"]
        else:
            profiles[identity] = profile
    aliases = list(read_details(client, english, gaps, withdrawn))
    if gaps:
        raise AdapterError(f"Incomplete Volkswagen scan: {gaps[0]}")
    for url, alias in aliases:
        identity = alias["identity"]
        if alias["excluded"]:
            if identity not in excluded:
                raise AdapterError("English excluded alias lacks German identity")
            if excluded[identity] != alias["level"]:
                raise AdapterError("English excluded alias contradicts native career level")
            continue
        if identity not in profiles:
            raise AdapterError("English alias lacks current German opportunity")
        canonical = profiles[identity]
        if (alias["level"] != canonical["level"]
                or alias["location"] != canonical["location"]):
            raise AdapterError("English alias contradicts native career level/location")
        canonical.setdefault("aliases", []).append(url)
    pages = german_pages + english_pages + len(german) + len(english)
    print(
        f"Scanned {pages} listing/detail pages: {len(german)} German listings, "
        f"{len(english)} English aliases; {len(profiles)} qualifying JobIDs, "
        f"{len(excluded)} non-youth JobIDs, {len(withdrawn)} explicit withdrawals.",
        flush=True,
    )
    return list(profiles.values()), sorted(withdrawn.intersection(german))
