"""Read the public grants.at catalogue and its programme-specific FAQ."""

import gzip
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from common import http_access, timing
from common import robots

SOURCE_URL = "https://grants.at/en/"
SERVICE = "https://ajs.scholarships.at/"
FAQ = (
    "https://oead.at/en/study-research-teaching/overview-grants-and-"
    "scholarships/ernst-mach-grant/faq-ernst-mach-grant-fachhochschule"
)


class RequestFailure(RuntimeError):
    """A local request failed without stopping the shared publisher budget."""


class Publisher(http_access.Client):
    """Share one budget across the public STIMA client and OeAD."""

    def __init__(self, window, *sources):
        self.window = window
        super().__init__(SOURCE_URL)
        self.policies = {}
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        timing.apply(self.limiter, *sources)

    def _get(self, url, inventory, policy, payload=None):
        for _ in range(6):
            self.window.check()
            parts = urllib.parse.urlsplit(url)
            if parts.scheme != "https" or parts.netloc != self.host:
                raise RequestFailure("Unexpected publisher redirect")
            if policy and parts.path != "/robots.txt":
                raise RequestFailure("Unexpected robots redirect")
            if not policy:
                self.rules.check(url)
            headers = {"User-Agent": http_access.USER_AGENT}
            if payload is not None:
                headers["Content-Type"] = "application/json; charset=utf-8"
            request = urllib.request.Request(url, payload, headers)
            status, headers, body = self._send(request, inventory)
            redirects = (307, 308) if payload else (301, 302, 303, 307, 308)
            if status in redirects and headers.get("Location"):
                url = urllib.parse.urljoin(url, headers["Location"])
                continue
            if policy and status in (404, 410):
                return "", headers
            if status != 200 and not (policy and status == 204):
                raise RequestFailure(f"HTTP {status} at {parts.path}")
            encoding = headers.get_content_charset() or "utf-8-sig"
            try:
                return body.decode(encoding).lstrip("\ufeff"), headers
            except (LookupError, UnicodeError) as error:
                raise RequestFailure(
                    f"Invalid encoding at {parts.path}"
                ) from error
        raise RequestFailure("Publisher redirect limit exceeded")

    def _send(self, request, inventory):
        limit = self.limiter
        path = urllib.parse.urlsplit(request.full_url).path
        for attempt in range(2):
            status = None
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            limit.wait(inventory, timeout=90)
            print(request.get_method(), self.host, path, attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except urllib.error.HTTPError as error:
                    response = error
                except (OSError, http.client.HTTPException) as error:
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
                        raise robots.Blocked(
                            f"Refusal at {path} (HTTP {status})"
                        )
                    if status == 429 and not limit.explicit_delay:
                        # Extend the shared fallback beyond its cap.
                        if limit.strikes > 7:
                            limit.retry_at = max(
                                limit.retry_at, time.time() + 1800 * 2 ** (
                                    limit.strikes - 1
                                )
                            )
                    self.window.check()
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
                    raise robots.Blocked(
                        f"Refusal at {path} (HTTP {status})"
                    )
                if status == 429 or 500 <= status < 600:
                    self._slow_down(inventory)
                    if not attempt:
                        continue
                    if status == 429:
                        raise RuntimeError(f"HTTP 429 at {path}")
                return status, headers, body
            except (OSError, http.client.HTTPException, EOFError,
                    zlib.error) as error:
                self._slow_down(inventory)
                if status == 429:
                    raise RuntimeError(f"HTTP 429 at {path}") from error
                if not attempt:
                    continue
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
        self.host = urllib.parse.urlsplit(url).netloc
        if self.host not in self.policies:
            self.website = url
            gap = self.limiter.robots_delay
            try:
                self.check_robots(self.check_access())
            finally:
                self.limiter.robots_delay = max(gap, self.limiter.robots_delay)
            self.policies[self.host] = self.rules
        self.rules = self.policies[self.host]
        return self._get(url, payload is not None, False, payload)[0]


def service(client, method, categories=None):
    payload = {"TemplateID": "44", "LanguageID": "0"}
    if categories:
        types = ";".join(map(str, categories))
        parameters = f"foerderart:{types},eingabetyp:4"
        payload["SearchParameters"] = urllib.parse.quote(parameters)
    body = json.dumps(payload).encode()
    return json.loads(client.read(SERVICE + method, body))


def get_data(client, inventory):
    """Check the aggregate and every advertised funding category."""
    home = client.read(SOURCE_URL)
    if not re.search(r"STIMAQuery\.View\s*\([^,]+,\s*2,\s*44\s*\)", home):
        raise ValueError("Unrecognized STIMA template")
    script = client.read(SERVICE + "JS_1.0/STIMAQuery.min.js")
    search = "STIMAEntrySearchForTextParameters"
    if search not in script or "GetMetadata" not in script:
        raise ValueError("Unrecognized STIMA search")
    metadata = service(client, "GetMetadata")
    if metadata["TemplateID"] != 44:
        raise ValueError("Unrecognized STIMA taxonomy")
    for item in metadata["FoerderArten"]:
        client.window.check()
        inventory.category(item)
    categories = inventory.categories
    if not categories:
        raise ValueError("Missing STIMA taxonomy")
    for key in (None, *categories):
        client.window.check()
        label = "All categories" if key is None else f"Category {key}"
        try:
            selected = categories if key is None else [key]
            results = service(client, search, selected)
            if not isinstance(results, list):
                raise ValueError("Expected STIMA result array")
        except (ValueError, RequestFailure, RecursionError) as error:
            reason = str(error) if isinstance(error, RequestFailure) else (
                type(error).__name__
            )
            inventory.failures.append(f"{label}: {reason}")
            continue
        print(label, len(results), flush=True)
        for row in results:
            client.window.check()
            inventory.add(row, key)
    if not inventory.combined or inventory.combined != inventory.parts:
        inventory.failures.append("STIMA inventory differs from category union")
    if inventory.fh:
        html = client.read(FAQ)
        client.window.check()
        inventory.apply_faq(html)
    if inventory.failures:
        raise RuntimeError("Incomplete STIMA inventory")
