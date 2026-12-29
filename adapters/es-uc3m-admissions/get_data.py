"""Read the public UC3M early admission pages under one publisher budget."""

import gzip
from http.client import HTTPException
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked

SOURCE = "es-uc3m-admissions"
WEBSITE = "https://www.uc3m.es/"
SOURCE_URL = (
    WEBSITE + "bachelor-degree/admission/application/"
    "international-students/early-admission"
)
POLICY = (WEBSITE + "inicio/informacion-legal/"
          "condiciones-generales-uso-portal-uc3m")
CALENDAR = SOURCE_URL + "/deadline"
CRITERIA = SOURCE_URL + "/what-is"


class PublisherRate(RateLimit):
    """Retain the publisher's completion gaps even with quota headers."""

    def __init__(self):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0
        # Reserve time for the timing upload and publication on Actions.
        self.collect_until = time.monotonic() + 6 * 3600 - 300

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at,
                                self.inventory_at + self.inventory_gap)
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        gap = max(self.physical_gap, self.robots_delay)
        if self.quota_until > now:
            gap = max(gap, self.quota_interval)
        self.retry_at = max(self.retry_at, now + gap)
        if transport_error:
            self.strikes += 1
            self.retry_at = max(self.retry_at,
                                now + 30 * 2 ** min(self.strikes - 1, 6))


class Publisher(Client):
    """Use shared redirects and robots checks with UC3M response handling."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter = PublisherRate()

    def _request(self, url, inventory):
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            failed = True
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read(8 * 1024 * 1024 + 1)
                    if len(body) > 8 * 1024 * 1024:
                        raise ValueError(f"Oversized response at {path}")
                    if body.startswith(b"\x1f\x8b"):
                        try:
                            body = gzip.decompress(body)
                        except (EOFError, zlib.error) as error:
                            if status != 200:
                                raise
                            raise ValueError(f"Invalid gzip at {path}") from error
                    visible = re.sub(
                        rb"<(script|style|template)\b.*?</\1>|<!--.*?-->",
                        b" ", body, flags=re.I | re.S,
                    )
                    visible = re.sub(rb"<[^>]*>", b" ", visible)
                    visible = b" ".join(visible.split())
                    if re.search(
                        rb"verify (?:that )?you are human|complete the captcha|"
                        rb"checking your browser|enable javascript and cookies",
                        visible, re.I,
                    ) or (status >= 400 and re.search(
                        rb"access denied|request blocked|permission denied|"
                        rb"just a moment\.\.\.", visible, re.I,
                    )):
                        raise Blocked(f"Publisher challenge at {path}")
                failed = 500 <= status < 600
                if not attempt and (failed or status == 429):
                    print(f"HTTP {status} {path}, waiting to retry", flush=True)
                    continue
                if status == 429:
                    raise PublisherCooldown(f"HTTP 429 at {path}")
                return status, headers, body
            finally:
                self.limiter.complete(inventory, transport_error=failed)


class PublisherCooldown(RuntimeError):
    """A repeated throttle ends collection for the current run."""


class _Conditions(HTMLParser):
    """Find explicit restrictions on automated collection in the terms."""

    def __init__(self):
        super().__init__()
        self.text = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.text.append(data)


def _check_conditions(policy):
    parser = _Conditions()
    parser.feed(policy)
    parser.close()
    text = " ".join(" ".join(parser.text).casefold().split())
    if not text:
        raise ValueError("Empty UC3M conditions")
    for sentence in re.split(r"[.;]", text):
        if re.search(r"prohibid[oa]|no se permite|not permitted|prohibited",
                     sentence) and re.search(
            r"scraping|crawling|automatizad|automated (?:access|collection)|"
            r"extracción de datos|data extraction", sentence
        ):
            raise Blocked("UC3M conditions prohibit automated collection")


def get_data(client):
    """Read both required pages after checking current access and conditions."""
    client.check_robots(client.check_access())
    policy, _ = client.get(POLICY)
    _check_conditions(policy)
    pages = []
    errors = []
    for url in (CALENDAR, CRITERIA):
        try:
            pages.append(client.get(url, inventory=url == CALENDAR)[0])
        except (Blocked, PublisherCooldown):
            raise
        except (OSError, HTTPException, RuntimeError, ValueError) as error:
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__
            )
            errors.append(f"{urlsplit(url).path} ({reason})")
    if errors:
        raise RuntimeError("Incomplete UC3M pages: " + ", ".join(errors))
    return pages
