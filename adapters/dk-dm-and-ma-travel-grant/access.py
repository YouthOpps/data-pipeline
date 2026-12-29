"""DM request pacing and response handling."""

import gzip
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked


class PublisherDeferred(RuntimeError):
    """The remaining run cannot continue within the publisher budget."""


class Budget(RateLimit):
    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def observe(self, status, headers):
        previous_until = self.quota_until
        super().observe(status, headers)
        self.quota_until = max(previous_until, self.quota_until)
        if self.quota_interval:
            policy = headers.get("RateLimit-Policy") or headers.get(
                "RateLimit-Limit", ""
            )
            for seconds in re.findall(r";\s*w\s*=\s*(\d{1,9})\b", policy):
                self.quota_until = max(
                    self.quota_until, time.time() + int(seconds)
                )
            for prefix in ("RateLimit-", "X-RateLimit-"):
                reset = headers.get(prefix + "Reset", "")
                if reset.isdecimal() and len(reset) <= 11:
                    until = int(reset)
                    if until < 1_000_000_000:
                        until += time.time()
                    self.quota_until = max(self.quota_until, until)
        for value in headers.get_all("Retry-After", []):
            delay = _retry_delay(value)
            if delay is not None:
                self.retry_at = max(self.retry_at, time.time() + delay)
        if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
            delay = 1800 * 2 ** min(self.strikes - 1, 38)
            self.retry_at = max(
                self.retry_at, min(253402300799, time.time() + delay)
            )

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        try:
            super().wait(inventory)
        except RuntimeError as error:
            raise PublisherDeferred(str(error)) from error

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.retry_at = max(self.retry_at, now + self.physical_gap,
                            now + self.robots_delay,
                            now + (self.quota_interval or 0))
        if inventory:
            self.inventory_at = max(
                self.inventory_at, now + self.inventory_gap
            )


class DMClient(Client):
    def __init__(self):
        super().__init__("https://dm.dk/")
        self.limiter = Budget()
        # Reserve time for timing backup and publication within Actions.
        self.limiter.collect_until = time.monotonic() + 6 * 3600 - 300

    def _request(self, url, inventory):
        path = urlsplit(url).path
        if re.search(r"/(?:login|log-ind|signin)(?:/|$)", path, re.I):
            raise Blocked(f"Login required at {path}")
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Challenge at {path}")
                    if status == 429 and attempt:
                        raise PublisherDeferred(
                            f"HTTP 429 at {path} — publisher cooldown"
                        )
                    body = response.read()
                    if body.startswith(b"\x1f\x8b"):
                        try:
                            body = gzip.decompress(body)
                        except zlib.error as error:
                            raise RuntimeError(f"Invalid gzip at {path}") from error
                visible = re.sub(
                    rb"<(?:script|style)\b[^>]*>.*?</(?:script|style)>|"
                    rb"<!--.*?-->", b"", body, flags=re.I | re.S,
                )
                if re.search(
                    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request "
                    rb"blocked|verify (?:that )?you are human|checking your "
                    rb"browser|just a moment|log ind|sign in|login|captcha)\b"
                    rb"|(?:complete|solve) (?:the |a )?captcha"
                    rb"|verify (?:that )?you are human|checking your browser"
                    rb"|(?:human|browser) verification required",
                    visible, re.I,
                ):
                    raise Blocked(f"Access restriction at {path}")
                if not attempt and (status == 429 or 500 <= status < 600):
                    print(f"HTTP {status} at {path}, retrying after delay")
                    continue
                return status, headers, body
            except (OSError, HTTPException, EOFError) as error:
                raise RuntimeError(f"Response failed at {path}") from error
            finally:
                self.limiter.complete(inventory)
