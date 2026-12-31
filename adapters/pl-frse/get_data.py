"""Discover FRSE funding, training, jobs and calls from current public HTML."""

import ast
from contextvars import ContextVar
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException, IncompleteRead
from zoneinfo import ZoneInfo
from http.cookies import SimpleCookie
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from common.http_access import Client, USER_AGENT
from common.rate_limit import _retry_delay
from common.robots import Blocked
from common.timing import apply

SOURCE_ID = "pl-frse"
SOURCE_URL = "https://www.frse.org.pl/"
WEBSITE_URL = "https://www.frse.org.pl/"
LANGUAGE = "pl"
PUBLISHER_COUNTRY = "PL"
PUBLISHER_TYPE = "education-foundation"
ATTRIBUTION = (
    "Fundacja Rozwoju Systemu Edukacji (FRSE), https://www.frse.org.pl/; "
    "official Erasmus+, European Solidarity Corps and named FRSE programmes")

ROBOTS_ORIGINS = [
    "https://eduinspiracje.org.pl",
    "https://eks.org.pl",
    "https://erasmusplus.org.pl",
    "https://etwinning.pl",
    "https://selfieplus.frse.org.pl",
    "https://www.frse.org.pl",
]

def fetch_inventory_page(fetch, *args, **kwargs):
    """Mark real inventory requests; cached documents perform no transport."""
    return fetch(*args, inventory=True, **kwargs)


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
        n for n in node.walk() if (tag is None or n.tag == tag) and
        (class_name is None or class_name in n.attrs.get("class", "").split())
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


class AdapterError(Exception):

    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


class ResourceFailure(AdapterError):
    """A single content URL failed independently of publisher access."""


