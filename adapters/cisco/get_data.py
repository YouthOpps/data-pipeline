"""Collect Cisco's global English inventory and current job details."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import json
import os
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import Request
from xml.etree import ElementTree

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

SOURCE_URL = "https://careers.cisco.com/global/en/sitemap_index.xml"
WEBSITE_URL = "https://careers.cisco.com/global/en/entry-level-careers"
ENTRY_URL = "https://careers.cisco.com/global/en/entry-level-jobs"
HOST = "careers.cisco.com"


class Pacing(RateLimit):
    """Keep Cisco's floors even when a short explicit wait is supplied."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self):
        super().__init__()
        self.collect_until = float("inf")
        if os.environ.get("GITHUB_ACTIONS") == "true":
            self.collect_until = time.monotonic() + 6 * 3600

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at +
                                self.inventory_gap)
        if self.retry_at - time.time() >= 6 * 3600:
            raise RuntimeError(f"Publisher deferred until {self.retry_at}")
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(self.retry_at, now + max(
            self.physical_gap, self.robots_delay, self.quota_interval or 0))
        print("Completed", now, "next", self.retry_at, flush=True)

    def backoff(self):
        self.retry_at = max(self.retry_at, time.time() +
                            30 * 2 ** min(self.strikes, 6))
        self.strikes += 1
        self.physical_gap = max(self.physical_gap, min(
            30, 12.2 * 1.5 ** min(self.strikes, 3)))
        self.inventory_gap = max(self.inventory_gap, self.physical_gap)


