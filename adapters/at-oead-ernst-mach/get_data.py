"""Collect OeAD's Worldwide scholarship notices."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

WEBSITE = "https://studyinaustria.at/"
INVENTORY = WEBSITE + "en/news"


class DeferredError(RuntimeError):
    """The publisher budget prevents further requests in this run."""


class Budget(RateLimit):
    """Keep request floors and defer waits beyond the Actions window."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0
    completed = 0

    def __init__(self):
        super().__init__()
        self.collect_until = float("inf")
        self.job_end = time.monotonic() + 6 * 3600

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        if self.quota_interval and time.time() < self.quota_until:
            self.retry_at = max(
                self.retry_at, self.completed + self.quota_interval
            )
        delay = self.retry_at - time.time()
        if delay > 0 and time.monotonic() + delay + 90 > self.job_end:
            raise DeferredError("Publisher wait exceeds remaining job time")
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        self.completed = time.time()
        self.retry_at = max(
            self.retry_at, self.completed + self.physical_gap,
            self.completed + self.robots_delay,
        )
        if inventory:
            self.inventory_at = self.completed + self.inventory_gap


class Publisher(Client):
    """Keep local timing floors even when the server also supplies a quota."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter = Budget()

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        for attempt in range(2):
            limit.wait(inventory)
            print("GET", path, "attempt", attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(
                        Request(url, headers={"User-Agent": USER_AGENT}),
                        timeout=90,
                    )
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"Connection failed at {path}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (
                        OSError, HTTPException, EOFError, zlib.error
                    ) as error:
                        if status == 429:
                            raise DeferredError(
                                f"HTTP 429 at {path}"
                            ) from error
                        raise RuntimeError(
                            f"Unreadable body at {path}"
                        ) from error
                if re.search(
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"cf-challenge|<(?:h1|title)[^>]*>\s*"
                    rb"(?:just a moment\.\.\.|request blocked|access denied|"
                    rb"log in|sign in)",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if attempt and status == 429:
                    raise DeferredError(f"HTTP 429 at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print("Retry after HTTP", status, path, flush=True)
            finally:
                limit.complete(inventory)


def news_url(base, href):
    """Resolve a publisher link without treating fragments as new pages."""
    href = href.strip() if isinstance(href, str) else ""
    if not href or href.startswith("#"):
        raise ValueError("Missing news link")
    url = urldefrag(urljoin(base, href)).url
    parts = urlsplit(url)
    if (parts.scheme != "https" or parts.netloc != urlsplit(WEBSITE).netloc
            or re.search(r"[\s\x00-\x1f\x7f]", url) or not url.isascii()):
        raise ValueError("Invalid news link")
    return url


class News(HTMLParser):
    """Read the news cards, the forward link and the article's visible text."""

    def __init__(self, html):
        super().__init__()
        self.cards = []
        self.forward = None
        self.terminal = False
        self.canonical = None
        self.language = ""
        self.heading = ""
        self.paragraphs = []
        self.field = None
        self.parts = []
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get("class") or "").split()
        if tag == "html":
            self.language = attrs.get("lang") or ""
        elif tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")
        elif tag == "a" and attrs.get("title") == "pagination.next":
            self.forward = attrs.get("href")
            self.terminal = (
                self.forward == "#" and attrs.get("tabindex") == "-1"
            )
        elif tag == "a" and "news-item__title" in classes:
            self.field = tag
            self.link = attrs.get("href")
        elif tag in ("h1", "p"):
            self.field = tag

    def handle_data(self, data):
        if self.field:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != self.field:
            return
        value = " ".join("".join(self.parts).split())
        if tag == "a":
            self.cards.append((self.link, value))
        elif tag == "h1":
            self.heading = value
        elif value:
            self.paragraphs.append(value)
        self.field = None
        self.parts.clear()


def read_page(client, url, failures, inventory=False):
    """Record a local read failure while propagating publisher-wide stops."""
    try:
        html, _ = client.get(url, inventory=inventory)
        return News(html)
    except (Blocked, DeferredError):
        raise
    except (
        OSError, HTTPException, RuntimeError, ValueError, LookupError
    ) as error:
        failures.append(f"{urlsplit(url).path}: {type(error).__name__}")
        return None


def inventory(client, failures):
    url = INVENTORY
    cards = {}
    visited = set()
    while url:
        if url in visited:
            failures.append("Repeated news page")
            break
        visited.add(url)
        page = read_page(client, url, failures, inventory=True)
        if page is None:
            break
        print(urlsplit(url).path, len(visited), len(page.cards), "articles")
        if not page.cards:
            failures.append(f"Empty news page {len(visited)}")
        for href, title in page.cards:
            try:
                link = news_url(INVENTORY, href)
            except ValueError:
                failures.append(f"Invalid card on news page {len(visited)}")
                continue
            titles = cards.setdefault(link, set())
            if not title or (titles and title not in titles):
                failures.append(
                    f"Unreadable or conflicting card {urlsplit(link).path}"
                )
            titles.add(title)
        if page.terminal:
            break
        try:
            url = news_url(url, page.forward)
        except ValueError:
            failures.append(f"Invalid continuation on news page {len(visited)}")
            break
    return cards


def get_data(client, previous):
    """Revisit older calls even if the publisher has removed their cards."""
    failures = []
    cards = inventory(client, failures)
    targets = {
        url for url, titles in cards.items()
        if re.search(r"ernst[\s-]+mach", urlsplit(url).path, re.I)
        or any(re.search(r"ernst[\s-]+mach", title, re.I) for title in titles)
    }
    for row in previous:
        try:
            targets.add(news_url(WEBSITE, row["url"]))
        except (KeyError, ValueError):
            failures.append("Invalid previous notice URL")
    if not targets and not failures:
        raise ValueError("No Worldwide notices found in news inventory")
    notices = {}
    for url in sorted(targets):
        page = read_page(client, url, failures)
        if page is None:
            continue
        try:
            if not page.heading or not page.paragraphs or not page.canonical:
                raise ValueError("Missing article identity")
            parts = urlsplit(page.canonical)
            if parts.scheme != "https" or parts.netloc != client.host:
                raise ValueError("Unexpected canonical origin")
            client.rules.check(page.canonical)
            if not re.search(r"world[\s-]*wide|weltweit", page.heading, re.I):
                if url not in cards or any(
                    re.search(r"world[\s-]*wide|weltweit", title, re.I)
                    for title in cards[url]
                ):
                    raise ValueError("Unconfirmed Worldwide identity")
                print("Other programme", urlsplit(url).path)
                continue
            if page.language.split("-")[0].lower() != "en":
                raise ValueError("Expected English scholarship notice")
            if (page.canonical in notices
                    and notices[page.canonical].heading != page.heading):
                raise ValueError("Conflicting canonical notice")
            notices[page.canonical] = page
        except ValueError as error:
            failures.append(f"{urlsplit(url).path}: {error}")
    if failures:
        print("Incomplete collection", *failures, sep="\n")
        raise RuntimeError("Incomplete collection: " + ", ".join(failures))
    if not notices:
        raise ValueError("No readable Worldwide notice")
    return notices
