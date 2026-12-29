"""Collect IBM's public early-career programme inventory."""

import gzip
from graphlib import CycleError, TopologicalSorter
from html.parser import HTMLParser
from http.client import HTTPException, InvalidURL
import re
import ssl
import time
import zlib
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request

from common import timing
from common.http_access import Client, USER_AGENT
from common.robots import Blocked

SOURCE_URL = "https://www.ibm.com/careers"
WEBSITE_URL = "https://www.ibm.com/"


class Throttled(RuntimeError):
    """Stop collection while the publisher cooldown is active."""


class IBMClient(Client):
    """Keep IBM's minimum gaps even in an explicit rate window."""

    def _request(self, url, inventory):
        public_url(url)
        path = urlsplit(url).path
        limiter = self.limiter
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap,
                )
            try:
                limiter.wait(inventory)
            except RuntimeError as error:
                raise Throttled(str(error)) from error
            print(f"GET {path} (attempt {attempt + 1})")
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except InvalidURL as error:
                    raise AdapterError("Invalid IBM request URL") from error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self._backoff()
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    # Extend the shared fallback beyond its six-strike cap.
                    if (status == 429 and not limiter.explicit_delay
                            and limiter.strikes > 7):
                        fallback = 1800 * 2 ** (limiter.strikes - 1)
                        limiter.retry_at = max(
                            limiter.retry_at, time.time() + fallback
                        )
                    data = response.read()
                    if data.startswith(b"\x1f\x8b"):
                        data = gzip.decompress(data)
                if re.search(
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"captcha challenge|please complete the captcha|"
                    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
                    rb"just a moment\.\.\.)",
                    data, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if status == 200 and not data and path != "/robots.txt":
                    if not attempt:
                        self._backoff()
                        continue
                    raise AdapterError(f"Empty response at {path}")
                if status == 429 or 500 <= status < 600:
                    if re.search(
                        rb"access denied|request blocked|just a moment\.\.\.",
                        data, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if status != 429:
                        self._backoff()
                    if not attempt:
                        print(f"HTTP {status} {path}, waiting to retry")
                        continue
                    if status == 429:
                        raise Throttled(f"HTTP 429 at {path}, cooldown")
                return status, headers, data
            except (OSError, HTTPException, zlib.error) as error:
                if status == 429:
                    raise Throttled(f"HTTP 429 at {path}") from error
                if status == 200 and not attempt and not isinstance(
                    error, ssl.SSLError
                ):
                    self._backoff()
                    continue
                raise RuntimeError(
                    f"Response failed at {path}: {type(error).__name__}"
                ) from error
            finally:
                limiter.complete(inventory)
                now = time.time()
                if inventory:
                    limiter.inventory_at = now
                limiter.retry_at = max(
                    limiter.retry_at, now + limiter.physical_gap,
                    now + limiter.robots_delay,
                )
                print(f"Completed {path} at {now}")

    def _backoff(self):
        limiter = self.limiter
        limiter.strikes += 1
        limiter.retry_at = max(
            limiter.retry_at, time.time() + 30 * 2 ** min(
                limiter.strikes - 1, 10
            )
        )


def client_for(*holds):
    client = IBMClient(WEBSITE_URL)
    limiter = client.limiter
    limiter.physical_gap = 12.2
    limiter.inventory_gap = 30
    limiter.inventory_at = 0
    # Reserve time for the timing backup and publication.
    limiter.collect_until = time.monotonic() + 6 * 3600 - 300
    timing.apply(limiter, *holds)
    return client


def get_data(client):
    """Collect all cards and linked programme articles once per URL."""
    policy = client.check_access()
    client.check_robots(policy)
    print(f"Robots delay: {client.limiter.robots_delay}s")
    pages = {}

    def read(url, *, inventory=False):
        if url not in pages:
            try:
                text, headers = client.get(url, inventory)
                if "html" not in headers.get("Content-Type", "").lower():
                    raise AdapterError("Expected official IBM HTML")
                pages[url] = document_root(text)
            except UnicodeError as error:
                raise AdapterError(
                    f"{urlsplit(url).path}: {type(error).__name__}"
                ) from error
        return pages[url]

    programmes, cards = discover_programmes(read)
    return {"documents": pages, "programmes": programmes, "cards": cards}


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        attrs = list(attrs)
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
    """Retain the publisher's content boundaries."""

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
        and (class_name is None
             or class_name in (n.attrs.get("class") or "").split())
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description)
    return values[0]


class AdapterError(RuntimeError):
    """The public inventory could not be read completely."""


def document_root(text, complete=True):
    if complete and not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I
    ):
        raise AdapterError("Incomplete public HTML")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|"
        r"checking your browser|verify you are human",
        title,
    ):
        raise Blocked("Publisher access challenge")
    return root


