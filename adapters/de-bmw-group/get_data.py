"""Collect the global BMW Jobfinder inventory."""

from datetime import datetime
import gzip
from html import unescape
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request
import zlib

from common import http_access, rate_limit, timing
from common.robots import Blocked

WEBSITE = "https://www.bmwgroup.jobs/"
SOURCE_URL = WEBSITE + "en.html"


class Client(http_access.Client):
    """Keep BMW's minimum gaps even with explicit publisher rate headers."""

    def __init__(self, *sources):
        super().__init__(WEBSITE)
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0
        limit.collect_until = time.monotonic() + 5.5 * 3600
        timing.apply(limit, *sources)

    def _slow_down(self):
        limit = self.limiter
        limit.physical_gap = max(
            limit.physical_gap, min(60, limit.physical_gap * 2)
        )
        limit.inventory_gap = max(
            limit.inventory_gap, min(120, limit.inventory_gap * 2)
        )

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self._slow_down()
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    delays = [rate_limit._retry_delay(value) for value in
                              headers.get_all("Retry-After", [])]
                    for delay in delays:
                        if delay is not None:
                            limit.retry_at = max(limit.retry_at,
                                                 time.time() + delay)
                    if status == 429 or 500 <= status < 600:
                        self._slow_down()
                    if status == 429 and all(d is None for d in delays):
                        delay = 1800 * 2 ** (limit.strikes - 1)
                        limit.retry_at = max(
                            limit.retry_at, time.time() + delay
                        )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    try:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b"):
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError,
                            zlib.error) as error:
                        if self.rules is None and status in (404, 410):
                            return status, headers, b""
                        self._slow_down()
                        if attempt or isinstance(error, ssl.SSLError):
                            raise RuntimeError(
                                f"{path}: {type(error).__name__}"
                            ) from error
                        continue
                    if re.search(
                        rb"verify (?:that )?you are human|"
                        rb"checking your browser|"
                        rb"just a moment\.\.\.|<title>\s*access denied|"
                        rb"\b(?:request blocked|access denied)\b"
                        rb"(?=\s*(?:<|$))",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print(f"HTTP {status} at {path}, paced retry", flush=True)
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(limit.retry_at, now + limit.physical_gap)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap


PAGE_SIZE = 50
YOUTH_TYPES = {
    "APPRENTICESHIP": ("Apprenticeship", "training"),
    "INTERNSHIP": ("Internship", "internships"),
    "GRADUATE_JOB": ("Recent Graduate", "jobs"),
    "SUMMER_JOB": ("Talent Programs", "training"),
}


class InventoryError(ValueError):
    """A diagnostic containing only collector labels and counts."""


def clean(value):
    if not isinstance(value, str):
        raise InventoryError("Invalid publisher text")
    text = " ".join(unescape(value).split())
    if not text or re.search(r"<[^>]+>", text):
        raise InventoryError("Empty or nonliteral publisher text")
    return text


class Element:
    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, dict(attrs or []), []

    def text(self):
        return " ".join(
            child if isinstance(child, str) else child.text()
            for child in self.children
        )

    def find(self, tag=None, css=None):
        result = []
        for child in self.children:
            if isinstance(child, Element):
                if (tag is None or child.tag == tag) and (
                    css is None
                    or css in (child.attrs.get("class") or "").split()
                ):
                    result.append(child)
                result.extend(child.find(tag, css))
        return result


class NativeHTML(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Element("document")
        self.stack = [self.root]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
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

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Element(tag, attrs))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def single(values, label):
    if len(values) != 1:
        raise InventoryError("Expected one native " + label)
    return values[0]


def home_configuration(text):
    root = NativeHTML(text).root
    path = single(root.find(css="grp-jobfinder"), "jobfinder").attrs.get(
        "data-jobfinder-path", ""
    )
    if not re.fullmatch(
        r"/_jcr_content/[A-Za-z0-9_/-]+\.jobfinder_table\.content\.html", path
    ):
        raise ValueError("Publisher jobfinder path changed")
    types = {
        n.attrs.get("value")
        for n in root.find("input")
        if n.attrs.get("name") == "jobtype"
        and n.attrs.get("type") == "checkbox"
    }
    if not set(YOUTH_TYPES) <= types:
        raise ValueError("Publisher career taxonomy changed")
    locations = {}
    for node in root.find("input"):
        attrs = node.attrs
        if attrs.get("name") != "location":
            continue
        match = re.fullmatch(r"([A-Z]{2})/(.+)", attrs.get("value", ""))
        if match:
            label = clean(attrs.get("aria-label")).casefold()
            locations.setdefault(label, set()).add(match[1])
    area = single(root.find(css="grp-jobfinder-filter-area"), "global filter")
    if area.attrs.get("data-prefilter", ""):
        raise ValueError("Global inventory acquired a regional prefilter")
    return SOURCE_URL.removesuffix(".html") + path, locations


def inventory_url(route, offset):
    filters = ["jobType_" + value for value in YOUTH_TYPES]
    return (
        route
        + "?"
        + urlencode(
            {
                "filterSearch": ",".join(filters),
                "rowIndex": offset,
                "blockCount": PAGE_SIZE,
            }
        )
    )


def parse_inventory_page(text):
    root = NativeHTML(text).root
    table = single(root.find(css="grp-jobfinder__table"), "inventory table")
    total_text = table.attrs.get("data-counter") or ""
    if not re.fullmatch(r"[0-9]+", total_text):
        raise InventoryError("Missing inventory total")
    return int(total_text), table


def parse_rows(table):
    rows = []
    for wrapper in table.find(css="grp-jobfinder__wrapper"):
        identifier = wrapper.attrs.get("data-job-id") or ""
        if not re.fullmatch(r"[1-9][0-9]*", identifier):
            raise InventoryError("Invalid native job identity")
        cell = single(
            wrapper.find(css="grp-jobfinder-cell-refno"), "job facts"
        )
        link = single(
            wrapper.find("a", "grp-jobfinder__link-jobdescription"),
            "original link",
        )
        expected = "/en/jobfinder/job-description-copy." + identifier + ".html"
        if (link.attrs.get("href") != expected
                or clean(cell.text()) != identifier):
            raise InventoryError("Conflicting native job identity/link")
        facts = []
        for key in (
            "data-job-title",
            "data-job-location",
            "data-job-legal-entity",
            "data-job-field",
            "data-posting-date",
            "data-job-type",
        ):
            try:
                facts.append(clean(cell.attrs.get(key)))
            except InventoryError as error:
                raise InventoryError(f"{key}: {error}") from None
        if facts[-1] not in {value[0] for value in YOUTH_TYPES.values()}:
            raise InventoryError("Non-youth item in filtered inventory")
        try:
            datetime.strptime(facts[4], "%Y%m%d")
        except ValueError:
            raise InventoryError(
                "Invalid native publication date"
            ) from None
        rows.append((identifier, expected, *facts))
    return rows


def read_frontier(client, route, previous_extent=None):
    records = {}
    total = None
    offset = 0
    extent = None
    failed = False
    while extent is None or offset < extent:
        # Bound even a continuously growing inventory by the run deadline.
        if time.monotonic() + 90 > client.limiter.collect_until:
            raise RuntimeError("BMW inventory deferred by request budget")
        url = inventory_url(route, offset)
        count = None
        before = len(records)
        try:
            text, _ = client.get(url, inventory=True)
            count, table = parse_inventory_page(text)
            if total is None:
                total = count
            # Keep known offsets even if a later page advertises fewer.
            extent = max(extent or 0, count)
            for row in parse_rows(table):
                if records.setdefault(row[0], row) != row:
                    raise InventoryError("Conflicting vacancy ID")
            added = len(records) - before
            expected = max(0, min(PAGE_SIZE, count - offset))
            if count != total or added != expected:
                raise InventoryError(
                    f"Initial total {total}, expected {expected} new IDs, "
                    f"got {added}"
                )
            print(f"Offset {offset}: {added} of {total}", flush=True)
        except Blocked:
            raise
        except (ValueError, RuntimeError, OSError, HTTPException) as error:
            reason = str(error) if isinstance(
                error, (InventoryError, RuntimeError)
            ) else type(error).__name__
            print(f"Offset {offset}: {reason}, advertised {count}, "
                  f"unique IDs {len(records)}", flush=True)
            failed = True
            if extent is None:
                # Use earlier offsets only when the first page gave no count.
                extent = previous_extent
            if (
                    client.limiter.retry_at - time.time() + 90
                    > client.limiter.collect_until - time.monotonic()):
                raise RuntimeError("BMW inventory deferred by request budget")
            if extent is None:
                break
        offset += PAGE_SIZE
    print(f"Inventory: initial total {total}, unique IDs {len(records)}",
          flush=True)
    if failed or len(records) != total:
        return None, extent
    return records, extent


def get_data(client):
    """Check all youth vacancies twice, including older postings."""
    home, _ = client.get(SOURCE_URL, inventory=True)
    route, locations = home_configuration(home)
    previous = extent = None
    # Allow one fresh pair after disruption, within the same request budget.
    for scan in range(1, 5):
        print(f"Inventory pass {scan}", flush=True)
        current, extent = read_frontier(client, route, extent)
        if current is not None and current == previous:
            return current, locations
        if current is not None and previous is not None:
            print("BMW inventory changed between complete passes", flush=True)
        previous = current
    raise RuntimeError("BMW inventory lacks two matching complete passes")
