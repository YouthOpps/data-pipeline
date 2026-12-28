"""Collect the public CampusBourses English catalogue."""

import gzip
from http.client import HTTPException
import json
import re
import ssl
import time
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

    def wait(self, inventory):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(self.retry_at,
                                self.inventory_at + self.inventory_gap)
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(self.retry_at, now + self.robots_delay,
                            now + (self.quota_interval or 0))
        print("Completed", now, "next", self.retry_at)


class Publisher(Client):
    def _request(self, url, inventory):
        """Read error bodies before retrying and never replay a failed read."""
        request = Request(url, headers={"User-Agent": USER_AGENT})
        budget = self.limiter
        for attempt in range(2):
            budget.wait(inventory)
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
                    raise RuntimeError(f"Connection failed at {url}") from error
                continue
            try:
                with response:
                    status, headers = response.status, response.headers
                    budget.observe(status, headers)
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
            finally:
                budget.complete(inventory)
            print("HTTP", status, len(body))
            challenge = headers.get("cf-mitigated", "").lower() == "challenge"
            if challenge or re.search(
                rb"(?i)cf-chl-|<(\s*title|h1)\b[^>]*>\s*(access denied|"
                rb"request blocked|verify (that )?you are human|"
                rb"checking your browser|just a moment|captcha|login|sign in)"
                rb"|(?:^|\n)\s*(?:access denied|request blocked|"
                rb"verify (?:that )?you are human)\b", body
            ):
                raise Blocked(f"Publisher challenge at {url}")
            if attempt or not (status == 429 or 500 <= status < 600):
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


def get_data(budget):
    ui = access(HOME, budget)
    home, _ = ui.get(HOME, inventory=True)
    scripts = re.findall(r'<script\b[^>]*\bsrc=["\']([^"\']+)', home, re.I)
    bundle, = [s for s in scripts if re.fullmatch(r"/?main[-.][\w-]+\.js", s)]
    script, _ = ui.get("https://" + ui.host + "/" + bundle.lstrip("/"))
    if API not in script or "sgetgrants/" not in script:
        raise ValueError("Public catalogue route unverified")
    labels, _ = ui.get("https://" + ui.host + "/i18n/en.json")
    try:
        label = json.loads(labels)["vlist"]["date-candidature"]
    except (ValueError, KeyError, TypeError):
        label = ""
    deadlines = isinstance(label, str) and application_dates(script, label)
    print("Application dates verified:", deadlines)
    legal = access(TERMS, budget)
    terms, _ = legal.get(TERMS)
    check_terms(terms)
    api = access(INDEX, budget)
    first = json.loads(api.get(INDEX, inventory=True)[0])
    second = json.loads(api.get(INDEX, inventory=True)[0])
    return first, second, deadlines