def public_url(value):
    """Restrict discovery to public IBM careers HTML and legal pages."""
    parsed = urlsplit(value)
    path = parsed.path.rstrip("/")
    if (
        parsed.scheme != "https"
        or parsed.netloc != "www.ibm.com"
        or parsed.username
        or parsed.password
        or parsed.port
        or not (
            path == "/robots.txt"
            or path in {"/legal", "/legal/terms"}
            or path == "/careers"
            or path.startswith("/careers/")
        )
        or path == "/careers/search"
        or any(part in {"..", "."} for part in parsed.path.split("/"))
        or "%" in parsed.path
    ):
        raise AdapterError("Unreviewed public source route")
    return urlunsplit(parsed._replace(fragment=""))


def linked_url(base, href):
    """Normalize only literal public links; do not invent API routes."""
    url = urljoin(base, href)
    parsed = urlsplit(url)
    if parsed.hostname != "www.ibm.com" or parsed.path == "/careers/search":
        return None
    if not (parsed.path == "/careers" or parsed.path.startswith("/careers/")):
        return None
    return public_url(url)


def article_body(root):
    return one(nodes(root, class_name="body-article-8"), "IBM article body")


def programme_cards(root):
    """Keep the programme section separate from advice and job alerts."""
    active = False
    cards = []
    section_text = []
    for node in root.walk():
        if node.tag == "h2":
            label = node.text().lower()
            if label.startswith(("our programs", "our programmes")):
                active = True
            elif label:
                active = False
        if active and node.tag in ("p", "h3"):
            section_text.append(node.text())
        if active and node.tag == "c4d-cta-block-item":
            cards.append(node)
    if not cards and not re.search(
        r"\bno (?:early.career )?program(?:me)?s (?:are )?"
        r"(?:currently )?available\b", " ".join(section_text), re.I,
    ):
        raise AdapterError("IBM programme section missing or empty")
    return cards


def destination(url, node, failures):
    """Record malformed links without discarding their siblings."""
    href = node.attrs.get("href")
    if href:
        try:
            return linked_url(url, href)
        except (AdapterError, ValueError):
            failures.append(f"{urlsplit(url).path}: invalid IBM link")
    return None


def pagination(root, url, failures):
    links = set()
    total = 1
    for node in root.walk():
        rel = (node.attrs.get("rel") or "").split()
        if "next" in rel or (
            node.tag == "a"
            and re.fullmatch(r"next(?: page)?", node.text(), re.I)
        ):
            target = destination(url, node, failures)
            if target:
                links.add(target)
            else:
                failures.append(f"{urlsplit(url).path}: unresolved next page")
        for key in ("data-pagescount", "data-page-count"):
            count = node.attrs.get(key)
            if count:
                try:
                    if not count.isdecimal():
                        raise ValueError
                    total = max(total, int(count))
                except ValueError:
                    failures.append(f"{urlsplit(url).path}: invalid page count")
    return links, total


