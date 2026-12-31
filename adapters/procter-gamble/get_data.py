"""Read P&G's US careers sitemap and its advertised requisitions."""

import gzip
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request
import xml.etree.ElementTree as ET
import zlib

from common import http_access, rate_limit, robots

WEBSITE = "https://www.pgcareers.com/us/en"
SOURCE_URL = WEBSITE + "/sitemap.xml"
JOB_PATH = re.compile(r"/us/en/job/(R[0-9]+)/([^/?#]+)")
NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
READ_ERRORS = (ValueError, RuntimeError, OSError, HTTPException, LookupError)


class Withdrawn(Exception):
    """The publisher returned HTTP 410 for an individual job."""


class MissingDetail(Exception):
    """HTTP 404 needs confirmation against the current sitemap."""


class Pacing(rate_limit.RateLimit):
    """Keep the P&G floors even when a response advertises a quota."""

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

    def backoff(self):
        """Learn a longer gap after a transient failure."""
        self.physical_gap = max(
            self.physical_gap, min(30, self.physical_gap * 2)
        )
        self.inventory_gap = max(self.inventory_gap, self.physical_gap)
        self.retry_at = max(self.retry_at, time.time() + self.physical_gap)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(
            self.retry_at, now + self.robots_delay,
            now + (self.quota_interval or 0)
        )


