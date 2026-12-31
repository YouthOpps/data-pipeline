"""Read the public Cloudflare board using one publisher budget."""

import json
import re
import ssl
import time
from http import client
from urllib import error as url_error
from urllib import parse
from urllib import request as url_request

from common import http_access, rate_limit, robots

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


class Board(http_access.Client):
    """Inspect throttle bodies and retry only before headers or after close."""

    def __init__(self):
        super().__init__(BOARD)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        request = url_request.Request(url, headers={
            "User-Agent": http_access.USER_AGENT,
            "Accept": "application/json",
        })
        rate = self.limiter
        path = parse.urlsplit(url).path
        for attempt in range(2):
            rate.robots_delay = max(rate.robots_delay, rate.physical_gap)
            if inventory:
                rate.retry_at = max(rate.retry_at, rate.inventory_at)
            try:
                rate.wait(inventory, timeout=90)
            except rate_limit.CollectionStopped:
                raise
            except RuntimeError as error:
                raise BoardError(f"{path}: {error}") from error
            print(f"GET {path} attempt {attempt + 1}")
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except url_error.HTTPError as error:
                    response = error
                except (OSError, client.HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    self._backoff(inventory)
                    if attempt or isinstance(reason, ssl.SSLError):
                        failure = type(reason).__name__
                        raise BoardError(
                            f"{path}: connection failed ({failure})"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    rate.observe(status, headers)
                    if status == 429 and rate_limit._retry_delay(
                            headers.get("Retry-After")) is None:
                        delay = 1800 * 2 ** (rate.strikes - 1)
                        rate.retry_at = max(rate.retry_at, time.time() + delay)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise robots.Blocked(
                            f"{path}: challenge HTTP {status}")
                    if status in (401, 403, 451):
                        raise robots.Blocked(f"{path}: HTTP {status}")
                    body = response.read()
            except (OSError, client.HTTPException) as error:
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
                raise robots.Blocked(
                    f"{path}: publisher challenge HTTP {status}")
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


def _inventory(board, window, gaps):
    text, _ = board.get(BOARD, inventory=True)
    window.check()
    try:
        data = json.loads(text)
        jobs = data["jobs"]
    except (ValueError, KeyError, TypeError) as error:
        raise BoardError("Invalid JSON or missing jobs") from error
    if not isinstance(jobs, list):
        raise BoardError("Invalid jobs array")
    total = data.get("meta")
    total = total.get("total") if isinstance(total, dict) else None
    if type(total) is not int or len(jobs) != total or not jobs:
        gaps.append("Empty board or jobs do not match meta.total")
    rows = {}
    for job in jobs:
        number = job.get("id") if isinstance(job, dict) else None
        if type(number) is not int or number <= 0:
            gaps.append("Invalid Cloudflare job ID")
        elif number in rows:
            gaps.append(f"Duplicate job {number}")
            rows[number] = None
        else:
            rows[number] = job
    print(f"Board entries {len(jobs)}")
    return rows


def get_data(board, window, gaps):
    """Yield each board before requesting the next confirmation read."""
    for _ in range(2):
        window.check()
        yield _inventory(board, window, gaps)
