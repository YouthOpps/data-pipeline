"""Discover DM student programmes and extract their application terms."""

from datetime import datetime
from graphlib import CycleError, TopologicalSorter
import hashlib
from html.parser import HTMLParser
import re
import urllib.parse

from common.robots import Blocked
from .access import PublisherDeferred

SOURCE_ID = "dk-dm-and-ma-travel-grant"
SOURCE_URL = "https://dm.dk/students/membership/travel-grant/"
WEBSITE_URL = "https://dm.dk/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "DK"
PUBLISHER_TYPE = "non-profit"
ATTRIBUTION = "DM Students — DM and MA student membership programmes"


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style", "noscript"):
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
        raise ValueError("Expected one " + description)
    return values[0]


def main_content(root):
    return one(nodes(root, "main"), "complete public programme content")


MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january januar jaanuar jaanuari",
            "february februar veebruar veebruari",
            "march marts märts märtsi",
            "april aprill aprilli",
            "may maj mai",
            "june juni juuni",
            "july juli juuli",
            "august augusti",
            "september sept september septemberi septembri",
            "october oktober oktoober oktoobri oktoobrist",
            "november novemberi novembri novembrini",
            "december decemberi detsember detsembri",
        ),
        1,
    )
    for name in names.split()
}
MONTH_PATTERN = "(?:" + "|".join(MONTHS) + ")"
DATE_PATTERN = re.compile(
    r"(?<!\d)(?:(?P<day>\d{1,2})(?:st|nd|rd|th|\.)?\s*(?:of\s+)?"
    r"(?P<month>"
    + MONTH_PATTERN
    + r")|(?P<month_first>"
    + MONTH_PATTERN
    + r")\s+(?P<day_last>\d{1,2})(?:st|nd|rd|th|\.)?)"
    r"(?:\s*,?\s*(?P<year>20\d{2}))?\b|"
    r"(?<!\d)(?P<n_day>\d{1,2})\.(?P<n_month>\d{1,2})\."
    r"(?P<n_year>20\d{2})(?!\d)",
    re.I,
)


def dated_values(text):
    """Retain only calendar dates with explicit years."""
    matches = list(DATE_PATTERN.finditer(text))
    values = []
    for match in matches:
        year = match["year"] or match["n_year"]
        if not year:
            continue
        month = (
            int(match["n_month"])
            if match["n_month"]
            else MONTHS[(match["month"] or match["month_first"]).lower()]
        )
        day = int(match["day"] or match["day_last"] or match["n_day"])
        try:
            date = datetime(int(year), month, day).date().isoformat()
        except ValueError:
            continue
        values.append((match.start(), match.end(), date))
    return values


def content_blocks(root):
    """Retain semantic text blocks once, including lists and table rows."""
    result = []
    block_tags = {"p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def visit(node):
        if node.tag in (
            "script",
            "style",
            "noscript",
            "form",
            "nav",
            "footer",
            "aside",
            "button",
        ) or node.attrs.get("role") == "complementary":
            return
        if (node.attrs.get("id") or "").startswith(
            ("accordion--tulemused", "warning-modal")
        ):
            return
        if node.tag == "a" and node.attrs.get("id"):
            result.append(("anchor", node.attrs["id"]))
        if node.tag in block_tags:
            nested = [
                n for n in node.walk() if n is not node and n.tag in block_tags
            ]
            if not nested:
                for anchor in nodes(node, "a"):
                    if anchor.attrs.get("id"):
                        result.append(("anchor", anchor.attrs["id"]))
                text = node.text()
                if text:
                    result.append((node.tag, text))
                return
        for child in node.children:
            if isinstance(child, Node):
                visit(child)
            elif child.strip():
                result.append(("text", " ".join(child.split())))

    visit(root)
    return result


def check_access(root):
    text = root.text()
    if re.search(
        r"(?:scraping|automated (?:access|collection)|text and data mining)"
        r".{0,100}(?:prohibited|not permitted|forbidden)|"
        r"(?:prohibit|forbid|do not permit).{0,100}"
        r"(?:scraping|automated access)",
        text,
        re.I,
    ):
        raise Blocked("Publisher restricts automated collection")


ENTRY_URLS = (
    "https://dm.dk/students/",
    "https://dm.dk/studerende/",
)
PROGRAMME_WORDS = re.compile(
    r"grant|fund|legat|sponsor|gratis.*kurs|free.*class|online.*cours|mentor",
    re.I,
)
LEGACY_ROUTES = {
    "/students/membership/travel-grant/": "travel-grant",
    "/studerende/medlemskab/legater-og-sponsorater/rejselegat/": "travel-grant",
    "/students/membership/activity-fund/": "activity-fund",
    ("/studerende/medlemskab/legater-og-sponsorater/"
     "sponsoratpulje/"): "activity-fund",
    ("/students/membership/membership-benefits/"
     "come-to-free-classes-and-events/"): "free-member-classes",
    ("/studerende/medlemskab/medlemsfordele/"
     "gratis-kurser-og-arrangementer/"): "free-member-classes",
    "/studerende/medlemskab/medlemsfordele/gratis-online-kurser/":
        "free-online-courses",
    ("/studerende/medlemskab/medlemsfordele/faglige-medlemsfordele/"
     "mentorordning-for-studerende-ved-sling-uling-og-naku/"):
        "sling-uling-naku-mentoring",
}


def own_url(value, base):
    if re.search(r"[\s\x00-\x1f\x7f]|%(?![\da-fA-F]{2})", value):
        raise ValueError("Malformed link")
    parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, value))
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.port
        or (parsed.hostname or "").removeprefix("www.") != "dm.dk"
    ):
        return None
    if re.search(r"\.(?:pdf|docx?|xlsx?|jpg|png|zip)$", parsed.path, re.I):
        return None
    query = urllib.parse.parse_qs(parsed.query)
    if any(key not in ("page", "p") for key in query):
        return None
    return urllib.parse.urlunsplit(
        ("https", "dm.dk", parsed.path, parsed.query, "")
    )


