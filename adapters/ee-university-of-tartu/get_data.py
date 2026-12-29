"""Collect the University of Tartu mobility calendar and linked notices."""

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
import gzip
from http.client import HTTPException
import re
import ssl
import time
import zlib
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.robots import Blocked

SOURCE_URL = "https://ut.ee/en/open-calls"



class PrimaryText(HTMLParser):
    """Inspect primary visible text and genuine head titles."""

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
        style = values.get("style") or ""
        style = re.sub(r"/\*.*?\*/", "", style, flags=re.S).lower()
        declarations, priorities = {}, {}
        for declaration in style.split(";"):
            name, separator, value = declaration.partition(":")
            if separator:
                name = name.strip()
                important = bool(re.search(r"!\s*important\s*$", value))
                if priorities.get(name) and not important:
                    continue
                clean = re.sub(r"\s*!\s*important\s*$", "", value)
                declarations[name] = clean.strip()
                priorities[name] = important
        explicit_suppressed = (
            "hidden" in values
            or (values.get("aria-hidden") or "").strip().lower() == "true"
            or declarations.get("display") == "none"
            or declarations.get("visibility") == "hidden"
        )
        if (
            tag == "head"
            and not self.head_seen
            and all(
                name == "html" and not suppressed and not visibility
                for name, suppressed, visibility in self.stack
            )
        ):
            self.head_seen = True
            self.head_allowed = not explicit_suppressed
        if (
            tag == "title"
            and self.head_allowed
            and self.stack
            and self.stack[-1][0] == "head"
            and not explicit_suppressed
        ):
            self.title_depth = len(self.stack) + 1
        suppressed = (
            tag
            in {
                "head",
                "title",
                "script",
                "style",
                "template",
                "noscript",
                "footer",
                "nav",
                "aside",
            }
            or "hidden" in values
            or (values.get("aria-hidden") or "").strip().lower() == "true"
            or declarations.get("display") == "none"
        )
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
        if (
            self.title_depth is not None
            and len(self.stack) == self.title_depth
            and self.stack[-1][0] == "title"
        ):
            self.head_title_parts.append(value)
        if not self.stack or not any(self.stack[-1][1:]):
            self.parts.append(value)


def visible_access_challenge(body, challenge_only=False):
    """Recognize primary HTML refusals, not arbitrary JS/JSON/PDF strings."""
    document = body.decode("utf-8-sig", "replace")
    if not document.lstrip().startswith("<"):
        return False

    class RefusalText(PrimaryText):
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
    if re.search(
        r"\b(?:sign in|log in|login|authenticate) "
        r"(?:is required|to (?:continue|access|view|proceed))\b|"
        r"\b(?:login required|(?:solve|enter|complete|pass) "
        r"(?:the )?captcha)\b", text,
    ):
        return True
    explicit_title = without_instruction(parser.head_title_parts)
    return any(phrase in text for phrase in phrases) or bool(
        re.search(
            (
                r"just a moment|attention required|captcha"
                if challenge_only
                else r"just a moment|attention required|access denied|captcha"
            ),
            explicit_title,
        )
    )


class StopPass(RuntimeError):
    """End collection for this run, even if the publisher wait has elapsed."""


_HTTP_DATE = (
    r"(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun|Monday|Tuesday|Wednesday|"
    r"Thursday|Friday|Saturday|Sunday), "
    r"\d{2}(?: [A-Z][a-z]{2} \d{4}|-[A-Z][a-z]{2}-\d{2}) "
    r"\d{2}:\d{2}:\d{2} GMT|"
    r"[A-Z][a-z]{2} [A-Z][a-z]{2} [ \d]\d \d{2}:\d{2}:\d{2} \d{4}"
)
_DELAY = r"(?<![\w:.-])\d+(?:\.\d+)?(?![\w:.-])"


def observe(limit, status, headers):
    """Retain the longest delay, including valid members of malformed fields."""
    now = time.time()
    limit.observe(status, headers)
    if status == 429:
        limit.physical_gap *= 2
        limit.inventory_gap *= 2
        embargo = now + 1800 * 2 ** (limit.strikes - 1)
        limit.retry_at = max(limit.retry_at, embargo)
    ambiguous = False
    for field in headers.get_all("Retry-After", []):
        value = field.strip()
        if not re.fullmatch(f"{_HTTP_DATE}|{_DELAY}", value):
            ambiguous = True
        for match in re.finditer(f"{_HTTP_DATE}|{_DELAY}", value):
            item = match.group()
            try:
                if re.fullmatch(_DELAY, item):
                    until = now + float(item)
                else:
                    date = parsedate_to_datetime(item)
                    if date.tzinfo is None:
                        date = date.replace(tzinfo=timezone.utc)
                    until = date.timestamp()
                datetime.fromtimestamp(until, timezone.utc)
                limit.retry_at = max(limit.retry_at, until)
            except (ValueError, OverflowError, OSError):
                ambiguous = True
    return ambiguous


