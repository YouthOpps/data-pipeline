"""Collect IKY financial programme facts from the public catalogue."""

from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import json
import os
import re
import ssl
import time
import unicodedata
import urllib.parse
from urllib.error import HTTPError, URLError
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked

SOURCE_URL = "https://www.iky.gr/ypotrofies/"


def check_path(url):
    parts = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parts.path)
    if (parts.query or parts.fragment or "%" in path or ".." in path
            or not path.startswith(("/ypotrofies/",
                                    "/metaptyxiakes-ypotrofies/"))
            or "//" in path or chr(92) in path or "/./" in path
            or parts.netloc != "www.iky.gr" or parts.scheme != "https"):
        raise ValueError("Outside IKY programme scope")


def observe(limit, status, headers):
    now = time.time()
    previous = limit.quota_until
    limit.observe(status, headers)
    if limit.quota_interval:
        # Keep the longest window even when a shorter one sets the pace.
        resets = [previous, limit.quota_until]
        for prefix in ("RateLimit-", "X-RateLimit-"):
            reset = _integer(headers.get(prefix + "Reset"))
            if reset:
                resets.append(reset if reset >= 1_000_000_000 else now + reset)
        policy = headers.get("RateLimit-Policy") or headers.get(
            "RateLimit-Limit", ""
        )
        for seconds in re.findall(r";\s*w\s*=\s*(\d{1,9})", policy):
            resets.append(now + int(seconds))
        limit.quota_until = max(resets)
    if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
        delay = 1800 * 2 ** min(limit.strikes - 1, 28)
        limit.retry_at = max(limit.retry_at, min(253402300798, now + delay))


