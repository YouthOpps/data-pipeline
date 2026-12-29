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
from urllib.parse import unquote, urljoin, urlsplit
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
    """Inspect responses for challenges before any paced retry."""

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
                missing = status == 404 and path != "/robots.txt"
                if attempt or not (
                        missing or status == 429 or 500 <= status < 600):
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
        r"/global/en/job/CISCISGLOBAL([1-9][0-9]*)EXTERNALENGLOBAL"
        r"(?:/[^/]+)?/?",
        parsed.path,
    )
    if (parsed.scheme != "https" or parsed.netloc != HOST or not match or
            parsed.query or parsed.fragment):
        raise ValueError("Unrecognized Cisco job identity")
    return match[1]


def search_link(value):
    """Keep the official job path and discard search tracking parameters."""
    parsed = urlsplit(urljoin(ENTRY_URL, value))
    url = parsed._replace(query="", fragment="").geturl()
    return canonical_job(url), url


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
    if root.tag != namespace + kind or not entries:
        raise ValueError("Invalid Cisco sitemap")
    print(url, len(entries), flush=True)
    return list(dict.fromkeys(entries))


def catalog(client):
    partitions = locations(client, SOURCE_URL, "sitemapindex")
    jobs = {}
    errors = 0
    for partition in partitions:
        if not re.fullmatch(
                r"https://careers\.cisco\.com/global/en/sitemap\d+\.xml",
                partition):
            print("Unexpected Cisco sitemap partition", flush=True)
            errors += 1
            continue
        try:
            urls = locations(client, partition, "urlset")
        except Blocked:
            raise
        except (RuntimeError, ValueError, ElementTree.ParseError) as error:
            print("Partition", urlsplit(partition).path, type(error).__name__)
            errors += 1
            continue
        for url in urls:
            if "/global/en/job/" not in url:
                continue
            try:
                key = canonical_job(url)
            except ValueError:
                print("Unrecognized Cisco job URL", flush=True)
                errors += 1
                continue
            jobs.setdefault(key, set()).add(url)
    print("Cisco jobs", len(jobs), "sitemap errors", errors, flush=True)
    return jobs, bool(jobs) and not errors


class Pagination(HTMLParser):
    """Follow only the publisher's advertised next link."""

    def __init__(self, text):
        super().__init__()
        self.next = None
        self.jobs = {}
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and attrs.get("href"):
            try:
                key, url = search_link(attrs["href"])
            except ValueError:
                return
            self.jobs.setdefault(key, set()).add(url)
        if tag == "link" and attrs.get("rel") == "next":
            if self.next or not attrs.get("href"):
                raise ValueError("Ambiguous Cisco search pagination")
            self.next = attrs["href"]


def entry_pass(client):
    """Follow advertised pages and measure coverage against current facets."""
    url = ENTRY_URL
    visited = set()
    selected = set()
    seen = {}
    links = {}
    rows = 0
    counts = None
    changed = False
    while url:
        if url in visited or url.split("?")[0] != ENTRY_URL:
            raise ValueError("Unexpected Cisco search pagination")
        visited.add(url)
        try:
            text, _ = client.get(url, inventory=True)
        except Blocked:
            raise
        except (RuntimeError, ValueError) as error:
            print("Cisco search page", len(visited), type(error).__name__)
            return selected, seen, links, None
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
        current = (result["totalHits"],
                   countries.get("United States of America", 0))
        changed |= counts is not None and counts != current
        counts = current
        rows += len(items)
        for item in items:
            key = str(item["reqId"])
            if (not re.fullmatch(r"[1-9][0-9]*", key) or
                    str(item["jobId"]) != key):
                raise ValueError("Invalid Cisco search identity")
            country = item.get("country")
            places = item.get("multi_location")
            if not isinstance(country, str):
                country = ""
            valid = isinstance(places, list) and all(
                isinstance(place, str) and place.strip() for place in places)
            if not valid or not country.strip():
                print("Cisco search location incomplete", key)
                seen[key] = None
                selected.discard(key)
            elif key not in seen or seen[key] is not None:
                seen[key] = country
                if any(re.search(r"United States|\bUS(?:A)?\b|U\.S\.",
                                 place, re.I) for place in [country, *places]):
                    selected.add(key)
            for value in item.values():
                if not isinstance(value, str) or "/job/" not in value:
                    continue
                try:
                    link_id, candidate = search_link(value)
                    if link_id == key:
                        links.setdefault(key, set()).add(candidate)
                except ValueError:
                    continue
        page = Pagination(text)
        for key, urls in page.jobs.items():
            links.setdefault(key, set()).update(urls)
        next_page = page.next
        url = urljoin(url, next_page) if next_page else None
    print("Entry-level pages", len(visited), "rows", rows, "distinct", len(seen),
          "US IDs", len(selected), "expected", counts, "changed", changed)
    expected = counts[1] if not changed and rows == counts[0] else None
    return selected, seen, links, expected


