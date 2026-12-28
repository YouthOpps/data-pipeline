"""Read the public WordPress pages inventory."""

import gzip
import html
import json
import re
from http.client import HTTPException
from time import monotonic, time
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common import timing
from common.rate_limit import _retry_delay
from common.http_access import Client, USER_AGENT
from common.robots import Blocked

HOME = "https://stipendiumplus.de/"
API = HOME + "wp-json/wp/v2/pages?per_page=100"


def challenge(body):
    """Match visible challenge screens, excluding JSON and script content."""
    if body.removeprefix(b"\xef\xbb\xbf").lstrip().startswith((b"{", b"[")):
        return False
    markup = re.sub(
        rb"<!--.*?-->|<(script|style|template)\b[^>]*>.*?</\1\s*>",
        b" ", body, flags=re.I | re.S)
    visible = b" ".join(re.sub(rb"<[^>]*>", b" ", markup).split())
    return bool(re.search(
        rb"verify (?:that )?you are human|checking your browser|"
        rb"just a moment\.\.\.|access denied|human verification|"
        rb"confirm (?:that )?you are human|prove you are human|"
        rb"verify you(?:'re| are) (?:a )?human|"
        rb"best.tigen sie,? dass sie ein mensch sind",
        visible, re.I))


class Publisher(Client):
    def _request(self, url, inventory):
        limit = self.limiter
        for attempt in range(2):
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.collect_until = self.end
            limit.wait(inventory)
            try:
                request = Request(url, headers={"User-Agent": USER_AGENT})
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (URLError, HTTPException, OSError):
                    if attempt:
                        raise
                    continue
                with response:
                    status, headers = response.status, response.headers
                    previous = limit.quota_interval or 0
                    until = limit.quota_until
                    limit.observe(status, headers)
                    if until > time():
                        limit.quota_interval = max(
                            previous, limit.quota_interval or 0)
                        limit.quota_until = max(until, limit.quota_until)

                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status}")
                    if status == 429:
                        if _retry_delay(headers.get("Retry-After")) is None:
                            # Keep the deadline representable by timing.apply.
                            delay = 1800 * 2 ** min(limit.strikes - 1, 28)
                            deadline = min(time() + delay, 253402300799)
                            limit.retry_at = max(limit.retry_at, deadline)
                        limit.physical_gap = max(limit.physical_gap, 24.4)
                        limit.inventory_gap = max(limit.inventory_gap, 60)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked("Publisher challenge")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
            finally:
                limit.complete(inventory)
                if inventory:
                    limit.inventory_at = time() + limit.inventory_gap
                limit.retry_at = max(limit.retry_at,
                                     time() + limit.physical_gap)

            if challenge(body):
                raise Blocked("Publisher challenge")
            if attempt or not (status == 429 or 500 <= status < 600):
                return status, headers, body
            if limit.retry_at - time() + 90 > self.end - monotonic():
                return status, headers, body


def start(*sources):
    client = Publisher(HOME)
    client.limiter.inventory_at = 0
    # Reserve ten minutes for timing upload and publication on Actions.
    client.end = monotonic() + 6 * 3600 - 600
    client.stage = "access"
    client.route = "/robots.txt"
    timing.apply(client.limiter, {"physical_gap": 12.2, "inventory_gap": 30},
                 *sources)
    return client


def get_data(client):
    if client.rules is None:
        response = client.check_access()
        client.stage = "robots"
        client.check_robots(response)
    client.route = "/wp-json/wp/v2/pages"
    page = 1
    rows = []
    while True:
        client.stage = f"collection page {page}"
        body, headers = client.get(f"{API}&page={page}", inventory=True)
        batch = json.loads(body)
        count = int(headers["X-WP-Total"])
        pages = int(headers["X-WP-TotalPages"])
        if page == 1:
            expected = count, pages
        if (count, pages) != expected or not batch:
            raise ValueError("Incomplete WordPress inventory")
        rows.extend(batch)
        print(f"Page {page}/{pages}: {len(batch)} pages")
        if page >= pages:
            break
        page += 1
    client.stage = "inventory reconciliation"
    return reconcile(rows, count)


def reconcile(rows, count):
    if len(rows) != count or len({r["id"] for r in rows}) != count:
        raise ValueError("Missing or repeated WordPress pages")
    result = {}
    for row in rows:
        url = row["link"]
        if not url.startswith(HOME) or url in result:
            raise ValueError("Invalid page address")
        content = row["content"]["rendered"]
        text = html.unescape(re.sub(r"<[^>]+>", " ", content))
        result[url] = " ".join(text.replace("\xad", "").split())
    return result
