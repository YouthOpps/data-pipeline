"""Read the public Cloudflare board using one publisher budget."""

import json
import re
import ssl
import time
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import _retry_delay
from common.robots import Blocked

BOARD = "https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs"


class BoardError(RuntimeError):
    """A fixed diagnostic safe for the source metadata."""


def _refusal(body):
    """Recognize an explicit denial page or standalone challenge message."""
    message = (rb"(?:access denied|request blocked|verify (?:that )?"
               rb"you are human|checking your browser|"
               rb"enable cookies to continue|just a moment\.\.\.|"
               rb"login required|sign in to continue|captcha required)")
    return (re.fullmatch(message + rb"[.!]?", body.strip(), re.I)
            or re.search(rb"<(?:title|h1)\b[^>]*>\s*" + message
                         + rb"[.!]?\s*</(?:title|h1)>", body, re.I))


class Board(Client):
    """Inspect throttle bodies and retry only before headers or after close."""

    def __init__(self):
        super().__init__(BOARD)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT,
                                        "Accept": "application/json"})
        rate = self.limiter
        path = urlsplit(url).path
        for attempt in range(2):
            rate.robots_delay = max(rate.robots_delay, rate.physical_gap)
            if inventory:
                rate.retry_at = max(rate.retry_at, rate.inventory_at)
            try:
                rate.wait(inventory)
            except RuntimeError as error:
                raise BoardError(f"{path}: {error}") from error
            print(f"GET {path} attempt {attempt + 1}")
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self._backoff(inventory)
                    if attempt or isinstance(reason, ssl.SSLError):
                        failure = type(reason).__name__
                        raise BoardError(
                            f"{path}: connection failed ({failure})") from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    rate.observe(status, headers)
                    if status == 429 and _retry_delay(
                            headers.get("Retry-After")) is None:
                        delay = 1800 * 2 ** (rate.strikes - 1)
                        rate.retry_at = max(rate.retry_at, time.time() + delay)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"{path}: challenge HTTP {status}")
                    if status in (401, 403, 451):
                        raise Blocked(f"{path}: HTTP {status}")
                    body = response.read()
            except (OSError, HTTPException) as error:
                self._backoff(inventory)
                raise BoardError(
                    f"{path}: response failed ({type(error).__name__})"
                ) from error
            finally:
                rate.complete(inventory)
                now = time.time()
                if rate.quota_interval and rate.quota_until > now:
                    gap = min(rate.quota_interval, rate.quota_until - now)
                    rate.retry_at = max(rate.retry_at, now + gap)
                rate.retry_at = max(rate.retry_at, now + rate.robots_delay)
                if inventory:
                    rate.inventory_at = now + rate.inventory_gap
                print(f"Completed {now:.3f}")
            if _refusal(body):
                raise Blocked(f"{path}: publisher challenge HTTP {status}")
            if status != 429 and not 500 <= status < 600:
                return status, headers, body
            print(f"HTTP {status}")
            self._backoff(inventory, throttled=status == 429)
            if attempt:
                raise BoardError(f"{path}: HTTP {status} after retry")

    def _backoff(self, inventory, throttled=False):
        rate = self.limiter
        rate.physical_gap = max(rate.physical_gap,
                                min(60, rate.physical_gap * 2))
        if inventory:
            rate.inventory_gap = max(rate.inventory_gap,
                                     min(120, rate.inventory_gap * 2))
            rate.inventory_at = time.time() + rate.inventory_gap
        if not throttled:
            delay = 30 * 2 ** rate.strikes
            rate.retry_at = max(rate.retry_at, time.time() + delay)
            rate.strikes += 1


def _inventory(board):
    text, _ = board.get(BOARD, inventory=True)
    try:
        data = json.loads(text)
        jobs = data["jobs"]
        total = data["meta"]["total"]
    except (ValueError, KeyError, TypeError) as error:
        raise BoardError("Invalid JSON or missing jobs/meta.total") from error
    if (not isinstance(jobs, list) or type(total) is not int
            or len(jobs) != total):
        raise BoardError("Incomplete board: jobs do not match meta.total")
    rows = {}
    for job in jobs:
        number = job.get("id") if isinstance(job, dict) else None
        if type(number) is not int or number <= 0 or number in rows:
            raise BoardError("Invalid or duplicate Cloudflare job ID")
        rows[number] = job
    print(f"Board total {total}")
    return rows


def get_data(board):
    """Read both complete inventories before reconciling eligibility."""
    return _inventory(board), _inventory(board)