MEMBERSHIP_PATHS = ("/students/membership/", "/studerende/medlemskab/")
POLICY_PATH = re.compile(
    r"cookie|privatliv|privacy|handelsvilkaar|konkurrencebetingelser"
)


def report_gap(failures, path, message):
    """Only standalone privacy and cookie notices are optional."""
    if re.fullmatch(
        r"/(?:privacy(?:-policy)?|privatliv(?:spolitik)?|"
        r"cookies?(?:-policy|politik)?)/?", path
    ):
        print(f"Optional notice {path}: {message}")
    else:
        failures.append(message)


def in_discovery_scope(path, query):
    if path == "/students/membership/":
        # This is the membership signup redirect, not a programme hub.
        return False
    if path.startswith(MEMBERSHIP_PATHS):
        return not re.search(
            r"insurance|forsikring|membership-dues|kontingent|kontante|"
            r"financial|bank|meld-dig|join|mentorliste|studiekunde|"
            r"studiekonto|smil|mofibo|studierabat",
            path,
        )
    return (
        path == "/om-dm/refusion/"
        or (path in ("/students/", "/studerende/") and bool(query))
        or bool(POLICY_PATH.search(path))
    )


def discovery_links(root, url, failures):
    """Follow both languages' member hubs and their programme detail links."""
    for link in nodes(root, "a"):
        href = (link.attrs.get("href") or "").strip()
        if not href:
            continue
        try:
            target = own_url(href, url)
        except ValueError:
            try:
                candidate = urllib.parse.urlsplit(urllib.parse.urljoin(url, href))
                path, query = candidate.path, candidate.query
            except ValueError:
                path, _, query = href.partition("?")
            if in_discovery_scope(path, query):
                report_gap(failures, path, f"Invalid discovery link at {url}")
            continue
        if target:
            candidate = urllib.parse.urlsplit(target)
            if in_discovery_scope(candidate.path, candidate.query):
                yield target


def is_inventory(url):
    path = urllib.parse.urlsplit(url).path
    return url in ENTRY_URLS or "?" in url or path.endswith((
        "/medlemskab/", "/membership-benefits/", "/medlemsfordele/",
        "/legater-og-sponsorater/", "/professional-member-benefits/",
        "/faglige-medlemsfordele/",
    ))


def read_pages(client):
    pending = list(ENTRY_URLS)
    pages = {}
    failures = []
    continuations = TopologicalSorter()
    required_targets = set()
    complete_pages = set()
    while pending:
        url = pending.pop(0)
        if url in pages:
            continue
        try:
            document, _ = client.get(url, inventory=is_inventory(url))
            if not re.search(r"</body\s*>\s*</html\s*>", document, re.I):
                raise ValueError("Incomplete HTML")
            root = PublisherHTML(document).root
            check_access(root)
        except (Blocked, PublisherDeferred):
            raise
        except (RuntimeError, ValueError, LookupError) as error:
            report_gap(failures, urllib.parse.urlsplit(url).path, f"{url}: {error}")
            continue
        pages[url] = root
        try:
            main = main_content(root)
            if not main.text():
                raise ValueError("Empty programme page")
        except ValueError as error:
            report_gap(failures, urllib.parse.urlsplit(url).path, f"{url}: {error}")
            main = root
        else:
            complete_pages.add(url)
        for link in nodes(main, "a") + nodes(root, "link"):
            if "next" not in (link.attrs.get("rel") or "").lower().split():
                continue
            href = (link.attrs.get("href") or "").strip()
            disabled = "disabled" in link.attrs or (
                (link.attrs.get("aria-disabled") or "").lower() == "true"
            )
            if disabled and href in ("", "#"):
                continue
            try:
                target = own_url(href, url) if href else None
            except ValueError:
                target = None
            if not target or target == url:
                failures.append(f"Invalid continuation at {url}")
                continue
            continuations.add(url, target)
            required_targets.add(target)
            if target not in pages and target not in pending:
                pending.append(target)
        for target in discovery_links(root, url, failures):
            if target not in pages and target not in pending:
                pending.append(target)
    for target in sorted(required_targets - complete_pages):
        failures.append(f"Missing continuation at {target}")
    if failures:
        raise RuntimeError("Incomplete scan: " + "; ".join(dict.fromkeys(failures)))
    try:
        continuations.prepare()
    except CycleError as error:
        raise ValueError(f"Pagination cycle at {error.args[1][0]}") from error
    return pages