class Publisher(Client):
    def __init__(self):
        super().__init__("https://www.iky.gr/")
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0
        # Only bound waits that cannot finish within the Actions job.
        limit.collect_until = float("inf")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            limit.collect_until = time.monotonic() + 6 * 3600 - 300
        self.programmes = set()
        self.pages = 0
        self.path = "/robots.txt"

    def _request(self, url, inventory):
        self.path = urllib.parse.urlsplit(url).path
        if self.rules is None and url != self.website + "robots.txt":
            raise ValueError("Unexpected robots redirect")
        if inventory and url != SOURCE_URL:
            raise ValueError("Unexpected catalogue redirect")
        if url not in {self.website + "robots.txt", SOURCE_URL}:
            if url not in self.programmes:
                raise ValueError("Unlisted IKY programme path")
            check_path(url)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        limit = self.limiter
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            limit.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                reason = error.reason if isinstance(error, URLError) else error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise
                continue
            else:
                with response:
                    status, headers = response.status, response.headers
                    self.pages += 1
                    observe(limit, status, headers)
                    if status == 429:
                        limit.physical_gap = max(
                            limit.physical_gap, min(120, limit.physical_gap * 2)
                        )
                        limit.inventory_gap = max(
                            limit.inventory_gap,
                            min(240, limit.inventory_gap * 2),
                        )
                    if status in (401, 403, 451):
                        raise Blocked(f"IKY HTTP {status} at {url}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"IKY access challenge at {url}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                    if challenge(body):
                        raise Blocked(f"IKY HTTP {status} challenge at {url}")
                    if attempt or not (status == 429
                                       or 500 <= status < 600):
                        return status, headers, body
                    print(f"HTTP {status}, paced retry")
            finally:
                limit.complete(inventory)
                now = time.time()
                if inventory:
                    limit.inventory_at = now
                limit.retry_at = max(
                    limit.retry_at, now + limit.physical_gap,
                    now + limit.robots_delay, now + (limit.quota_interval or 0)
                )
                print(datetime.now(timezone.utc).isoformat(), limit.retry_at)


class HtmlNode:
    """Retain a bounded response tree in RAM, never a catalogue file."""

    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.parts = []

    def nodes(self, tag=None):
        for part in self.parts:
            if isinstance(part, HtmlNode):
                if tag is None or part.tag == tag:
                    yield part
                yield from part.nodes(tag)

    def text(self):
        return " ".join(
            part if isinstance(part, str) else part.text()
            for part in self.parts
            if isinstance(part, str) or part.tag not in {"script", "style"}
        )


class HtmlTree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = HtmlNode("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = HtmlNode(tag, attrs)
        self.stack[-1].parts.append(node)
        if tag not in {
            "area", "base", "br", "col", "embed", "hr", "img", "input",
            "link", "meta", "param", "source", "track", "wbr",
        }:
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
        self.stack[-1].parts.append(data)


def challenge(body):
    """Check visible prompts, excluding hidden content and policy references."""
    tree = HtmlTree()
    tree.feed(body.decode("utf-8", errors="replace"))
    tree.close()

    def visible(node):
        attrs = node.attrs
        if (node.tag in {"script", "style", "template", "noscript"}
                or "hidden" in attrs
                or attrs.get("aria-hidden") == "true"
                or re.search(r"display\s*:\s*none|visibility\s*:\s*hidden",
                             attrs.get("style") or "", re.I)):
            return ""
        if node.tag == "form" and "wp-login" in (attrs.get("action") or ""):
            return "\naccess denied\n"
        text = " ".join(
            part if isinstance(part, str) else visible(part)
            for part in node.parts
        )
        if node.tag in {"title", "body", "main", "div", "p", "h1", "h2"}:
            return "\n" + text + "\n"
        return text

    prompts = (
        r"(?:please )?(?:complete (?:the )?captcha|"
        r"enable javascript and cookies to continue|"
        r"verify (?:that )?you are (?:a )?human|checking your browser|"
        r"access denied|request blocked|just a moment|attention required|"
        r"captcha|human verification)(?: to (?:continue|proceed))?[.!]*"
    )
    return any(re.fullmatch(prompts, clean(line), re.I)
               for line in visible(tree.root).splitlines())


def clean(value):
    return " ".join(value.split())


def family(label):
    """Recognise applicant tracks independently of punctuation and accents."""
    name = unicodedata.normalize("NFD", label.casefold())
    name = "".join(c for c in name if not unicodedata.combining(c))
    return next((stem for stem in (
        "προπτυχ", "μεταπτυχ", "διδακτορ", "ερευν", "συνεργασ",
        "κληροδοτ", "βραβ", "αλλοδαπ",
    ) if stem in name), None)


def programme_menus(root):
    return [node for node in root.nodes("nav")
            if "ypot-mn" in (node.attrs.get("class") or "").split()]


def parse_branches(menu, errors):
    """Read the financial-programme branches, excluding publicity."""
    groups = [
        part for part in menu.parts
        if isinstance(part, HtmlNode) and part.tag == "li"
        and "w-nav-close" not in (part.attrs.get("class") or "").split()
    ]
    inventory = {}
    for group in groups:
        anchors = [
            part for part in group.parts
            if isinstance(part, HtmlNode) and part.tag == "a"
        ]
        labels = {clean(anchor.text()) for anchor in anchors}
        if len(labels) != 1 or "" in labels:
            errors.append("Missing or ambiguous programme branch")
            continue
        label = labels.pop()
        if "Δημοσιότητα" in label:
            continue
        category = ("grants" if re.search("συνεργασ|βραβ|ενισχύ", label, re.I)
                    else "scholarships")
        leaves = set()
        for item in group.nodes("li"):
            classes = (item.attrs.get("class") or "").split()
            if "menu-item-has-children" in classes:
                continue
            links = {(link.attrs.get("href"), clean(link.text()))
                     for link in item.nodes("a")}
            if len(links) != 1:
                errors.append(f"Invalid financial programme leaf in {label}")
                continue
            href, title = links.pop()
            try:
                url = urllib.parse.urljoin(SOURCE_URL, href or "")
                check_path(url)
            except ValueError:
                errors.append(f"Invalid programme link in {label}")
                continue
            if url == SOURCE_URL:
                errors.append(f"Missing programme URL in {label}")
                continue
            if not title:
                errors.append(f"Missing programme label at {url}")
            leaves.add(url)
            titles, branches, categories = inventory.get(url, ((), (), ()))
            inventory[url] = (
                tuple(sorted(set(titles) | {title})),
                tuple(sorted(set(branches) | {label})),
                tuple(sorted(set(categories) | {category})),
            )
        if not leaves:
            errors.append(f"No programme leaves for {label}")
        print(label, len(leaves))
    return inventory


def parse_catalogue(body, errors):
    parser = HtmlTree()
    parser.feed(body)
    parser.close()
    inventory = {}
    for menu in programme_menus(parser.root):
        lists = [
            part for part in menu.parts
            if isinstance(part, HtmlNode) and part.tag == "ul"
        ]
        if not lists:
            errors.append("Programme menu structure changed")
        for root in lists:
            branches = parse_branches(root, errors)
            if not branches:
                errors.append("Empty financial programme menu")
            elif inventory and inventory != branches:
                errors.append("Conflicting programme menus")
            for url, facts in branches.items():
                inventory.setdefault(url, facts)
    # The catalogue introduction also links selected programmes. These
    # references independently corroborate a subset of the menu.
    for link in parser.root.nodes("a"):
        href = link.attrs.get("href") or ""
        try:
            url = urllib.parse.urljoin(SOURCE_URL, href)
        except ValueError:
            if not link.attrs.get("class"):
                errors.append("Invalid catalogue reference")
            continue
        if (url.startswith(SOURCE_URL) and url != SOURCE_URL
                and not link.attrs.get("class")
                and url not in inventory):
            errors.append(f"Catalogue references missing programme: {url}")
    if not inventory:
        raise ValueError("Empty financial programme catalogue")
    families = {family(label) for _, groups, _ in inventory.values()
                for label in groups}
    families.discard(None)
    if len(families) < 2:
        errors.append("Insufficient independent programme families")
    print("Families", sorted(families))
    return inventory


def parse_programme(body, url, groups, categories, inventory=None):
    """Use native ID/title/canonical/date; no descriptions or images."""
    parser = HtmlTree()
    parser.feed(body)
    parser.close()
    if inventory is not None:
        for menu in programme_menus(parser.root):
            for link in menu.nodes("a"):
                href = link.attrs.get("href") or ""
                target = urllib.parse.urljoin(url, href)
                classes = (link.attrs.get("class") or "").split()
                if (target.startswith(SOURCE_URL) and target != SOURCE_URL
                        and target not in inventory
                        and "level_1" not in classes):
                    raise ValueError(f"Menu references missing page: {target}")
    headings = {clean(node.text()) for node in parser.root.nodes("h1")}
    bodies = list(parser.root.nodes("body"))
    canonical = {
        node.attrs.get("href") for node in parser.root.nodes("link")
        if (node.attrs.get("rel") or "").lower() == "canonical"
    }
    if len(headings) != 1 or "" in headings or len(bodies) != 1:
        raise ValueError("Expected unique native programme heading")
    ids = set(re.findall(
        r"\bpage-id-([1-9][0-9]*)\b", bodies[0].attrs.get("class") or ""
    ))
    if len(ids) != 1 or canonical != {url}:
        raise ValueError("Native programme ID/canonical mismatch")
    dates = set()
    for node in parser.root.nodes("script"):
        if node.attrs.get("type") != "application/ld+json":
            continue
        raw = "".join(part for part in node.parts if isinstance(part, str))
        try:
            data = json.loads(raw)
        except (ValueError, TypeError):
            raise ValueError(
                "Invalid native structured facts"
            ) from None
        graph = data.get("@graph", []) if isinstance(data, dict) else []
        if not isinstance(graph, list):
            raise ValueError("Invalid native structured graph")
        for item in graph:
            if not isinstance(item, dict):
                raise ValueError("Invalid native structured node")
            if item.get("@type") == "WebPage" and item.get("url") == url:
                value = item.get("datePublished")
                if value is not None:
                    try:
                        date = datetime.fromisoformat(
                            value.replace("Z", "+00:00")
                        )
                        if date.tzinfo is None:
                            raise ValueError("Unknown publication timezone")
                        dates.add(
                            date.astimezone(timezone.utc).isoformat()
                            .replace("+00:00", "Z")
                        )
                    except (ValueError, TypeError, AttributeError,
                            OverflowError):
                        raise ValueError(
                            "Invalid native publication date"
                        ) from None
    if len(dates) > 1:
        raise ValueError("Conflicting native publication dates")
    return (ids.pop(), headings.pop(), url, next(iter(dates), None),
            groups, categories)


def get_data(client):
    policy = client.check_access()
    client.check_robots(policy)
    errors = []
    first = parse_catalogue(client.get(SOURCE_URL, inventory=True)[0], errors)
    client.programmes = set(first)
    print("Catalogue", len(first))
    records = {}
    for url, (_, groups, categories) in sorted(first.items()):
        try:
            row = parse_programme(
                client.get(url)[0], url, groups, categories, first
            )
            if row[0] in records and records[row[0]] != row:
                raise ValueError("Conflicting programme ID")
            records[row[0]] = row
            print(row[0], row[1])
        except Blocked:
            raise
        except (ValueError, RuntimeError, OSError, HTTPException,
                LookupError, EOFError, zlib.error) as error:
            errors.append(f"{url}: {error}")
            if client.limiter.retry_at + 90 > (
                time.time() + client.limiter.collect_until - time.monotonic()
            ):
                raise
    last = parse_catalogue(client.get(SOURCE_URL, inventory=True)[0], errors)
    print("Closing catalogue", len(last), "HTTP responses", client.pages)
    if errors:
        raise RuntimeError(f"Incomplete programme scan: {errors[0]}")
    if first != last:
        raise RuntimeError("Catalogue changed between reads")
    return records.values()
