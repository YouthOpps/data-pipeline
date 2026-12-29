"""Collect the commission's own award directories and details."""

import gzip
import html.parser
from http.client import HTTPException
import json
import re
import ssl
import time
import urllib.parse
import zlib
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import _retry_delay
from common.robots import Blocked

SOURCE_ID = "be-fulbright-belgium-luxembourg"
WEBSITE_URL = "https://www.fulbright.be/"
SOURCE_URL = WEBSITE_URL + "grants-for-belgian-and-luxembourgish-citizens/"
INCOMING = WEBSITE_URL + "grants-for-american-citizens/"
PARTNERS = SOURCE_URL + "fulbright-partner-awards/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "BE"
PUBLISHER_TYPE = "commission"
ATTRIBUTION = "Fulbright Commission for Belgium and Luxembourg"


class IsolatedRefusal(Blocked):
    """An unexplained HTTP refusal stops this run without a permanent lock."""


class PageFailure(RuntimeError):
    """A single unavailable page, distinct from a publisher-wide stop."""


class Publisher(Client):
    """Apply the commission's minimum gaps even with explicit rate headers."""

    def __init__(self, job_deadline=None):
        super().__init__(WEBSITE_URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        self.limiter.collect_until = float("inf")
        if job_deadline is not None:
            self.limiter.collect_until = job_deadline

    def backoff(self):
        limit = self.limiter
        limit.physical_gap += min(5, max(0, 60 - limit.physical_gap))
        limit.retry_at = max(limit.retry_at, time.time() + limit.physical_gap)

    def _request(self, url, inventory):
        limit = self.limiter
        limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
        if inventory:
            limit.retry_at = max(limit.retry_at, limit.inventory_at)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urllib.parse.urlsplit(url).path
        for attempt in range(2):
            limit.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (
                        error.reason if isinstance(error, URLError) else error
                    )
                    self.backoff()
                    if isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"Connection failed at {path}"
                        ) from error
                    if attempt:
                        raise PageFailure(
                            f"Connection failed at {path}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    limit.observe(status, headers)
                    if status == 429 and _retry_delay(
                        headers.get("Retry-After")
                    ) is None:
                        limit.retry_at = max(
                            limit.retry_at, time.time() + 1800 * 2 ** (
                                limit.strikes - 1
                            )
                        )
                    if headers.get("WWW-Authenticate"):
                        raise Blocked(f"Authentication required at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    try:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b"):
                            body = gzip.decompress(body)
                    except (
                        OSError, EOFError, HTTPException, zlib.error
                    ) as error:
                        if status != 200 or isinstance(error, ssl.SSLError):
                            raise
                        self.backoff()
                        if attempt:
                            raise PageFailure(
                                f"Unreadable response at {path}"
                            ) from error
                        continue
                    if re.search(
                        rb"<(?:title|h1)[^>]*>\s*(?:Just a moment|"
                        rb"Verify you are human|"
                        rb"Checking your browser)|"
                        rb"cf-challenge|/cdn-cgi/challenge-platform/|"
                        rb"verify (?:that )?you are human|captcha required|"
                        rb"<form[^>]*id=[\x22\x27]loginform",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if re.search(
                        rb"(?:authentication|login|sign[ -]in) "
                        rb"(?:is )?required|"
                        rb"(?:please|must) (?:log|sign) in|"
                        rb"(?:log|sign) in to (?:continue|access|view)",
                        body, re.I,
                    ):
                        raise Blocked(f"Login required at {path}")
                    if status in (401, 403, 451):
                        notice = PublicHtml(body.decode("utf-8", "replace"))
                        check_policy(clean_text(notice.root.text()))
                        raise IsolatedRefusal(f"HTTP {status} at {path}")
                    if re.search(
                        rb"<(?:title|h1)[^>]*>\s*"
                        rb"(?:Access denied|Request blocked)",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher refusal at {path}")
                if status in (301, 302, 303, 307, 308) and re.search(
                    r"/(?:wp-login\.php|login|sign-in)(?:[/?#]|$)",
                    headers.get("Location", ""), re.I,
                ):
                    raise Blocked(f"Login required at {path}")
                if status == 429 or 500 <= status < 600:
                    self.backoff()
                    if not attempt:
                        continue
                if inventory and (status in (404, 410) or 500 <= status < 600):
                    raise PageFailure(f"HTTP {status} at {path}")
                return status, headers, body
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(limit.retry_at, now + limit.robots_delay)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap
                print(path, now, limit.retry_at, flush=True)


class AdapterError(ValueError):
    """Incomplete or ambiguous award evidence."""


class Element:
    """Retain visible publisher text, native IDs and literal links."""

    def __init__(self, tag, attrs=None, parent=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.parent = parent
        self.children = []

    def text(self):
        if self.tag in {"script", "style", "noscript"}:
            return ""
        return " ".join(
            child.text() if isinstance(child, Element) else child
            for child in self.children
        )

    def find(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Element):
                result.extend(child.find(predicate))
        return result


class PublicHtml(html.parser.HTMLParser):
    """Parse public HTML without JavaScript, assets or external entities."""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Element("root")
        self.stack = [self.root]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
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
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, value):
        self.stack[-1].children.append(value)


def clean_text(value):
    return " ".join(html.unescape(value).split())


def own_url(value):
    parsed = urllib.parse.urlsplit(value)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "www.fulbright.be"
        or parsed.username
        or parsed.password
        or parsed.query
    ):
        raise AdapterError("Unreviewed publisher URL")
    return urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, "", "")
    )


def literal_links(page):
    return list(
        dict.fromkeys(
            urllib.parse.urljoin(page["url"], n.attrs["href"])
            for n in page["root"].find(lambda n: n.tag == "a")
            if n.attrs.get("href")
        )
    )


