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

from common import http_access, timing
from common.robots import Blocked

SOURCE_URL = "https://grants.at/en/"
SERVICE = "https://ajs.scholarships.at/"
FAQ = (
    "https://oead.at/en/study-research-teaching/overview-grants-and-"
    "scholarships/ernst-mach-grant/faq-ernst-mach-grant-fachhochschule"
)
FH = (44772, 0)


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
            if policy and status in (404, 410):
                return "", headers
            redirects = (307, 308) if payload else (301, 302, 303, 307, 308)
            if status in redirects and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            if status != 200 and not (policy and status == 204):
                raise RuntimeError(f"HTTP {status} at {parts.path}")
            encoding = headers.get_content_charset() or "utf-8-sig"
            return body.decode(encoding).lstrip("\ufeff"), headers
        raise RuntimeError("Publisher redirect limit exceeded")

    def _send(self, request, inventory):
        limit = self.limiter
        path = urlsplit(request.full_url).path
        for attempt in range(2):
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
                        raise RuntimeError(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    print("HTTP", status, path, flush=True)
                    headers = response.headers
                    limit.observe(status, headers)
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                if status in (401, 403, 451) or (
                    headers.get("cf-mitigated", "").lower() == "challenge"
                    or re.search(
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
                if status == 429 and not headers.get("Retry-After"):
                    # Extend the shared fallback beyond its capped escalation.
                    if limit.strikes > 7:
                        limit.retry_at = max(
                            limit.retry_at, time.time() + 1800 * 2 ** (
                                limit.strikes - 1
                            )
                        )
                if status == 429 or 500 <= status < 600:
                    self._slow_down(inventory)
                    if not attempt:
                        continue
                return status, headers, body
            except (OSError, HTTPException) as error:
                self._slow_down(inventory)
                raise RuntimeError(f"Response failed at {path}") from error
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
    for item in metadata["FoerderArten"]:
        key = item["ID"]
        if type(key) is not int or key <= 0 or key in categories:
            raise ValueError("Invalid funding category")
        categories[key] = item["T"]
    if not categories or metadata["TemplateID"] != 44:
        raise ValueError("Missing STIMA taxonomy")
    rows = service(client, search, categories)
    print("All categories", len(rows), flush=True)
    parts = {}
    failures = []
    for key in categories:
        try:
            parts[key] = service(client, search, [key])
            print("Category", key, len(parts[key]), flush=True)
        except Blocked:
            raise
        except (ValueError, RuntimeError) as error:
            print("Incomplete category", key, type(error).__name__)
            failures.append(key)
    if failures:
        raise RuntimeError(f"Missing STIMA categories {failures}")
    faq = client.read(FAQ) if any(
        (row["StipFoeID"], row["HZGID"]) == FH for row in rows
    ) else None
    return categories, rows, parts, faq
