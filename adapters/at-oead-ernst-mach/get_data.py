"""Collect OeAD's Worldwide scholarship notices."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

WEBSITE = "https://studyinaustria.at/"
INVENTORY = WEBSITE + "en/news"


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
            raise RuntimeError("Publisher wait exceeds remaining job time")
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
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                if re.search(
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"cf-challenge|<(?:h1|title)[^>]*>\s*"
                    rb"(?:just a moment\.\.\.|request blocked|access denied|"
                    rb"log in|sign in)",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print("Retry after HTTP", status, path, flush=True)
            finally:
                limit.complete(inventory)


class News(HTMLParser):
    """Read the news cards, the forward link and the article's visible text."""

    def __init__(self, html):
        super().__init__()
        self.cards = {}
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
        classes = attrs.get("class", "").split()
        if tag == "html":
            self.language = attrs.get("lang", "")
        elif tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs["href"]
        elif tag == "a" and attrs.get("title") == "pagination.next":
            self.forward = attrs["href"]
            self.terminal = (
                self.forward == "#" and attrs.get("tabindex") == "-1"
            )
        elif tag == "a" and "news-item__title" in classes:
            self.field = tag
            self.link = urljoin(INVENTORY, attrs["href"])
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
            self.cards[self.link] = value
        elif tag == "h1":
            self.heading = value
        elif value:
            self.paragraphs.append(value)
        self.field = None
        self.parts.clear()


def inventory(client):
    url = INVENTORY
    cards = {}
    visited = set()
    while url:
        if url in visited:
            raise ValueError("Repeated news page")
        visited.add(url)
        page = News(client.get(url, inventory=True)[0])
        if (not page.cards or not page.forward
                or not page.cards.keys() - cards.keys()):
            raise ValueError("Incomplete news pagination")
        if page.forward == "#" and not page.terminal:
            raise ValueError("Unconfirmed final news page")
        if any(not title for title in page.cards.values()):
            raise ValueError("Unreadable news card")
        if any(cards[url] != page.cards[url]
               for url in cards.keys() & page.cards):
            raise ValueError("Conflicting news cards")
        print(urlsplit(url).path, len(visited), len(page.cards), "articles")
        cards.update(page.cards)
        url = None if page.terminal else urljoin(url, page.forward)
    return cards


def get_data(client, previous):
    """Revisit older calls even if the publisher has removed their cards."""
    cards = inventory(client)
    targets = {
        url for url, title in cards.items()
        if re.search(r"ernst[\s-]+mach", urlsplit(url).path + " " + title, re.I)
    }
    targets.update(row["url"] for row in previous)
    if not targets:
        raise ValueError("No Worldwide notices found in news inventory")
    notices = {}
    failures = []
    for url in sorted(targets):
        try:
            page = News(client.get(url)[0])
            if not page.heading or not page.paragraphs or not page.canonical:
                raise ValueError("Missing article identity")
            parts = urlsplit(page.canonical)
            if parts.scheme != "https" or parts.netloc != client.host:
                raise ValueError("Unexpected canonical origin")
            client.rules.check(page.canonical)
            if not re.search(r"world[\s-]*wide|weltweit", page.heading, re.I):
                if url not in cards or re.search(
                    r"world[\s-]*wide|weltweit", cards[url], re.I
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
        except Blocked:
            raise
        except (OSError, HTTPException, RuntimeError, ValueError) as error:
            print(urlsplit(url).path, type(error).__name__)
            failures.append(urlsplit(url).path)
    if failures:
        raise RuntimeError("Incomplete details: " + ", ".join(failures))
    if not notices:
        raise ValueError("No readable Worldwide notice")
    return notices
