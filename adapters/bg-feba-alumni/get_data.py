"""Read the public FEBA Alumni WordPress archive."""

import gzip
from http.client import HTTPException
import json
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request
import zlib

from common import http_access, rate_limit, robots

WEBSITE = "https://febalumni.org/"
API = WEBSITE + "wp-json/wp/v2/posts"
_CHALLENGE = re.compile(
    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
    rb"verify (?:that )?you are human|checking your browser|"
    rb"just a moment|captcha|login required)|"
    rb"cf-challenge|/cdn-cgi/challenge-platform/|"
    rb"<form\b[^>]*(?:login|captcha)|"
    rb"verify (?:that )?you are human|human verification",
    re.I,
)


class PublisherLimit(rate_limit.RateLimit):
    """Keep the publisher floors even when explicit quota headers apply."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory, timeout=90):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap
            )
        super().wait(inventory, timeout=timeout)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.retry_at = max(self.retry_at, now + self.robots_delay)
        if inventory:
            self.inventory_at = now
        if transport_error:
            self.backoff()

    def backoff(self):
        delay = 12.2 * 2 ** min(self.strikes, 6)
        self.strikes += 1
        self.retry_at = max(self.retry_at, time.time() + delay)
        self.learn_gap()

    def learn_gap(self):
        gap = min(60, 12.2 * 2 ** min(self.strikes, 6))
        self.physical_gap = max(self.physical_gap, gap)
        self.inventory_gap = max(self.inventory_gap, gap)


class Publisher(http_access.Client):
    """Inspect error bodies before retrying and never replay a failed read."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter = PublisherLimit()

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory, timeout=90)
            print(f"GET {request.selector} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                self.limiter.complete(inventory, transport_error=True)
                reason = error.reason if isinstance(error, URLError) else error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise
                continue
            status, headers = response.status, response.headers
            challenge = f"Publisher challenge at {request.selector}"
            refusal = None
            if status in (401, 403, 451):
                refusal = f"HTTP {status} at {request.selector}"
            elif headers.get("cf-mitigated", "").lower() == "challenge":
                refusal = challenge
            try:
                with response:
                    self.limiter.observe(status, headers)
                    if refusal:
                        raise robots.Blocked(refusal)
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                    if status != 200 or body.lstrip().startswith(b"<"):
                        if _CHALLENGE.search(body):
                            refusal = challenge
                            raise robots.Blocked(refusal)
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                if refusal:
                    raise robots.Blocked(refusal) from error
                if status == 429:
                    self.limiter.learn_gap()
                    raise RuntimeError(
                        f"HTTP 429 response failed at {request.selector}"
                    ) from error
                self.limiter.backoff()
                raise PageError(
                    f"Response read or close failed at {request.selector}"
                ) from error
            finally:
                self.limiter.complete(inventory)
            if status not in (408, 429) and not 500 <= status < 600:
                if inventory and status != 200 and not (
                    status in (301, 302, 303, 307, 308) and headers.get("Location")
                ):
                    raise PageError(f"HTTP {status}")
                return status, headers, body
            print(f"HTTP {status} at {request.selector}", flush=True)
            if status == 429:
                self.limiter.learn_gap()
            else:
                self.limiter.backoff()
            if attempt:
                if status != 429:
                    raise PageError(f"HTTP {status}")
                return status, headers, body


class PageError(RuntimeError):
    """A local inventory failure that permits scanning other known pages."""


def read_page(client, page):
    url = (
        f"{API}?per_page=100&page={page}"
        "&_fields=id,date_gmt,link,title,content"
    )
    try:
        body, headers = client.get(url, inventory=True)
    except (OSError, HTTPException, UnicodeError, LookupError) as error:
        raise PageError(type(error).__name__) from error
    try:
        items = json.loads(body)
    except (ValueError, RecursionError):
        items = None
    try:
        total = int(headers["X-WP-Total"])
        pages = int(headers["X-WP-TotalPages"])
    except (ValueError, TypeError, KeyError):
        return items, None, None
    if total < 0 or pages != (total + 99) // 100:
        return items, None, None
    return items, total, pages


def get_data(client, posts=None, window=None):
    """Require a consistent WordPress total and unique posts on every page."""
    if posts is None:
        posts = {}
    conflicts = set()
    failures = []
    page = 1
    expected = None
    pages = 1
    while page <= pages:
        if window is not None:
            window.check()
        try:
            items, total, reported_pages = read_page(client, page)
            if total is None:
                failures.append(f"API page {page}: invalid pagination")
            elif expected is None:
                expected = total
                pages = reported_pages
            elif total != expected:
                failures.append(f"API page {page}: inconsistent total")
            if not isinstance(items, list):
                raise PageError("Unreadable API response")
            protected = False
            page_ids = set()
            for post in items:
                if not isinstance(post, dict):
                    failures.append(f"API page {page}: invalid post")
                    continue
                key = post.get("id")
                content = post.get("content")
                if isinstance(content, dict) and content.get("protected"):
                    protected = True
                    if type(key) is int:
                        posts.pop(key, None)
                        conflicts.add(key)
                    continue
                if type(key) is not int or key <= 0:
                    failures.append(f"API page {page}: invalid post")
                elif not isinstance(content, dict):
                    posts.pop(key, None)
                    conflicts.add(key)
                    failures.append(f"API page {page}: invalid post")
                elif key in conflicts:
                    continue
                elif key in posts and posts[key] != post:
                    conflicts.add(key)
                    del posts[key]
                    failures.append(f"API page {page}: conflicting post {key}")
                else:
                    page_ids.add(key)
                    posts[key] = post
            if protected:
                raise robots.Blocked(f"Protected post on page {page}")
            if total is not None and len(page_ids) != min(
                100, total - 100 * (page - 1)
            ):
                failures.append(f"API page {page}: incomplete page")
            print(f"Page {page}/{pages}: {len(items)} posts, {expected} total")
        except PageError as error:
            failure = f"API page {page}: {error}"
            print(failure, flush=True)
            failures.append(failure)
        page += 1
    if expected is not None and len(posts) != expected:
        failures.append(f"Expected {expected} unique posts, read {len(posts)}")
    if failures:
        raise RuntimeError("; ".join(failures))
    return list(posts.values())
