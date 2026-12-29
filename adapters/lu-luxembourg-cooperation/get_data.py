"""Collect the English programme hub and its native application pages."""

import gzip
from http.client import HTTPException
import html.parser
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request
import zlib

from common import rate_limit, timing
from common.http_access import Client, USER_AGENT
from common.robots import Blocked

WEBSITE = "https://cooperation.gouvernement.lu/"
HUB = WEBSITE + "en/s-engager.html"
CALLS = WEBSITE + "en/s-engager/appels-a-candidature.html"


class Publisher(Client):
    """Keep the publisher floors even when a quota allows faster requests."""

    def __init__(self, *sources):
        super().__init__(WEBSITE)
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0
        self.started = time.monotonic()
        timing.apply(limit, *sources)

    def check_robots(self, response):
        super().check_robots(response)
        limit = self.limiter
        limit.physical_gap = max(limit.physical_gap, limit.robots_delay)

    def slow_down(self):
        limit = self.limiter
        limit.physical_gap = max(
            limit.physical_gap, min(60, limit.physical_gap * 2)
        )
        limit.inventory_gap = max(
            limit.inventory_gap, min(120, limit.inventory_gap * 2)
        )

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            # Defer long waits that would prevent the Action saving timing.
            limit.collect_until = self.started + 6 * 3600 - 120
            limit.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (
                        error.reason if isinstance(error, URLError) else error
                    )
                    self.slow_down()
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} connection: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    retry = headers.get("Retry-After")
                    if retry and re.fullmatch(r"\d+\.\d+", retry):
                        limit.retry_at = max(
                            limit.retry_at, time.time() + float(retry)
                        )
                    if status == 429 or 500 <= status < 600:
                        self.slow_down()
                    if status == 429 and limit.strikes > 7 and (
                        rate_limit._retry_delay(retry) is None
                    ):
                        # Extend the shared fallback beyond its cap.
                        delay = 1800 * 2 ** (limit.strikes - 1)
                        limit.retry_at = max(
                            limit.retry_at,
                            min(time.time() + delay, 253402300798),
                        )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        try:
                            body = gzip.decompress(body)
                        except (EOFError, zlib.error) as error:
                            raise RuntimeError(
                                f"{path} invalid gzip response"
                            ) from error
                    if re.search(
                        rb"cf-chl-|verify (?:that )?you are human|"
                        rb"access denied|request (?:has been )?blocked|"
                        rb"checking your browser|just a moment\.\.\.|"
                        rb"unusual traffic|request denied|access blocked",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print(f"HTTP {status} at {path}, paced retry")
            except (OSError, HTTPException) as error:
                self.slow_down()
                raise RuntimeError(f"{path} response read failed") from error
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(limit.retry_at, now + limit.physical_gap)
                if limit.quota_until > now:
                    limit.retry_at = max(
                        limit.retry_at, now + limit.quota_interval
                    )
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap


class Element:
    """Minimal tree for explicit publisher content and native navigation."""

    def __init__(self, tag="", attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Element):
                yield from child.walk()

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        return " ".join(
            " ".join(
                child.text() if isinstance(child, Element) else child
                for child in self.children
            ).split()
        )


class PublicHTML(html.parser.HTMLParser):
    """Parse public HTML without scripts, browser state or remote assets."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Element()
        self.stack = [self.root]
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag == "br":
            self.stack[-1].children.append(" ")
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


def one(nodes, description):
    if len(nodes) != 1:
        raise ValueError("Expected one " + description)
    return nodes[0]


def page(client, url, failures):
    document, _ = client.get(url, inventory=True)
    if not re.search(r"</body\s*>\s*</html\s*>\s*$", document, re.I):
        raise ValueError(f"Incomplete HTML at {urlsplit(url).path}")
    parsed = PublicHTML(document)
    root = one([n for n in parsed.root.walk() if n.tag == "main"], "main")
    root.application_links = set(links(root, url, failures))
    for node in parsed.root.walk():
        if node.tag == "ul" and node.attrs.get("id") == "localnav":
            root.application_links.update(
                links(node, url, failures, native=True)
            )
    root.application_links.discard(url)
    root.next_pages = list(pagination(parsed.root, url, failures))
    return root


def resolve(parent, href, failures, next_page=False):
    """Keep a broken reference local to its link and omit queries from errors."""
    path = urlsplit(parent).path
    if not href or not href.strip():
        failures.append(f"Missing link at {path}")
        return None
    try:
        url = urldefrag(urljoin(parent, href)).url
    except ValueError:
        failures.append(f"Invalid link at {path}")
        return None
    if next_page and url == parent:
        failures.append(f"Repeated pagination target at {path}")
        return None
    return url


def links(root, parent, failures, native=False):
    """Follow native application links, including permitted query strings."""
    base = urlsplit(CALLS).path
    for node in root.walk():
        if node.tag != "a" or not node.attrs.get("href"):
            continue
        url = resolve(parent, node.attrs["href"], failures)
        if url is None:
            continue
        path = urlsplit(url).path
        if path == base or path.startswith(base.removesuffix(".html") + "/"):
            yield url
        elif native and parent != HUB and url != HUB:
            failures.append(
                f"Unrecognised subsection at {urlsplit(parent).path}"
            )


def disabled(node):
    return (node.attrs.get("aria-disabled") or "").lower() == "true"


def pagination(root, parent, failures):
    """Use rel=next and numbered page links inside native pagers."""
    for node in root.walk():
        rel = (node.attrs.get("rel") or "").split()
        if node.tag in ("a", "link") and "next" in rel and not disabled(node):
            url = resolve(
                parent, node.attrs.get("href"), failures, next_page=True
            )
            if url:
                yield url
        classes = node.attrs.get("class") or ""
        if not re.search("pagination|pager", classes, re.I):
            continue
        for link in node.walk():
            if link.tag != "a" or disabled(link):
                continue
            if "next" in (link.attrs.get("rel") or "").split():
                continue
            label = link.text()
            is_next = bool(re.search(r"\bnext\b", label, re.I))
            href = link.attrs.get("href")
            if is_next or (label.isdigit() and href):
                url = resolve(parent, href, failures, next_page=is_next)
                if url and url != parent:
                    yield url


def get_data(client):
    """Read the permitted programme and application inventory."""
    failures = []
    hub = page(client, HUB, failures)
    if CALLS not in hub.application_links:
        failures.append("Missing application navigation")
    pending = sorted(hub.application_links) + hub.next_pages
    pages = {}
    visited = {HUB}
    while pending:
        url = pending.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            root = page(client, url, failures)
        except Blocked:
            raise
        except (OSError, HTTPException, RuntimeError, ValueError) as error:
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__
            )
            failures.append(f"{urlsplit(url).path}: {reason}")
            continue
        pages[url] = root
        pending.extend(sorted(root.application_links))
        pending.extend(root.next_pages)
    if failures:
        raise RuntimeError(
            "Incomplete inventory: " + ", ".join(dict.fromkeys(failures))
        )
    return hub, pages