def programme_blocks(root):
    main = one(nodes(root, "main"), "publisher programme content")
    blocks = content_blocks(main)
    start = next((i for i, (tag, _) in enumerate(blocks) if tag == "h1"), None)
    if start is None:
        raise ValueError("Missing DM programme heading")
    result = []
    skip = False
    for tag, text in blocks[start:]:
        if tag in ("h1", "h2", "h3"):
            skip = bool(
                re.search(
                    r"^(?:Contact|Kontakt|Meld dig ind|Bliv medlem)",
                    text,
                )
            )
        if not skip and not re.search(r"^Del artikel:|^Membership$", text):
            result.append((tag, text))
    return result


def application_windows(blocks):
    result = []
    clauses = [
        clause
        for _, text in blocks
        for clause in re.split(r"(?<=[.!?])\s+(?=[A-ZÆØÅ])|;", text)
    ]
    for text in clauses:
        closing = re.search(r"application deadline|ansøgningsfrist", text, re.I)
        period = re.search(
            r"application (?:period|round)|ansøgnings(?:runde|periode)|"
            r"^apply(?: here)? during the period\b|"
            r"^ansøg(?: her)? i perioden\b",
            text,
            re.I,
        )
        label = closing or period
        if not label:
            continue
        statement = text[label.end() :]
        matches = list(DATE_PATTERN.finditer(statement))
        if not matches:
            continue
        prefix = statement[: matches[0].start()].strip(" :.,")
        allowed = (
            r"(?:(?:is|on|no later than|senest|er|den|by)\s*)*"
            if closing
            else r"(?:(?:is|will|be|open|from|er|til|forårssemestret|"
            r"efterårssemestret|fra|den)\s*)*"
        )
        if not re.fullmatch(allowed, prefix, re.I):
            continue
        if closing:
            dates = dated_values(matches[0][0])
            if not dates:
                continue
            opening, deadline = None, dates[0][2]
        else:
            if len(matches) != 2:
                continue
            separator = statement[matches[0].end() : matches[1].start()]
            if not re.fullmatch(
                r"\s*(?:[-–—]|to|until|til)\s*", separator, re.I
            ):
                continue
            dates = dated_values(
                statement[matches[0].start() : matches[1].end()]
            )
            if len(dates) != 2:
                continue
            opening, deadline = dates[0][2], dates[1][2]
        if opening and opening > deadline:
            raise ValueError("Reversed application window")
        item = (opening, deadline)
        if item not in result:
            result.append(item)
    return result


