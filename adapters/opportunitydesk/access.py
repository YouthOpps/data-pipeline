"""Opportunity Desk pacing and bounded retries on the shared HTTP client."""

import gzip
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request
import zlib

from common.http_access import Blocked, Client, USER_AGENT
from common.rate_limit import RateLimit


class DeskLimit(RateLimit):
    """Carry observed delays through redirects, retries and later runs."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory):
        now = time.time()
        if self.quota_until > now and not self.starts:
            self.retry_at = max(self.retry_at, now + self.quota_interval)
        if self.starts and self.robots_delay:
            remaining = self.last + self.robots_delay - time.monotonic()
            self.retry_at = max(self.retry_at, now + remaining)
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        super().wait(inventory, timeout=90)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.physical_gap, self.robots_delay)
        if self.quota_until > now:
            gap = max(gap, self.quota_interval)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now + max(gap, self.inventory_gap)

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            # Keep the exponential wait separate from the steady request rate.
            gap = min(30, 12.2 + self.strikes)
            self.physical_gap = max(self.physical_gap, gap)
            gap = min(60, 30 + self.strikes)
            self.inventory_gap = max(self.inventory_gap, gap)


class DeskClient(Client):
    """Inspect error bodies before deciding whether a request can be retried."""

    def __init__(self, website, retry_at=None, strikes=0):
        super().__init__(website)
        self.limiter = DeskLimit(retry_at, strikes)

    def _request(self, url, inventory):
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            received = False
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                received = True
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    data = response.read()
                    if (data.startswith(b"\x1f\x8b")
                            or headers.get("Content-Encoding") == "gzip"):
                        data = gzip.decompress(data)
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                reason = error.reason if isinstance(error, URLError) else error
                # An unreadable body must never turn a quota response into
                # a recoverable URL gap. The limiter already observed it.
                if received and status == 429:
                    raise RuntimeError(
                        f"HTTP 429 at {path} — publisher cooldown"
                    ) from error
                if isinstance(reason, ssl.SSLError):
                    if attempt or isinstance(reason, ssl.SSLCertVerificationError):
                        raise RuntimeError(f"TLS failure at {path}") from error
                    continue
                if received or attempt:
                    raise RuntimeError(
                        f"{path} failed with {type(reason).__name__}"
                    ) from error
                continue
            finally:
                self.limiter.complete(inventory)
            if status not in (408, 429) and not 500 <= status < 600:
                return status, headers, data
            if re.search(
                rb"cf-chl-|(?:verify|confirm) (?:that )?you are human|"
                rb"checking your browser|access denied|request blocked|"
                rb"<title>\s*just a moment|captcha challenge", data, re.I
            ):
                raise Blocked(f"Publisher challenge at {path}")
            if attempt:
                return status, headers, data
            print(f"HTTP {status} at {path}, pacing retry", flush=True)
