"""Read the public grants.at catalogue and its programme-specific FAQ."""

import gzip
from http.client import HTTPException
import json
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import Request
import zlib

from common import http_access, timing
from common.robots import Blocked

SOURCE_URL = "https://grants.at/en/"
SERVICE = "https://ajs.scholarships.at/"
FAQ = (
    "https://oead.at/en/study-research-teaching/overview-grants-and-"
    "scholarships/ernst-mach-grant/faq-ernst-mach-grant-fachhochschule"
)
FH = (44772, 0)


class RequestFailure(RuntimeError):
    """A local request failed without stopping the shared publisher budget."""


class Publisher(http_access.Client):
    """Share one budget across the public STIMA client and OeAD."""

    def __init__(self, *sources):
        super().__init__(SOURCE_URL)
        self.policies = {}
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        timing.apply(self.limiter, *sources)
        # Reserve time for the backup and publication within the Actions job.
        self.limiter.collect_until = time.monotonic() + 6 * 3600 - 300

    def _get(self, url, inventory, policy, payload=None):
        for _ in range(6):
            parts = urlsplit(url)
            if parts.scheme != "https" or parts.netloc != self.host:
                raise ValueError("Unexpected publisher redirect")
            if policy and parts.path != "/robots.txt":
                raise ValueError("Unexpected robots redirect")
            if not policy:
                self.rules.check(url)
            headers = {"User-Agent": http_access.USER_AGENT}
            if payload is not None:
                headers["Content-Type"] = "application/json; charset=utf-8"
            request = Request(url, payload, headers)
            status, headers, body = self._send(request, inventory)
            redirects = (307, 308) if payload else (301, 302, 303, 307, 308)
            if status in redirects and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            if policy and status in (404, 410):
                return "", headers
            if status != 200 and not (policy and status == 204):
                raise RequestFailure(f"HTTP {status} at {parts.path}")
            encoding = headers.get_content_charset() or "utf-8-sig"
            try:
                return body.decode(encoding).lstrip("\ufeff"), headers
            except LookupError as error:
                raise RequestFailure(f"Invalid encoding at {parts.path}") from error
        raise RequestFailure("Publisher redirect limit exceeded")

    def _send(self, request, inventory):
        limit = self.limiter
        path = urlsplit(request.full_url).path
        for attempt in range(2):
            status = None
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            limit.wait(inventory)
            print(request.get_method(), self.host, path, attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self._slow_down(inventory)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RequestFailure(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    print("HTTP", status, path, flush=True)
                    headers = response.headers
                    limit.observe(status, headers)
                    if status in (401, 403, 451) or (
                        headers.get("cf-mitigated", "").lower() == "challenge"
                    ):
                        raise Blocked(f"Refusal at {path} (HTTP {status})")
                    if status == 429 and not headers.get("Retry-After"):
                        # Extend the shared fallback beyond its capped escalation.
                        if limit.strikes > 7:
                            limit.retry_at = max(
                                limit.retry_at, time.time() + 1800 * 2 ** (
                                    limit.strikes - 1
                                )
                            )
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                if (
                    re.search(
                        rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                        rb"request blocked|verify (?:that )?you are human|"
                        rb"checking your browser|just a moment\.\.\.)"
                        rb"\s*</(?:title|h1)>", body, re.I
                    )
                    or (status >= 400 and re.search(
                        rb"\b(?:verify (?:that )?you are human|"
                        rb"human verification|access denied|request blocked|"
                        rb"cf-chl-)\b", body, re.I
                    ))
                ):
                    raise Blocked(f"Refusal at {path} (HTTP {status})")
                if status == 429 or 500 <= status < 600:
                    self._slow_down(inventory)
                    if not attempt:
                        continue
                    if status == 429:
                        raise RuntimeError(f"HTTP 429 at {path}")
                return status, headers, body
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                self._slow_down(inventory)
                if status == 429:
                    raise RuntimeError(f"HTTP 429 at {path}") from error
                raise RequestFailure(f"Response failed at {path}") from error
            finally:
                limit.complete(inventory)
                now = time.time()
                if inventory:
                    limit.inventory_at = now
                limit.retry_at = max(
                    limit.retry_at, now + limit.robots_delay,
                    now + limit.physical_gap,
                    now + (limit.quota_interval or 0)
                )
                print("Completed", path, now, flush=True)

    def _slow_down(self, inventory):
        limit = self.limiter
        if limit.physical_gap < 60:
            limit.physical_gap = min(60, limit.physical_gap * 2)
        if inventory and limit.inventory_gap < 120:
            limit.inventory_gap = min(120, limit.inventory_gap * 2)

    def read(self, url, payload=None):
        self.host = urlsplit(url).netloc
        if self.host not in self.policies:
            self.website = url
            gap = self.limiter.robots_delay
            self.check_robots(self.check_access())
            self.limiter.robots_delay = max(gap, self.limiter.robots_delay)
            self.policies[self.host] = self.rules
        self.rules = self.policies[self.host]
        return self._get(url, payload is not None, False, payload)[0]


def service(client, method, categories=None):
    payload = {"TemplateID": "44", "LanguageID": "0"}
    if categories:
        types = ";".join(map(str, categories))
        payload["SearchParameters"] = quote(f"foerderart:{types},eingabetyp:4")
    body = json.dumps(payload).encode()
    return json.loads(client.read(SERVICE + method, body))


def get_data(client):
    """Reconcile the public index against each advertised funding category."""
    home = client.read(SOURCE_URL)
    if not re.search(r"STIMAQuery\.View\s*\([^,]+,\s*2,\s*44\s*\)", home):
        raise ValueError("Unrecognized STIMA template")
    script = client.read(SERVICE + "JS_1.0/STIMAQuery.min.js")
    search = "STIMAEntrySearchForTextParameters"
    if search not in script or "GetMetadata" not in script:
        raise ValueError("Unrecognized STIMA search")
    metadata = service(client, "GetMetadata")
    categories = {}
    failures = []
    for item in metadata["FoerderArten"]:
        key = item.get("ID") if isinstance(item, dict) else None
        if type(key) is not int or key <= 0:
            failures.append("Invalid funding category")
            continue
        title = item.get("T")
        previous = categories.setdefault(key, title)
        if not isinstance(title, str) or previous != title:
            failures.append(f"Invalid category label {key}")
    if not categories or metadata["TemplateID"] != 44:
        raise ValueError("Missing STIMA taxonomy")
    rows = []
    parts = {}
    has_fh = False
    for key in (None, *categories):
        label = "All categories" if key is None else f"Category {key}"
        try:
            results = service(client, search, categories if key is None else [key])
            if not isinstance(results, list):
                raise ValueError("Expected STIMA result array")
        except (ValueError, RequestFailure) as error:
            print("Incomplete", label, type(error).__name__)
            failures.append(label)
            continue
        print(label, len(results), flush=True)
        if key is None:
            rows = results
        else:
            parts[key] = results
        has_fh = has_fh or any(
            isinstance(row, dict)
            and (row.get("StipFoeID"), row.get("HZGID")) == FH
            for row in results
        )
    faq = client.read(FAQ) if has_fh else None
    if failures:
        raise RuntimeError(f"Incomplete STIMA inventory: {', '.join(failures)}")
    return categories, rows, parts, faq