def candidates(jobs, entry, known):
    return {
        key for key, urls in jobs.items()
        if key in known or key in entry or any(
            url.rstrip("/").endswith(f"/CISCISGLOBAL{key}EXTERNALENGLOBAL")
            or youth_title(unquote(url.rstrip("/").rsplit("/", 1)[1]))
            for url in urls)
    }


def fetch_candidates(client, jobs, links, known, required, details, attempted):
    """Try advertised aliases independently, retaining successful details."""
    for key in sorted(required):
        primary = jobs.get(key, set())
        alternatives = links.get(key, set()).copy()
        if key in known:
            try:
                if canonical_job(known[key]) == key:
                    alternatives.add(known[key])
            except ValueError:
                print("Invalid prior Cisco URL", key)
        routes = sorted(primary) + sorted(alternatives - primary)
        if key in links:
            routes.append(
                f"https://{HOST}/global/en/job/CISCISGLOBAL{key}EXTERNALENGLOBAL")
        if key in details:
            if details[key][0] in routes:
                continue
            del details[key]
        for url in routes:
            if url in attempted:
                continue
            attempted.add(url)
            try:
                details[key] = (url, client.get(url)[0])
                break
            except Blocked:
                raise
            except (RuntimeError, ValueError, OSError, HTTPException) as error:
                print("Cisco detail", key, type(error).__name__, flush=True)


def get_data(client, previous=()):
    """Reconcile rotating search pages and the latest complete sitemap."""
    jobs, catalog_complete = catalog(client)
    known = {row["id"].removeprefix("cisco-"): row["url"] for row in previous}
    details = {}
    attempted = set()
    for attempt in range(1, 5):
        selected, seen, links, expected = entry_pass(client)
        extra = seen.keys() - jobs.keys()
        unknown = {key for key, country in seen.items() if not country}
        foreign = extra - selected - known.keys() - unknown
        for key in sorted(foreign):
            print("Search-only foreign requisition", key, seen[key])
        entry = selected | unknown
        for key in entry | (extra - foreign):
            links.setdefault(key, set())
        required = candidates(jobs, entry, known) | (extra - foreign)
        fetch_candidates(client, jobs, links, known, required, details,
                         attempted)
        missing = required - details.keys()
        covered = (expected is not None and
                   len(selected) <= expected <= len(entry))
        print("Search pass", attempt, "search-only IDs", sorted(extra),
              "unresolved details", sorted(missing), "details", len(details))
        if catalog_complete and not covered:
            continue
        closing, valid = catalog(client)
        if not valid:
            catalog_complete = False
            continue
        if catalog_complete and closing == jobs and covered and not missing:
            break
        print("Cisco sitemap added", len(closing.keys() - jobs.keys()),
              "removed", len(jobs.keys() - closing.keys()))
        if closing == jobs and catalog_complete:
            continue
        jobs = closing
        catalog_complete = True
        fetch_candidates(client, jobs, links, known,
                         candidates(jobs, set(), known), details, attempted)
    else:
        raise ValueError("Unreconciled Cisco search or sitemap coverage")

    print("Search US IDs", len(selected), "expected", expected,
          "pending location checks", sorted(unknown))
    result = {key: (url, body, key in entry, key in jobs)
              for key, (url, body) in details.items() if key in required}
    return result, unknown, expected - len(selected)
