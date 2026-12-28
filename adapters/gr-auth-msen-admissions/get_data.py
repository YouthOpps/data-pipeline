"""Collect the public MSEn admissions inventory."""

import gzip
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common import timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import _retry_delay
from common.robots import Blocked

WEBSITE = "https://msen.auth.gr/"
SOURCE_URL = WEBSITE + "admissions"


class AdmissionsClient(Client):
    """Keep the shared redirect and robots checks, including on retries."""

    def __init__(self, *sources):
        super().__init__(WEBSITE)
        limiter = self.limiter
        # Leave time for the timing backup and publication.
        limiter.collect_until = time.monotonic() + 6 * 3600 - 300
        timing.apply(limiter, *sources)
        limiter.physical_gap = max(12.2, getattr(limiter, "physical_gap", 0))
        limiter.inventory_gap = max(30, getattr(limiter, "inventory_gap", 0))
        limiter.inventory_at = getattr(limiter, "inventory_at", 0)

    def _request(self, url, inventory):
        limiter = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            limiter.robots_delay = max(
                limiter.robots_delay, limiter.physical_gap
            )
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap,
                )
            limiter.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    self._increase_gaps()
                    if attempt or isinstance(
                        getattr(error, "reason", error), ssl.SSLError
                    ):
                        raise
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    limiter.observe(status, headers)
                    if status == 429 or 500 <= status < 600:
                        self._increase_gaps()
                    if status == 429 and _retry_delay(
                        headers.get("Retry-After")
                    ) is None:
                        delay = 1800 * 2 ** min(limiter.strikes - 1, 26)
                        limiter.retry_at = max(
                            limiter.retry_at, time.time() + delay
                        )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                if headers.get("cf-mitigated") == "challenge" or re.search(
                    rb"(?i)cf-chl-|/cdn-cgi/challenge-platform/|"
                    rb"<form\b[^>]*(?:login|sign-in)[^>]*>"
                    rb"(?:(?!</form>).)*?type=[\"']password[\"']|"
                    rb"<(?:title|h1)[^>]*>\s*(?:access denied|request blocked|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"just a moment|forbidden|captcha|login required|"
                    rb"sign in to continue)", body, re.S
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print(f"HTTP {status} at {path}, paced retry")
            finally:
                limiter.complete(inventory)
                completed = time.time()
                if inventory:
                    limiter.inventory_at = completed
                limiter.retry_at = max(
                    limiter.retry_at, completed + limiter.physical_gap,
                )
                if limiter.quota_interval:
                    limiter.retry_at = max(
                        limiter.retry_at, completed + limiter.quota_interval
                    )

    def _increase_gaps(self):
        limiter = self.limiter
        for key in ("physical_gap", "inventory_gap"):
            gap = getattr(limiter, key)
            setattr(limiter, key, max(gap, min(2 * gap, 3600)))


def get_data(client):
    """Read the entire admissions page under the current robots rules."""
    response = client.check_access()
    client.check_robots(response)
    client.limiter.physical_gap = max(
        client.limiter.physical_gap, client.rules.delay
    )
    client.limiter.inventory_gap = max(
        client.limiter.inventory_gap, client.rules.delay
    )
    page, _ = client.get(SOURCE_URL, inventory=True)
    return page