def discover_programmes(read):
    """Walk the programme frontier with one memoized document reader."""
    programmes = {}
    home = read(SOURCE_URL, inventory=True)
    terms = read("https://www.ibm.com/legal/terms")
    if re.search(
        r"\b(?:may not|must not|do not|prohibited from)\s+"
        r"(?:use|using|deploy|run) (?:any |a )?(?:web )?crawlers?\b",
        terms.text(), re.I,
    ):
        raise Blocked("IBM terms prohibit crawling")
    failures = []
    hubs = {
        destination(SOURCE_URL, node, failures)
        for node in nodes(home, "a")
        if re.search(r"entry[- ]level", node.text(), re.I)
    }
    hubs.discard(None)
    if not hubs:
        raise AdapterError("IBM early-career hub not discovered")
    listings = {}
    seen_cards = {}
    failed_listings = set()

    def listing(url):
        if url in listings:
            return listings[url]
        root = read(url, inventory=True)
        try:
            cards = programme_cards(root)
        except AdapterError as error:
            failures.append(f"{urlsplit(url).path}: {error}")
            cards = []
        print(f"{urlsplit(url).path}: {len(cards)} programme cards")
        for card in cards:
            targets = {
                destination(url, node, failures) for node in nodes(card, "a")
            }
            targets.discard(None)
            if len(targets) != 1:
                failures.append(f"{urlsplit(url).path}: unresolved programme card")
                continue
            target = targets.pop()
            programmes.setdefault(target, {target})
            descriptions = seen_cards.setdefault(target, [])
            description = card.text()
            if description not in descriptions:
                descriptions.append(description)
        listings[url] = pagination(root, url, failures)
        return listings[url]

    for hub in sorted(hubs):
        visited = set()
        frontier = {hub}
        expected = 1
        while frontier:
            url = min(frontier)
            frontier.remove(url)
            visited.add(url)
            if url in failed_listings:
                continue
            try:
                targets, total = listing(url)
            except (Blocked, Throttled):
                raise
            except (RuntimeError, ValueError, LookupError, EOFError) as error:
                failed_listings.add(url)
                reason = f"{urlsplit(url).path}: {error}"
                print(f"Failed {reason}")
                failures.append(reason)
                continue
            expected = max(expected, total)
            frontier.update(targets - visited)
        if len(visited) < expected:
            failures.append("Incomplete IBM listing pagination")

    # Shared successors are valid. Only a cycle repeats a pagination path.
    try:
        graph = {url: targets for url, (targets, _) in listings.items()}
        TopologicalSorter(graph).prepare()
    except CycleError:
        failures.append("Repeated IBM listing page")

    pending = set(programmes)
    scanned = set()
    while pending:
        url = min(pending)
        pending.remove(url)
        if url in scanned or url in failed_listings:
            continue
        scanned.add(url)
        try:
            root = read(url)
            body = article_body(root) if "/blog/" in url else root
        except (Blocked, Throttled):
            raise
        except (RuntimeError, ValueError, LookupError, EOFError) as error:
            reason = f"{urlsplit(url).path}: {error}"
            print(f"Failed {reason}")
            failures.append(reason)
            continue
        for node in nodes(body, "a"):
            target = destination(url, node, failures)
            if not target or target == url or "/blog/" not in target:
                continue
            if not re.search(
                r"program(?:me)?s?\b", node.text() + " " + target, re.I
            ):
                continue
            # This explanatory article belongs to the already published
            # internship identity, rather than a second internship offer.
            if target == INTERNSHIP_EXPLANATION:
                programmes.setdefault(INTERNSHIP_URL, {INTERNSHIP_URL}).add(
                    target
                )
            else:
                programmes.setdefault(target, {target})
            if target not in scanned:
                pending.add(target)
    if failures:
        raise AdapterError("Incomplete IBM inventory: " + ", ".join(failures))
    return programmes, seen_cards


INTERNSHIP_URL = "https://www.ibm.com/careers/internships"
INTERNSHIP_EXPLANATION = (
    "https://www.ibm.com/careers/blog/"
    "5-things-that-make-the-ibm-internship-programs-unique"
)