class Careers(http_access.Client):
    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter = Pacing()

    def check_robots(self, response):
        super().check_robots(response)
        self.limiter.physical_gap = max(
            self.limiter.physical_gap, self.rules.delay
        )

    def _request(self, url, inventory):
        """Read error bodies before retrying. Never replay a failed read."""
        request = Request(
            url, headers={"User-Agent": http_access.USER_AGENT}
        )
        path = urlsplit(url).path
        rate = self.limiter
        for attempt in range(2):
            rate.wait(inventory, timeout=90)
            print("GET", path, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                rate.complete(inventory, transport_error=True)
                reason = error.reason if isinstance(error, URLError) else error
                rate.backoff()
                if attempt or isinstance(reason, ssl.SSLError):
                    raise RuntimeError(
                        f"{path} connection: {type(reason).__name__}"
                    ) from error
                continue
            try:
                with response:
                    status, headers = response.status, response.headers
                    rate.observe(status, headers)
                    if status == 429 and rate_limit._retry_delay(
                        headers.get("Retry-After")
                    ) is None:
                        delay = 1800 * 2 ** min(rate.strikes - 1, 26)
                        rate.retry_at = max(rate.retry_at, time.time() + delay)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise robots.Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        raise robots.Blocked(f"HTTP {status} at {path}")
                    body = response.read()
                    if response.length:
                        raise HTTPException(f"Truncated response at {path}")
                    encoding = headers.get("Content-Encoding", "").lower()
                    if body.startswith(b"\x1f\x8b") or encoding == "gzip":
                        body = gzip.decompress(body)
            except (EOFError, zlib.error) as error:
                raise HTTPException(f"Invalid gzip at {path}") from error
            finally:
                rate.complete(inventory)
            visible = re.sub(
                rb"<(script|style)\b[^>]*>.*?</\1\s*>", b" ", body,
                flags=re.I | re.S
            )
            visible = re.sub(rb"<[^>]*>", b" ", visible)
            if re.search(
                rb"verify (?:that )?you are human|unusual traffic|"
                rb"checking your browser|enable cookies to continue|"
                rb"\b(?:access denied|request blocked|just a moment)\b",
                visible, re.I
            ):
                raise robots.Blocked(f"Publisher challenge at {path}")
            if status != 429 and not 500 <= status < 600:
                if status in (404, 410) and JOB_PATH.fullmatch(path):
                    print("HTTP", status, path, flush=True)
                    if status == 404:
                        raise MissingDetail
                    raise Withdrawn
                return status, headers, body
            print("HTTP", status, path, flush=True)
            rate.backoff()
            if attempt:
                return status, headers, body


def job_url(url):
    parts = urlsplit(url)
    match = JOB_PATH.fullmatch(parts.path)
    if (parts.scheme != "https" or parts.netloc != "www.pgcareers.com"
            or parts.query or parts.fragment or not match
            or re.search(r"[\x00-\x1f\x7f]", url)
            or re.search(r"%(?![0-9A-Fa-f]{2})", parts.path)):
        raise ValueError("Invalid P&G requisition URL")
    return match[1], quote(url, safe="/%:@!$&'()*+,;=-._~")


def inventory(client, window, records):
    xml, _ = client.get(SOURCE_URL, inventory=True)
    window.check()
    root = ET.fromstring(xml)
    if root.tag != NS + "urlset":
        raise ValueError("Unexpected US sitemap")
    jobs = {}
    errors = []
    conflicts = set()
    for index, entry in enumerate(root, 1):
        window.check()
        locs = {(loc.text or "").strip() for loc in entry.findall(NS + "loc")}
        if entry.tag != NS + "url" or len(locs) != 1:
            errors.append(f"Invalid sitemap entry {index}")
        for url in sorted(locs):
            try:
                parts = urlsplit(url)
                if not parts.netloc or not parts.scheme:
                    raise ValueError("Missing origin")
                if not parts.path.startswith("/us/en/job/"):
                    continue
                key, address = job_url(url)
            except ValueError:
                errors.append(f"Invalid sitemap URL at entry {index}")
                continue
            if jobs.setdefault(key, address) != address:
                conflicts.add(key)
            if key in records and records[key]["url"] != address:
                records.pop(key)
    for key in sorted(conflicts):
        records.pop(key, None)
        del jobs[key]
        errors.append(f"Conflicting URLs for {key}")
    for error in errors:
        print(error, flush=True)
    if not jobs:
        raise ValueError("No requisitions in US sitemap")
    print(len(root), "URLs", len(jobs), "jobs", flush=True)
    return jobs, errors


def collect_details(client, pending, pages, records, formatter, window):
    """Keep each verified result before the next request can interrupt."""
    for key, url in pending.items():
        window.check()
        try:
            page = client.get(url)[0]
        except MissingDetail:
            continue
        except Withdrawn:
            page = None
        except (robots.Blocked, rate_limit.CollectionStopped):
            raise
        except READ_ERRORS as error:
            print(key, type(error).__name__, flush=True)
            continue
        window.check()
        try:
            record = formatter(key, url, page)
        except (ValueError, LookupError, TypeError, RecursionError,
                AssertionError, OverflowError, AttributeError) as error:
            print(key, "Invalid detail", type(error).__name__, flush=True)
            continue
        pages[key] = page is not None
        if record:
            records[key] = record
        else:
            records.pop(key, None)


def get_data(client, window, records, formatter):
    """Reconcile the latest sitemap with details read at its exact URLs."""
    jobs, _ = inventory(client, window, records)
    pages = {}
    for _ in range(3):
        pending = {
            key: url for key, url in jobs.items() if key not in pages
        }
        collect_details(client, pending, pages, records, formatter, window)
        try:
            current, errors = inventory(client, window, records)
        except (robots.Blocked, rate_limit.CollectionStopped):
            raise
        except READ_ERRORS + (ET.ParseError,) as error:
            reason = type(error).__name__
            print("Sitemap recheck failed", reason, flush=True)
            errors = [f"Sitemap recheck failed: {reason}"]
            continue
        for key in list(pages):
            if current.get(key) != jobs[key]:
                del pages[key]
        pending = {
            key: url for key, url in current.items() if key not in pages
        }
        print("Removed", len(jobs.keys() - current.keys()),
              "pending", len(pending), flush=True)
        if not pending and not errors:
            if not any(pages.values()):
                raise RuntimeError("No readable P&G job pages")
            window.check()
            # Only complete coverage establishes withdrawal by omission.
            for key in records.keys() - current.keys():
                del records[key]
            return
        jobs = current
    if errors:
        raise RuntimeError(errors[0])
    raise RuntimeError(f"Unresolved requisitions: {len(pending)}")