def check_policy(value):
    """Review crawler restrictions separately from visitor privacy terms."""
    if re.search(
        r"(?:automated|scrap(?:ing|er)|crawling|data mining).{0,160}"
        r"(?:prohibit|not permitted|not allowed|prior written permission)",
        value,
        re.I,
    ):
        raise Blocked("Publisher automation conditions require review")


def read_pages(client):
    """Read the public WordPress pages collection to its declared end."""
    endpoint = WEBSITE_URL + "wp-json/wp/v2/pages?per_page=100"
    rows = []
    missing = []
    expected = None
    number = 1
    while expected is None or number <= expected[1]:
        try:
            text, headers = client.get(
                f"{endpoint}&page={number}", inventory=True
            )
            try:
                total = int(headers["X-WP-Total"])
                count = int(headers["X-WP-TotalPages"])
            except (TypeError, ValueError) as error:
                raise PageFailure("Invalid WordPress pagination") from error
        except (PageFailure, UnicodeDecodeError) as error:
            if expected is None:
                raise AdapterError(
                    f"Cannot establish inventory: {error}"
                ) from error
            print(f"WP page {number} unavailable: {error}")
            missing.append(number)
            number += 1
            continue
        if expected and expected != (total, count):
            raise AdapterError("WordPress page inventory changed")
        expected = total, count
        try:
            chunk = json.loads(text)
        except json.JSONDecodeError:
            chunk = None
        if not isinstance(chunk, list) or not chunk:
            print(f"WP page {number} empty or unreadable")
            missing.append(number)
        else:
            rows.extend(chunk)
            print(f"WP page {number}/{count}, {len(chunk)} entries")
        number += 1
    if missing:
        raise AdapterError(f"Missing WordPress inventory pages: {missing}")
    if len(rows) != total or len({row["id"] for row in rows}) != total:
        raise AdapterError("Missing or repeated WordPress pages")
    return rows


def parse_page(client, row):
    """Read the rendered WordPress content and its actual application links."""
    url = row["link"]
    client.rules.check(url)
    content = row["content"]
    if content["protected"]:
        raise Blocked(f"Protected publisher page {url}")
    root = PublicHtml(content["rendered"]).root
    title = clean_text(row["title"]["rendered"])
    value = clean_text(root.text())
    if re.match(
        r"(?:Access denied|Log in to continue|Verify you are human)\b",
        value, re.I,
    ):
        raise Blocked(f"Publisher challenge at {url}")
    if not title or not value:
        raise AdapterError(f"Incomplete page {url}")
    native = str(row["id"])
    if not root.find(
        lambda node: node.attrs.get("data-elementor-id") == native
    ):
        raise AdapterError(f"Unmatched WordPress content at {url}")
    return dict(native=native, title=title, url=url, root=root, text=value)


def parse_inventory(client, rows):
    """Resolve directory links against the full API, including moved awards."""
    directories = (SOURCE_URL, INCOMING, PARTNERS)
    index = {}
    for row in rows:
        key = own_url(row["link"]).rstrip("/")
        if key in index:
            raise AdapterError(f"Duplicate URL {key}")
        index[key] = row
    for name in ("privacy-policy", "cookie-policy"):
        url = WEBSITE_URL + name
        if url in index:
            client.rules.check(url)
            content = index[url]["content"]
            if content["protected"]:
                raise Blocked(f"Protected publisher policy {url}")
            root = PublicHtml(content["rendered"]).root
            check_policy(clean_text(root.text()))

    directory_keys = {url.rstrip("/") for url in directories}
    pages = {
        url: parse_page(client, index[url.rstrip("/")]) for url in directories
    }
    linked = {}
    for directory, page in pages.items():
        targets = set()
        for link in literal_links(page):
            parts = urllib.parse.urlsplit(link)
            if parts.hostname != client.host:
                continue
            if parts.path.startswith("/wp-content/uploads/"):
                continue
            key = own_url(link).rstrip("/")
            if key in directory_keys:
                continue
            if key not in index:
                raise AdapterError(f"Unresolved directory link {key}")
            if key in linked and linked[key] != directory:
                raise AdapterError(f"Ambiguous directory assignment {key}")
            linked[key] = directory
            targets.add(key)
        print(directory, len(targets), "linked details")
    for key in index:
        if key in linked or key in directory_keys:
            continue
        for directory in (PARTNERS, SOURCE_URL, INCOMING):
            if key.startswith(directory):
                linked[key] = directory
                print("Additional published page", key)
                break
    details = []
    for key, directory in linked.items():
        page = parse_page(client, index[key])
        page["directory"] = directory
        page["calls"] = []
        for anchor in page["root"].find(lambda node: node.tag == "a"):
            href = anchor.attrs.get("href")
            if not href:
                continue
            link = urllib.parse.urljoin(page["url"], href)
            parts = urllib.parse.urlsplit(link)
            if parts.hostname != client.host:
                continue
            target = urllib.parse.urlunsplit(
                (parts.scheme, parts.netloc, parts.path, "", "")
            ).rstrip("/")
            if target in linked or target in directory_keys:
                continue
            if not re.search(
                r"\b(?:apply|application|call|competition|deadline)\b",
                clean_text(anchor.text()) + " " + parts.path.replace("-", " "),
                re.I,
            ):
                continue
            if parts.path.startswith("/wp-content/uploads/"):
                client.rules.check(link)
                continue
            if target not in index:
                raise AdapterError(f"Unresolved call information at {target}")
            page["calls"].append(parse_page(client, index[target]))
        details.append(page)
    return pages, details


def get_data(client):
    """Collect all public award pages in one paginated API inventory."""
    return parse_inventory(client, read_pages(client))