class Cisco(Client):
    """Read error bodies before retrying and never replay a failed read."""

    def __init__(self):
        super().__init__(WEBSITE_URL)
        self.limiter = Pacing()

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            print("GET", path, "attempt", attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    self.limiter.backoff()
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} connection: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451) or headers.get(
                            "cf-mitigated") == "challenge":
                        raise Blocked(f"HTTP {status} refusal at {path}")
                    if status == 429:
                        self.limiter.physical_gap = max(
                            self.limiter.physical_gap, 30)
                    elif 500 <= status < 600:
                        self.limiter.backoff()
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                if re.search(
                    rb"<(?:title|h1)\b[^>]*>\s*(?:just a moment|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"access denied|request blocked|unusual traffic|"
                    rb"enable cookies to continue|sign in|log in)|"
                    rb"/cdn-cgi/challenge-platform/", body, re.I
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if status in (429, 503) and re.search(
                        rb"access denied|verify (?:that )?you are human|"
                        rb"request blocked|checking your browser|captcha",
                        body, re.I):
                    raise Blocked(f"Publisher challenge at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print("HTTP", status, path, "retry after",
                      self.limiter.retry_at, flush=True)
            except (OSError, HTTPException) as error:
                self.limiter.backoff()
                raise RuntimeError(
                    f"{path} response: {type(error).__name__}"
                ) from error
            finally:
                self.limiter.complete(inventory)


def canonical_job(url):
    parsed = urlsplit(url)
    match = re.fullmatch(
        r"/global/en/job/CISCISGLOBAL([1-9][0-9]*)EXTERNALENGLOBAL/([^/]+)",
        parsed.path,
    )
    if (parsed.scheme != "https" or parsed.netloc != HOST or not match or
            parsed.query or parsed.fragment):
        raise ValueError("Unrecognized Cisco job identity")
    return match[1]


def youth_title(value):
    return bool(re.search(
        r"(?:^|[^a-z])(?:intern(?:ship)?|graduate|new[ -]grad(?:uate)?|"
        r"apprentice(?:ship)?|co[ -]op)(?:[^a-z]|$)", value, re.I))


def locations(client, url, kind):
    text, _ = client.get(url, inventory=True)
    root = ElementTree.fromstring(text)
    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    child = namespace + ("sitemap" if kind == "sitemapindex" else "url")
    entries = []
    for item in root:
        nodes = item.findall(namespace + "loc")
        if item.tag != child or len(nodes) != 1 or not nodes[0].text:
            raise ValueError("Invalid Cisco sitemap entry")
        entries.append(nodes[0].text.strip())
    if (root.tag != namespace + kind or not entries or
            len(entries) != len(set(entries))):
        raise ValueError("Invalid Cisco sitemap")
    print(url, len(entries), flush=True)
    return entries


def catalog(client):
    partitions = locations(client, SOURCE_URL, "sitemapindex")
    urls = set()
    jobs = {}
    for partition in partitions:
        if not re.fullmatch(
                r"https://careers\.cisco\.com/global/en/sitemap\d+\.xml",
                partition):
            raise ValueError("Unexpected Cisco sitemap partition")
        for url in locations(client, partition, "urlset"):
            parsed = urlsplit(url)
            if (parsed.scheme != "https" or parsed.netloc != HOST or
                    parsed.query or parsed.fragment or
                    not (parsed.path == "/global/en" or
                         parsed.path.startswith("/global/en/"))):
                raise ValueError("Unexpected Cisco sitemap destination")
            if url in urls:
                continue
            urls.add(url)
            if parsed.path.startswith("/global/en/job/"):
                key = canonical_job(url)
                if key in jobs:
                    raise ValueError("Conflicting Cisco job URLs")
                jobs[key] = url
    if not jobs:
        raise ValueError("No identifiable Cisco jobs")
    print("Unique URLs", len(urls), "jobs", len(jobs), flush=True)
    return partitions, urls, jobs


class Pagination(HTMLParser):
    """Follow only the publisher's advertised next link."""

    def __init__(self, text):
        super().__init__()
        self.next = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "next":
            if self.next or not attrs.get("href"):
                raise ValueError("Ambiguous Cisco search pagination")
            self.next = attrs["href"]


def entry_pass(client, jobs):
    """Read one complete sequence of advertised search pages."""
    url = ENTRY_URL
    visited = set()
    selected = set()
    rows = 0
    expected = None
    while url:
        if url in visited or url.split("?")[0] != ENTRY_URL:
            raise ValueError("Unexpected Cisco search pagination")
        visited.add(url)
        text, _ = client.get(url, inventory=True)
        match = re.search(r"phApp\.ddo\s*=\s*", text)
        if not match:
            raise ValueError("Missing Cisco search data")
        data = json.JSONDecoder().raw_decode(text[match.end():])[0]
        result = data["eagerLoadRefineSearch"]
        items = result["data"]["jobs"]
        if result["status"] != 200 or result["hits"] != len(items):
            raise ValueError("Incomplete Cisco search page")
        countries = next(
            facet["value"] for facet in result["data"]["aggregations"]
            if facet["field"] == "country")
        counts = (result["totalHits"],
                  countries.get("United States of America", 0))
        if expected and counts != expected:
            raise ValueError("Cisco search counts changed")
        expected = counts
        rows += len(items)
        for item in items:
            key = str(item["reqId"])
            if key not in jobs or str(item["jobId"]) != key:
                raise ValueError("Cisco search identity differs from sitemap")
            if ("United States" in item["country"] or any(
                    "United States" in place
                    for place in item["multi_location"])):
                selected.add(key)
        url = Pagination(text).next
    print("Entry-level rows", rows, "US IDs", len(selected),
          "expected", expected)
    if rows != expected[0]:
        raise ValueError("Incomplete Cisco entry-level search")
    return selected, expected


def entry_jobs(client, jobs):
    """Reconcile shifting search results against the US facet and sitemap."""
    selected, expected = entry_pass(client, jobs)
    if len(selected) < expected[1]:
        second, counts = entry_pass(client, jobs)
        if counts != expected:
            raise ValueError("Cisco search counts changed between passes")
        selected.update(second)
    if len(selected) != expected[1]:
        raise ValueError("Unreconciled Cisco entry-level search results")
    print("Reconciled US requisitions", len(selected))
    return selected


def get_data(client, previous=()):
    """Reconcile the opening and closing inventory around all details."""
    opening = catalog(client)
    known = {row["id"].removeprefix("cisco-") for row in previous}
    entry = entry_jobs(client, opening[2])
    candidates = {
        key: url for key, url in opening[2].items()
        if key in known or key in entry or
        youth_title(unquote(url.rsplit("/", 1)[1]))
    }
    print("Candidates", len(candidates), flush=True)
    details = {}
    errors = []
    for key, url in candidates.items():
        try:
            details[key] = (url, client.get(url)[0], key in entry)
        except Blocked:
            raise
        except (RuntimeError, OSError, HTTPException, ValueError) as error:
            print(url, type(error).__name__, flush=True)
            errors.append(key)
    closing = catalog(client)
    if opening[0] != closing[0] or opening[2] != closing[2]:
        raise ValueError("Cisco job inventory changed during collection")
    print("Other URLs added", len(closing[1] - opening[1]),
          "removed", len(opening[1] - closing[1]))
    if errors:
        raise ValueError(f"Unresolved Cisco details: {errors}")
    return details
