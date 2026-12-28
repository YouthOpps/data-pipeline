"""Read the public FEBA Alumni WordPress archive."""

import gzip
from http.client import HTTPException
import json
import os
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

WEBSITE = "https://febalumni.org/"
API = WEBSITE + "wp-json/wp/v2/posts"


class PublisherLimit(RateLimit):
    """Keep the publisher floors even when explicit quota headers apply."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self):
        super().__init__()
        self.collect_until = float("inf")
        if os.getenv("GITHUB_ACTIONS") == "true":
            start = float(os.environ["FEBA_STARTED"])
            remaining = start + 6 * 3600 - time.time()
            self.collect_until = time.monotonic() + remaining

    def wait(self, inventory):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap
            )
        self.collect_until = min(self.collect_until, time.monotonic() + 21600)
        super().wait(inventory)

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


class Publisher(Client):
    """Inspect error bodies before retrying and never replay a failed read."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter = PublisherLimit()

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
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
            try:
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {request.selector}")
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
            except (OSError, HTTPException, EOFError) as error:
                self.limiter.backoff()
                raise RuntimeError(
                    f"Response read or close failed at {request.selector}"
                ) from error
            finally:
                self.limiter.complete(inventory)
            challenge = headers.get("cf-mitigated", "").lower() == "challenge"
            inspect_body = status != 200 or body.lstrip().startswith(b"<")
            if challenge or (inspect_body and re.search(
                rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
                rb"verify (?:that )?you are human|checking your browser|"
                rb"just a moment|captcha|login required)|"
                rb"cf-challenge|/cdn-cgi/challenge-platform/|"
                rb"<form\b[^>]*(?:login|captcha)|"
                rb"verify (?:that )?you are human|human verification",
                body, re.I
            )):
                raise Blocked(f"Publisher challenge at {request.selector}")
            if status != 429 and not 500 <= status < 600:
                return status, headers, body
            print(f"HTTP {status} at {request.selector}", flush=True)
            if status == 429:
                self.limiter.learn_gap()
            else:
                self.limiter.backoff()
            if attempt:
                return status, headers, body


def get_data(client):
    """Require a consistent WordPress total and unique posts on every page."""
    posts = {}
    page = 1
    while True:
        url = (
            f"{API}?per_page=100&page={page}"
            "&_fields=id,date_gmt,link,title,content"
        )
        body, headers = client.get(url, inventory=True)
        try:
            items = json.loads(body)
            total = int(headers["X-WP-Total"])
            pages = int(headers["X-WP-TotalPages"])
        except (ValueError, TypeError) as error:
            raise RuntimeError(f"Unreadable API page {page}") from error
        if page == 1:
            expected = total
        if (total != expected or pages != (total + 99) // 100
                or not isinstance(items, list)
                or len(items) != min(100, total - len(posts))):
            raise RuntimeError(f"Incomplete WordPress inventory on page {page}")
        for post in items:
            key = post["id"]
            if type(key) is not int or key in posts:
                raise RuntimeError(f"Invalid or duplicate post on page {page}")
            if post["content"].get("protected"):
                raise Blocked(f"Protected post on page {page}")
            posts[key] = post
        print(f"Page {page}/{pages}: {len(items)} posts, {total} total")
        if len(posts) == total:
            return list(posts.values())
        page += 1
