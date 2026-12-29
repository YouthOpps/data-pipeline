"""Fulbright Germany's university and HAW study scholarship."""

from datetime import datetime, timezone
import gzip
from http.client import HTTPException
from html import unescape
import json
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request
from zoneinfo import ZoneInfo

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked, Robots

SOURCE = "de-fulbright-germany"
URL = ("https://www.fulbright.de/stipendien/programm/"
       "studienstipendium-uni-und-haw")


class Pacing(RateLimit):
    """Keep the publisher floors even when a rate header is present."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def __init__(self):
        super().__init__()
        self.started = time.monotonic()

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        self.collect_until = float("inf")
        now = time.time()
        if self.quota_until > now:
            self.retry_at = max(
                self.retry_at, min(self.quota_until,
                                   now + self.quota_interval))
        elapsed = time.monotonic() - self.started
        if self.retry_at - now + elapsed + 90 >= 6 * 3600:
            raise RuntimeError("Publisher wait exceeds Actions window")
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.physical_gap, self.quota_interval or 0)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now + self.inventory_gap
        print("Completed", datetime.now(timezone.utc).isoformat())

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            self.physical_gap = max(
                self.physical_gap, min(60, self.physical_gap * 2))
            self.inventory_gap = max(
                self.inventory_gap, min(120, self.inventory_gap * 2))
            if _retry_delay(headers.get("Retry-After")) is None:
                delay = 1800 * 2 ** min(self.strikes - 1, 26)
                self.retry_at = max(self.retry_at, time.time() + delay)


class Publisher(Client):
    def __init__(self):
        super().__init__(URL)
        self.limiter = Pacing()

    def check_robots(self, response):
        super().check_robots(response)
        self.legacy = self.rules
        if re.search(r"(?im)^\s*user-agent:\s*youthopp\s*(?:#|$)", response[0]):
            self.legacy = Robots(response[0], "YouthOpp")
        self.limiter.physical_gap = max(
            self.limiter.physical_gap, self.rules.delay, self.legacy.delay)

    def _request(self, url, inventory):
        if self.rules is not None:
            self.legacy.check(url)
            if re.search(r"/(?:login|sign-in)(?:/|$)", urlsplit(url).path):
                raise Blocked("Publisher requires login")
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            print("GET", path, attempt + 1)
            retry = False
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}") from error
                    retry = True
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                if re.search(
                        rb"cf-chl-|verify (?:that )?you are human|"
                        rb"checking your browser|just a moment\.\.\.|"
                        rb"<input\b[^>]*type=[\"']password|"
                        rb"<(?:title|h1)[^>]*>\s*(?:access denied|"
                        rb"request blocked)", body, re.I):
                    raise Blocked(f"Publisher challenge at {path}")
                if not attempt and (status == 429 or 500 <= status < 600):
                    print("Transient HTTP", status, path)
                    retry = True
                    continue
                return status, headers, body
            except (OSError, HTTPException) as error:
                raise RuntimeError(
                    f"{path}: response {type(error).__name__}") from error
            finally:
                self.limiter.complete(inventory, retry)


def _text(markup):
    return " ".join(unescape(re.sub(r"<[^>]*>", " ", markup)).split())


BERLIN = ZoneInfo("Europe/Berlin")


def expired(deadline, now):
    if not deadline:
        return False
    if "T" in deadline:
        return now > datetime.fromisoformat(deadline)
    return now.astimezone(BERLIN).date().isoformat() > deadline


def _programme(page, now):
    """Read the detail component rather than its related programme cards."""
    payload = re.search(
        r'<script\b[^>]*\bid="__NUXT_DATA__"[^>]*>(.*?)</script>',
        page, re.S)
    if not payload:
        raise ValueError("Missing programme data")
    values = json.loads(payload[1])
    blocks = [
        values[block["content"]] for block in values
        if isinstance(block, dict) and "type" in block and "content" in block
        and values[block["type"]] == "fulbrightprogram_detail"
    ]
    if len(blocks) != 1:
        raise ValueError("Ambiguous programme detail")
    data = values[blocks[0]["data"]]
    detail = values[data["detail"]]
    if values[detail["canonical"]] != urlsplit(URL).path:
        raise ValueError("Unexpected programme path")
    title = _text(values[detail["title"]])
    summary = _text(values[detail["teaser"]])
    if not title or not summary or len(summary) > 600:
        raise ValueError("Missing or invalid programme facts")

    sections = []
    for index in values[data["contentElements"]]:
        content = values[values[index]["content"]]
        if "bodytext" in content:
            sections.append(_text(values[content["bodytext"]]))
    application = " ".join(sections)
    if not application:
        raise ValueError("Missing application information")
    closed = re.search(
        r"Bewerbungsfrist\b[^.]*\bverstrichen|"
        r"Bewerbungsverfahren\b[^.]*\babgeschlossen|"
        r"Bewerbungsphase\b[^.]*\bgeschlossen", application, re.I)
    start = values[detail["openToApplyFrom"]]
    end = values[detail["openToApplyUntil"]]
    opened = values[detail["isOpenToApply"]]
    if not isinstance(opened, bool):
        raise ValueError("Unknown application flag")
    print("Programme", values[detail["uid"]], title,
          "window", start, end, "open", opened, "closed", bool(closed))
    if closed and opened:
        raise ValueError("Conflicting application status")
    application_start = None
    if start:
        first_day = datetime.strptime(start, "%d.%m.%Y").date()
        application_start = first_day.isoformat()
        if first_day > now.astimezone(BERLIN).date():
            if opened:
                raise ValueError("Application open before published start")
            return []
    deadline = None
    if end:
        day = datetime.strptime(end, "%d.%m.%Y")
        deadline = day.date().isoformat()
        clock = re.search(
            r"Bewerbungsfrist[^;]{0,80}?(\d{1,2}):(\d{2})\s*Uhr",
            application, re.I)
        if clock:
            deadline = day.replace(
                hour=int(clock[1]), minute=int(clock[2]),
                tzinfo=BERLIN).isoformat()
        if not closed and opened == expired(deadline, now):
            raise ValueError("Application flag conflicts with deadline")
    status = "open" if opened else "unknown"
    if closed:
        status = "expired"
    return [dict(title=title, summary=summary, deadline=deadline,
                 application_start=application_start, status=status)]


def get_data(client):
    page, _ = client.get(URL, inventory=True)
    return _programme(page, datetime.now(timezone.utc))
