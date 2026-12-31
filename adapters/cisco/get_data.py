"""Collect Cisco's global English inventory and current job details."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request
from xml.etree import ElementTree
import zlib

from common import http_access
from common import rate_limit
from common import robots

SOURCE_URL = "https://careers.cisco.com/global/en/sitemap_index.xml"
WEBSITE_URL = "https://careers.cisco.com/global/en/entry-level-careers"
ENTRY_URL = "https://careers.cisco.com/global/en/entry-level-jobs"
HOST = "careers.cisco.com"


class PublisherDeferred(RuntimeError):
    """The shared publisher budget prevents further requests this run."""


class Pacing(rate_limit.RateLimit):
    """Keep Cisco's floors even when a short explicit wait is supplied."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory, timeout=90):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at +
                                self.inventory_gap)
        try:
            super().wait(inventory, timeout=timeout)
        except rate_limit.CollectionStopped as error:
            raise PublisherDeferred(str(error)) from error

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


class Cisco(http_access.Client):
    """Inspect responses for challenges before any paced retry."""

    def __init__(self, window):
        window.check()
        super().__init__(WEBSITE_URL)
        self.window = window
        self.limiter = Pacing()

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory, timeout=90)
            print("GET", path, "attempt", attempt + 1, flush=True)
            status = None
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
                        raise robots.Blocked(f"HTTP {status} refusal at {path}")
                    if status == 429:
                        self.limiter.physical_gap = max(
                            self.limiter.physical_gap, 30)
                    elif 500 <= status < 600:
                        self.limiter.backoff()
                    if path == "/robots.txt" and status in (404, 410):
                        return status, headers, b""
                    body = response.read()
                    if (body.startswith(b"\x1f\x8b") or
                            headers.get("Content-Encoding") == "gzip"):
                        body = gzip.decompress(body)
                if re.search(
                    rb"<(?:title|h1)\b[^>]*>\s*(?:just a moment|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"access denied|request blocked|unusual traffic|"
                    rb"enable cookies to continue|sign in|log in)|"
                    rb"/cdn-cgi/challenge-platform/", body, re.I
                ):
                    raise robots.Blocked(f"Publisher challenge at {path}")
                if status in (429, 503) and re.search(
                        rb"access denied|verify (?:that )?you are human|"
                        rb"request blocked|checking your browser|captcha",
                        body, re.I):
                    raise robots.Blocked(f"Publisher challenge at {path}")
                missing = status == 404 and path != "/robots.txt"
                if attempt and status == 429:
                    raise PublisherDeferred(
                        f"HTTP 429 at {path} â€” publisher cooldown")
                if attempt or not (
                        missing or status == 429 or 500 <= status < 600):
                    return status, headers, body
                print("HTTP", status, path, "retry after",
                      self.limiter.retry_at, flush=True)
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                self.limiter.backoff()
                if status == 429:
                    raise PublisherDeferred(
                        f"HTTP 429 at {path} â€” publisher cooldown") from error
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
    valid = root.tag == namespace + kind
    for item in root:
        client.window.check()
        nodes = item.findall(namespace + "loc")
        if (item.tag != child or len(nodes) != 1 or
                not (nodes[0].text or "").strip()):
            valid = False
            continue
        entries.append(nodes[0].text.strip())
    print(urlsplit(url).path, len(entries), flush=True)
    return list(dict.fromkeys(entries)), valid and bool(entries)


def catalog(client):
    try:
        partitions, valid = locations(client, SOURCE_URL, "sitemapindex")
    except (robots.Blocked, PublisherDeferred):
        raise
    except (RuntimeError, ValueError, LookupError,
            ElementTree.ParseError) as error:
        print("Cisco sitemap index", type(error).__name__)
        return {}, False
    jobs = {}
    errors = int(not valid)
    for partition in partitions:
        client.window.check()
        if not re.fullmatch(
                r"https://careers\.cisco\.com/global/en/sitemap\d+\.xml",
                partition):
            print("Unexpected Cisco sitemap partition", flush=True)
            errors += 1
            continue
        try:
            urls, valid = locations(client, partition, "urlset")
            errors += int(not valid)
        except (robots.Blocked, PublisherDeferred):
            raise
        except (RuntimeError, ValueError, LookupError,
                ElementTree.ParseError) as error:
            print("Partition", urlsplit(partition).path, type(error).__name__)
            errors += 1
            continue
        for url in urls:
            client.window.check()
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

    def __init__(self, text, url):
        super().__init__()
        self.url = url
        self.next = set()
        self.invalid = False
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
            try:
                target = urljoin(self.url, attrs.get("href") or "")
                if not attrs.get("href") or target.split("?")[0] != ENTRY_URL:
                    raise ValueError("Invalid Cisco next link")
                self.next.add(target)
            except ValueError:
                self.invalid = True


def search_page(text):
    match = re.search(r"phApp\.ddo\s*=\s*", text)
    if not match:
        raise ValueError("Missing Cisco search data")
    data = json.JSONDecoder().raw_decode(text[match.end():])[0]
    result = data["eagerLoadRefineSearch"]
    items = result["data"]["jobs"]
    if not isinstance(items, list):
        raise ValueError("Invalid Cisco search rows")
    try:
        countries = next(
            facet["value"] for facet in result["data"]["aggregations"]
            if facet["field"] == "country"
        )
        counts = (result["totalHits"],
                  countries.get("United States of America", 0))
    except (KeyError, TypeError, AttributeError, StopIteration):
        return items, None, False
    complete = (result.get("status") == 200 and
                result.get("hits") == len(items) and
                all(type(count) is int and count >= 0 for count in counts))
    return items, counts, complete


