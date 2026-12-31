"""University of Zagreb request spacing and transient response handling."""

from http.client import IncompleteRead
import os
import re
import socket
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked


class Unavailable(RuntimeError):
    """A single resource failed without a publisher-wide restriction."""


class Interrupted(Unavailable):
    """A transient service or transport failure exhausted the retry."""


class Missing(Unavailable):
    """The publisher reported that a resource is absent."""


class Budget(RateLimit):
    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0
    service_failures = 0

    def observe(self, status, headers):
        now = time.time()
        windows = []
        if self.quota_interval and self.quota_until > now:
            windows.append((self.quota_interval, self.quota_until))
        self.quota_interval = None
        self.quota_until = 0
        super().observe(status, {"Retry-After": headers.get("Retry-After")})
        if status == 503:
            self.service_failures += 1
            pause = min(900, 30 * 2 ** min(self.service_failures - 1, 5))
            self.retry_at = max(self.retry_at, now + pause)
        else:
            self.service_failures = 0
        for key in ("RateLimit-Policy", "RateLimit-Limit"):
            for value in headers.get(key, "").split(","):
                if ";w=" in value.replace(" ", ""):
                    super().observe(status=200, headers={key: value})
                    if self.quota_interval:
                        windows.append((self.quota_interval, self.quota_until))
                        self.quota_interval = None
                        self.quota_until = 0
        for prefix in ("RateLimit-", "X-RateLimit-"):
            window = {prefix + key: headers.get(prefix + key, "")
                      for key in ("Remaining", "Reset", "Limit")}
            super().observe(200, window)
            if self.quota_interval:
                windows.append((self.quota_interval, self.quota_until))
                self.quota_interval = None
                self.quota_until = 0
        if windows:
            self.quota_interval = max(gap for gap, _ in windows)
            self.quota_until = max(until for _, until in windows)
        if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
            fallback = 1800 * 2 ** min(self.strikes - 1, 28)
            self.retry_at = max(
                self.retry_at, min(253402300799, now + fallback)
            )

    def wait(self, inventory):
        now = time.time()
        if self.quota_until > now:
            self.retry_at = max(
                self.retry_at,
                now + self.last - time.monotonic() + self.quota_interval,
            )
        self.retry_at = max(self.retry_at, now + self.last - time.monotonic()
                            + max(self.physical_gap, self.robots_delay))
        if inventory:
            self.retry_at = max(self.retry_at,
                                self.inventory_at + self.inventory_gap)
        if self.retry_at > now + 60:
            print("Publisher wait until", self.retry_at, flush=True)
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(self.retry_at, now + self.physical_gap,
                            now + self.robots_delay)
        # A fresh runner cannot reuse the previous job's monotonic clock.
        if self.quota_interval and self.quota_until > now:
            self.retry_at = max(self.retry_at, now + self.quota_interval)


def transient(error):
    """Retry interrupted transport only, keeping TLS verification terminal."""
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, ssl.SSLCertVerificationError):
        return False
    if isinstance(reason, ssl.SSLError):
        return isinstance(reason, (
            ssl.SSLEOFError, ssl.SSLZeroReturnError,
            ssl.SSLWantReadError, ssl.SSLWantWriteError,
        )) or getattr(reason, "reason", None) == "UNEXPECTED_EOF_WHILE_READING"
    if isinstance(reason, socket.gaierror):
        return reason.errno == socket.EAI_AGAIN
    return isinstance(reason, (TimeoutError, ConnectionError, IncompleteRead))


class University(Client):
    def __init__(self, website):
        super().__init__(website)
        self.limiter = Budget()
        self.delayed = set()
        self.rechecking = False
        # Only defer waits that cannot fit in the hosted job.
        self.limiter.collect_until = float("inf")
        if os.environ.get("GITHUB_ACTIONS"):
            self.limiter.collect_until = time.monotonic() + 6 * 3600 - 300

    def get(self, url, inventory=False):
        # A delayed read has one attempt, including any permitted redirect.
        self.rechecking = url in self.delayed
        try:
            return super().get(url, inventory)
        finally:
            self.rechecking = False

    def pdf(self, url):
        self.rechecking = url in self.delayed
        try:
            return self._pdf(url)
        finally:
            self.rechecking = False

    def _pdf(self, url):
        for _ in range(6):
            parts = urlsplit(url)
            if parts.scheme != "https" or parts.netloc != self.host:
                raise ValueError("Unexpected document origin")
            self.rules.check(url)
            status, headers, body = self._request(url, False)
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                url = urljoin(url, headers["Location"])
                continue
            if status == 429:
                raise RuntimeError(f"Document HTTP {status} at {parts.path}")
            if status != 200 or not body.startswith(b"%PDF-"):
                raise Unavailable(f"Invalid document HTTP {status} at {parts.path}")
            return body
        raise Unavailable("Too many document redirects")

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            self.last_path = path
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=60)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 407, 451, 511):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read(30000001)
                    if len(body) > 30000000:
                        raise ValueError(f"Oversized response at {path}")
                    length = headers.get("Content-Length")
                    if re.search(
                        rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                        rb"request blocked|verify (?:that )?you are human|"
                        rb"checking your browser|just a moment|"
                        rb"attention required)",
                        body, re.I
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if (length and length.isdigit()
                            and len(body) != int(length)):
                        raise IncompleteRead(body)
                if status in (429, 503) and re.search(
                    rb"verify (?:that )?you are human|prove you are human|"
                    rb"checking your browser|complete (?:the )?captcha|"
                    rb"(?:h|re)captcha|/cdn-cgi/challenge-platform/",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if not attempt and not self.rechecking and (
                    status == 429 or 500 <= status < 600
                ):
                    print(f"HTTP {status} at {path}, paced retry")
                    continue
                if status in (404, 410) and self.rules is not None:
                    raise Missing(f"HTTP {status} at {path}")
                if status == 503:
                    raise Interrupted(f"HTTP {status} at {path}")
                if status >= 400 and status not in (404, 410, 429):
                    raise Unavailable(f"HTTP {status} at {path}")
                return status, headers, body
            except (OSError, IncompleteRead) as error:
                # An unreadable quota or challenge response cannot be cleared.
                reason = error.reason if isinstance(error, URLError) else error
                if status in (429, 503) or (
                    isinstance(reason, ssl.SSLError) and not transient(error)
                ):
                    raise RuntimeError(
                        f"{path}: {type(reason).__name__}"
                    ) from error
                if not transient(error):
                    raise Unavailable(
                        f"{path}: {type(reason).__name__}"
                    ) from error
                if attempt or self.rechecking:
                    raise Interrupted(
                        f"{path}: {type(reason).__name__}"
                    ) from error
                print(f"{path}: interrupted transport, paced retry")
            finally:
                self.limiter.complete(inventory)