class Tartu(Client):
    """Use shared robots and redirects, inspecting error bodies before retry."""

    def __init__(self):
        super().__init__(SOURCE_URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        self.limiter.collect_until = float("inf")

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            if limit.retry_at - time.time() >= 6 * 3600 - 90:
                raise StopPass(f"Publisher wait until {limit.retry_at}")
            try:
                limit.wait(inventory)
            except RuntimeError as error:
                raise StopPass(str(error)) from error
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            response = None
            ambiguous = False
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    ambiguous = observe(limit, status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                    policy = path == "/robots.txt"
                    challenge_only = status == 429 or (
                        policy and 400 <= status < 500
                    )
                    if visible_access_challenge(body, challenge_only):
                        raise Blocked(f"Publisher challenge at {path}")
                    if status == 429 and visible_access_challenge(body):
                        raise Blocked(f"Publisher refusal at {path}")
                    if re.search(
                        rb"(window\._cf_chl_opt|id=['\"]challenge-form"
                        rb"|<(?:title|h1)[^>]*>\s*(?:access denied|"
                        rb"request blocked|"
                        rb"verify (?:that )?you are human|just a moment|"
                        rb"checking your browser|login required|sign in))",
                        body, re.I,
                    ) or (status >= 400 and
                          b"/cdn-cgi/challenge-platform/" in body):
                        raise Blocked(f"Publisher challenge at {path}")
                if ambiguous:
                    raise StopPass("Ambiguous Retry-After")
                if status == 429:
                    raise StopPass(f"HTTP 429 at {path}, publisher cooldown")
                if not 500 <= status < 600:
                    return status, headers, body
                failure = f"HTTP {status}"
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                reason = error.reason if isinstance(error, URLError) else error
                failure = type(reason).__name__
                if status == 429 or ambiguous:
                    message = f"{path}: HTTP {status}, {failure}"
                    raise StopPass(message) from error
                if isinstance(reason, ssl.SSLError):
                    raise RuntimeError(f"{path}: {failure}") from error
            finally:
                limit.complete(inventory)
                completed = time.time()
                if inventory:
                    limit.inventory_at = completed
                limit.retry_at = max(
                    limit.retry_at, completed + limit.physical_gap
                )
                print(f"Completed {path} at {completed}", flush=True)
            print(f"{path}: {failure}", flush=True)
            limit.physical_gap = max(
                limit.physical_gap, min(60, 24.4 * 2**attempt)
            )
            limit.inventory_gap = max(limit.inventory_gap, 60)
            limit.retry_at = max(limit.retry_at, completed + limit.physical_gap)
            if attempt:
                raise RuntimeError(f"{path}: {failure}")


def access(client):
    """Check the publisher policy before reading the calendar."""
    policy = client.check_access()
    client.check_robots(policy)
    return policy[0]


_PARTNERS_URL = "https://ut.ee/en/competitions-ut-partner-universities"


_ENLIGHT_URL = (
    "https://ut.ee/en/news/enlight-short-term-blended-mobility-courses"
)

_PARTNER_ANCHOR = re.compile(
    re.escape(_PARTNERS_URL)
    + r"#(accordion-[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})"
)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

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
    """Read only the publisher's content block, excluding navigation/footer."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(document)
        blocks = [
            n for n in self.root.walk()
            if n.attrs.get("id") == "block-utheme-content"
        ]
        if len(blocks) != 1:
            raise ValueError("Missing or ambiguous publisher content")
        self.content = blocks[0]
        self.content.page_title = next(
            (n.text() for n in self.root.walk() if n.tag == "title"), ""
        )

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


def calendar(document, errors):
    """Read both sections, including explicitly empty tables."""
    sections = {}
    section = None
    for node in PublisherHTML(document).content.walk():
        if node.tag in ("h1", "h2", "h3") and node.text():
            heading = node.text().casefold()
            section = None
            if re.search(r"\b(?:current(?:ly)?|open)\b", heading):
                section = "current"
            elif re.search(r"\b(?:upcoming|forthcoming|future)\b", heading):
                section = "upcoming"
        if node.tag != "table":
            continue
        if not section or section in sections:
            errors.append("Unassigned or repeated calendar table")
        rows = sections.setdefault(section, [])
        start = len(rows)
        empty = False
        for number, row in enumerate(
            (n for n in node.walk() if n.tag == "tr"), 1
        ):
            cells = [n for n in row.children if isinstance(n, Node)
                     and n.tag in ("th", "td")]
            if cells and all(n.tag == "th" for n in cells):
                continue
            if cells and all(n.text() in ("-", "–", "—") for n in cells):
                empty = True
                continue
            label = f"{section or 'unassigned'} row {number}"
            incomplete = len(cells) != 4 or any(n.tag != "td" for n in cells)
            if incomplete:
                errors.append(f"{label}: incomplete calendar row")
            links = []
            programme = row if incomplete else cells[0]
            for link in programme.walk():
                if link.tag != "a":
                    continue
                href = link.attrs.get("href") or ""
                try:
                    url = urljoin(SOURCE_URL, href).removesuffix("#")
                except ValueError:
                    url = ""
                if not href.strip() or not url.startswith("https://ut.ee/en/"):
                    errors.append(f"{label}: invalid programme URL")
                    continue
                if url not in links:
                    links.append(url)
            if not incomplete and (not links or not programme.text()):
                errors.append(f"{label}: missing programme name or link")
            rows.append((links, cells))
        if len(rows) == start and not empty:
            errors.append("Calendar table has no inventory evidence")
    if not {"current", "upcoming"}.issubset(sections):
        errors.append("Both calendar tables are required")
    return sections


def get_data(client):
    """Collect all listed public destinations once, retaining panel anchors."""
    errors = []
    sections = calendar(client.get(SOURCE_URL, inventory=True)[0], errors)
    pages = {}
    destinations = dict.fromkeys(
        urldefrag(url)[0] for rows in sections.values()
        for links, _ in rows for url in links
    )
    for url in destinations:
        try:
            document, _ = client.get(
                url, inventory=url in (_PARTNERS_URL, _ENLIGHT_URL)
            )
            pages[url] = PublisherHTML(document).content
            if not pages[url].text():
                raise ValueError("Empty programme page")
        except (Blocked, StopPass):
            raise
        except (RuntimeError, ValueError, OSError, LookupError) as error:
            errors.append(f"{urlsplit(url).path}: {type(error).__name__}")
    if errors:
        raise RuntimeError("Incomplete collection: " + ", ".join(errors))
    return sections, pages