def entry_pass(client):
    """Follow advertised pages and measure coverage against current facets."""
    pending = {ENTRY_URL}
    visited = set()
    selected = set()
    seen = {}
    links = {}
    rows = 0
    counts = None
    changed = False
    while pending:
        client.window.check()
        url = pending.pop()
        visited.add(url)
        try:
            text, _ = client.get(url, inventory=True)
        except (robots.Blocked, PublisherDeferred):
            raise
        except (RuntimeError, ValueError, LookupError) as error:
            print("Cisco search page", len(visited), type(error).__name__)
            changed = True
            continue
        try:
            page = Pagination(text, url)
        except (ValueError, AssertionError, RecursionError) as error:
            print("Cisco pagination", len(visited), type(error).__name__)
            changed = True
            continue
        for key, urls in page.jobs.items():
            links.setdefault(key, set()).update(urls)
        changed |= (page.invalid or len(page.next) > 1 or
                    bool(page.next & visited))
        pending.update(page.next - visited)
        try:
            items, current, complete = search_page(text)
        except (ValueError, KeyError, TypeError, RecursionError) as error:
            print("Cisco search data", len(visited), type(error).__name__)
            changed = True
            continue
        changed |= not complete
        changed |= counts is not None and counts != current
        counts = current
        rows += len(items)
        for item in items:
            client.window.check()
            if not isinstance(item, dict):
                changed = True
                continue
            key = str(item.get("reqId"))
            valid_id = (re.fullmatch(r"[1-9][0-9]*", key) and
                        str(item.get("jobId")) == key)
            for value in item.values():
                if not isinstance(value, str) or "/job/" not in value:
                    continue
                try:
                    link_id, candidate = search_link(value)
                except ValueError:
                    continue
                if not valid_id or link_id == key:
                    links.setdefault(link_id, set()).add(candidate)
            if not valid_id:
                print("Invalid Cisco search identity", len(visited))
                changed = True
                continue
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
                is_us = any(re.search(r"United States|\bUS(?:A)?\b|U\.S\.",
                                      place, re.I) for place in [country, *places])
                if key in seen and is_us != (key in selected):
                    seen[key] = None
                    selected.discard(key)
                    continue
                seen[key] = country
                if is_us:
                    selected.add(key)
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


def fetch_candidates(client, jobs, links, known, required, details, attempted,
                     entry, unknown):
    """Try advertised aliases independently, retaining successful details."""
    missing = set()
    for key in sorted(required):
        client.window.check()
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
                details[key] = (*details[key][:2], key in entry,
                                key in jobs, key in unknown)
                continue
        for url in routes:
            if url in attempted:
                continue
            attempted.add(url)
            try:
                details[key] = (url, client.get(url)[0], key in entry,
                                key in jobs, key in unknown)
                break
            except (robots.Blocked, PublisherDeferred):
                raise
            except (RuntimeError, ValueError, LookupError, OSError,
                    HTTPException) as error:
                print("Cisco detail", key, type(error).__name__, flush=True)
        else:
            missing.add(key)
    return missing


def get_data(client, previous=(), progress=None):
    """Reconcile rotating search pages and the latest complete sitemap."""
    jobs, catalog_complete = catalog(client)
    known = {row["id"].removeprefix("cisco-"): row["url"] for row in previous}
    details = {} if progress is None else progress
    attempted = set()
    for attempt in range(1, 5):
        client.window.check()
        selected, seen, links, expected = entry_pass(client)
        extra = seen.keys() - jobs.keys()
        unknown = {key for key, country in seen.items() if not country}
        foreign = extra - selected - known.keys() - unknown
        for key in sorted(foreign):
            print("Search-only foreign requisition", key, seen[key])
        entry = selected | unknown
        for key in entry | (extra - foreign):
            links.setdefault(key, set())
        # Absence from both inventories cannot establish withdrawal.
        required = candidates(jobs, entry, known) | (extra - foreign)
        required.update(known)
        if expected is None:
            required.update(links.keys() - seen.keys())
        missing = fetch_candidates(client, jobs, links, known, required,
                                   details, attempted, entry, unknown)
        covered = (expected is not None and
                   len(selected) <= expected <= len(entry))
        print("Search pass", attempt, "search-only IDs", sorted(extra),
              "unresolved details", sorted(missing), "details", len(details))
        if catalog_complete and not covered:
            continue
        closing, valid = catalog(client)
        if not valid:
            # Only a complete inventory can supersede a cached URL.
            partial = candidates(closing, entry, known) - details.keys()
            fetch_candidates(client, closing, links, known, partial, details,
                             attempted, entry, unknown)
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
                         candidates(jobs, set(), known), details, attempted,
                         entry, unknown)
    else:
        raise ValueError(
            f"Unreconciled Cisco coverage: sitemap={catalog_complete}, "
            f"search={covered}, missing details={len(missing)}")

    print("Search US IDs", len(selected), "expected", expected,
          "pending location checks", sorted(unknown))
    client.window.check()
    result = {key: details[key][:4] for key in required}
    return result, unknown, expected - len(selected)
