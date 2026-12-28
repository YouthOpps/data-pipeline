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
                        body = gzip.decompress(body)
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


def page(client, url):
    document, _ = client.get(url, inventory=True)
    if not re.search(r"</body\s*>\s*</html\s*>\s*$", document, re.I):
        raise ValueError(f"Incomplete HTML at {urlsplit(url).path}")
    parsed = PublicHTML(document)
    root = one([n for n in parsed.root.walk() if n.tag == "main"], "main")
    root.application_links = set(links(root, url))
    for node in parsed.root.walk():
        if node.tag == "ul" and node.attrs.get("id") == "localnav":
            root.application_links.update(links(node, url, native=True))
    root.application_links.discard(url)
    root.next_pages = list(pagination(parsed.root, url))
    return root


def links(root, parent, native=False):
    """Follow native application links, including permitted query strings."""
    base = urlsplit(CALLS).path
    for node in root.walk():
        if node.tag != "a" or not node.attrs.get("href"):
            continue
        url = urldefrag(urljoin(parent, node.attrs["href"])).url
        path = urlsplit(url).path
        if path == base or path.startswith(base.removesuffix(".html") + "/"):
            yield url
        elif native and parent != HUB and url != HUB:
            raise ValueError("Unrecognised application subsection")


def pagination(root, parent):
    """Use rel=next and numbered page links inside native pagers."""
    for node in root.walk():
        rel = node.attrs.get("rel", "").split()
        if node.tag in ("a", "link") and "next" in rel:
            if not node.attrs.get("href"):
                raise ValueError("Missing next page URL")
            yield urldefrag(urljoin(parent, node.attrs["href"])).url
        classes = node.attrs.get("class", "")
        if not re.search("pagination|pager", classes, re.I):
            continue
        for link in node.walk():
            if link.tag != "a" or not link.attrs.get("href"):
                continue
            if link.text().isdigit() or re.search(
                r"\bnext\b", link.text(), re.I
            ):
                yield urldefrag(urljoin(parent, link.attrs["href"])).url


def get_data(client):
    """Read the permitted programme and application inventory."""
    hub = page(client, HUB)
    if CALLS not in hub.application_links:
        raise ValueError("Missing application navigation")
    pending = sorted(hub.application_links) + hub.next_pages
    pages = {}
    failures = []
    visited = set()
    while pending:
        url = pending.pop(0)
        if url in visited:
            continue
        visited.add(url)
        try:
            root = page(client, url)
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
        if url in root.next_pages:
            raise ValueError("Repeated pagination target")
        pending.extend(root.next_pages)
    if failures:
        raise RuntimeError("Incomplete inventory: " + ", ".join(failures))
    return hub, pages
