"""Collect the Commission's public programme directories and details."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from common import timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

WEBSITE_URL = "https://fulbright.edu.pl/"
OUTGOING_URL = WEBSITE_URL + "stypendia-do-usa/"
INCOMING_URL = WEBSITE_URL + "amerykanie-w-polsce/"


class PublisherLimit(RateLimit):
    """Keep the Commission's minimum gaps even with explicit quota headers."""

    def __init__(self):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0
        self.collect_until = time.monotonic() + 6 * 3600

    def wait(self, inventory):
        self.robots_delay = max(self.physical_gap, self.robots_delay)
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap
            )
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.retry_at = max(
            self.retry_at, now + self.robots_delay,
            now + min(self.quota_interval or 0, max(0, self.quota_until - now))
        )
        if inventory:
            self.inventory_at = now


class Commission(Client):
    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        self.limiter = PublisherLimit()
        timing.apply(self.limiter, *sources)

    def _request(self, url, inventory):
        """Read and close error responses before considering a retry."""
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})")
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                if re.search(
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"complete the captcha|just a moment\.\.\.|"
                    rb"enable javascript and cookies to continue|"
                    rb"<(?:title|h1)[^>]*>\s*(?:access denied|request blocked|"
                    rb"captcha|forbidden|log in|sign in)",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if status in (429, 503) and re.search(
                    rb"access denied|request blocked|human verification|"
                    rb"complete (?:the |a )?captcha|challenge-platform/",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if not attempt and (status == 429 or 500 <= status < 600):
                    print(f"HTTP {status} {path}, retry after publisher wait")
                    continue
                return status, headers, body
            finally:
                self.limiter.complete(inventory)


def directories(client):
    client.check_robots(client.check_access())
    return dict(read_pages(client, (OUTGOING_URL, INCOMING_URL), True))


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
            class_name is None or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise ValueError("Expected one " + description)
    return next(iter(values))


def content(root):
    return one(nodes(root, class_name="entry-content"), "programme content")


def sections(node):
    """Retain distinct publisher heading sections without menu/sidebar text."""
    result = []
    active = None
    for child in node.children:
        if not isinstance(child, Node):
            continue
        if child.tag in ("h2", "h3"):
            active = [child, []]
            result.append(active)
        elif active:
            active[1].append(child)
    return result



def page(client, url, inventory=False):
    document, _ = client.get(url, inventory=inventory)
    root = PublisherHTML(document).root
    if "CC BY-NC 4.0" not in root.text():
        raise ValueError(f"Check publisher licence at {url}")
    body = content(root)
    seen = {url}
    current = root
    while True:
        links = {
            urljoin(url, link.attrs["href"])
            for link in current.walk()
            if link.tag in ("link", "a")
            and ("next" in link.attrs.get("rel", "").split()
                 or "next" in link.attrs.get("class", "").split())
        }
        if not links:
            return root
        url = one(links, "next page")
        if url in seen:
            raise ValueError("Repeated publisher page")
        seen.add(url)
        document, _ = client.get(url, inventory=True)
        current = PublisherHTML(document).root
        if "CC BY-NC 4.0" not in current.text():
            raise ValueError(f"Check publisher licence at {url}")
        body.children.extend(content(current).children)


def programmes(root):
    """Use the programme submenu, excluding news and alumni cards."""
    paths = set()
    has_outgoing = False
    for menu in nodes(root, "li", "menu-item-has-children"):
        links = nodes(menu, "a")
        if not links:
            continue
        parent = urljoin(WEBSITE_URL, links[0].attrs["href"]).rstrip("/")
        if parent not in (OUTGOING_URL.rstrip("/"),
                          WEBSITE_URL + "dla-instytucji"):
            continue
        if parent == OUTGOING_URL.rstrip("/"):
            has_outgoing = True
        for link in links[1:]:
            url = urljoin(WEBSITE_URL, link.attrs["href"]).rstrip("/")
            if url in (parent, INCOMING_URL.rstrip("/"),
                       WEBSITE_URL + "dla-instytucji",
                       "https://educationusa.pl"):
                continue
            if url == "https://topminds.pl":
                paths.add("topminds")
                continue
            if not url.startswith(WEBSITE_URL):
                raise ValueError("Unexpected external programme")
            path = url.removeprefix(WEBSITE_URL)
            paths.add("graduate-student" if path == "graduate-student-award"
                      else path)
    if not paths or not has_outgoing:
        raise ValueError("Missing programme navigation")
    for section in nodes(content(root), class_name="cnvs-block-section"):
        headings = nodes(section, "h3")
        if not any("Award" in h.text() for h in headings):
            continue
        cards = nodes(section, "a", "wp-block-button__link")
        if len(cards) != len(headings):
            raise ValueError("Incomplete programme cards")
        for link in cards:
            url = urljoin(WEBSITE_URL, link.attrs["href"])
            if not url.startswith(WEBSITE_URL):
                raise ValueError("Unexpected programme card destination")
            paths.add(url.removeprefix(WEBSITE_URL).strip("/"))
    return paths


def get_data(client, inventory=None):
    """Yield each complete programme and the incoming directory."""
    if inventory is None:
        inventory = directories(client)
    paths = set()
    for root in inventory.values():
        paths.update(programmes(root))
    yield INCOMING_URL, inventory[INCOMING_URL]
    urls = (WEBSITE_URL + path + "/" for path in sorted(paths))
    yield from read_pages(client, urls, False)


def read_pages(client, urls, inventory):
    """Continue after isolated failures, but reject an incomplete refresh."""
    failed = []
    for url in urls:
        try:
            yield url, page(client, url, inventory)
        except Blocked:
            raise
        except (ValueError, RuntimeError, OSError, HTTPException) as error:
            print(f"{url}: {type(error).__name__}")
            failed.append(url)
    if failed:
        raise RuntimeError("Incomplete scan: " + ", ".join(failed))
