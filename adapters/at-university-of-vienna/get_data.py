"""Collect the Vienna outgoing exchange inventory."""

import gzip
from http.client import HTTPException
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError, URLError
import urllib.parse
from urllib.request import Request
import zlib

from common import http_access, rate_limit, robots

SOURCE_ID = "at-university-of-vienna"
SOURCE_URL = (
    "https://international.univie.ac.at/en/"
    "study-abroad-with-erasmus-and-co/non-eu-student-exchange-program"
)
WEBSITE_URL = "https://international.univie.ac.at/en/"
ATTRIBUTION = "Source: University of Vienna"
PORTAL = "https://mobility.univie.ac.at/mobility/MobilitySearchServlet"
COUNTRIES = {
    "Argentina": "AR",
    "Australia": "AU",
    "Brazil": "BR",
    "Canada": "CA",
    "Chile": "CL",
    "China": "CN",
    "Colombia": "CO",
    "Costa Rica": "CR",
    "India": "IN",
    "Japan": "JP",
    "Lebanon": "LB",
    "Mexico": "MX",
    "Peru": "PE",
    "Singapore": "SG",
    "South Africa": "ZA",
    "South Korea": "KR",
    "Taiwan": "TW",
    "Tanzania": "TZ",
    "Thailand": "TH",
    "USA": "US",
    "United States": "US",
    "United States of America": "US",
    "Uruguay": "UY",
}


class AdapterError(ValueError):
    """Incomplete exchange inventory."""


class CollectionDeferred(Exception):
    """The shared publisher budget prevents further requests."""


READ_ERRORS = (OSError, HTTPException, EOFError, zlib.error)
LOCAL_ERRORS = (ValueError, RuntimeError, OSError, HTTPException)


class Pacing(rate_limit.RateLimit):
    """Keep both origins on one completion-based allowance."""

    def __init__(self):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0
        # Reserve time for the final request and Actions timing upload.
        self.collect_until = time.monotonic() + 6 * 3600 - 120

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        try:
            super().wait(inventory)
        except RuntimeError as error:
            raise CollectionDeferred(str(error)) from error

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.physical_gap, self.quota_interval or 0)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now + self.inventory_gap
        print("Completed", now, "next", self.retry_at, self.inventory_at)

    def backoff(self):
        self.physical_gap = max(
            self.physical_gap, min(120, self.physical_gap * 2)
        )
        self.inventory_gap = max(
            self.inventory_gap, min(180, self.inventory_gap * 2)
        )

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
            )
            self.backoff()


class PublisherRules:
    """Apply each product's longest match independently on every hop."""

    def __init__(self, current, text):
        self.policies = [current]
        if re.search(r"(?im)^\s*user-agent\s*:\s*youthopp\s*(?:#.*)?$", text):
            self.policies.append(robots.Robots(text, "YouthOpp"))

    def check(self, url):
        for policy in self.policies:
            policy.check(url)


