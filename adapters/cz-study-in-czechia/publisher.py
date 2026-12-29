"""One physical request budget across the two public scholarship origins."""

from datetime import datetime, timezone
from http.client import HTTPException
import gzip
import re
import ssl
import time
import zlib
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked
from common.timing import apply

ORIGINS = ("https://studyin.gov.cz/", "https://studujnavs.gov.cz/")


class DetailUnavailable(RuntimeError):
    """An individual detail could not be collected after permitted attempts."""


class DetailGone(DetailUnavailable):
    """The portal explicitly reported HTTP 410 for a content URL."""

    def __init__(self, url):
        self.url = url
        super().__init__(f"HTTP 410 at {urlsplit(url).path}")


class Budget(RateLimit):
    def __init__(self, *timings):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0
        self.responses = 0
        self.completed = None
        self.started = time.monotonic()
        apply(self, *timings)

    def wait(self, inventory):
        now = time.time()
        resume = self.retry_at
        if inventory:
            resume = max(resume, self.inventory_at + self.inventory_gap)
        if len(self.starts) == 5:
            resume = max(resume, self.starts[0] + 60)
        delay = max(0, resume - now)
        # Leave time for the request, timing backup and publication.
        if (delay and time.monotonic() - self.started + delay + 10 * 60
                >= 6 * 3600):
            self.retry_at = max(self.retry_at, resume)
            raise RuntimeError(f"Publisher wait exceeds job window: {resume}")
        if delay:
            time.sleep(delay)
        self.starts.append(time.time())

    def observe(self, status, headers):
        now = time.time()
        until = self.quota_until if self.quota_until > now else 0
        super().observe(status, headers)
        self.quota_until = max(until, self.quota_until)
        # A longer window still applies when a shorter one sets the pace.
        policy = headers.get("RateLimit-Policy") or headers.get(
            "RateLimit-Limit", ""
        )
        for limit, seconds in re.findall(
                r"(\d{1,9})\s*;\s*w\s*=\s*(\d{1,9})", policy):
            if int(limit) and int(seconds):
                self.quota_until = max(self.quota_until, now + int(seconds))
        for prefix in ("RateLimit-", "X-RateLimit-"):
            reset = headers.get(prefix + "Reset", "")
            remaining = headers.get(prefix + "Remaining", "")
            if re.fullmatch(r"[0-9]{1,11}", reset) and re.fullmatch(
                    r"[0-9]{1,11}", remaining) and int(remaining):
                end = int(reset)
                if end < 1_000_000_000:
                    end += now
                if self.quota_interval:
                    self.quota_until = max(self.quota_until, end)
        if status == 429:
            # Increase learned gaps up to a viable next healthy run.
            self.physical_gap = max(
                self.physical_gap, min(30, self.physical_gap * 2)
            )
            self.inventory_gap = max(
                self.inventory_gap, min(90, self.inventory_gap * 2)
            )
            if (_retry_delay(headers.get("Retry-After")) is None
                    and self.strikes > 7):
                delay = 1800 * 2 ** min(self.strikes - 1, 28)
                self.retry_at = max(
                    self.retry_at, min(253402300798, time.time() + delay)
                )

    def complete(self, inventory, transport_error=False):
        now = time.time()
        self.responses += 1
        gap = self.physical_gap
        if self.quota_until > now:
            gap = max(gap, self.quota_interval or 0)
        else:
            self.quota_interval = None
            self.quota_until = 0
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now
        self.completed = datetime.fromtimestamp(now, timezone.utc).isoformat()


class Portal(Client):
    """Read error bodies before deciding whether a retry is permitted."""

    def _request(self, url, inventory):
        path = urlsplit(url).path
        if self.rules is None and path != "/robots.txt":
            raise ValueError("Unexpected robots redirect")
        if re.search(r"/(login|ucet|account|prihlasit|register)(/|$)", path,
                     re.I):
            raise Blocked(f"Login route {path}")
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise DetailUnavailable(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if status == 429:
                            # The quota response still governs an unreadable body.
                            body = b""
                        elif not attempt and not isinstance(error, ssl.SSLError):
                            print(f"Incomplete response at {path}, paced retry")
                            continue
                        else:
                            raise DetailUnavailable(
                                f"{path}: incomplete response"
                            ) from error
                markup = re.sub(
                    rb"<(script|style|template)\b[^>]*>.*?</\1\s*>",
                    b" ", body, flags=re.I | re.S,
                )
                markup = re.sub(
                    rb"<(\w+)\b[^>]*(?:\shidden\b|aria-hidden=['\"]true['\"]"
                    rb"|display\s*:\s*none)[^>]*>.*?</\1\s*>",
                    b" ", markup, flags=re.I | re.S,
                )
                if re.search(
                    rb'<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked'
                    rb'|verify (?:that )?you are human|checking your browser'
                    rb'|just a moment|attention required|sign in|login)\b'
                    rb'|<form[^>]+challenge-form|'
                    rb'<main\b[^>]*>\s*<form[^>]+(?:login|sign-in)',
                    markup, re.I,
                ):
                    raise Blocked(f"Publisher challenge or login at {path}")
                visible = re.sub(rb"<[^>]*>", b" ", markup)
                if re.search(
                    rb"verify (?:that )?you are human|human verification|"
                    rb"checking your browser|complete (?:the )?captcha|"
                    rb"captcha required", b" ".join(visible.split()), re.I
                ):
                    raise Blocked(f"Human verification at {path}")
                if not attempt and (status in (408, 429) or 500 <= status < 600):
                    print(f"HTTP {status} at {path}, paced retry")
                    continue
                if status == 429:
                    raise RuntimeError(f"HTTP 429 at {path}, cooldown")
                if self.rules and status == 410:
                    raise DetailGone(url)
                if status >= 500 or (self.rules and status >= 400):
                    raise DetailUnavailable(f"HTTP {status} at {path}")
                return status, headers, body
            finally:
                self.limiter.complete(inventory)


class Publisher:
    def __init__(self, *timings):
        self.budget = Budget(*timings)
        self.clients = {}

    def check(self, origin):
        client = Portal(origin)
        client.limiter = self.budget
        response = client.check_access()
        client.check_robots(response)
        self.budget.physical_gap = max(
            self.budget.physical_gap, client.rules.delay
        )
        self.budget.retry_at = max(
            self.budget.retry_at, time.time() + self.budget.physical_gap
        )
        self.clients[origin] = client

    def get(self, url, inventory=False):
        origin = "https://" + urlsplit(url).netloc + "/"
        if origin not in ORIGINS or urlsplit(url).scheme != "https":
            raise ValueError("Unexpected portal origin")
        if origin not in self.clients:
            try:
                self.check(origin)
            except DetailUnavailable as error:
                raise RuntimeError("Could not check robots.txt") from error
        return self.clients[origin].get(url, inventory)[0]
