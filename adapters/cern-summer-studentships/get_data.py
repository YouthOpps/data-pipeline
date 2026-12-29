"""Collect the public CERN summer programme and its advertised details."""

from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request
from zlib import error as ZlibError
from zoneinfo import ZoneInfo

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked
from common.timing import apply, snapshot

ENTRY = 'https://careers.cern/programmes/summer-studentship/'


class PublisherDeferred(RuntimeError):
    """The remaining requests share this publisher's cooldown or time limit."""


class Pacing(RateLimit):
    """Keep CERN's minimum gaps even when a quota or Retry-After applies."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self):
        super().__init__()
        # The shared limiter reserves time for the next physical request.
        self.collect_until = time.monotonic() + 6 * 3600

    def wait(self, inventory):
        now = time.time()
        gap = max(self.physical_gap, self.robots_delay)
        self.retry_at = max(self.retry_at, now + self.last + gap
                            - time.monotonic())
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        try:
            super().wait(inventory)
        except RuntimeError as error:
            raise PublisherDeferred(str(error)) from error

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.physical_gap = max(self.physical_gap, self.robots_delay)
        self.retry_at = max(self.retry_at, now + self.physical_gap,
                            now + (self.quota_interval or 0))
        if inventory:
            self.inventory_at = now + self.inventory_gap
        print('Completed', datetime.now(timezone.utc).isoformat(),
              snapshot(self))


class Careers(Client):
    """Read error bodies before retrying and never replay a failed read."""

    def __init__(self, *sources):
        super().__init__(ENTRY)
        self.limiter = Pacing()
        apply(self.limiter, *sources)
        self.pages = {}

    def _request(self, url, inventory):
        request = Request(url, headers={'User-Agent': USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            print('GET', path, attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        message = f'Connection failed at {path}'
                        raise RuntimeError(message) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    print('HTTP', status, path)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated', '').lower() == 'challenge':
                        raise Blocked(f'Challenge at {path}')
                    try:
                        body = response.read()
                    except (OSError, HTTPException) as error:
                        raise RuntimeError(f'Read failed at {path}') from error
                    if headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                    if re.search(rb'cf-chl-|/cdn-cgi/challenge-platform/|'
                                 rb'verify (?:that )?you are human|'
                                 rb'<(?:title|h1)[^>]*>\s*(?:access denied|'
                                 rb'request blocked|checking your browser|'
                                 rb'just a moment|log in|sign in)|'
                                 rb'<input[^>]+type=["\x27]password',
                                 body, re.I):
                        raise Blocked(f'Challenge at {path}')
                    if not attempt and (status == 429 or 500 <= status < 600):
                        continue
                    if status == 429:
                        raise PublisherDeferred(f'HTTP 429 at {path} — cooldown')
                    return status, headers, body
            finally:
                self.limiter.complete(inventory)

    def read(self, url, inventory=False):
        if url not in self.pages:
            self.pages[url] = self.get(url, inventory)[0]
        return self.pages[url]


HOST_ZONE = ZoneInfo("Europe/Zurich")
REFERENCE = re.compile(r"(?<![\w-])(SUMM|SUM-OPENLAB)-(20[0-9]{2})(?![\w-])")
DEADLINE = re.compile(
    r"\bbefore\s+([0-9]{2}/[0-9]{2}/[0-9]{4})\s+at\s+([0-9]{2}:[0-9]{2})\s*"
    r"\(Geneva Time\)",
    re.IGNORECASE,
)
START = re.compile(
    r"\bIdeal start date:\s*([0-9]{2}/[0-9]{2}/[0-9]{4})",
    re.IGNORECASE
)
ALLOWANCE = re.compile(
    r"\b([0-9]+)\s+CHF per calendar day net subsistence allowance\b",
    re.IGNORECASE
)
HIDDEN_TAGS = frozenset(("script", "style", "template", "noscript"))
VOID_TAGS = frozenset((
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
))


@dataclass(frozen=True)
class Opportunity:
    title: str
    reference: str
    url: str

    @property
    def programme(self):
        return self.reference.rsplit("-", 1)[0]

    @property
    def year(self):
        return int(self.reference.rsplit("-", 1)[1])


def finish(chunks):
    return " ".join("".join(chunks).split())


class Page(HTMLParser):
    """Read visible main content and inventory cards without resolving links."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.main = False
        self.main_seen = False
        self.main_closed = False
        self.main_text = []
        self.vacancy = []
        self.related = False
        self.section_heading = None
        self.next_page = False
        self.heading = None
        self.titles = []
        self.card = None
        self.cards = []
        self.card_errors = []

    def finish_card(self):
        self.cards.append((
            self.card["url"], finish(self.card["title"]),
            finish(self.card["reference"]),
        ))
        self.card = None

    def handle_starttag(self, tag, pairs):
        attributes = dict(pairs)
        classes = (attributes.get("class") or "").split()
        hidden = (tag in HIDDEN_TAGS or "hidden" in attributes
                  or (attributes.get("aria-hidden") or "").lower() == "true")
        hidden = hidden or bool(self.stack and self.stack[-1][1])
        if self.titles and any(
                re.search(r"(?:related|similar|other)[_-](?:jobs|offers)", c)
                for c in classes):
            hidden = True
        if tag not in VOID_TAGS:
            self.stack.append((tag, hidden))
        if hidden:
            return
        rel = (attributes.get("rel") or "").split()
        if tag in ("a", "link") and "next" in rel:
            self.next_page = True
        if tag == "main":
            if self.main_seen:
                raise ValueError("Multiple visible main elements")
            self.main_seen = self.main = True
        if not self.main:
            return
        self.main_text.append(" ")
        if tag == "h1":
            if self.heading is not None:
                raise ValueError("Nested main heading")
            self.heading = []
        if tag in ("h2", "h3") and self.titles:
            self.section_heading = []
        if tag == "a" and "job-offer-teaser" in classes:
            if self.card is not None:
                self.card_errors.append("Nested job card")
                self.finish_card()
            self.card = {
                "url": attributes.get("href"), "title": [], "reference": [],
                "regions": {}, "seen": set(),
            }
        if self.card is not None:
            regions = self.card["regions"]
            field = {"h3": "title"}.get(tag)
            if tag == "div" and "ref" in classes:
                field = "reference"
            if field:
                if field in self.card["seen"]:
                    self.card_errors.append("Duplicate job card field")
                self.card["seen"].add(field)
                regions[field] = len(self.stack)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            name, hidden = self.stack[index]
            if name != tag:
                continue
            del self.stack[index:]
            if self.card is not None:
                regions = self.card["regions"]
                for field in tuple(regions):
                    if regions[field] > index:
                        del regions[field]
            if not hidden and self.main:
                self.main_text.append(" ")
                if tag == "h1" and self.heading is not None:
                    self.titles.append(finish(self.heading))
                    self.heading = None
                if tag in ("h2", "h3") and self.section_heading is not None:
                    heading = finish(self.section_heading)
                    if re.search(r"\b(?:related|similar|other|more) "
                                 r"(?:jobs|positions|vacancies|opportunities)",
                                 heading, re.I):
                        self.related = True
                    self.section_heading = None
                if self.card is not None and tag == "a":
                    self.finish_card()
                if tag == "main":
                    self.main = False
                    self.main_closed = True
            break

    def handle_startendtag(self, tag, pairs):
        self.handle_starttag(tag, pairs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if not self.main or (self.stack and self.stack[-1][1]):
            return
        self.main_text.append(data)
        if self.section_heading is not None:
            self.section_heading.append(data)
        if self.titles and not self.related and self.card is None:
            if not any(tag == "aside" for tag, _ in self.stack):
                self.vacancy.extend((" ", data))
        if self.heading is not None:
            self.heading.append(data)
        if self.card is not None:
            for field, depth in self.card["regions"].items():
                if depth <= len(self.stack):
                    self.card[field].append(data)


def read_page(body, *, inventory=False):
    page = Page()
    page.feed(body)
    page.close()
    if not page.main_closed or page.heading is not None:
        raise ValueError("Incomplete CERN main content")
    if page.card:
        page.card_errors.append("Unclosed job card")
        page.finish_card()
    if page.card_errors and not inventory:
        raise ValueError(page.card_errors[0])
    return page


def parse_inventory(body):
    """Group by the official reference because slugs may be stale."""
    page = read_page(body, inventory=True)
    if not any("summer student" in title.casefold() for title in page.titles):
        raise ValueError("Unexpected CERN programme page")
    failures = page.card_errors
    if page.next_page:
        failures.append("Unexpected CERN inventory pagination")
    opportunities = {}
    routes = {}
    for url, title, reference in page.cards:
        match = REFERENCE.fullmatch(reference)
        summer = "summer student" in title.casefold()
        if not match:
            if title and reference and not summer:
                continue
            failures.append("Unrecognized CERN summer reference")
            if not summer:
                continue
        else:
            programme, year = match.groups()
            openlab = programme == "SUM-OPENLAB"
            if (year not in title or not summer
                    or ("openlab" in title.casefold()) != openlab):
                failures.append(f"Conflicting title for {reference}")
        try:
            url = urldefrag(urljoin(ENTRY, url or "")).url
            parts = urlsplit(url)
        except ValueError:
            failures.append("Invalid CERN detail link")
            continue
        if (parts.scheme != "https" or parts.netloc != "careers.cern"
                or not parts.path.startswith("/jobs/") or parts.path == "/jobs/"
                or re.search(r"[\s\x00-\x1f\x7f\\]", url)):
            failures.append("Invalid CERN detail link")
            continue
        candidate = Opportunity(title, reference, url)
        if opportunities.setdefault(reference, candidate) != candidate:
            failures.append(f"Conflicting cards for {reference}")
        if routes.setdefault(url, candidate).reference != reference:
            failures.append("CERN detail route has multiple references")
    text = finish(page.main_text)
    if not opportunities and not re.search(
            r"\b(?:applications (?:are )?closed|no (?:open |current )?"
            r"(?:summer )?(?:positions|vacancies|studentships))\b", text, re.I):
        failures.append("Missing CERN summer calls or explicit closure")
    print("Cards", len(page.cards), "Calls", len(opportunities))
    return sorted(routes.values(), key=lambda item: item.reference), failures


def get_data(client):
    """Read the whole programme, including older calls still advertised."""
    if client.rules is None:
        client.check_robots(client.check_access())
    inventory = client.read(ENTRY, inventory=True)
    calls, failures = parse_inventory(inventory)
    details = []
    for call in calls:
        try:
            details.append((call, client.read(call.url)))
        except (Blocked, PublisherDeferred):
            raise
        except (OSError, ValueError, RuntimeError, HTTPException, LookupError,
                EOFError, ZlibError) as error:
            path = urlsplit(call.url).path
            failures.append(f"{path} ({type(error).__name__})")
    if failures:
        reasons = ", ".join(dict.fromkeys(failures))
        raise RuntimeError(f"Incomplete CERN collection: {reasons}")
    return details
