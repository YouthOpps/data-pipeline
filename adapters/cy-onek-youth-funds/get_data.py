"""Collect the Youth Board of Cyprus programme and notice inventories."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.robots import Blocked

WEBSITE_URL = "https://youthfunds.onek.org.cy/en/"


class Publisher(Client):
    """Use one budget for the WordPress API, HTML and calendar POST."""

    def __init__(self):
        super().__init__(WEBSITE_URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        # Only the Actions job window limits waits, not a local scan timeout.
        self.limiter.collect_until = time.monotonic() + 6 * 3600

    def _request(self, url, inventory, data=None):
        path = urllib.parse.urlsplit(url).path
        request = Request(url, data=data, headers={"User-Agent": USER_AGENT})
        limit = self.limiter
        for attempt in range(2):
            limit.robots_delay = max(self.rules.delay if self.rules else 0,
                                     limit.physical_gap)
            if inventory:
                limit.retry_at = max(limit.retry_at,
                                     limit.inventory_at + limit.inventory_gap)
            limit.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self.backoff(30)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}") from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status == 429:
                        self.backoff(0)
                        if not headers.get("Retry-After"):
                            delay = 1800 * 2 ** (limit.strikes - 1)
                            limit.retry_at = max(limit.retry_at,
                                                 time.time() + delay)
                    if (status in (401, 403, 451)
                            or headers.get("cf-mitigated") == "challenge"):
                        raise Blocked(f"Refused {path} (HTTP {status})")
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (EOFError, OSError, HTTPException,
                            zlib.error) as error:
                        self.backoff(30)
                        raise RuntimeError(
                            f"{path}: {type(error).__name__}") from error
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(limit.retry_at, now + limit.robots_delay,
                                     now + (limit.quota_interval or 0))
                if inventory:
                    limit.inventory_at = now
            if data is not None or status != 200:
                print(f"HTTP {status} {path}", flush=True)
            if re.search(
                    rb"(?i)(?:<title[^>]*>\s*(?:access denied|just a moment|"
                    rb"request blocked|attention required)|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"challenge-platform/|<form[^>]+id=.loginform)",
                    body):
                raise Blocked(f"Publisher challenge at {path}")
            if status != 429 and not 500 <= status < 600:
                return status, headers, body
            if status != 429:
                self.backoff(30)
            if attempt:
                raise RuntimeError(f"HTTP {status} at {path}")

    def backoff(self, seconds):
        limit = self.limiter
        limit.physical_gap = max(limit.physical_gap,
                                 min(60, limit.physical_gap * 2))
        limit.inventory_gap = max(limit.inventory_gap,
                                  min(90, limit.inventory_gap * 2))
        limit.retry_at = max(limit.retry_at, time.time() + seconds)

    def listing(self, body, page):
        url = WEBSITE_URL + "em-ajax/get_listings/"
        self.rules.check(url)
        status, _, data = self._request(
            url, True, calendar_parameters(body, page))
        if status != 200:
            raise RuntimeError(f"Calendar page {page}: HTTP {status}")
        return json.loads(data)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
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
        raise AdapterError("Expected one " + description)
    return values[0]


class AdapterError(ValueError):
    """Incomplete or ambiguous publisher content."""


def document_root(text):
    if not re.search(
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


def links(root, base, failures=None):
    for node in nodes(root, "a"):
        href = node.attrs.get("href", "")
        if href and href.strip():
            try:
                target = urllib.parse.urljoin(base, href)
            except ValueError:
                if failures is None:
                    raise
                failures.append(f"Invalid link at {base}")
                continue
            yield node.text(), target


def calendar_parameters(body, page):
    """Read current public form values; do not bind rotating nonces."""
    root = document_root(body)
    form = one([node for node in nodes(root, "form")
                if node.attrs.get("id") == "event_filters"], "event form")
    values = [(node.attrs["name"], node.attrs.get("value", ""))
              for node in nodes(form, "input") if node.attrs.get("name")]
    nonce = dict(values).get("wpem_filter_nonce")
    if not nonce:
        raise AdapterError("Missing public calendar nonce")
    return urllib.parse.urlencode([
        ("lang", ""), ("search_keywords", ""), ("search_location", ""),
        ("search_datetimes[]", ""), ("per_page", "10"),
        ("orderby", "meta_value"), ("order", "ASC"), ("page", str(page)),
        ("event_online", ""), ("show_pagination", "false"),
        ("form_data", urllib.parse.urlencode(values)),
        ("wpem_filter_nonce", nonce),
    ]).encode()


def material_root(body):
    return one(nodes(document_root(body), "div", "lendiz-content-wrapper"),
               "official material content region")


def api_pages(client, name, collect, failures):
    """Require the full WordPress collection, including its advertised total."""
    found = {}
    page, pages, total = 0, 1, None
    while page < pages:
        page += 1
        url = WEBSITE_URL + f"wp-json/wp/v2/{name}?per_page=100"
        if page > 1:
            url += f"&page={page}"
        route = f"{name} page {page}"
        response = collect(lambda: client.get(url, inventory=True), route)
        if response is None:
            continue
        body, headers = response
        last = pages
        try:
            last = int(headers["X-WP-TotalPages"])
            count = int(headers["X-WP-Total"])
        except (KeyError, ValueError):
            failures.append(f"Invalid totals for {route}")
        else:
            if total is not None and (count != total or last != pages):
                failures.append(f"Changed totals for {route}")
            total = count
        pages = max(pages, last)
        rows = collect(lambda: json.loads(body), route)
        if not isinstance(rows, list) or (not rows and page < pages):
            failures.append(f"Invalid {route}")
            continue
        print(f"{route}/{pages}: {len(rows)}")
        for row in rows:
            if not isinstance(row, dict) or type(row.get("id")) is not int:
                failures.append(f"Invalid item on {route}")
                continue
            key = row["id"]
            if found.setdefault(key, row) != row:
                failures.append(f"Conflicting {name} item {key}")
    if len(found) != total:
        failures.append(f"Incomplete {name} collection")
    return list(found.values())


def archive_links(html, failures):
    base = WEBSITE_URL + "nea-anakoinoseis/"
    pending = [base]
    seen, notices = set(), set()
    while pending:
        url = pending.pop(0)
        seen.add(url)
        root = html(url, inventory=True)
        if root is None:
            continue
        cards = nodes(root, "div", "blog-inner")
        if not cards:
            failures.append("Missing announcements at " + url)
        print(f"Archive page {len(seen)}: {len(cards)} notices")
        for card in cards:
            targets = {target for title in nodes(card, "div", "entry-title")
                       for _, target in links(title, url, failures)}
            if len(targets) != 1:
                failures.append("Ambiguous announcement at " + url)
                continue
            notices.update(targets)
        for _, target in links(root, url, failures):
            if (re.fullmatch(re.escape(base) + r"page/\d+/", target)
                    and target not in seen and target not in pending):
                pending.append(target)
    return notices


def programme_links(body, failures):
    urls = {url for _, url in links(material_root(body), WEBSITE_URL, failures)
            if re.fullmatch(re.escape(WEBSITE_URL) + r"services/[^/]+/", url)}
    if not urls:
        raise AdapterError("No funding programmes discovered")
    return sorted(urls)


def notice_data(posts, categories, archive):
    labels = {row["id"]: row["name"].strip().casefold()
              for row in categories}
    notices = {}
    for post in posts:
        url = post["link"]
        title = PublisherHTML(post["title"]["rendered"]).root.text()
        body = PublisherHTML(post["content"]["rendered"]).root
        if post["content"]["protected"]:
            raise Blocked("Login required for an announcement")
        if not title or not body.text():
            raise AdapterError("Unreadable notice: " + url)
        kinds = {labels[i] for i in post["categories"]}
        notices[url] = (title, body, kinds, post["date"])
    if notices.keys() != archive or len(posts) != len(notices):
        raise AdapterError("Announcement API and archive differ")
    return notices


def calendar_links(client, body, collect, failures):
    """Page the public listing until the publisher explicitly returns empty."""
    found = set()
    page, last = 0, 1
    while page < last:
        page += 1
        route = f"Calendar page {page}"
        result = collect(lambda: client.listing(body, page), route)
        if result is None:
            continue
        if not isinstance(result, dict):
            failures.append(f"Invalid {route}")
            continue
        advertised = result.get("max_num_pages")
        if type(advertised) is int:
            last = max(last, advertised)
        if not isinstance(result.get("html"), str):
            failures.append(f"Invalid {route}")
            continue
        root = PublisherHTML(result["html"]).root
        urls = {url for _, url in links(root, WEBSITE_URL, failures)
                if "/ekdilosi/" in url}
        print(f"Calendar page {page}: {len(urls)} events")
        if result.get("found_events") is False:
            if urls or advertised != 0 or page < last:
                failures.append("Inconsistent empty calendar page")
        elif result.get("found_events") is not True or urls <= found:
            failures.append("Calendar pagination did not advance")
        else:
            # A productive page warrants the next request until explicit empty.
            last = max(last, page + 1)
        found.update(urls)
    return sorted(found)


def get_data(client):
    """Finish independent pages before reporting an incomplete inventory."""
    failures = []

    def collect(operation, route):
        try:
            return operation()
        except Blocked:
            raise
        except (ValueError, KeyError, OSError, HTTPException,
                RuntimeError) as error:
            print(f"Failed {route}: {type(error).__name__}")
            if isinstance(error, (AdapterError, RuntimeError)):
                print(error)
            failures.append(route)
            return None

    def html(url, inventory=False):
        return collect(lambda: material_root(client.get(url, inventory)[0]),
                       urllib.parse.urlsplit(url).path)

    posts = api_pages(client, "posts", collect, failures)
    categories = api_pages(client, "categories", collect, failures)
    archive = archive_links(html, failures)
    directory = WEBSITE_URL + "programmata/"
    urls = collect(
        lambda: programme_links(client.get(directory, True)[0], failures),
        directory)
    programmes = {url: html(url, True) for url in urls or []}
    calendar = WEBSITE_URL + "imerologio-draseon/"
    events = collect(
        lambda: calendar_links(client, client.get(calendar, True)[0],
                               collect, failures), calendar)
    details = {url: html(url) for url in events or []}
    if failures:
        raise AdapterError("Incomplete inventory: " + ", ".join(failures))
    notices = notice_data(posts, categories, archive)
    print(f"Reconciled {len(notices)} API notices with the archive")
    return programmes, notices, details