def utc_now():
    return (datetime.now(
        timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"))


class RateLimitText(HTMLParser):
    """Read visible primary refusals, excluding unrelated ancillary notices."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.parts, self.stack, self.head_title_parts = [], [], []
        self.head_seen = self.head_allowed = False
        self.title_depth = None
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        # HTML block starts close a paragraph in button scope, including its
        # inline descendants. Keep suppression inherited from outer elements.
        if tag in {
                "address",
                "article",
                "aside",
                "blockquote",
                "center",
                "details",
                "dialog",
                "dir",
                "div",
                "dl",
                "fieldset",
                "figcaption",
                "figure",
                "footer",
                "header",
                "hgroup",
                "main",
                "menu",
                "nav",
                "ol",
                "p",
                "search",
                "section",
                "summary",
                "ul",
                "h1",
                "h2",
                "h3",
                "h4",
                "h5",
                "h6",
                "pre",
                "listing",
                "hr",
        }:
            for index in range(len(self.stack) - 1, -1, -1):
                ancestor = self.stack[index][0]
                if ancestor == "p":
                    del self.stack[index:]
                    break
                if ancestor in {
                        "applet",
                        "button",
                        "caption",
                        "html",
                        "marquee",
                        "object",
                        "table",
                        "td",
                        "template",
                        "th",
                }:
                    break
        values = {}
        for name, value in attrs:
            values.setdefault(name, value)
        style = re.sub(r"/\*.*?\*/", "", values.get("style") or "",
                       flags=re.S).lower()
        declarations, priorities = {}, {}
        for declaration in style.split(";"):
            name, separator, value = declaration.partition(":")
            if separator:
                name = name.strip()
                important = bool(re.search(r"!\s*important\s*$", value))
                if priorities.get(name) and not important:
                    continue
                declarations[name] = re.sub(r"\s*!\s*important\s*$", "",
                                            value).strip()
                priorities[name] = important
        explicit_suppressed = ("hidden" in values or
                               (values.get("aria-hidden") or
                                "").strip().lower() == "true" or
                               declarations.get("display") == "none" or
                               declarations.get("visibility") == "hidden")
        if (tag == "head" and not self.head_seen and
                all(name == "html" and not suppressed and not visibility
                    for name, suppressed, visibility in self.stack)):
            self.head_seen = True
            self.head_allowed = not explicit_suppressed
        if (tag == "title" and self.head_allowed and self.stack and
                self.stack[-1][0] == "head" and not explicit_suppressed):
            self.title_depth = len(self.stack) + 1
        suppressed = (tag in {
            "head",
            "title",
            "script",
            "style",
            "template",
            "noscript",
            "footer",
            "nav",
            "aside",
        } or "hidden" in values or (values.get("aria-hidden") or
                                    "").strip().lower() == "true" or
                      declarations.get("display") == "none")
        inherited = self.stack[-1][1] if self.stack else False
        visibility = self.stack[-1][2] if self.stack else False
        if declarations.get("visibility") == "hidden":
            visibility = True
        elif declarations.get("visibility") == "visible":
            visibility = False
        if tag not in {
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
        }:
            self.stack.append((tag, inherited or suppressed, visibility))

    def handle_endtag(self, tag):
        if tag == "title":
            self.title_depth = None
        if tag == "head":
            self.head_allowed = False
        for position in range(len(self.stack) - 1, -1, -1):
            if self.stack[position][0] == tag:
                del self.stack[position:]
                break

    def handle_data(self, value):
        if (self.title_depth is not None and
                len(self.stack) == self.title_depth and
                self.stack[-1][0] == "title"):
            self.head_title_parts.append(value)
        if not self.stack or not any(self.stack[-1][1:]):
            self.parts.append(value)


def visible_access_challenge(body, challenge_only=False):
    """Recognize primary HTML refusals, not arbitrary JS/JSON/PDF strings."""
    document = body.decode("utf-8-sig", "replace")
    if not document.lstrip().startswith("<"):
        return False

    class RefusalText(RateLimitText):
        """Retain already-visible headlines as independent refusal evidence."""

        def __init__(self, value):
            self.headlines = []
            self.heading = None
            super().__init__(value)

        def handle_starttag(self, tag, attrs):
            super().handle_starttag(tag, attrs)
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                self.headlines.append([])
                self.heading = (tag, len(self.headlines) - 1)

        def handle_endtag(self, tag):
            super().handle_endtag(tag)
            if self.heading is not None and self.heading[0] == tag:
                self.heading = None

        def handle_data(self, value):
            before = len(self.parts)
            super().handle_data(value)
            if self.heading is not None and len(self.parts) > before:
                self.headlines[self.heading[1]].append(value)

    parser = RefusalText(document)

    # This support instruction describes a possible error, not a refusal.
    # Remove only its own mention; adjacent denials and real HEAD titles stay.
    def without_instruction(parts):
        text = " ".join(" ".join(parts).lower().split())
        return re.sub(
            r"\bif you see access denied\s*,?\s*"
            r"(?:please\s+)?contact support\b",
            " ",
            text,
        )

    units = [parser.parts, parser.head_title_parts] + parser.headlines
    text = " ".join(without_instruction(parts) for parts in units)
    phrases = (
        "verify you are human",
        "verify that you are human",
        "human verification",
        "confirm you are human",
        "confirm that you are human",
        "confirm you are a human",
        "confirm that you are a human",
        "complete a captcha",
        "complete the captcha",
        "enable javascript and cookies to continue",
        "checking your browser",
    )
    if not challenge_only:
        phrases += (
            "access denied",
            "permission denied",
            "request rejected",
            "request denied",
            "request blocked",
            "unusual traffic",
        )
    explicit_title = without_instruction(parser.head_title_parts)
    return any(phrase in text for phrase in phrases) or bool(
        re.search(
            r"just a moment|attention required|access denied|captcha",
            explicit_title,
        ))



_session = ContextVar("publisher")


_TRANSIENT_HTTP = (408, 500, 502, 503, 504)


class Publisher:
    """One budget across all FRSE programme origins."""

    def __init__(self, *timing):
        self.client = Client(SOURCE_URL)
        self.limit = self.client.limiter
        apply(self.limit, *timing)
        self.rules = {}
        self.last = 0

    def request(self, url, inventory, headers, *, robots=False):
        path = urllib.parse.urlsplit(url).path
        request = urllib.request.Request(
            url, headers={"User-Agent": USER_AGENT, **headers})
        limit = self.limit
        for attempt in range(2):
            limit.retry_at = max(
                limit.retry_at,
                self.last + getattr(limit, "physical_gap", 12.2))
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, getattr(limit, "inventory_at", 0)
                    + getattr(limit, "inventory_gap", 30))
            limit.wait(inventory, timeout=90)
            try:
                try:
                    response = self.client.opener.open(request, timeout=90)
                except urllib.error.HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        failure = AdapterError
                        if not robots and isinstance(reason, (
                                TimeoutError, ConnectionError, IncompleteRead)):
                            failure = ResourceFailure
                        raise failure(
                            f"Connection error {path}: "
                            f"{type(reason).__name__}",
                            "fetch") from error
                    continue
                with response:
                    status, fields = response.status, response.headers
                    previous_reset = limit.quota_until
                    limit.observe(status, fields)
                    if limit.quota_interval:
                        limit.quota_until = max(
                            previous_reset, limit.quota_until)
                    if (status in (401, 403, 451)
                            or fields.get("cf-mitigated") == "challenge"):
                        raise Blocked(f"Publisher refusal {status} {path}")
                    if status == 429 and _retry_delay(
                            fields.get("Retry-After")) is None:
                        delay = 1800 * 2 ** min(limit.strikes - 1, 28)
                        limit.retry_at = max(
                            limit.retry_at, min(253402300798,
                                                time.time() + delay))
                    try:
                        body = response.read()
                        size = fields.get("Content-Length")
                        if size and int(size) != len(body):
                            raise IncompleteRead(body)
                    except (TimeoutError, ConnectionError, IncompleteRead) as error:
                        if robots or status == 429:
                            raise AdapterError(
                                f"Response read error {path}: "
                                f"{type(error).__name__}", "fetch") from error
                        if not attempt:
                            continue
                        raise ResourceFailure(
                            f"Response read error {path}: "
                            f"{type(error).__name__}", "fetch") from error
                print(utc_now(), status, path, flush=True)
                if visible_access_challenge(body):
                    raise Blocked(f"Publisher refusal {status} {path}")
                if status == 429:
                    limit.physical_gap = max(
                        getattr(limit, "physical_gap", 12.2),
                        min(30, 12.2 * 2 ** min(limit.strikes, 2)))
                    limit.inventory_gap = max(
                        getattr(limit, "inventory_gap", 30),
                        min(60, 30 * 2 ** min(limit.strikes, 1)))
                if (status == 429 or status in _TRANSIENT_HTTP) and not attempt:
                    limit.retry_at = max(limit.retry_at, time.time() + 30)
                    continue
                return status, fields, body
            finally:
                limit.complete(inventory)
                self.last = time.time()
                limit.retry_at = max(
                    limit.retry_at, self.last + getattr(
                        limit, "physical_gap", 12.2))
                if inventory:
                    limit.inventory_at = self.last

    def get(self, url, inventory=False, headers=None, robots=False):
        for _ in range(6):
            url = public_url(url)
            parts = urllib.parse.urlsplit(url)
            origin = "https://" + parts.netloc
            if robots:
                if parts.path != "/robots.txt" or parts.query:
                    raise ValueError("Unexpected robots redirect")
            else:
                if origin not in self.rules:
                    self.robots(origin)
                self.rules[origin].check(url)
            status, fields, body = self.request(
                url, inventory, headers or {}, robots=robots)
            if status in (301, 302, 303, 307, 308) and fields.get("Location"):
                url = urllib.parse.urljoin(url, fields["Location"])
                headers = None
                continue
            if robots and status in (204, 404, 410):
                return status, fields, b""
            if status != 200:
                if not robots and status != 429:
                    raise ResourceFailure(
                        f"HTTP {status} {parts.path}", "fetch", status)
                raise AdapterError(
                    f"HTTP {status} {parts.path}", "fetch", status)
            return status, fields, body
        raise ValueError("Excessive redirects")

    def robots(self, origin):
        _, fields, body = self.get(origin + "/robots.txt", robots=True)
        delay = self.limit.robots_delay
        text = body.decode("utf-8-sig")
        self.client.check_robots((text, fields))
        self.rules[origin] = self.client.rules
        self.limit.robots_delay = max(delay, self.client.rules.delay)


def fetch_public(url, *, inventory=False, headers=None):
    return _session.get().get(url, inventory, headers)


def document_root(text, complete=True):
    if complete and not re.search(
            r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I):
        raise AdapterError("Incomplete public HTML", "parse")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
            r"just a moment|access denied|attention required|"
            r"checking your browser|verify you are human",
            title,
    ):
        raise Blocked("Publisher access challenge")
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


def record_identity(url, reference=None):
    """Keep URL hashes and literal recruitment references."""
    # The official overview is the same award when its edition rules disappear.
    url = AWARD_IDENTITIES.get(url, url)
    identity = url + ("|" + reference if reference else "")
    return hashlib.sha256(
        (SOURCE_ID + "|" + identity).encode()).hexdigest()[:24]


def public_url(value):
    parsed = urllib.parse.urlsplit(value)
    clean = urllib.parse.urlunsplit(parsed._replace(fragment=""))
    if ("https://" + parsed.netloc not in ROBOTS_ORIGINS or
            parsed.scheme != "https" or parsed.username or parsed.password or
            parsed.port or re.search(r"[\x00-\x20\\]", value) or
            any(part in parsed.path.lower().split("/")
                for part in ("admin", "login", "logout", "api"))):
        raise AdapterError("Unreviewed public source origin or route",
                           "access")
    return clean


def absolute_link(base, href):
    """Normalize public links without interpreting forms or fetching assets."""
    url = urllib.parse.urljoin(base, href)
    parts = urllib.parse.urlsplit(url)
    host = "www.frse.org.pl" if parts.netloc == "frse.org.pl" else parts.netloc
    scheme = "https" if "https://" + host in ROBOTS_ORIGINS else parts.scheme
    path = urllib.parse.quote(urllib.parse.unquote(parts.path), safe="/:@-._~")
    path = re.sub(r"/{2,}", "/", path).rstrip("/") or "/"
    query = urllib.parse.quote(parts.query, safe="!$&'()*+,;=:/?@%")
    if query.startswith("anchor=") and "&" not in query:
        query = ""
    return urllib.parse.urlunsplit(
        parts._replace(path=path, netloc=host, scheme=scheme, query=query))


def content_blocks(root):
    """Keep paragraph and list boundaries for all conditions."""
    result = []

    def visit(node):
        if node.tag in ("script", "style", "nav", "form", "footer"):
            return
        if node.tag in ("p", "li", "h1", "h2", "h3", "h4", "td"):
            text = node.text()
            if text:
                result.append(text)
            return
        for child in node.children:
            if isinstance(child, Node):
                visit(child)

    visit(root)
    return result or ([root.text()] if root.text() else [])


def discovered_link(base, href):
    """Resolve a link for scope selection without assuming it is required."""
    try:
        return absolute_link(base, href)
    except ValueError:
        return None


def selected_target(href, link, gaps, label):
    """Validate only selected targets, without logging their queries."""
    if link and urllib.parse.urlsplit(link).path.lower().endswith(".pdf"):
        return None
    try:
        if not link or re.search(r"[\x00-\x1f\\]|%(?![0-9a-fA-F]{2})", href):
            raise ValueError("Malformed link")
        raw = urllib.parse.urlsplit(href)
        urllib.parse.unquote(raw.path, errors="strict")
        if re.search(r"%2f|%5c|%00|%2e", raw.path, re.I):
            raise ValueError("Ambiguous path")
        return public_url(link)
    except (ValueError, AdapterError):
        gaps.append(label + ": rejected detail route")
        return None


def is_navigation(node):
    """Exclude site navigation while retaining article and card headlines."""
    return (node.tag in ("nav", "footer", "aside")
            or node.attrs.get("role") in ("navigation", "banner")
            or re.search(r"\b(?:menu|nav|navigation|footer|breadcrumb)\b",
                         node.attrs.get("class", ""), re.I))


def content_anchors(root):
    """Keep discovery within substantive content, including nested cards."""
    if is_navigation(root):
        return
    if root.tag == "a":
        yield root
    for child in root.children:
        if isinstance(child, Node):
            yield from content_anchors(child)


def link_pairs(root, url):
    for node in content_anchors(root):
        href = node.attrs.get("href") or ""
        if not href:
            continue
        link = discovered_link(url, href)
        if link and urllib.parse.urlsplit(link).scheme in ("http", "https"):
            yield href, link


def material_links(root, url):
    return sorted({link for _, link in link_pairs(root, url)})


def read_html(url, *, inventory=False):
    _, headers, body = fetch_public(url, inventory=inventory)
    path = urllib.parse.urlsplit(url).path
    if "html" not in headers.get("Content-Type", "").lower():
        raise ResourceFailure("Expected public HTML: " + path, "parse")
    try:
        return document_root(body.decode("utf-8", "strict"))
    except UnicodeDecodeError:
        raise ResourceFailure(
            "Invalid HTML encoding: " + path, "parse") from None
    except AdapterError as error:
        if error.stage != "parse":
            raise
        raise ResourceFailure(
            "Invalid public HTML: " + path, "parse") from error


LISTINGS = {
    "finansowanie-projektow": "grants",
    "wydarzenia-i-szkolenia": "training",
    "konkursy": "competitions",
}
# These are identity aliases, never a store of programme facts.
ALIASES = {
    SOURCE_URL + "finansowanie-projektow/zmiana-ktora-pomagasz-tworzyc":
        SOURCE_URL + "finansowanie-projektow/zmiana-ktora-ty-tworzysz",
}
# Historical discrepancies are unresolved warnings, not replacement facts.
_GOVERNING_CONFLICTS = {
    "zagraniczne-wyjazdy-doskonalenia-kadry":
        "Course-duration limits differ from the previously reviewed "
        "programme guide.",
    "erasmus-mundus-design-measures":
        "The overview grant amount differs from the previously reviewed "
        "programme guide.",
    "dzialania-jean-monnet-debata-nt-polityk":
        "Network geography and consortium eligibility differ from the "
        "previously reviewed guide.",
    "erasmus-mundus-joint-masters":
        "The overview omits governing mobility/residence-country eligibility "
        "conditions.",
}
_FACT_PATTERNS = {
    "eligibility":
        r"dla kogo|wiek|pełnolet|wymag|uprawni|wyklucz|nie mog|nie może|"
        r"skierowan|beneficjent|sympatyk|"
        r"co najmniej|minimum|muszą|musi|uczestni|nauczyciel|student|uczni",
    "funding":
        r"dofinans|stypend|nagrod|honorarium|\beuro\b|\bEUR\b|\bPLN\b|"
        r"\bzł\b|koszt|bezpłat",
    "application":
        r"prześlij|przesłać|zgłosz|zgłasz|wniosk|formularz|aplik|"
        r"rejestr|zapis|termin|\bCV\b|list motyw",
    "requirements":
        r"język|polsku|znaków|słowach|limitu|format|maksymaln|autorski|"
        r"oryginaln|niepublikowan|nienagradz|"
        r"jedną pracę|skan|zdjęcie|kategorii",
    "duration":
        r"(?<![\w@])\d{1,3}(?:[–-]\d{1,3})?\s+(?:dni|dzień|godzin\w*|"
        r"miesi\w*|tygodni\w*|lat|sekund\w*|minut\w*)\b",
}
_CALL_WORDS = re.compile(r"konkurs|nab[oó]r|discovereu", re.I)
_MONTHS = {
    "stycznia": 1,
    "lutego": 2,
    "marca": 3,
    "kwietnia": 4,
    "maja": 5,
    "czerwca": 6,
    "lipca": 7,
    "sierpnia": 8,
    "września": 9,
    "października": 10,
    "listopada": 11,
    "grudnia": 12,
}
_DATE = re.compile(
    r"(?<!\d)(?:(?P<day>\d{1,2})\s+(?P<month>" + "|".join(_MONTHS) +
    r")\s+(?P<year>20\d{2})|(?P<d>\d{1,2})[./](?P<m>\d{1,2})"
    r"[./](?P<y>20\d{2}))(?!\d)",
    re.I,
)
_CLOSING = re.compile(
    r"(?:zgłosze\w*|wniosk\w*|aplikac\w*|zapis\w*|rejestrac\w*|"
    r"nab[oó]r|nadsyłani\w*|przesyłani\w*)[^.!?;]{0,100}?"
    r"(?:\bdo\b|upływa|kończy się|mija)|"
    r"(?:prześlij|przesłać|nadsyłać)[^.!?;]{0,100}?\bdo\b|"
    r"(?:prace będą przyjmowane|zdjęcie należy dodać)[^.!?;]{0,100}?\bdo\b|"
    r"uczestnicy zgłaszają swój udział.{0,150}?\bw terminie od.{0,60}?\bdo\b|"
    r"konkurs trwa(?:[^.!?;]|\br\.){0,80}?\bdo\b",
    re.I,
)


def closing_dates(blocks, *, adjacent=False):
    """Use only explicit application closings with a complete source year."""
    dates = []
    for index, block in enumerate(blocks):
        for closing in _CLOSING.finditer(block):
            tail = block[closing.end():]
            # Only a date at the start of the next block can complete a
            # dangling closing phrase. Never borrow a later year.
            if (adjacent and not tail.strip() and index + 1 < len(blocks)
                    and _DATE.match(blocks[index + 1])):
                tail = " " + blocks[index + 1]
            match = re.match(r"\s*(?:(?:dnia|w dniu)\s+)?", tail)
            date = _DATE.match(tail, match.end())
            if date is None:
                continue
            # Cancellation instructions may precede the matched keyword.
            prefix = re.split(r"(?<!r)[.!?;]\s*", block[:closing.start()])[-1]
            suffix = re.split(r"(?<!\br)[.!?;]", tail[date.end():], 1)[0]
            context = prefix + closing.group() + suffix
            if re.search(
                    r"rezygnac|odwołan|wycofani|czas trwania.*projekt|"
                    r"okres realizacji|okres trwałości|planowan|przewidywan|"
                    r"orientacyjn|wstępny termin", context, re.I):
                continue
            try:
                if date["day"]:
                    value = datetime(
                        int(date["year"]),
                        _MONTHS[date["month"].lower()],
                        int(date["day"]),
                    )
                else:
                    value = datetime(int(date["y"]), int(date["m"]),
                                     int(date["d"]))
            except ValueError:
                continue
            evidence = closing.group() + tail[:date.end()]
            closing_date = value.date().isoformat()
            clock = re.match(
                r"\s*(?:r\.?\s*)?\(?\s*(?:o\s+)?(?:godz\.?\s*)?"
                r"([01]?\d|2[0-3]):([0-5]\d)(?![\d:])",
                tail[date.end():], re.I)
            if clock and not re.match(
                    r"\s*[-–]", tail[date.end() + clock.end():]):
                value = value.replace(hour=int(clock[1]), minute=int(clock[2]),
                                      tzinfo=ZoneInfo("Europe/Warsaw"))
                closing_date = value.isoformat(timespec="seconds")
                evidence += clock.group()
            dates.append({
                "date": closing_date,
                "evidence": evidence
            })
    return [
        dict(pair) for pair in dict.fromkeys(tuple(d.items()) for d in dates)
    ]


def page_numbers(root):
    values = {1}
    for node in root.walk():
        for key in ("data-page", "data-pagescount"):
            value = node.attrs.get(key)
            if value is not None:
                if not re.fullmatch(r"[1-9]\d*", value):
                    raise AdapterError(
                        "Invalid directory pagination")
                values.update(range(1, int(value) + 1))
    return values


def listing_url(slug, page):
    if page == 1:
        return SOURCE_URL + slug
    prefix = "s_" if slug == "wydarzenia-i-szkolenia" else ""
    params = {prefix + "filter_for_who": "0"}
    if prefix:
        params[prefix + "filter_terms"] = "0"
    params.update({
        prefix + "filter_string": "",
        prefix + "filter_send": "filtruj",
        "active_page": str(page),
    })
    return SOURCE_URL + slug + "?" + urllib.parse.urlencode(params)


def calendar_configuration(root):
    """Read the public widget's unfiltered defaults, without executing JS."""
    declarations = []
    for node in nodes(root, "script"):
        script = "".join(
            item for item in node.children if isinstance(item, str))
        declarations.extend(
            re.findall(r"new\s+PioroMyCalendar2\(([^;]+)\);", script))
    expression = one(declarations, "public calendar initialization")
    try:
        values = ast.literal_eval("[" + expression + "]")
    except (ValueError, SyntaxError):
        raise AdapterError("Unsupported calendar initialization",
                           "parse") from None
    if (not isinstance(values, list) or len(values) != 11 or
            values[0] != "/wydarzenia-i-szkolenia" or
            not isinstance(values[2], str) or
            not re.fullmatch(r"[A-Za-z0-9_-]+", values[2]) or
            values[3:7] != ["", "", "", ""] or values[7] != 1 or
            values[9:] != [0, 1] or not isinstance(values[8], list) or
            not values[8] or any(not isinstance(value, str) or
                                 not re.fullmatch(r"[a-z][a-z0-9_]*", value)
                                 for value in values[8]) or
            len(set(values[8])) != len(values[8])):
        raise AdapterError("Public calendar scope changed", "parse")
    key, classes = values[2], values[8]
    fields = []
    for name in classes:
        inputs = nodes(root, class_name=name)
        if not inputs:
            continue
        node = one(inputs, "calendar filter " + name)
        if node.duplicate_attrs:
            raise AdapterError("Ambiguous calendar filter", "parse")
        if node.tag == "select":
            options = nodes(node, "option")
            selected = [
                option for option in options if "selected" in option.attrs
            ]
            if not options or len(selected) > 1 or "multiple" in node.attrs:
                raise AdapterError("Unsupported calendar selection", "parse")
            option = (selected or options[:1])[0]
            if "value" not in option.attrs or option.duplicate_attrs:
                raise AdapterError("Missing calendar filter value", "parse")
            value = option.attrs["value"]
        elif node.tag in ("input", "button"):
            if node.attrs.get("type") in ("password", "file", "checkbox",
                                          "radio"):
                raise AdapterError("Unsupported public calendar filter",
                                   "parse")
            value = node.attrs.get("value", "")
        else:
            raise AdapterError("Unsupported public calendar input", "parse")
        fields.append(("s_" + name, value))
    if not fields:
        raise AdapterError("Public calendar filters are missing", "parse")
    fields.extend((name, "") for name in ("year", "month", "week", "day"))
    endpoint = SOURCE_URL + "pioro/mycalendar2/get-calendar-content/" + key
    return key, endpoint, fields


def calendar_session(headers):
    """Retain only anonymous cookies issued by the public FRSE entry page."""
    values = {}
    for header in headers.get_all("Set-Cookie", []):
        cookies = SimpleCookie()
        try:
            cookies.load(header)
        except Exception:
            raise AdapterError("Invalid anonymous calendar session",
                               "fetch") from None
        for name, cookie in cookies.items():
            if name not in {"PHPSESSID", "front_front2_lang", "frse_session"}:
                continue
            if (name in values or cookie["path"] != "/" or
                    cookie["domain"] not in ("", "www.frse.org.pl",
                                             ".frse.org.pl", "frse.org.pl") or
                    not cookie.value or re.search(r"[\r\n;]", cookie.value)):
                raise AdapterError("Unsafe anonymous calendar cookie",
                                   "access")
            if cookie["expires"]:
                try:
                    expires = parsedate_to_datetime(
                        cookie["expires"]).timestamp()
                except (ValueError, TypeError, OverflowError):
                    raise AdapterError("Invalid calendar cookie expiry",
                                       "fetch") from None
                if expires <= time.time():
                    raise AdapterError("Anonymous calendar session expired",
                                       "fetch")
            values[name] = cookie.coded_value
    if not {"PHPSESSID", "frse_session"} <= set(values):
        raise AdapterError("Public calendar session was not established",
                           "fetch")
    return "; ".join(name + "=" + values[name] for name in sorted(values))


def calendar_links(root, gaps, label):
    """Extract every event card's canonical public detail identity."""
    links = set()
    for index, article in enumerate(nodes(root, "article"), 1):
        candidates = set()
        for node in content_anchors(article):
            href = node.attrs.get("href")
            if not href:
                continue
            link = discovered_link(SOURCE_URL, href)
            if not link:
                continue
            parsed = urllib.parse.urlsplit(link)
            if parsed.netloc == "www.frse.org.pl" and parsed.path.startswith(
                    "/wydarzenia-i-szkolenia/"):
                target = selected_target(href, link, gaps, label)
                if target:
                    candidates.add(target)
        if len(candidates) != 1:
            gaps.append(f"{label} card {index}: missing or ambiguous detail")
        links.update(candidates)
    if not links:
        gaps.append(label + ": empty calendar inventory")
    return links


def calendar_page(value, number, gaps):
    """Bind active page, full advertised frontier and exact filter context."""
    if (not isinstance(value, dict) or
            not {"params", "ajax_box", "ajax_box_pagination", "views"
                } <= set(value) or not isinstance(value["params"], dict) or
            set(value["params"]) != {"year", "month", "week", "day"} or
            any(item is not None and
                (not isinstance(item, str) or not re.fullmatch(r"\d*", item))
                for item in value["params"].values()) or
            not isinstance(value["ajax_box"], str) or
            not isinstance(value["ajax_box_pagination"], str)):
        raise AdapterError("Invalid public calendar response", "parse")
    root = document_root(value["ajax_box"], complete=False)
    listing = one(nodes(root, class_name="events_list"), "calendar page list")
    links = calendar_links(listing, gaps, f"Calendar page {number}")
    pager = document_root(value["ajax_box_pagination"], complete=False)
    controls = nodes(pager, class_name="js_ajax_box_page_link")
    pages, active = [], []
    for node in controls:
        text = node.attrs.get("data-page", "")
        if (not re.fullmatch(r"[1-9]\d*", text) or node.text() != text or
                node.duplicate_attrs):
            raise AdapterError("Invalid public calendar page identity",
                               "parse")
        page = int(text)
        pages.append(page)
        if "active" in node.attrs.get("class", "").split():
            active.append(page)
    if (active != [number] or sorted(pages) != list(range(1, len(pages) + 1))):
        raise AdapterError("Incomplete or mismatched calendar pager", "parse")
    return links, set(pages), value["params"]


def read_calendar(gaps):
    """Reconcile one explicit filter universe plus the static programmes."""
    entry = SOURCE_URL + "wydarzenia-i-szkolenia"
    response = inventory_page(gaps, fetch_public, entry)
    if response is None:
        return None, set()
    _, headers, body = response
    if "html" not in headers.get("Content-Type", "").lower():
        raise AdapterError("Expected public calendar HTML", "parse")
    try:
        root = document_root(body.decode("utf-8", "strict"))
    except UnicodeDecodeError:
        raise AdapterError("Invalid calendar encoding", "parse") from None
    key, endpoint, fields = calendar_configuration(root)
    main = one(nodes(root, "main"), "calendar directory main")
    dynamic = one(
        nodes(main, class_name="pioromycalendar2_js_ajax_box_" + key),
        "dynamic calendar entry",
    )
    dynamic_nodes = set(dynamic.walk())
    static = [node for node in nodes(main, class_name="events_list")
              if node not in dynamic_nodes]
    if len(static) != 1:
        gaps.append("Missing or ambiguous static event programmes")
    links = set()
    for listing in static:
        links.update(calendar_links(listing, gaps, "Static calendar"))
    try:
        cookie = calendar_session(headers)
    except AdapterError as error:
        if error.stage != "fetch":
            raise
        gaps.append(str(error))
        return root, links
    request_headers = {
        "Accept": "*/*",
        "X-Requested-With": "XMLHttpRequest",
        "Cookie": cookie,
    }
    expected_pages = expected_params = None
    pending, attempted, visited, signatures = {1}, set(), set(), set()
    while pending:
        number = min(pending)
        pending.remove(number)
        query = fields + [("active_page", str(number)), ("by", "month")]
        url = endpoint + "?" + "&".join(
            name + "=" + urllib.parse.quote(value, safe="~()*!.'")
            for name, value in query)
        response = inventory_page(
            gaps, fetch_public, url, page=number, headers=request_headers)
        attempted.add(number)
        if response is None:
            continue
        _, _, payload = response
        try:
            value = json.loads(payload)
        except ValueError:
            gaps.append(f"Invalid calendar JSON on page {number}")
            continue
        try:
            fresh, advertised, params = calendar_page(value, number, gaps)
        except AdapterError as error:
            if error.stage != "parse":
                raise
            gaps.append(f"Calendar page {number}: {error}")
            continue
        visited.add(number)
        if expected_pages is None:
            expected_pages, expected_params = advertised, params
        elif advertised != expected_pages or params != expected_params:
            gaps.append(f"Changed calendar inventory on page {number}")
        signature = tuple(sorted(fresh))
        if signature in signatures:
            gaps.append(f"Repeated calendar page {number}")
        signatures.add(signature)
        links.update(fresh)
        pending.update(advertised - attempted)
    if expected_pages is not None and visited != expected_pages:
        gaps.append("Incomplete public calendar inventory")
    print(
        f"wydarzenia-i-szkolenia: read {len(signatures)} canonical pages "
        f"and reconciled {len(links)} event/programme URLs",
        file=sys.stderr,
    )
    return root, links


# Preserve the original hash for an award previously published under its rules.
AWARD_IDENTITIES = {
    "https://eduinspiracje.org.pl/eduinspirator/o-konkursie":
        "https://eduinspiracje.org.pl/eduinspirator/regulamin",
}
_EDU_SELF_APPLICATION = re.compile(
    r"zgłosić swoją kandydaturę|samodzielnie zgłosić|"
    r"zgłosić się przez formularz", re.I)
_NOMINATION_ONLY = re.compile(
    r"nie ma możliwości samodzielnego zgłoszenia|"
    r"nie wymaga samodzielnego zgłoszenia|"
    r"nie muszą ubiegać się o nagrodę|"
    r"do udziału w konkursie są zapraszane osoby wytypowane|"
    r"pierwszym etapem jest przyznanie przez nas nominacji", re.I)


def unambiguous_award(text):
    """Accept exactly one application route for a missing rules page."""
    return bool(_NOMINATION_ONLY.search(text)) != bool(
        _EDU_SELF_APPLICATION.search(text))


def verified_award_overview(rules, pages, candidates, catalogues, parents):
    """Check the alternative and its dependencies."""
    if not is_rules_page(rules) or rules.endswith("/obwieszczenie-o-konkursie"):
        return None
    cards = [links for _, links, _ in catalogues if rules in links]
    if len(cards) != 1:
        return None
    origin = urllib.parse.urlsplit(rules).netloc
    alternatives = {
        link for link in cards[0] if link in pages and link != rules
        and not is_rules_page(link)
        and urllib.parse.urlsplit(link).netloc == origin
    }
    if len(alternatives) != 1:
        return None
    overview = alternatives.pop()
    text = detail_content(pages[overview], overview).text()
    if not unambiguous_award(text):
        return None
    catalog_parents = {parent for parent in parents if parent in pages and
                       urllib.parse.urlsplit(parent)._replace(
                           query="").geturl()
                       == SOURCE_URL + "konkursy"}
    if not catalog_parents or parents - catalog_parents - {overview}:
        return None
    referenced = any(urllib.parse.urldefrag(link).url == rules
                   for other in candidates
                   if other in pages and other != overview
                   for link in material_links(one(nodes(pages[other], "main"),
                                                  "detail main"), other))
    return None if referenced else overview


def is_rules_page(url):
    return bool(re.search(r"regulamin|lista-plikow|obwieszczenie-o-konkursie",
                          urllib.parse.urlsplit(url).path, re.I))


def known_news_candidates(records):
    return {
        record["url"]: record["categories"][0]
        for record in records
        if record["url"].startswith(SOURCE_URL + "aktualnosci/")
        and not record.get("application_closed")
    }


def results_only_news(title, content):
    """Separate explicit completed results from a current public invitation."""
    if not re.search(r"za nami|poznaj laureat|poznaj zwycięzc|wyniki konkursu|"
                     r"konkurs.*rozstrzygnię", title, re.I):
        return False
    text = content.text()
    # A mixed results/new-call article remains eligible for normal extraction.
    if re.search(r"trwa nab[oó]r|przyjmujemy zgłoszenia|zapraszamy do udziału|"
                 r"nab[oó]r rozpocznie się|na zgłoszenia czekamy|"
                 r"zgłoszenia[^.!?]*do|"
                 r"zgłoś|weź udział", text, re.I):
        dates = application_dates(content)
        today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
        if not dates or any(item["date"][:10] >= today for item in dates):
            return False
    return True


_NEWS_CALL = re.compile(
    r"konkurs|nab[oó]r|rejestr|zgłosz|wniosk|zapisy|stypendi|grant|"
    r"zaprasza|zapraszamy|aplikuj|discovereu|rekrutacj|zgłoś|"
    r"weź udział|zapisz się", re.I)
def inventory_page(gaps, fetch, url, *, page=None, **kwargs):
    """Record a required page failure and continue independent routes."""
    try:
        return fetch_inventory_page(fetch, url, **kwargs)
    except ResourceFailure as error:
        reason = f"Page {page}: {error}" if page is not None else str(error)
        print("Unresolved inventory:", reason, file=sys.stderr)
        gaps.append(reason)
        return None


def news_link(href):
    """Resolve public FRSE card targets without merging distinct queries."""
    if not href or re.search(r"[\x00-\x20\\]|%(?![\da-fA-F]{2})", href):
        return None
    try:
        parts = urllib.parse.urlsplit(urllib.parse.urljoin(
            SOURCE_URL + "aktualnosci", href))
    except ValueError:
        return None
    if (parts.scheme not in ("http", "https")
            or parts.netloc not in ("frse.org.pl", "www.frse.org.pl")
            or parts.path.rstrip("/") in ("", "/aktualnosci")
            or re.search(r"%2f|%5c|%00|%2e|//", parts.path, re.I)
            or (parts.query and not parts.path.startswith("/aktualnosci/"))):
        return None
    try:
        # Reject malformed UTF-8 before the common path normalizer runs.
        urllib.parse.unquote(parts.path, errors="strict")
        return public_url(absolute_link(SOURCE_URL + "aktualnosci", href))
    except (AdapterError, UnicodeError):
        return None


def news_candidates(read, gaps):
    """Scan all public news cards and select potential application notices."""
    seen, signatures = set(), set()
    duplicates = 0
    first = inventory_page(gaps, read, listing_url("aktualnosci", 1))
    if first is None:
        return
    try:
        advertised = page_numbers(first)
    except AdapterError:
        gaps.append("Invalid news pagination on page 1")
        advertised = {1}
    scanned = 0
    pending = set(advertised)
    while pending:
        number = min(pending)
        pending.remove(number)
        source = listing_url("aktualnosci", number)
        root = first if number == 1 else inventory_page(
            gaps, read, source, page=number)
        if root is None:
            continue
        scanned += 1
        active = [node.attrs["data-page"] for node in root.walk()
                  if "data-page" in node.attrs
                  and "active" in node.attrs.get("class", "").split()]
        try:
            pages = page_numbers(root)
        except AdapterError:
            gaps.append(f"Invalid news pagination on page {number}")
            pages = set()
        if active != [str(number)] or pages != advertised:
            gaps.append(f"Changed news pagination on page {number}")
        pending.update(pages - advertised)
        advertised.update(pages)
        cards = nodes(root, "article", "news_box")
        if not cards:
            gaps.append(f"Missing news cards on page {number}")
            continue
        wrappers = {}
        for node in nodes(root, "a"):
            for card in nodes(node, "article", "news_box"):
                wrappers.setdefault(card, []).append(node)
        page_links = set()
        for index, card in enumerate(cards, 1):
            label = f"News page {number} card {index}"
            anchors = wrappers.get(card) or nodes(card, "a")
            links = {news_link(node.attrs.get("href")) for node in anchors}
            if not anchors or any(not node.attrs.get("href") for node in anchors):
                gaps.append(label + ": missing URL")
            elif None in links:
                gaps.append(label + ": invalid or unverified route")
            elif len(links) != 1:
                gaps.append(label + ": ambiguous URLs")
            titles = [node.text() for node in nodes(card, "h3") if node.text()]
            for link in sorted(links - {None}):
                if link in seen:
                    duplicates += 1
                seen.add(link)
                page_links.add(link)
                # Check every headline, including later versions of a card.
                title = next((title for title in titles
                              if _NEWS_CALL.search(title)), "")
                if title or not titles or not link.startswith(
                        SOURCE_URL + "aktualnosci/"):
                    yield link, title, source
        signature = frozenset(page_links)
        if signature and signature in signatures:
            gaps.append(f"Repeated news page {number}")
        signatures.add(signature)
    print("News pages", scanned, "of", len(advertised),
          "unique URLs", len(seen), "duplicate cards", duplicates)


def news_category(title, text):
    """Classify the opportunity described by the announcement."""
    if re.search(r"stypendi", title, re.I):
        return "scholarships"
    if re.search(r"rekrutacj|praca|stanowisko", title, re.I) and re.search(
            r"zatrudni|stanowisk|wynagrodzeni|oferta pracy", text, re.I):
        return "jobs"
    if re.search(r"wolontari", title, re.I):
        return "volunteering"
    if re.search(r"webinari|warsztat|szkoleni", title, re.I):
        return "training"
    if re.search(r"konkurs", title, re.I):
        return "competitions"
    if re.search(r"grant|wniosk|dofinansowan|nab[oó]r", title, re.I):
        return "grants"
    if re.search(r"kurs", title, re.I):
        return "training"
    return "other"


_RENEWAL = re.compile(
    r"trwa\s+nab[oó]r\s+20\d{2}\b|"
    r"(?:trwa|otwarto|rozpoczął się)\s+(?:nowy|kolejny)\s+nabór"
    r"|(?:nowy|kolejny|wznowiony)\s+nabór"
    r"|(?:nabór|rejestracja)\s+(?:został[ay]?\s+)?wznowion[ay]"
    r"|wznowiono rejestrację|ponownie (?:otwarto|uruchomiono) "
    r"(?:zapisy|rejestrację)|(?:nowa|kolejna) rejestracja", re.I)


def current_round(text):
    """Separate an explicit new invitation from earlier application dates."""
    renewals = list(_RENEWAL.finditer(text))
    return text[renewals[-1].start():] if renewals else text


def application_dates(content, fields=None):
    """Keep paragraph boundaries after the last explicit renewal."""
    blocks = content_blocks(content)
    for index in range(len(blocks) - 1, -1, -1):
        if _RENEWAL.search(blocks[index]):
            return closing_dates(
                [current_round(blocks[index]), *blocks[index + 1:]],
                adjacent=True)
    if fields is None:
        fields = programme_fields(content)
    dates = closing_dates(blocks, adjacent=True)
    for field in fields:
        for item in closing_dates([field["label"] + " " + field["text"]]):
            if item not in dates:
                dates.append(item)
    return dates


def invitation(text):
    """Recognize an invitation in the current round, including undated calls."""
    return bool(re.search(
        r"trwa (?:nowy |kolejny )?nab[oó]r|otwart[yae] nab[oó]r|"
        r"przyjmujemy zgłoszenia|zapraszamy do udziału|zgłoś|weź udział|"
        r"zapisz się|zarejestruj|składać wnioski|aplikuj|"
        r"rejestracja (?:trwa|otwarta)|"
        r"czekamy na (?:wnioski|zgłoszenia)|nab[oó]r .{0,30}otwarty",
        current_round(text), re.I))


def edition_year(title, text):
    years = re.findall(
        r"(?:nabór|konkurs|edycja|rejestracja|zapisy)\s+(20\d{2})",
        title + " " + text, re.I)
    return max(years, default="")


def current_invitation(title, text):
    """Allow undated invitations unless they describe an elapsed edition."""
    text = current_round(text)
    year = edition_year(title, text)
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
    return invitation(text) and (
        not year or year >= today[:4] or bool(_RENEWAL.search(text)))


def live_announcement(content, title):
    """Require a current application window or a dated invitation."""
    text = current_round(content.text())
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
    if application_closed("", text):
        return False
    dates = application_dates(content)
    if dates:
        return any(item["date"][:10] >= today for item in dates)
    if not (invitation(text) or re.search(r"rejestracja", text, re.I)):
        return False
    context = re.sub(r"Data publikacji:\s*\d+\.\d+\.\d{4}\s*r\.?", "", text)
    dates = []
    for date in _DATE.finditer(context):
        year = date["year"] or date["y"]
        month = (_MONTHS[date["month"].lower()] if date["month"]
                 else int(date["m"]))
        day = int(date["day"] or date["d"])
        dates.append(f"{year}-{month:02d}-{day:02d}")
    if dates:
        return max(dates) >= today
    year = edition_year(title, context)
    return bool(year > today[:4] or
                year == today[:4] and _RENEWAL.search(text))


def programme_content(root, url):
    """Read programme hubs without treating navigation as edition evidence."""
    def copy_content(node):
        result = Node(node.tag, node.attrs.items())
        for child in node.children:
            if isinstance(child, str):
                result.children.append(child)
            elif (child.tag not in ("script", "style", "form")
                  and not is_navigation(child)):
                result.children.append(copy_content(child))
        return result

    path = urllib.parse.urlsplit(url).path[:120]
    main = one(nodes(root, "main"), "programme main: " + path)
    content = copy_content(main)
    if not content.text():
        raise AdapterError("Empty programme main: " + path)
    return content


def has_successor(url, year, today, pages, catalogues, supporting):
    """Follow a catalogue card or its programme page to newer rules."""
    prefix = url.rsplit("-", 1)[0] + "-"
    origin = urllib.parse.urlsplit(url).netloc
    for _, links, _ in catalogues:
        for link in links:
            programme = urllib.parse.urldefrag(link).url
            if (programme not in pages
                    or urllib.parse.urlsplit(programme).netloc != origin):
                continue
            for target in {programme} | supporting.get(programme, set()):
                if not target.startswith(prefix) or target not in pages:
                    continue
                edition = target[len(prefix):]
                if not re.fullmatch(r"20\d{2}", edition) or edition <= year:
                    continue
                if target != programme:
                    content = programme_content(pages[programme], programme)
                    editions = {urllib.parse.urldefrag(item).url
                                for item in material_links(content, programme)}
                    editions = {item for item in editions
                                if re.fullmatch(re.escape(prefix) + r"20\d{2}", item)
                                and item[-4:] >= min(today[:4], edition)}
                    if editions != {target}:
                        continue
                if edition < today[:4]:
                    # A published application window can span New Year.
                    text = detail_content(pages[target], target).text()
                    if (application_closed("", text) or not any(
                            item["date"][:10] >= today
                            for item in closing_dates([current_round(text)]))):
                        continue
                if any(rule in pages and rule.startswith(target + "/")
                       and "regulamin" in urllib.parse.urlsplit(rule).path
                       for rule in supporting.get(target, ())):
                    return True
    return False


def news_heading(content, url):
    """Use the article heading for both archive checks and publication."""
    titles = nodes(content, "h2")
    if not titles or not titles[0].text():
        path = urllib.parse.urlsplit(url).path[:120]
        raise AdapterError("Missing news heading: " + path)
    return titles[0].text()


def historical_rules(url, parents, pages, previous, catalogues, supporting):
    """Require an archived article reference for every missing edition."""
    edition = re.search(r"/konkurs-(20\d{2})$", urllib.parse.urlsplit(url).path)
    if not edition or not parents or url in previous:
        return False
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
    year = edition[1]
    for parent in parents:
        if not parent.startswith(SOURCE_URL + "aktualnosci/"):
            return False
        content = detail_content(pages[parent], parent)
        headline = news_heading(content, parent)
        text = content.text()
        years = set(re.findall(r"\b20\d{2}\b", headline + " " + text))
        if (years - {year} or _RENEWAL.search(text)
                or live_announcement(content, headline)):
            print("Ambiguous edition:", urllib.parse.urlsplit(parent).path,
                  "years", sorted(years), file=sys.stderr)
            return False
        # Publication identifies the archive context, never a closing date.
        publications = set(re.findall(
            r"Data publikacji:\s*\d{1,2}\.\d{1,2}\.(20\d{2})\b",
            one(nodes(pages[parent], "main"), "news main").text(), re.I))
        linked = any(urllib.parse.urldefrag(link).url == url
                     for link in material_links(content, parent))
        if not linked or publications - {year}:
            print("Unverified article:", urllib.parse.urlsplit(parent).path,
                  "article link", linked, "publication years",
                  sorted(publications), file=sys.stderr)
            return False
        dates = closing_dates([text, headline])
        if any(item["date"][:10] >= today or not item["date"].startswith(year)
               for item in dates):
            return False
        headline_date = re.search(
            r"\bdo\s+(\d{1,2})\s+(" + "|".join(_MONTHS) + r")\b",
            headline, re.I)
        if headline_date:
            month = _MONTHS[headline_date[2].lower()]
            day = int(headline_date[1])
            if any(item["date"][5:10] != f"{month:02d}-{day:02d}"
                   for item in dates):
                return False
        if (dates and re.search(rf"\b{year}\b", headline)
                and (headline_date or closing_dates([headline])
                     or any("konkurs" in item["evidence"].lower()
                            for item in dates))):
            continue
        identified = (publications or re.search(
            rf"\b(?:konkurs\w*|edycj\w*)\b[^.!?;]{{0,60}}\b{year}\b",
            headline + " " + text, re.I))
        successor = bool(identified) and has_successor(
            url, year, today, pages, catalogues, supporting)
        print("Archive reference:", urllib.parse.urlsplit(parent).path,
              "edition", year, "identified", bool(identified),
              "successor", successor, file=sys.stderr)
        if not (year < today[:4] and identified and successor):
            return False
    return True


def read_pages(previous, inventory):
    """Read all catalogue pages and discovered call details."""
    known_news = known_news_candidates(previous)
    prior_urls = {public_url(item["url"]) for item in previous}
    pages, eligible, catalogues, supporting, alternatives = inventory
    candidates = {}

    referrers = {}
    contest_cards = set()
    gaps = []

    def discovered(link, category, parent):
        candidates.setdefault(link, category)
        referrers.setdefault(link, set()).add(parent)

    def read(url, *, inventory=False):
        url = public_url(url)
        if url not in pages:
            pages[url] = read_html(url, inventory=inventory)
        return pages[url]


    for slug, category in LISTINGS.items():
        if slug == "wydarzenia-i-szkolenia":
            try:
                root, links = read_calendar(gaps)
            except AdapterError as error:
                if (error.stage != "parse"
                        and not isinstance(error, ResourceFailure)):
                    raise
                gaps.append(f"Calendar directory: {error}")
                continue
            if root is not None:
                pages[SOURCE_URL + slug] = root
            for link in sorted(links):
                candidates.setdefault(link, category)
            continue
        pending, seen, signatures = {1}, set(), set()
        while pending:
            page = min(pending)
            pending.remove(page)
            url = listing_url(slug, page)
            seen.add(page)
            root = inventory_page(gaps, read, url, page=page)
            if root is None:
                continue
            label = f"{slug} page {page}"
            try:
                pending.update(page_numbers(root) - seen)
            except AdapterError:
                gaps.append(label + ": invalid pagination")
            mains = nodes(root, "main")
            if len(mains) != 1:
                gaps.append(label + ": invalid directory layout")
                continue
            main = mains[0]
            if slug == "konkursy":
                cards = nodes(main, class_name="desc_holder")
                if not cards:
                    gaps.append(label + ": missing contest cards")
                    continue
                signature = set()
                for index, card in enumerate(cards, 1):
                    card_label = f"{label} card {index}"
                    titles = {node.text() for node in nodes(card, "h2")}
                    pairs = list(link_pairs(card, url))
                    links = sorted({urllib.parse.urldefrag(link).url
                                    for _, link in pairs})
                    if not links:
                        gaps.append(card_label + ": missing URL")
                    if len(titles) != 1 or not all(titles):
                        gaps.append(card_label + ": missing or ambiguous title")
                    else:
                        title = next(iter(titles))
                        identity = (title, tuple(links))
                        signature.add(identity)
                        if identity not in contest_cards:
                            contest_cards.add(identity)
                            catalogues.append((title, links, card))
                    for href, link in pairs:
                        parsed = urllib.parse.urlsplit(link)
                        if (parsed.netloc in {
                                "www.frse.org.pl",
                                "erasmusplus.org.pl",
                                "eks.org.pl",
                                "etwinning.pl",
                                "selfieplus.frse.org.pl",
                                "eduinspiracje.org.pl",
                        } and not parsed.path.lower().endswith(".pdf") and
                                not re.search(
                                    r"laurea|/aktualnosci/",
                                    parsed.path,
                                )):
                            target = selected_target(href, link, gaps, card_label)
                            if target:
                                discovered(target, category, url)
            else:
                links = set()
                for node in content_anchors(main):
                    href = node.attrs.get("href") or ""
                    if not href and node.text():
                        gaps.append(label + ": missing detail URL")
                    if href.startswith("/" + slug + "/"):
                        target = selected_target(
                            href, discovered_link(url, href), gaps, label)
                        if target:
                            links.add(target)
                if not links:
                    gaps.append(label + ": empty catalogue")
                    continue
                signature = links
                for link in sorted(links):
                    discovered(link, category, url)
            signature = frozenset(signature)
            if signature in signatures:
                gaps.append(label + ": repeated directory page")
            signatures.add(signature)
        print(f"{slug}: read {len(signatures)} of {len(seen)} known pages",
              file=sys.stderr)

    candidates[SOURCE_URL + "praca-w-frse"] = "jobs"
    # News recommendations can include rounds missing from catalogues.
    homepage = inventory_page(gaps, read, SOURCE_URL)
    recommendations = content_anchors(homepage) if homepage is not None else ()
    for node in recommendations:
        href = node.attrs.get("href") or ""
        if href.startswith("/aktualnosci/") and _CALL_WORDS.search(
                node.text()):
            target = selected_target(
                href, discovered_link(SOURCE_URL, href), gaps, "Homepage")
            if target:
                discovered(target, "competitions", SOURCE_URL)

    alternate_news = set()
    for link, title, source in news_candidates(read, gaps):
        if (not link.startswith(SOURCE_URL + "aktualnosci/")
                and link not in candidates):
            alternate_news.add(link)
        category = "competitions" if _CALL_WORDS.search(title) else "training"
        discovered(link, known_news.get(link, category), source)

    for url, category in known_news.items():
        candidates.setdefault(url, category)

    pending = list(candidates)
    retried = set()
    unresolved = {}
    while pending:
        url = pending.pop(0)
        cached = url in pages
        try:
            root = read(url)
        except ResourceFailure as error:
            if error.status in (404, 410):
                for parent in sorted(referrers.get(url, ())):
                    parsed = urllib.parse.urlsplit(parent)
                    print("Required detail linked from " + parsed.scheme +
                          "://" + parsed.netloc + parsed.path, file=sys.stderr)
                if url not in retried:
                    retried.add(url)
                    pending.append(url)
                else:
                    unresolved[url] = error
                continue
            print("Unresolved detail:", error, file=sys.stderr)
            gaps.append(str(error))
            continue
        if url in alternate_news and not nodes(root, class_name="news_details"):
            gaps.append("Unverified news route: "
                        + urllib.parse.urlsplit(url).path)
            continue
        mains = nodes(root, "main")
        if len(mains) != 1:
            gaps.append("Invalid detail layout: "
                        + urllib.parse.urlsplit(url).path)
            continue
        eligible[url] = candidates[url]
        if cached:
            continue
        main = mains[0]
        path = urllib.parse.urlsplit(url).path
        for node in content_anchors(main):
            href = node.attrs.get("href", "")
            if not href:
                if _CALL_WORDS.search(node.text()):
                    gaps.append(path + ": missing detail URL")
                continue
            link = discovered_link(url, href)
            if not link:
                if _CALL_WORDS.search(node.text()):
                    gaps.append(path + ": invalid detail URL")
                continue
            parsed = urllib.parse.urlsplit(link)
            if "https://" + parsed.netloc not in ROBOTS_ORIGINS:
                continue
            if parsed.path.lower().endswith(".pdf"):
                continue
            related = (parsed.netloc == "www.frse.org.pl" and
                       parsed.path.startswith("/aktualnosci/") and
                       _CALL_WORDS.search(node.text()))
            rules = (re.match(
                r"^(?:szczegółowe zasady|regulamin|zasady konkursu|"
                r"zobacz regulamin)",
                node.text(),
                re.I,
            ) or re.search(
                r"/konkurs-\d{4}$|/obwieszczenie-o-konkursie$", parsed.path) or
                     parsed.fragment and _CALL_WORDS.search(node.text()))
            if not (related or rules):
                continue
            clean = selected_target(href, link, gaps, path)
            if not clean:
                continue
            if rules:
                supporting.setdefault(url, set()).add(clean)
            if clean not in candidates:
                pending.append(clean)
            discovered(clean, candidates[url], url)
    inventory_page(gaps, read, "https://erasmusplus.org.pl/dokumenty")

    for rules, error in unresolved.items():
        parents = referrers.get(rules, set())
        try:
            historical = (all(rules in supporting.get(parent, ())
                              for parent in parents)
                          and historical_rules(rules, parents, pages, prior_urls,
                                               catalogues, supporting))
        except AdapterError as layout:
            if layout.stage != "parse":
                raise
            gaps.append(f"{urllib.parse.urlsplit(rules).path}: {layout}"[:220])
            continue
        if historical:
            print("Historical edition:", urllib.parse.urlsplit(rules).path,
                  file=sys.stderr)
            for parent in parents:
                supporting.get(parent, set()).discard(rules)
            continue
        try:
            overview = verified_award_overview(
                rules, pages, candidates, catalogues, parents)
        except AdapterError as layout:
            gaps.append(str(layout))
            continue
        if not overview:
            gaps.append(str(error))
            continue
        alternatives[overview] = rules
        supporting.get(overview, set()).discard(rules)
        print("Verified official award overview for missing rules: " +
              overview,
              file=sys.stderr)
    if gaps:
        raise AdapterError("Unresolved requests: " + ", ".join(gaps), "fetch")


def detail_content(root, url="", *, supporting=False):
    """Exclude navigation, related cards and decorative image captions."""
    path = urllib.parse.urlsplit(url).path[:120]
    for name in ("financing_details", "events_details", "news_details"):
        found = nodes(root, class_name=name)
        if found:
            return one(found, name + ": " + path)
    main = one(nodes(root, "main"), "detail main: " + path)
    result = Node("article")
    for section in nodes(main, "section"):
        if set(section.attrs.get("class", "").split()) & {
                "section_box",
                "text_page",
                "white_content",
                "details_more",
                "standard_text_page",
                "text_desc_box",
                "about",
                "download",
        }:
            result.children.append(section)
    if not result.children:
        if url.startswith(SOURCE_URL + "aktualnosci/"):
            articles = nodes(main, "article")
            if len(articles) == 1:
                if len(nodes(articles[0], "h2")) != 1:
                    raise AdapterError("Missing or ambiguous news heading: " + path)
                return articles[0]
        if re.fullmatch(r"/konkurs-20\d{2}", path) or (
                supporting and urllib.parse.urlsplit(url).netloc
                == "selfieplus.frse.org.pl"):
            content = programme_content(root, url)
            if supporting or nodes(content, "h1"):
                return content
        raise AdapterError("Unrecognized substantive page layout: " + path)
    return result


def factual_extracts(blocks):
    """Select short attributed factual clauses, not an article or rulebook."""
    facts = {key: [] for key in _FACT_PATTERNS}
    for block in blocks:
        if re.match(r"Załącznik nr", block, re.I):
            break
        block = re.sub(r"^Dla kogo\?\s*", "Dla kogo: ", block, flags=re.I)
        for clause in re.split(r";|(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ])", block):
            for label, pattern in _FACT_PATTERNS.items():
                if label == "duration" and not re.search(
                        r"trwa|długo|okres|maks|minimum|dni|godzin|miesi|"
                        r"tygodni|sekund|minut",
                        clause,
                        re.I,
                ):
                    continue
                covered = -1
                for match in re.finditer(pattern, clause, re.I):
                    if match.end() <= covered:
                        continue
                    start = max(0, match.start() - 70)
                    end = min(len(clause), max(match.end(), start + 230))
                    excerpt = clause[start:end]
                    if start:
                        excerpt = "[...] " + excerpt.split(" ", 1)[-1]
                    if end < len(clause):
                        excerpt = excerpt.rsplit(" ", 1)[0] + " [...]"
                    covered = start + len(
                        excerpt.removeprefix("[...] ").removesuffix(" [...]"))
                    if excerpt and excerpt not in facts[label]:
                        facts[label].append(excerpt)
    return {key: values for key, values in facts.items() if values}


def factual_material(content, url):
    blocks = content_blocks(content)
    links = material_links(content, url)
    material = json.dumps(
        {
            "text": content.text(),
            "links": links
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return {
        "facts": factual_extracts(blocks),
        "links": links,
        "material_sha256": hashlib.sha256(material.encode()).hexdigest(),
    }


def application_closed(term, text):
    """Distinguish a closed round from a subsequent explicit invitation."""
    scope = term or text
    closures = list(re.finditer(
        r"(?:nab[oó]r|konkurs|rejestracja|zapisy|przyjmowanie zgłoszeń)"
        r"(?:\s+w konkursie)?"
        r"(?:\s+\d{4})?\s+"
        r"(?:(?:jest|został[ay]?|zostało)\s+)?(?:już\s+)?"
        r"(?:zakończon[yae]|zamknięt[yae]|zakończył się)\b",
        scope, re.I))
    if not closures:
        return False
    closure = closures[-1]
    later = scope[closure.end():]
    if term:
        # A dated closure in the term box can coexist with a new invitation.
        later += " " + text
    invitation = re.search(
        r"(?:trwa|otwarto|rozpoczął się)\s+(?:nowy|kolejny)\s+nabór"
        r"|(?:nowy|kolejny|wznowiony)\s+nabór\s+(?:trwa|jest otwarty)"
        r"|nabór\s+(?:został\s+)?wznowiony"
        r"|rejestracja (?:została )?wznowiona|wznowiono rejestrację"
        r"|ponownie (?:otwarto|uruchomiono) (?:zapisy|rejestrację)"
        r"|(?:nowa|kolejna) rejestracja (?:trwa|otwarta)", later, re.I)
    if invitation or _RENEWAL.search(scope[closure.end():]):
        return False
    # A future deadline by itself might belong to a round closed early.
    preceding = re.split(r"(?<!r)[.!?]\s+", scope[:closure.start()])[-1]
    years = re.findall(r"\b20\d{2}\b", preceding + closure.group())
    if not years:
        return True
    for active in re.finditer(
            r"(?:trwa nabór|nabór|konkurs)\s+(20\d{2})"
            r"(?:\s+(?:jest\s+)?otwarty|\s+trwa)"
            r"|trwa nabór\s+(20\d{2})\b", later, re.I):
        if (active[1] or active[2]) > max(years):
            return False
    return True


def programme_fields(content):
    fields = []
    for group in nodes(content, class_name="details_list"):
        labels = nodes(group, class_name="list_left")
        values = nodes(group, class_name="list_right")
        if len(labels) != len(values):
            raise AdapterError("Unpaired programme fields")
        fields.extend({
            "label": label.text(),
            "text": value.text()
        } for label, value in zip(labels, values))
    return fields


def record_from_content(url, title, content, category, reference=None, *,
                        directory=False):
    fields = programme_fields(content)
    blocks = content_blocks(content)
    links = material_links(content, url)
    text = " ".join(blocks)
    categories = [category]
    kind = "opportunity"
    if "/finansowanie-projektow/" in url:
        kind = "institutional-grant"
        if re.search(r"studiuj", title, re.I):
            categories, kind = [
                "scholarships",
                "internships",
            ], "programme-overview"
        elif re.search(r"uczniowie.*praktyk", title, re.I):
            categories, kind = ["internships"], "programme-overview"
        elif re.search(r"wyjedź prowadzić|doskonalenia kadry", title, re.I):
            categories, kind = ["training"], "programme-overview"
        elif re.search(r"zostań wolontariuszem", title, re.I):
            categories, kind = ["volunteering"], "programme-overview"
    if re.search(r"worldskills|euroskills", title, re.I):
        categories, kind = ["competitions"], "programme-overview"
    overview = None
    if category == "training":
        overview = re.search(
            r"[^.!?]*(?:coroczn\w*|co roku|katalog kursów|archiwum nagrań "
            r"webinariów|"
            r"wg harmonogramu|tegorocznej edycji|edycji Tool Fair w roku \d{4}|"
            r"wszystkie lekcje)[^.!?]*",
            text,
            re.I,
        )
        if overview:
            kind = "programme-overview"
    record = make_record(
        title,
        url,
        categories,
        kind=kind,
        method="publisher-html",
        evidence=[ATTRIBUTION, url],
    )
    record["id"] = record_identity(url, reference)
    if reference:
        record["reference"] = reference
    record["country"] = PUBLISHER_COUNTRY
    if overview:
        record["classification"]["evidence"].append(overview[0].strip())
    record["details"] = factual_material(content, url)
    record["details"]["fields"] = [{
        "label": item["label"],
        "facts": factual_extracts([item["label"] + " " + item["text"]]),
    } for item in fields]
    record["limitations"] = [
        "HTML-reported conditions; linked programme rules can supersede "
        "overview text.",
        "PDF-only eligibility, funding and deadlines are not verified by "
        "this adapter.",
        "Residence and institutional affiliation are not nationality "
        "eligibility.",
    ]
    closings = application_dates(content, fields)
    record["application_dates"] = closings
    unique = {entry["date"] for entry in closings}
    days = {date[:10] for date in unique}
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date().isoformat()
    # An archive with only elapsed rounds cannot be an undated open call.
    # A renewal has already narrowed the evidence in application_dates().
    elapsed_directory = directory and bool(days) and max(days) < today
    if kind != "programme-overview" and (len(days) == 1 or elapsed_directory):
        record["deadline"] = max(unique)
    term = " ".join(
        n.text() for n in nodes(content, class_name="term_box_content"))
    record["application_closed"] = (
        kind != "programme-overview" and application_closed(term, text))
    if record["application_closed"]:
        record["status"] = "expired"
    elif record["deadline"]:
        if record["deadline"][:10] < today:
            record["status"] = "expired"
        elif (record["deadline"][:10] > today and re.search(
                r"zapraszamy|prześlij|należy przesłać|prosimy o przesłanie|"
                r"przyjmujemy|trwa nabór|zgłoszenia do|na zgłoszenia czekamy",
                text,
                re.I,
        ) and not re.search(r"nabór (?:rozpocznie|zacznie) się", text, re.I)):
            record["status"] = "open"
    elif re.search(
            r"trwa (?:nowy |kolejny )?nabór|ruszyła rejestracja|"
            r"rejestracja(?: dla [^.!?]{1,60})? (?:już )?(?:trwa|otwarta)"
            r"|trwa rejestracja|zapisy (?:już )?trwają", text, re.I):
        record["status"] = "open"
    locations = [
        item["text"] for item in fields if item["label"].startswith("Gdzie")
    ]
    if len(locations) == 1 and locations[0].lower() not in (
            "online",
            "internet",
    ):
        record["location"] = locations[0]
    conflict = _GOVERNING_CONFLICTS.get(
        urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
    if conflict:
        record["source_conflicts"] = [{
            "status": "unresolved",
            "issue": conflict,
            "affected_fields": ["eligibility", "funding", "duration"],
            "governing_documents": [],
        }]
        record["details"][
            "verification"] = "conflicting-overview-not-governing-conditions"
        record["limitations"].append(
            conflict +
            " Current PDF guide not parsed; do not rely on overview figures.")
    if re.search(r"worldskills|euroskills", title, re.I):
        record["limitations"].append(
            "FRSE programme overview only. Current WorldSkills-specific rules, "
            "eligibility, costs and recruitment dates have not been verified; "
            "the dedicated external origin is not accessed.")
    timing = ("Termin zgłoszeń: " + record["deadline"] + ". " if
              record["deadline"] else "Brak jednoznacznego terminu zgłoszeń. ")
    record["summary"] = ("FRSE; " + categories[0] + ". " + timing + (
        "Warunki strony są sprzeczne lub niepełne względem przewodnika; "
        "wymagają weryfikacji."
        if conflict else
        "Warunki udziału i szczegóły: oficjalna strona organizatora."))
    return record


def anchored_offers(content):
    """Split named call headings across the CMS's nested modular wrappers."""
    offers = []
    active = None

    def visit(node):
        nonlocal active
        if (node.tag == "section" and node.attrs.get("id") and
                nodes(node, "h2")):
            active = (
                node.attrs["id"],
                one(nodes(node, "h2"), "suboffer title").text(),
                Node("article"),
            )
            offers.append(active)
            active[2].children.append(node)
            return
        if node.tag in ("p", "li", "h1", "h2", "h3", "h4", "td", "a"):
            if active is not None:
                active[2].children.append(node)
            return
        for child in node.children:
            if isinstance(child, Node):
                visit(child)

    visit(content)
    return offers


def contest_identifier(url, rule):
    """Match a rules filename to the announcement's contest slug."""
    filename = urllib.parse.urlsplit(rule).path.rsplit("/", 1)[-1]
    identifier = re.sub(r"^regulamin-(?:konkursu-)?|\.pdf$",
                        "", filename.casefold())
    slug = urllib.parse.unquote(url.rsplit("/", 1)[-1]).casefold()
    slug = re.sub(r"\s+", "-", slug)
    return identifier if identifier and identifier in slug else None


def contest_support(record, catalogues, documents, prior):
    """Join current cards by direct target or verified contest rules."""
    url = record["url"].split("#", 1)[0]
    links = {urllib.parse.urldefrag(link).url
             for link in record["details"]["links"]}
    targets = set()
    for _, card, _ in catalogues:
        if url in card:
            targets.update(card)
    if targets or record["category"] != "competitions":
        return targets - {url}
    rules = {link for link in links if is_rules_page(link)
             and urllib.parse.urlsplit(link).path.lower().endswith(".pdf")}
    if not rules:
        return set()
    previous = {item["url"] for item in
                prior.get("details", {}).get("supporting", [])}
    matches = set()
    for title, card, _ in catalogues:
        for target in card:
            if target not in documents or target == url:
                continue
            origin = urllib.parse.urlsplit(target).netloc
            for rule in rules:
                if urllib.parse.urlsplit(rule).netloc != origin:
                    continue
                identifier = contest_identifier(url, rule)
                if rule in card or (identifier and (
                        target in previous or
                        identifier.replace("-", " ") in title.casefold())):
                    matches.add(target)
    return matches if len(matches) == 1 else set()


def contest_directory(url, children):
    """Recognize a programme index with a separate child notice."""
    prefix = url.rstrip("/") + "/"
    return any(child.startswith(prefix)
               and re.search(r"/(?:obwieszczenie-o-konkursie|konkurs-\d{4})$",
                             child) for child in children)


def directory_application(main, url, children):
    """Keep independent prose, excluding linked cards and standalone actions."""
    def is_card(node):
        classes = node.attrs.get("class", "").split()
        return (node.tag in ("article", "li", "tr")
                or "desc_holder" in classes
                or any(name == "card" or name.endswith("-card")
                       for name in classes))

    cards = set()
    parents = {child: node for node in main.walk() for child in node.children
               if isinstance(child, Node)}
    for anchor in content_anchors(main):
        link = discovered_link(url, anchor.attrs.get("href", ""))
        if not link or urllib.parse.urldefrag(link).url not in children:
            continue
        cards.add(anchor)
        node = parents[anchor]
        while node is not main:
            if is_card(node):
                cards.add(node)
                break
            node = parents[node]

    def copy(node):
        result = Node(node.tag, node.attrs.items())
        for child in node.children:
            if isinstance(child, str):
                result.children.append(child)
            elif child not in cards and child.tag != "button":
                if (child.tag == "a" and invitation(child.text())
                        and not any(isinstance(part, str) and part.strip()
                                    for part in node.children)):
                    continue
                result.children.append(copy(child))
        return result

    content = copy(main)
    # Newest-first directories can put the archive after the renewal.
    # Preserve adjacent prose only up to the next independent notice.
    parents = {child: node for node in content.walk() for child in node.children
               if isinstance(child, Node)}
    blocks = [node for node in content.walk()
              if node.tag in ("p", "li", "h1", "h2", "h3", "h4", "td")]
    for index in range(len(blocks) - 1, -1, -1):
        block = blocks[index]
        if not _RENEWAL.search(block.text()):
            continue
        node = block
        while node is not content:
            if is_card(node):
                return node
            node = parents[node]
        notice = Node("article")
        notice.children.append(block)
        for following in blocks[index + 1:]:
            if (parents[following] is not parents[block]
                    or following.tag != "p"
                    or re.search(r"\br\.?\s+\d{1,2}\.\d{1,2}\.\d{4}\s*$",
                                 following.text())):
                break
            notice.children.append(following)
        return notice
    return content


def competition_evidence(content, title):
    """Use the same application evidence for a page and its named offers."""
    text = content.text()
    return bool(application_dates(content) or application_closed("", text)
                or current_invitation(title, text))


def parse_inventory(pages, previous, verified):
    documents, candidates, catalogues, supporting, alternatives = pages
    prior_urls = {item["url"] for item in previous}
    prior_records = {item["id"]: item for item in previous}
    records = {}
    excluded = []
    attachments = set().union(*supporting.values()) if supporting else set()
    card_links = {link for _, links, _ in catalogues for link in links}
    directories = {}
    supporting_pages = set()
    for _, links, _ in catalogues:
        for link in links:
            children = set(links) | supporting.get(link, set())
            if contest_directory(link, children.intersection(documents)):
                directories.setdefault(link, set()).update(children - {link})
        notices = {link for link in links
                   if link.endswith("/obwieszczenie-o-konkursie")}
        if notices:
            supporting_pages.update(link for link in links
                                    if is_rules_page(link) and link not in notices)
    layouts = []
    for url in sorted(candidates, key=lambda value: (value in ALIASES, value)):
        try:
            category = candidates[url]
            root = documents[url]
            if (url in supporting_pages or
                    (url in attachments and is_rules_page(url)
                     and url not in card_links)):
                excluded.append(
                    (url, "supporting catalogue or rules, not another call"))
                continue
            if url in alternatives:
                content = detail_content(root, url)
                if _NOMINATION_ONLY.search(content.text()):
                    excluded.append((url, "publisher explicitly requires nomination"))
                    continue
                title = one([title for title, links, _ in catalogues
                             if alternatives[url] in links], "award catalogue title")
                record = record_from_content(url, title, content, category)
                record["kind"] = "programme-overview"
                if record["status"] != "expired":
                    record["status"] = "unknown"
                record["limitations"].append(
                    "The organiser describes self-application. The catalogue "
                    "rules page "
                    "is unavailable; an open round and its current terms are "
                    "unverified.")
                records[record["id"]] = record
                continue
            if category == "jobs" and url == SOURCE_URL + "praca-w-frse":
                boxes = nodes(root, class_name="module_faq_box")
                references = set()
                for box in boxes:
                    found = sorted(
                        set(re.findall(r"\bFRSE/\d+/\d{4}\b", box.text())))
                    if not found:
                        continue
                    reference = one(found, "job reference")
                    if reference in references:
                        raise AdapterError("Repeated job reference")
                    references.add(reference)
                    title_nodes = nodes(box, class_name="title")
                    title = one(title_nodes, "job title").text()
                    record = record_from_content(url, title, box, category,
                                                 reference)
                    records[record["id"]] = record
                if not references:
                    raise AdapterError("No current recruitment references")
                continue
            try:
                if url in directories:
                    main = programme_content(root, url)
                    content = directory_application(main, url, directories[url])
                else:
                    content = detail_content(root, url)
            except AdapterError as error:
                layouts.append(str(error))
                continue
            text = content.text()
            if _NOMINATION_ONLY.search(text):
                excluded.append((url, "publisher explicitly requires nomination"))
                continue
            is_news = (url.startswith(SOURCE_URL + "aktualnosci/")
                       or bool(nodes(root, class_name="news_details")))
            if is_news:
                try:
                    title = news_heading(content, url)
                except AdapterError as error:
                    layouts.append(str(error))
                    continue
            else:
                specialized = any(nodes(root, class_name=name)
                                  for name in ("financing_details", "events_details"))
                titles = (nodes(content, "h2") if specialized or is_rules_page(url)
                          else nodes(root, "h1"))
                if not titles and is_rules_page(url):
                    titles = nodes(root, "h1")
                if not titles and url in directories:
                    titles = nodes(content, "h2")
                if titles and titles[0].text():
                    title = titles[0].text()
                elif url in directories:
                    title = one([label for label, targets, _ in catalogues
                                 if url in targets], "programme catalogue title")
                else:
                    path = urllib.parse.urlsplit(url).path[:120]
                    layouts.append("Missing title: " + path)
                    continue
            if re.search(
                    r"bieg erasmusa|gala nagród|erasmus\s*days|"
                    r"dzień autorów|europejski tydzień młodzieży",
                    title,
                    re.I,
            ):
                excluded.append((url, "celebration, ceremony or charity activity"))
                continue
            results_only = is_news and results_only_news(title, content)
            if is_news and (results_only or not live_announcement(content, title)):
                if url in prior_urls or _CALL_WORDS.search(title):
                    dates = sorted({item["date"]
                                    for item in application_dates(content)})
                    if url in prior_urls or dates:
                        print("Excluded news:", urllib.parse.urlsplit(url).path[:120],
                              "results only", results_only, "closed",
                              application_closed("", current_round(content.text())),
                              "application dates", dates[:5], file=sys.stderr)
                if url in prior_urls:
                    record = record_from_content(
                        url, title, content, news_category(title, text))
                    # The formatter can recover a removed deadline by prior ID.
                    if record["application_closed"] or (
                            not results_only and record["deadline"]
                            and record["status"] == "expired"):
                        records[record["id"]] = record
                        continue
                reason = ("completed results article without a current call"
                          if results_only else "No current application evidence")
                excluded.append((url, reason))
                continue
            if is_news:
                category = news_category(title, text)
            offers = anchored_offers(content)
            if url in directories:
                offers = [(anchor, label, offer) for anchor, label, offer in offers
                          if competition_evidence(offer, label)]
            if offers:
                for anchor, offer_title, offer in offers:
                    record = record_from_content(url + "#" + anchor, offer_title,
                                                 offer, category)
                    records[record["id"]] = record
                continue
            # A call announcement linking individually named sections is a parent,
            # not an additional fifth competition.
            links = material_links(content, url)
            if any(
                    urllib.parse.urlsplit(link).fragment and
                    urllib.parse.urldefrag(link).url in documents and
                    anchored_offers(detail_content(
                        documents[urllib.parse.urldefrag(link).url],
                        urllib.parse.urldefrag(link).url))
                    for link in links
                    if "https://" +
                    urllib.parse.urlsplit(link).netloc in ROBOTS_ORIGINS):
                excluded.append(
                    (url, "parent of separately collected anchored calls"))
                continue
            canonical = ALIASES.get(url, url)
            if url in card_links and url.endswith("/obwieszczenie-o-konkursie"):
                category = "grants"
                title = one(
                    [
                        label for label, targets, _ in catalogues
                        if url in targets
                    ],
                    "publishing call catalogue title",
                )
            if (category == "competitions" and not is_news
                    and not competition_evidence(content, title)):
                excluded.append((url, "no current application evidence"))
                continue
            record = record_from_content(canonical, title, content, category,
                                         directory=url in directories)
            if is_news and record["application_dates"]:
                dates = sorted({item["date"] for item in record["application_dates"]})
                print("News application dates:", urllib.parse.urlsplit(url).path[:120],
                      dates[:5], file=sys.stderr)
            if record["id"] in records:
                prior = records[record["id"]]
                prior["details"].setdefault("aliases", []).append({
                    "url": url,
                    "details": record["details"]
                })
            else:
                records[record["id"]] = record
        except Exception as error:
            layouts.append(f"{urllib.parse.urlsplit(url).path}: {error}")
    for record in records.values():
        try:
            if record.get("application_closed"):
                verified.append(record)
                continue
            url = record["url"].split("#", 1)[0]
            linked = set(supporting.get(url, set())) - {url}
            linked.update(contest_support(
                record, catalogues, documents, prior_records.get(record["id"], {})))
            record["details"]["supporting"] = []
            for link in sorted(linked):
                if link not in documents:
                    if link in supporting.get(url, ()):
                        raise AdapterError("Missing supporting detail")
                    continue
                if link in directories:
                    content = programme_content(documents[link], link)
                else:
                    content = detail_content(documents[link], link, supporting=True)
                record["details"]["supporting"].append({
                    "url": link, **factual_material(content, link)})
            if record.get("source_conflicts"):
                index = "https://erasmusplus.org.pl/dokumenty"
                guides = [
                    link for link in material_links(documents[index], index)
                    if re.search(r"programme-guide-20\d{2}.*\.pdf$", link, re.I)
                ]
                if not guides:
                    raise AdapterError(
                        "Current governing programme-guide links missing")
                year = max(
                    re.search(r"programme-guide-(20\d{2})", link, re.I)[1]
                    for link in guides)
                current = [
                    link for link in guides
                    if "programme-guide-" + year in link.lower()
                ]
                record["source_conflicts"][0]["governing_documents"] = [
                    index
                ] + sorted(current)
                record["classification"]["evidence"].extend([index] +
                                                            sorted(current))
            verified.append(record)
        except Exception as error:
            layouts.append(f"{urllib.parse.urlsplit(record['url']).path}: {error}")
    if layouts:
        raise AdapterError("Unresolved layouts: " + ", ".join(layouts[:5]))
    print(
        json.dumps(
            {
                "detail_pages": len(candidates),
                "records": len(verified),
                "excluded": excluded,
            },
            ensure_ascii=False,
        ),
        file=sys.stderr,
    )
    return verified


def get_data(publisher, previous, verified):
    """Format downloaded details after collection, even on interruption."""
    inventory = ({}, {}, [], {}, {})
    token = _session.set(publisher)
    try:
        publisher.robots(SOURCE_URL.rstrip("/"))
        read_pages(previous, inventory)
    except Exception:
        try:
            parse_inventory(inventory, previous, verified)
        except Exception as error:
            print("Incomplete detail parsing:", error, file=sys.stderr)
        raise
    finally:
        _session.reset(token)
    return parse_inventory(inventory, previous, verified)