def parse_inventory(pages):
    groups = {}
    for url, root in pages.items():
        path = urllib.parse.urlsplit(url).path
        if not path.startswith(MEMBERSHIP_PATHS) or POLICY_PATH.search(path):
            continue
        blocks = programme_blocks(root)
        title = next(text for tag, text in blocks if tag == "h1")
        # Umbrellas discover detail programmes but are not separate awards.
        if path.endswith(
            (
                "/membership/",
                "/medlemskab/",
                "/membership-benefits/",
                "/medlemsfordele/",
                "/legater-og-sponsorater/",
                "/professional-member-benefits/",
                "/faglige-medlemsfordele/",
            )
        ):
            continue
        if not PROGRAMME_WORDS.search(title) and path not in LEGACY_ROUTES:
            continue
        identity = LEGACY_ROUTES.get(path, path)
        groups.setdefault(identity, []).append((url, blocks))
    records = []
    for identity, sections in groups.items():
        sections.sort(key=lambda item: ("/students/" not in item[0], item[0]))
        url, blocks = sections[0]
        title = next(text for tag, text in blocks if tag == "h1")
        text = " ".join(
            value for _, content in sections for _, value in content
        )
        category = (
            "scholarships"
            if re.search(r"travel grant|rejselegat", title, re.I)
            else (
                "grants"
                if re.search(r"fund|sponsor|legat|grant", title, re.I)
                else "training"
            )
        )
        windows = sorted(
            dict.fromkeys(
                window
                for _, content in sections
                for window in application_windows(content)
            ),
            key=lambda window: (window[1], window[0] or ""),
        )
        guidance = "https://dm.dk/om-dm/refusion/"
        if identity == "activity-fund" and guidance in pages:
            sections.append((guidance, []))
        record = {
            "id": hashlib.sha256(
                (SOURCE_ID + "|" + identity).encode()
            ).hexdigest()[:24],
            "application_windows": [
                {"opening": start, "deadline": end} for start, end in windows
            ],
        }
        if re.search(
            r"\b(?:applications (?:are |have )?closed|"
            r"ansøgning(?:en|er)? er lukket|ansøgningsperioden er slut)\b",
            text, re.I,
        ):
            print(f"Closed: {url}")
            record["status"] = "expired"
            records.append(record)
            continue
        if len(windows) == 1:
            opening, deadline = windows[0]
        else:
            opening, deadline = None, None
        record.update({
            "title": title,
            "url": url,
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "published_at": None,
            "tags": [],
            "location": None,
            "category": category,
            "categories": [category],
            "language": "en" if "/students/" in url else "da",
            "publisher_country": PUBLISHER_COUNTRY,
            "eligible_countries": [],
            "host_countries": [],
            "kind": {
                "grants": "institutional-grant",
                "training": "programme-overview",
                "scholarships": "opportunity",
            }[category],
            "classification": {
                "method": "publisher-html",
                "status": "classified",
                "evidence": [ATTRIBUTION, *(link for link, _ in sections)],
            },
            "deadline": deadline,
            "summary": summary(identity, title, text, opening, deadline),
            "summary_language": "en",
        })
        if category == "training" and all(
            city in text
            for city in ("Aalborg", "Aarhus", "Odense", "Copenhagen")
        ):
            record["host_countries"] = ["DK"]
        records.append(record)
    if not groups:
        empty = re.compile(
            r"no (?:current |open )?(?:programmes|opportunities)|"
            r"ingen (?:aktuelle |åbne )?(?:tilbud|muligheder)", re.I
        )
        if not all(empty.search(main_content(pages[url]).text())
                   for url in ENTRY_URLS):
            raise ValueError("No programme or explicit empty inventory found")
    return records


def travel_summary_with_window(text, opening, deadline):
    base = text.partition(" Applications run from ")[0]
    if opening and deadline:
        return f"{base} Applications run from {opening} through {deadline}."
    return base


def summary(identity, title, text, opening, deadline):
    if identity == "travel-grant":
        amounts = {
            int(re.sub(r"[.,]", "", value))
            for value in re.findall(
                r"(?:up to\s+DKK\s*|op til\s+)(\d+(?:[.,]\d{3})*)"
                r"(?=\s*kr\.|\s|[.,]|$)", text, re.I,
            )
        }
        if len(amounts) != 1:
            raise ValueError("Missing or conflicting travel grant maximum")
        if not re.search(r"member of DM|medlem af DM", text, re.I):
            raise ValueError("Unclear travel grant membership requirement")
        amount = amounts.pop()
        result = (
            f"DM student members can apply for up to DKK {amount:,} each "
            "for degree-related travel in Denmark or abroad."
        )
        if re.search(r"not exceed six months|maksimalt seks måneder", text):
            result += " Trips may last up to six months."
        if re.search(r"before commencing|før du rejser", text, re.I):
            result += " Apply before departure."
        if re.search(r"separate application|søge hver for sig", text, re.I):
            result += " Each traveller must apply separately."
        return travel_summary_with_window(result, opening, deadline)
    descriptions = {
        "activity-fund": (
            "Students can request funding for academic or social "
            "activities that benefit fellow students."
        ),
        "free-member-classes": (
            "DM and MA student members can attend free courses and events."
        ),
        "free-online-courses": (
            "DM and MA members have free access to online courses, including "
            "job search, finance and project management."
        ),
        "sling-uling-naku-mentoring": (
            "DM members studying SLING, ULING or NAKU can arrange mentoring "
            "with an employer or contact a mentor through DM."
        ),
    }
    result = descriptions.get(identity, f"{title}. See DM for eligibility.")
    if identity == "activity-fund" and re.search(
        r"senest en måned før|at least one month before", text, re.I
    ):
        result += " Apply at least one month before the event."
    return result


def get_data(client):
    pages = read_pages(client)
    print(f"Scanned {len(pages)} pages")
    return parse_inventory(pages)