class Client(http_access.Client):
    """Inspect error bodies before retrying and never replay a failed read."""

    def __init__(self, website, limiter):
        super().__init__(website)
        self.limiter = limiter

    def check_robots(self, response):
        previous = self.limiter.robots_delay
        super().check_robots(response)
        self.rules = PublisherRules(self.rules, response[0])
        previous = max(previous, *(rule.delay for rule in self.rules.policies))
        self.limiter.robots_delay = previous
        self.limiter.physical_gap = max(self.limiter.physical_gap, previous)
        self.limiter.retry_at = max(
            self.limiter.retry_at, time.time() + previous
        )

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    cause = (
                        error.reason if isinstance(error, URLError) else error
                    )
                    self.limiter.backoff()
                    if attempt or isinstance(cause, ssl.SSLError):
                        raise RuntimeError(
                            "Publisher connection failed"
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        path = urllib.parse.urlsplit(url).path
                        raise robots.Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise robots.Blocked("Publisher challenge")
                    try:
                        body = response.read()
                        if (body.startswith(b"\x1f\x8b")
                                or headers.get("Content-Encoding") == "gzip"):
                            body = gzip.decompress(body)
                    except READ_ERRORS as error:
                        self.limiter.backoff()
                        if status == 429:
                            raise CollectionDeferred(
                                "HTTP 429 — publisher cooldown"
                            ) from error
                        if status in (404, 410) and self.rules is None:
                            return status, headers, b""
                        if isinstance(error, (EOFError, zlib.error)):
                            raise AdapterError("Invalid gzip body") from error
                        raise
                if re.search(
                    rb"verify (?:that )?you are human|"
                    rb"checking your browser|just a moment\.\.\.|"
                    rb"access denied|request blocked|"
                    rb"<title>\s*(?:login|sign in)\b|"
                    rb'id="challenge-form"', body, re.I
                ):
                    raise robots.Blocked("Publisher challenge")
                if 500 <= status < 600:
                    self.limiter.backoff()
                if status == 429 and attempt:
                    raise CollectionDeferred("HTTP 429 — publisher cooldown")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print("Retry after HTTP", status)
            finally:
                self.limiter.complete(inventory)


class InventoryHTML(HTMLParser):
    """Extract public form options and all rows of the publisher's inventory."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []
        self.base = SOURCE_URL
        self.anchor = None
        self.label = []
        self.options = {}
        self.selected = {}
        self.select = None
        self.option = None
        self.option_text = []
        self.inventory = False
        self.in_body = False
        self.cells = None
        self.cell = None
        self.rows = []
        self.headers = []
        self.flags = []
        self.text = []
        self.skip = 0
        self.row_flags = []
        self.details = []
        self.row_details = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in ("script", "style"):
            self.skip += 1
        if tag == "base" and attributes.get("href"):
            try:
                self.base = urllib.parse.urljoin(SOURCE_URL, attributes["href"])
            except ValueError:
                self.base = ""
        if tag == "a":
            self.anchor = attributes.get("href", "")
            self.label = []
            if self.inventory and self.anchor:
                self.row_details.append(attributes["href"])
        if tag == "select":
            self.select = attributes.get("name")
            self.options.setdefault(self.select, {})
        if tag == "option" and self.select:
            self.option = attributes.get("value")
            if "selected" in attributes:
                self.selected[self.select] = self.option
            self.option_text = []
        if (
            tag == "table"
            and "datatable" in (attributes.get("class") or "").split()
        ):
            self.inventory = True
        if self.inventory and tag == "tbody":
            self.in_body = True
        if self.inventory and tag == "tr":
            self.cells = []
            self.row_flags = []
            self.row_details = []
        if self.inventory and tag in ("td", "th"):
            self.cell = []
        if self.inventory and tag == "i" and attributes.get("title"):
            self.row_flags.append(attributes["title"])
        if tag == "br":
            self.handle_data(" ")

    def handle_data(self, data):
        if self.skip:
            return
        self.text.append(data)
        if self.anchor is not None:
            self.label.append(data)
        if self.option is not None:
            self.option_text.append(data)
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)
        if tag == "a" and self.anchor is not None:
            self.links.append((self.anchor, " ".join(self.label)))
            self.anchor = None
        if tag == "option" and self.option is not None:
            self.options[self.select][self.option] = " ".join(
                "".join(self.option_text).split()
            )
            self.option = None
        if tag == "select":
            self.select = None
        if self.inventory and tag in ("td", "th") and self.cell is not None:
            self.cells.append(" ".join("".join(self.cell).split()))
            self.cell = None
        if self.inventory and tag == "tr" and self.cells:
            if not self.headers:
                self.headers = self.cells
            elif self.in_body:
                self.rows.append(self.cells)
                self.flags.append(self.row_flags)
                self.details.append(self.row_details)
            self.cells = None
        if tag == "tbody":
            self.in_body = False
        if tag == "table" and self.inventory:
            self.inventory = False


class AgreementHTML(HTMLParser):
    """Read explicit qualification checkboxes in public agreement details."""

    LABELS = {
        "First cycle/Bachelor/Undergraduate": "Bachelor",
        "Second cycle/Master/Postgraduate": "Master",
        "Third cycle/Phd/Doctoral": "Doctoral",
        "Jahresplätze": "annual",
        "Semesterplätze": "semester",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.mode = None
        self.parts = []
        self.images = []
        self.pending = None
        self.values = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "td":
            css = (attributes.get("class") or "").split()
            self.mode = (
                "label"
                if "colLabel" in css
                else "value" if "dispCol" in css else None
            )
            self.parts = []
            self.images = []
        if tag == "img" and self.mode == "value":
            self.images.append(
                urllib.parse.urlsplit(attributes.get("src") or "").path
            )

    def handle_data(self, data):
        if self.mode:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag != "td":
            return
        if self.mode == "label":
            label = " ".join("".join(self.parts).split())
            self.pending = self.LABELS.get(label)
        elif self.mode == "value" and self.pending:
            if (
                len(self.images) != 1
                or self.images[0]
                not in (
                    "/mobility/images/haken3.gif",
                    "/mobility/images/cancel.gif",
                )
                or self.pending in self.values
            ):
                raise AdapterError(
                    "Ambiguous agreement qualification indicator"
                )
            self.values[self.pending] = self.images[0].endswith("/haken3.gif")
            self.pending = None
        self.mode = None


def agreement_signature(links, client):
    details = {urllib.parse.urljoin(PORTAL, link) for link in links}
    if len(details) != 1:
        raise AdapterError(
            "Expected one public bilateral agreement detail link"
        )
    url = details.pop()
    parsed = urllib.parse.urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.netloc != "mobility.univie.ac.at"
        or parsed.path != "/mobility/DispSearchDetailServlet"
    ):
        raise AdapterError("Unexpected public agreement endpoint")
    page = AgreementHTML()
    page.feed(client.get(url)[0])
    page.close()
    if set(page.values) != set(AgreementHTML.LABELS.values()):
        raise AdapterError(
            "Agreement study-cycle or duration indicators missing"
        )
    signature = "|".join(
        key + "=" + str(page.values[key]) for key in sorted(page.values)
    )
    description = "; ".join(key for key, value in page.values.items() if value)
    if not description:
        raise AdapterError(
            "Agreement has no explicit supported study cycle/duration"
        )
    return signature, description


def parse_page(url, client):
    page = InventoryHTML()
    page.feed(client.get(url, inventory=True)[0])
    page.close()
    return page


def regional_links(programme, errors):
    """Match advertised areas to outgoing search forms, including repeats."""
    text = " ".join(" ".join(programme.text).split())
    directory = re.search(
        r"\b(?:by region|mobility portal)\b[:\s]*(.*?)(?:proof of language|"
        r"application deadlines?|funding|$)", text, re.I
    )
    remaining = directory[1].casefold() if directory else ""
    advertised = remaining
    links = {}
    labels = {}
    for href, label in programme.links:
        label = " ".join(label.split()).casefold()
        try:
            url = urllib.parse.urljoin(programme.base, href)
            parts = urllib.parse.urlsplit(url)
        except ValueError as error:
            if label and label in advertised:
                errors.append(error)
            continue
        if parts._replace(query="", fragment="").geturl() != PORTAL:
            if label and label in advertised and not href:
                errors.append(AdapterError("Unlinked regional inventory"))
            continue
        query = urllib.parse.parse_qs(parts.query)
        if (query.get("kz_bew_art") != ["OUT"]
                or query.get("kz_bew_pers") != ["S"]):
            continue
        ids = query.get("aust_prog_id", [])
        if len(ids) != 1 or not ids[0]:
            errors.append(AdapterError("Missing regional programme ID"))
            continue
        if label:
            remaining = remaining.replace(label, " ")
            if (label in advertised
                    and labels.setdefault(ids[0], label) != label):
                errors.append(AdapterError("Different areas share a form"))
        links.setdefault(ids[0], parts._replace(fragment="").geturl())
    # A missing anchor can leave an advertised area as plain text.
    remaining = re.sub(
        r"\b(?:on|our|the|mobility|online|portal|here|and|or|for|"
        r"only|summer|semester|available|at|in|by|region|regions)\b",
        "", remaining
    )
    if not links:
        raise AdapterError("Missing regional inventory")
    if re.search(r"[^\W\d_]", remaining):
        errors.append(AdapterError("Missing advertised regional inventory"))
    return sorted(links.values())


def get_data(limiter):
    office = Client(WEBSITE_URL, limiter)
    office.check_robots(office.check_access())
    programme = parse_page(SOURCE_URL, office)
    errors = []
    links = regional_links(programme, errors)
    print("Regional inventories", len(links))
    portal = Client(PORTAL, limiter)
    portal.check_robots(portal.check_access())
    return collect_inventory(portal, links, errors)


def regional_tables(client, url, errors):
    form = parse_page(url, client)
    years = {
        key: value
        for key, value in form.options.get("studj_id", {}).items()
        if re.fullmatch(r"\d{4}/\d{4}", value)
    }
    if not years:
        raise AdapterError("No published academic years in inventory")
    params = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    for year_id, year in years.items():
        try:
            table = regional_table(
                client, form, params.copy(), year_id, year, errors
            )
        except robots.Blocked:
            raise
        except LOCAL_ERRORS as error:
            print("Incomplete regional year", year, type(error).__name__)
            errors.append(error)
            continue
        if table:
            yield table


def regional_table(client, form, query, year_id, year, errors):
    page = form
    if query.get("studj_id") != year_id:
        query["studj_id"] = year_id
        page = parse_page(
            PORTAL + "?" + urllib.parse.urlencode(query), client
        )
    if (page.options.get("studj_id", {}).get(year_id) != year
            or page.selected.get("studj_id") != year_id
            or page.selected.get("aust_prog_id") != query["aust_prog_id"]):
        raise AdapterError("Unexpected regional programme or year")
    programme = page.options.get("aust_prog_id", {}).get(
        query["aust_prog_id"]
    )
    if not programme:
        raise AdapterError("Missing regional programme label")
    homes = page.options.get("inst_id_heim", {})
    if len(homes) != 1 or next(iter(homes.values())) != "Universität Wien":
        raise AdapterError("Unexpected home institution")
    partners = {
        name: key
        for key, name in page.options.get("inst_id_partner", {}).items()
        if key not in ("0", "-1")
    }
    count = re.search(
        r"(\d+)\s+Exchange possibilities\b", " ".join(page.text), re.I
    )
    if count is None:
        raise AdapterError("Missing regional allocation count")
    query.update(
        inst_id_heim=next(iter(homes)),
        readNew="0",
        kz_search="A",
        org_id="31",
        lcd_id="0",
        inst_id_partner="0",
    )
    result_url = PORTAL + "?" + urllib.parse.urlencode(query)
    listing = parse_page(result_url, client)
    print(query["aust_prog_id"], year, count[1], len(listing.rows))
    required = [
        "Home institution", "Host country", "Partner institution",
        "Study field", "Program", "Teaching language", "Total number",
        "Qty. free spots",
    ]
    if not listing.rows and int(count[1]) == 0:
        return None
    columns = [listing.headers.index(label) for label in required]
    if int(count[1]) != len(listing.rows):
        errors.append(AdapterError("Regional count differs from table"))
    return query, year, partners, result_url, listing, columns, programme


def collect_inventory(client, links, errors):
    tables = []
    for url in links:
        try:
            tables.extend(regional_tables(client, url, errors))
        except robots.Blocked:
            raise
        except LOCAL_ERRORS as error:
            print("Incomplete regional inventory", type(error).__name__)
            errors.append(error)
    allocations = []
    for table in tables:
        query, year, partners, result_url, listing, columns, programme = table
        for row, flags, details in zip(
            listing.rows, listing.flags, listing.details
        ):
            try:
                if len(row) != len(listing.headers) or not flags:
                    raise AdapterError("Incomplete allocation")
                cells = [row[index] for index in columns]
                if cells[0] != "University of Vienna" or cells[4] != programme:
                    raise AdapterError("Unexpected institution or programme")
                if not all(re.fullmatch(r"-?\d+", v) for v in cells[6:8]):
                    raise AdapterError("Unreadable exchange quantities")
                partner = cells[2]
                if partner not in partners:
                    raise AdapterError("Unknown partner institution")
                signature = qualification = ""
                if partner == "University of Ottawa":
                    signature, qualification = agreement_signature(
                        details, client
                    )
            except robots.Blocked:
                raise
            except LOCAL_ERRORS as error:
                print("Incomplete allocation", year, type(error).__name__)
                errors.append(error)
                continue
            allocation = (
                cells, flags, partners[partner], signature, qualification
            )
            allocations.append((query, year, result_url, allocation))
    if errors:
        raise errors[0]
    return allocations
