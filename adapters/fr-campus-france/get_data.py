"""Collect the public CampusBourses English catalogue."""

import gzip
from http.client import HTTPException
import json
import re
import ssl
import time
import zlib
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked

HOME = "https://campusbourses.campusfrance.org/?lang=en"
API = "https://bourses-api.campusfrance.org/"
INDEX = API + "sgetgrants/en"
TERMS = "https://www.campusfrance.org/fr/conditions-generales-d-utilisation"


class Budget(RateLimit):
    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            if not _retry_delay(headers.get("Retry-After")):
                self.retry_at = max(
                    self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
                )
            self.physical_gap = max(
                self.physical_gap, min(60, self.physical_gap * 2)
            )
            self.inventory_gap = max(
                self.inventory_gap, min(120, self.inventory_gap * 2)
            )
        elif 500 <= status < 600:
            self.physical_gap = max(self.physical_gap, 24.4)
            self.retry_at = max(self.retry_at, time.time() + 60)

    def wait(self, inventory, timeout=90):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(self.retry_at,
                                self.inventory_at + self.inventory_gap)
        super().wait(inventory, timeout=timeout)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(self.retry_at, now + self.robots_delay,
                            now + (self.quota_interval or 0))
        print("Completed", now, "next", self.retry_at)


class CoverageGap(RuntimeError):
    """The catalogue could only be verified in part."""


class RequestFailure(RuntimeError):
    """A local request failure, separate from access and budget stops."""


class Publisher(Client):
    def _request(self, url, inventory):
        """Read error bodies before retrying and never replay a failed read."""
        request = Request(url, headers={"User-Agent": USER_AGENT})
        budget = self.limiter
        for attempt in range(2):
            budget.wait(inventory, timeout=90)
            print("GET", url, time.time())
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                budget.complete(inventory, transport_error=True)
                budget.retry_at = max(budget.retry_at, time.time() + 60)
                budget.physical_gap = max(budget.physical_gap, 24.4)
                reason = error.reason if isinstance(error, URLError) else error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise RequestFailure(f"Connection failed at {url}") from error
                continue
            status = response.status
            try:
                with response:
                    headers = response.headers
                    budget.observe(status, headers)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {url}")
                    if status in (401, 403, 451):
                        return status, headers, b""
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                if status == 429:
                    raise RuntimeError(f"Publisher cooldown at {url}") from error
                raise RequestFailure(f"Read failed at {url}") from error
            finally:
                budget.complete(inventory)
            print("HTTP", status, len(body))
            if re.search(
                rb"(?i)cf-chl-|<(\s*title|h1)\b[^>]*>\s*(access denied|"
                rb"request blocked|verify (that )?you are human|"
                rb"checking your browser|just a moment|captcha|login|sign in)"
                rb"|(?:^|\n)\s*(?:access denied|request blocked|"
                rb"verify (?:that )?you are human)\b", body
            ):
                raise Blocked(f"Publisher challenge at {url}")
            if attempt or not (status == 429 or 500 <= status < 600):
                # Leave missing robots files to Client's policy handling.
                content_error = self.rules is not None and 400 <= status < 500
                if 500 <= status < 600 or (content_error and status != 429):
                    raise RequestFailure(f"HTTP {status} at {url}")
                return status, headers, body


def access(url, budget):
    client = Publisher(url)
    client.limiter = budget
    response = client.check_access()
    delay = budget.robots_delay
    client.check_robots(response)
    budget.robots_delay = max(delay, budget.robots_delay)
    budget.physical_gap = max(budget.physical_gap, budget.robots_delay)
    client.rules.check(url)
    return client


def application_dates(script, label):
    """Match the label and date operand in one Angular text interpolation."""
    binding = re.search(
        r"""[\w$]+\(\s*[\x60"']\s*[\x60"']\s*,\s*"""
        r"""[\w$]+\(\s*[\x60"']vlist\.date-candidature[\x60"']\s*\)"""
        r"""\s*,\s*[\x60"']\s*[\x60"']\s*,\s*[\w$]+\("""
        r"""\s*\d+\s*,\s*\d+\s*,\s*[\w$]+\.item\.endAt\s*,""",
        script,
    )
    return bool(binding and re.fullmatch(
        r"(?:apply (?:before|by)|(?:application |submission )?deadline|"
        r"closing date|last date to apply)\s*[:]?",
        label.strip(), re.I,
    ))


def check_terms(terms):
    text = " ".join(re.sub(r"<[^>]*>", " ", terms).split())
    # Require a direct prohibition on this service and this activity.
    if re.search(
        r"\b(?:automated (?:collection|extraction|access)|scraping|"
        r"l[’']extraction automatisée|la collecte automatisée) "
        r"(?:of (?:data from )?|on |from |des données de |sur |de )"
        r"campusbourses (?:is (?:prohibited|forbidden)|est interdite?)"
        r"(?=[.!]|\s*$)", text, re.I,
    ):
        raise Blocked("CampusBourses restriction in publisher terms")


def verify_catalogue(budget):
    ui = access(HOME, budget)
    home, _ = ui.get(HOME, inventory=True)
    scripts = re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)', home, re.I)
    bundle, = [s for s in scripts if re.fullmatch(r"/?main[-.][\w-]+\.js", s)]
    script, _ = ui.get("https://" + ui.host + "/" + bundle.lstrip("/"))
    if API not in script or "sgetgrants/" not in script:
        raise ValueError("Public catalogue route unverified")
    return ui, script


def verify_dates(ui, script):
    labels, _ = ui.get("https://" + ui.host + "/i18n/en.json")
    try:
        label = json.loads(labels)["vlist"]["date-candidature"]
    except (ValueError, KeyError, TypeError):
        label = ""
    return isinstance(label, str) and application_dates(script, label)


def get_data(budget, reads):
    failure = None
    label_failure = None
    deadlines = False
    try:
        ui, script = verify_catalogue(budget)
    except (RequestFailure, UnicodeDecodeError) as error:
        failure = error
    else:
        try:
            deadlines = verify_dates(ui, script)
            print("Application dates verified:", deadlines)
        except (RequestFailure, UnicodeDecodeError) as error:
            print(error)
            label_failure = error
    try:
        legal = access(TERMS, budget)
        check_terms(legal.get(TERMS)[0])
    except (RequestFailure, UnicodeDecodeError) as error:
        print(error)
        failure = failure or error
    if failure:
        raise failure
    api = access(INDEX, budget)
    read_failure = None
    for _ in range(2):
        try:
            result = json.loads(api.get(INDEX, inventory=True)[0])
            reads.append((result, deadlines))
        except (RequestFailure, json.JSONDecodeError,
                UnicodeDecodeError) as error:
            read_failure = f"Catalogue read failed at {INDEX}: {error}"
            print(read_failure)
    if len(reads) != 2:
        raise CoverageGap(read_failure)
    if label_failure:
        raise CoverageGap(f"English labels: {label_failure}") from label_failure
