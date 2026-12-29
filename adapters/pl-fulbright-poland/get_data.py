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
import zlib

from common import timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

WEBSITE_URL = "https://fulbright.edu.pl/"
OUTGOING_URL = WEBSITE_URL + "stypendia-do-usa/"
INCOMING_URL = WEBSITE_URL + "amerykanie-w-polsce/"


class PublisherDeferred(RuntimeError):
    """The publisher budget prevents further requests in this run."""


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
        try:
            super().wait(inventory)
        except RuntimeError as error:
            raise PublisherDeferred(str(error)) from error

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
                if status == 429:
                    raise PublisherDeferred(f"HTTP 429 at {path} — cooldown")
                return status, headers, body
            finally:
                self.limiter.complete(inventory)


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
            class_name is None
            or class_name in (n.attrs.get("class") or "").split()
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


def link_url(link, base):
    href = (link.attrs.get("href") or "").strip()
    if not href or re.search(r"[\s\x00-\x1f\x7f]", href):
        return None
    try:
        return urljoin(base, href)
    except ValueError:
        return None


def next_pages(root, url, errors):
    links = set()
    for link in root.walk():
        if link.tag not in ("link", "a"):
            continue
        if not any("next" in (link.attrs.get(key) or "").split()
                   for key in ("rel", "class")):
            continue
        target = link_url(link, url)
        if target:
            links.add(target)
        else:
            errors.append("Invalid next page")
    if len(links) > 1:
        errors.append("Conflicting next pages")
    return links


def menu_destination(url):
    return urlsplit(url)._replace(query="", fragment="").geturl().rstrip("/")


def programme_target(url, errors):
    if url:
        parts = urlsplit(url)
        path = parts.path.strip("/")
        if url.startswith(WEBSITE_URL) and path:
            if path == "graduate-student-award":
                path = "graduate-student"
            target = WEBSITE_URL + path + "/"
            if parts.query or parts.fragment:
                target = url
            return path, target
    errors.append("Invalid programme destination")
    return None


def programmes(root, errors):
    """Use the programme submenu, excluding news and alumni cards."""
    targets = set()
    has_outgoing = False
    for menu in nodes(root, "li", "menu-item-has-children"):
        links = nodes(menu, "a")
        if not links:
            continue
        parent = link_url(links[0], WEBSITE_URL)
        if not parent:
            continue
        parent = menu_destination(parent)
        if parent not in (OUTGOING_URL.rstrip("/"),
                          WEBSITE_URL + "dla-instytucji"):
            continue
        if parent == OUTGOING_URL.rstrip("/"):
            has_outgoing = True
        for link in links[1:]:
            url = link_url(link, WEBSITE_URL)
            if not url:
                errors.append("Invalid programme link")
                continue
            destination = menu_destination(url)
            if destination in (parent, INCOMING_URL.rstrip("/"),
                               WEBSITE_URL + "dla-instytucji",
                               "https://educationusa.pl"):
                continue
            if destination == "https://topminds.pl":
                targets.add(("topminds", WEBSITE_URL + "topminds/"))
                continue
            target = programme_target(url, errors)
            if target:
                targets.add(target)
    if not targets or not has_outgoing:
        errors.append("Missing programme navigation")
    for section in nodes(content(root), class_name="cnvs-block-section"):
        headings = nodes(section, "h3")
        if not any("Award" in h.text() for h in headings):
            continue
        cards = []
        for node in section.walk():
            if node.tag == "h3":
                cards.append((node.text(), set()))
            elif node.tag == "a" and "wp-block-button__link" in (
                node.attrs.get("class") or ""
            ).split():
                target = programme_target(link_url(node, WEBSITE_URL), errors)
                if target:
                    targets.add(target)
                    if cards:
                        cards[-1][1].add(target[0])
                    else:
                        errors.append("Unmatched programme card")
        matched = {}
        for title, destinations in cards:
            if not title or len(destinations) != 1:
                errors.append("Unresolved programme card")
                continue
            path = next(iter(destinations))
            if matched.setdefault(path, title) != title:
                errors.append("Conflicting programme headings")
    return targets


def get_data(client, inventory=None):
    """Yield each complete programme and the incoming directory."""
    errors = []
    if inventory is None:
        client.check_robots(client.check_access())
        inventory = read_pages(
            client, (OUTGOING_URL, INCOMING_URL), True, errors
        )
    else:
        inventory = inventory.items()
    targets = set()
    for url, root in inventory:
        targets.update(programmes(root, errors))
        if url == INCOMING_URL:
            yield url, root
    identities = {url: WEBSITE_URL + path + "/" for path, url in sorted(targets)}
    for url, root in read_pages(client, identities, False, errors):
        yield identities[url], root
    if errors:
        raise RuntimeError("Incomplete scan: " + ", ".join(dict.fromkeys(errors)))


def read_pages(client, urls, inventory, errors):
    """Keep successful pages available while recording isolated failures."""
    for url in urls:
        root = None
        pending = [url]
        seen = {url}
        while pending:
            target = pending.pop()
            try:
                document, _ = client.get(
                    target, inventory=inventory or target != url
                )
                current = PublisherHTML(document).root
                if "CC BY-NC 4.0" not in current.text():
                    raise ValueError("Check publisher licence")
                for link in next_pages(current, target, errors):
                    if link in seen:
                        errors.append("Repeated publisher page")
                        continue
                    seen.add(link)
                    pending.append(link)
                body = content(current)
                if target == url:
                    root = current
                elif root is not None:
                    content(root).children.extend(body.children)
            except (Blocked, PublisherDeferred):
                raise
            except (ValueError, RuntimeError, OSError, HTTPException,
                    LookupError, EOFError, zlib.error) as error:
                path = urlsplit(url).path
                print(f"{path}: {type(error).__name__}")
                errors.append(path)
        if root is not None:
            yield url, root
