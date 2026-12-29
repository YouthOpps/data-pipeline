"""Collect WBI calls with one publisher budget."""

import gzip
from http.client import HTTPException
import json
import os
from pathlib import Path
import re
import sys
import time
import zlib
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common import data_source, timing
from common.rate_limit import RateLimit, _retry_delay
from common.http_access import Client, USER_AGENT
from common.robots import Blocked
from get_data import (
    AdapterError, PageError, PublisherHTML, SOURCE_ID, WEBSITE_URL,
    check_route, get_data, utc_now,
)

BACKUP = "be-wbi-timing"
WORKFLOW = 378390052


def observe(limit, status, headers):
    """Keep the longest active window even if another has a stronger gap."""
    until = limit.quota_until if limit.quota_until > time.time() else 0
    limit.observe(status, headers)
    limit.quota_until = max(until, limit.quota_until)
    # The shared observer selects one (gap, end) pair. Merge overlapping
    # windows separately so a shorter, stronger quota cannot erase a wait.
    policy = headers.get("RateLimit-Policy") or headers.get("RateLimit-Limit")
    windows = [
        {"RateLimit-Policy": item} for item in (policy or "").split(",")
        if item
    ]
    for prefix in ("RateLimit-", "X-RateLimit-"):
        if headers.get(prefix + "Remaining") is not None:
            windows.append({
                prefix + key: headers.get(prefix + key)
                for key in ("Remaining", "Reset", "Limit")
            })
    for window in windows:
        quota = RateLimit()
        quota.observe(200, window)
        limit.quota_until = max(limit.quota_until, quota.quota_until)
    if status == 429:
        if _retry_delay(headers.get("Retry-After")) is None:
            fallback = 1800 * 2 ** min(28, limit.strikes - 1)
            limit.retry_at = max(
                limit.retry_at, min(253402300799, time.time() + fallback)
            )
        factor = 2 ** min(3, limit.strikes)
        limit.physical_gap = max(limit.physical_gap, min(60, 12.2 * factor))
        limit.inventory_gap = max(limit.inventory_gap, min(120, 30 * factor))


class WbiClient(Client):
    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0
        timing.apply(limit, *sources)
        self.last_response = None
        # Reserve time for timing backup, token creation and publication.
        limit.collect_until = time.monotonic() + 6 * 3600 - 600

    def _request(self, url, inventory):
        check_route(url)
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )

            if limit.retry_at >= 253402300799:
                raise RuntimeError(f"Publisher wait out of range: {path}")
            try:
                limit.wait(inventory)
            except RuntimeError as error:
                raise RuntimeError(f"{path}: {error}") from error
            print("GET", path, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt:
                        raise PageError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    observe(limit, status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")

                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        try:
                            body = gzip.decompress(body)
                        except (OSError, EOFError, zlib.error):
                            if status == 429 and attempt:
                                return status, headers, b""
                            raise
                    if (status in (429, 503) and re.search(
                        rb"\b(?:captcha|recaptcha|hcaptcha)\b", body, re.I
                    )) or re.search(
                        rb"cf-chl-|(?:solve|complete|enter) (?:the )?captcha|"
                        rb"(?:captcha|recaptcha|hcaptcha) "
                        rb"(?:required|challenge)|"
                        rb"verify (?:that )?you are human|human verification|"
                        rb"checking your browser|browser verification|"
                        rb"<title>\s*(?:just a moment|access denied|captcha|"
                        rb"attention required|verify you are human|"
                        rb"request blocked)|"
                        rb"<h1[^>]*>\s*(?:access denied|verify you are human|"
                        rb"checking your browser|request blocked)", body, re.I
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if not attempt and (status == 429 or 500 <= status < 600):
                        print("Transient response", status, path)
                        continue
                    if path != "/robots.txt":
                        if status == 410:
                            raise PageError(f"HTTP 410 Gone at {path}")
                        if status not in (200, 429) and not (
                            status in (301, 302, 303, 307, 308)
                            and headers.get("Location")
                        ):
                            raise PageError(f"HTTP {status} at {path}")
                    return status, headers, body
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                if not attempt:
                    continue
                raise PageError(
                    f"{path}: response {type(error).__name__}"
                ) from error
            finally:
                limit.complete(inventory)
                self.last_response = time.time()
                if inventory:
                    limit.inventory_at = self.last_response
                gap = max(limit.physical_gap, limit.quota_interval or 0)
                limit.retry_at = max(
                    limit.retry_at, min(253402300799, self.last_response + gap)
                )
                print("Completed", self.last_response, timing.snapshot(limit))

    def page(self, url, inventory=False):
        try:
            document, _ = self.get(url, inventory)
        except (AdapterError, ValueError, LookupError) as error:
            path = urlsplit(url).path
            raise PageError(f"Invalid route or content at {path}") from error
        except RuntimeError as error:
            # The shared client reports redirect exhaustion as RuntimeError.
            if str(error) != "Publisher redirect limit exceeded":
                raise
            raise PageError(f"{error} at {urlsplit(url).path}") from error
        return PublisherHTML(document).root

    def start(self):
        response = self.check_access()
        self.check_robots(response)
        self.limiter.physical_gap = max(
            self.limiter.physical_gap, self.limiter.robots_delay
        )
        self.limiter.retry_at = max(
            self.limiter.retry_at,
            self.last_response + self.limiter.physical_gap,
        )
        return response[0]


def collect():
    attempt = utc_now()
    client = WbiClient()
    timing.apply(client.limiter, timing.restore(WORKFLOW, BACKUP))
    failure = None
    records = None
    closures = {}
    stage = "snapshot"
    try:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        timing.apply(client.limiter, previous.get("timing", {}))
        stage = "access"
        client.start()
        stage = "collection"
        records = get_data(client, closures=closures)
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = str(error) if isinstance(error, RuntimeError) else (
            type(error).__name__
        )
        failure = dict(state=state, stage=stage, message=message)
        print(state, stage, message)
    payload = dict(
        attempt=attempt, timing=timing.snapshot(client.limiter),
        records=records, closures=closures, failure=failure,
    )
    Path(os.environ["WBI_TIMING"]).write_text(
        json.dumps(payload["timing"]), encoding="utf8"
    )
    Path(os.environ["WBI_RESULT"]).write_text(
        json.dumps(payload), encoding="utf8"
    )
    if failure:
        raise SystemExit(1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--publish"]:
        from publish import publish

        result = Path(os.environ["WBI_RESULT"]).read_text(encoding="utf8")
        publish(**json.loads(result))
    elif not sys.argv[1:]:
        collect()
    else:
        raise SystemExit("Unexpected argument")
