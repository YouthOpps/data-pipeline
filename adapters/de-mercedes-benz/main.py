"""Run Mercedes-Benz access, robots, collection and publication in Actions."""

from http.client import HTTPException, IncompleteRead
import json
import math
import os
from pathlib import Path
import re
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

from common import data_source
from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots
from get_data import (
    AccessRestriction, API, check_challenge, check_group_page, get_data,
    GROUP, GROUP_PAGES,
    SOURCE_ID, UnavailableResource,
)
from publish import publish, utc_now


def _retained(previous, key, floor):
    value = previous.get(key, floor)
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError("Invalid retained publisher timing")
    return max(value, floor)


class PublisherBudget(RateLimit):
    """One budget across both origins, including every redirect and retry."""

    def __init__(self, previous):
        strikes = previous.get("rate_limit_strikes", 0)
        if type(strikes) is not int or not 0 <= strikes <= 100:
            raise ValueError("Invalid rate limit history")
        super().__init__(strikes=strikes)
        self.retry_at = _retained(previous, "retry_at", 0)
        self.robots_delay = _retained(
            previous, "interval", 12.2 * 2 ** strikes
        )
        self.page_interval = _retained(
            previous, "page_interval", 30 * 2 ** strikes
        )
        # Reserve time for formatting and the separate publication step.
        self.collect_until = time.monotonic() + 6 * 3600 - 300
        self.requests = 0

    def wait(self, inventory):
        now = time.monotonic()
        gap = self.last + self.robots_delay - now
        if inventory:
            gap = max(gap, self.last_page + self.page_interval - now)
        if len(self.starts) == 5:
            gap = max(gap, self.starts[0] + 60 - now)
        if self.quota_interval and self.quota_until > time.time():
            gap = max(gap, self.last + self.quota_interval - now)
        self.retry_at = max(self.retry_at, time.time() + gap)
        super().wait(inventory)
        self.requests += 1

    def observe(self, status, headers):
        super().observe(status, headers)
        if status == 429:
            self.robots_delay *= 2
            self.page_interval *= 2
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** (self.strikes - 1)
            )

    def retained(self):
        retry_at = max(self.retry_at, self.quota_until)
        if self.requests:
            retry_at = max(retry_at, time.time() + self.robots_delay)
            if self.last_page == self.last:
                retry_at = max(retry_at, time.time() + self.page_interval)
        return {
            "retry_at": retry_at,
            "rate_limit_strikes": self.strikes,
            "interval": self.robots_delay,
            "page_interval": self.page_interval,
        }


class PublisherRules:
    """Apply the current bot group and any explicit legacy YouthOpps rules."""

    def __init__(self, text, current):
        self.current = current
        legacy = re.search(
            r"^\s*user-agent\s*:\s*youthopps(?:\s*#.*)?\s*$",
            text, re.I | re.M,
        )
        self.legacy = Robots(text, agent="YouthOpps") if legacy else None
        self.delay = max(current.delay, self.legacy.delay if self.legacy else 0)

    def check(self, url):
        self.current.check(url)
        if self.legacy:
            self.legacy.check(url)


def _plain_robots(text):
    """Keep comments out of challenge checks only for recognizable REP text."""
    lines = [line.partition("#")[0].strip() for line in text.splitlines()]
    rules = [line for line in lines if line]
    if not any(re.match(r"^user-agent\s*:", line, re.I) for line in rules):
        return text
    if not all(re.match(r"^[a-zA-Z][\w-]*\s*:", line) for line in rules):
        return text
    return "\n".join(rules)


def _check_response(text, inventory):
    """Inspect JSON error messages without treating vacancy prose as a gate."""
    if text.lstrip().startswith(("{", "[")):
        def envelope(fields):
            if inventory:
                fields.pop("MatchedObjectDescriptor", None)
            return fields

        try:
            data = json.loads(text, object_hook=envelope)
        except json.JSONDecodeError:
            pass
        else:
            text = json.dumps(data, ensure_ascii=False)
    check_challenge(text)


class PublisherClient(Client):
    """Check each response on the approved origin and route."""

    def _request(self, url, inventory):
        if self.rules is None:
            allowed = url == self.website + "/robots.txt"
        elif inventory:
            allowed = url.startswith(API + "/search?data=")
        else:
            allowed = url in GROUP_PAGES
        if not allowed:
            raise ValueError("Unexpected publisher redirect")
        request = Request(url, headers={
            "User-Agent": USER_AGENT, "Accept-Encoding": "identity",
        })
        route = self.host + urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            response = None
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=60)
                except HTTPError as error:
                    response = error
                with response:
                    status = response.status
                    headers = response.headers
                    self.limiter.observe(status, headers)
                    mitigation = headers.get("cf-mitigated", "").casefold()
                    if mitigation == "challenge":
                        raise AccessRestriction("Publisher access challenge")
                    if 300 <= status < 400:
                        target = urlsplit(headers.get("Location", ""))
                        if re.search(
                            r"(?:^|[./_-])(?:login|log-in|signin|sign-in|"
                            r"authenticate|sso|oauth2?|authorize)(?:[./_-]|$)",
                            target.netloc + target.path, re.I,
                        ):
                            raise AccessRestriction("Publisher login redirect")
                    length = headers.get("Content-Length")
                    encoding = headers.get("Content-Encoding", "identity")
                    if encoding != "identity":
                        raise ValueError("Unsupported publisher response")
                    try:
                        body = response.read()
                    except IncompleteRead as error:
                        body = error.partial
                        incomplete = True
                    else:
                        incomplete = length is not None and len(body) != int(length)
                    # Check even missing-policy and transient error bodies.
                    # Job description HTML inside normal JSON is not a gate.
                    text = body.decode("utf-8-sig", "replace")
                    if (self.rules is None and status == 200
                            and headers.get_content_type() == "text/plain"):
                        text = _plain_robots(text)
                        body = text.encode("utf-8")
                    _check_response(text, inventory)
                    if incomplete:
                        raise IncompleteRead(body)
                    server_error = status in (500, 502, 503, 504)
                    transient = server_error
                    if not inventory and self.rules is not None:
                        transient |= status in (404, 410)
                    if transient and not attempt:
                        self.limiter.retry_at = max(
                            self.limiter.retry_at, time.time() + 30
                        )
                        continue
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status}")
                    if status == 429:
                        raise RuntimeError(f"HTTP 429 at {route}")
                    if self.rules is not None and server_error:
                        raise UnavailableResource(f"HTTP {status} at {route}")
                    return status, headers, body
            except UnavailableResource:
                raise
            except AccessRestriction as error:
                raise AccessRestriction(f"{error} at {route}") from None
            except Blocked as error:
                raise Blocked(f"{error} at {route}") from None
            except (OSError, HTTPException, ValueError, RuntimeError) as error:
                if status in (401, 403, 451):
                    raise Blocked(f"HTTP {status} at {route}") from None
                if status == 429:
                    raise RuntimeError(f"HTTP 429 at {route}") from None
                if (
                    status == 200
                    and self.rules is not None
                    and isinstance(error, (TimeoutError, ConnectionError,
                                           IncompleteRead))
                ):
                    raise UnavailableResource(
                        f"{route} response failure: {type(error).__name__}"
                    ) from None
                if response is not None:
                    raise RuntimeError(
                        f"{route} response failure: {type(error).__name__}"
                    ) from None
                cause = error.reason if isinstance(error, URLError) else error
                transient = isinstance(cause, (TimeoutError, ConnectionError))
                if attempt and transient and self.rules is not None:
                    raise UnavailableResource(
                        f"{route} transport failure: {type(cause).__name__}"
                    ) from None
                if attempt or isinstance(cause, ssl.SSLError) or not transient:
                    detail = getattr(
                        cause, "verify_message", type(cause).__name__
                    )
                    raise RuntimeError(
                        f"{route} transport failure: {detail}"
                    ) from None
                self.limiter.retry_at = max(
                    self.limiter.retry_at, time.time() + 30
                )
            finally:
                self.limiter.complete(inventory)

    def get(self, url, inventory=False):
        if not inventory:
            return super().get(url, inventory)
        # Inspect the JSON endpoint separately so the shared HTML interstitial
        # check cannot match markup inside a legitimate job description.
        self.rules.check(url)
        status, headers, body = self._request(url, inventory=True)
        print(f"HTTP {status} /search", flush=True)
        if status != 200:
            if status in (404, 410):
                raise ValueError(f"HTTP {status} at {self.host}/search")
            raise RuntimeError(f"HTTP {status} at {self.host}/search")
        return body.decode("utf-8-sig"), headers


def _access(origin, timer):
    client = PublisherClient(origin)
    client.limiter = timer
    access = client.check_access()
    floor = timer.robots_delay
    client.check_robots(access)
    client.rules = PublisherRules(access[0], client.rules)
    timer.robots_delay = max(floor, client.rules.delay)
    return client


def _collect(result, timer):
    """Check Group conditions separately from the official vacancy inventory."""
    gaps = []
    try:
        group = _access(GROUP, timer)
        for url in GROUP_PAGES:
            try:
                body, headers = group.get(url)
                result["stats"]["pages"] += 1
                check_group_page(url, body, headers)
            except UnavailableResource as error:
                gaps.append(urlsplit(url).path)
                print(f"Group document unavailable: {error}", flush=True)
            except Blocked as error:
                if not str(error).startswith("robots.txt disallows"):
                    raise
                result["group_restriction"] = str(error)
                print(f"Group path skipped: {error}", flush=True)
            except ValueError as error:
                gaps.append(urlsplit(url).path)
                print(f"Invalid Group document: {error}", flush=True)
            except RuntimeError as error:
                if not re.match(r"HTTP (404|410) at ", str(error)):
                    raise
                result["group_restriction"] = str(error)
                print(f"Group page unavailable: {error}", flush=True)
    except AccessRestriction:
        raise
    except Blocked as error:
        # A local refusal ends Group traffic. The jobs API lists vacancies
        # independently and does not serve the refused Group documents.
        result["group_restriction"] = str(error)
        print(f"Group access stopped: {error}", flush=True)

    api = _access(API, timer)
    result["stage"] = "get_data"
    rows = get_data(api, result["stats"])
    if gaps:
        raise RuntimeError(f"Unresolved Group documents: {', '.join(gaps)}")
    result["rows"] = rows
    result["state"] = "success"


def collect():
    result = {
        "attempt": utc_now(), "stage": "http",
        "stats": {
            "publisher_requests": 0, "pages": 0, "records_read": 0,
            "excluded": 0, "published": 0,
        },
    }
    try:
        baseline = data_source.snapshot(SOURCE_ID)
        previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
        timer = PublisherBudget(previous)
    except (OSError, RuntimeError, ValueError, LookupError, TypeError,
            AttributeError, OverflowError) as error:
        result.update(
            state="failed", stage="snapshot", error=type(error).__name__,
        )
        return result
    result.update(baseline=baseline, previous=previous)
    restriction = previous.get("publisher_refusal") or {}
    if restriction.get("continuing"):
        result.update(
            state="blocked", error=restriction["reason"],
            publisher_refusal=restriction, pacing=timer.retained(),
        )
        return result
    timer.retry_at = max(timer.retry_at, time.time() + 60)
    try:
        _collect(result, timer)
    except Blocked as error:
        reason = " ".join(str(error).split())[:240]
        result.update(state="blocked", error=reason)
        if not reason.startswith("robots.txt disallows"):
            result["publisher_refusal"] = {
                "state": "active", "reason": reason, "observed_at": utc_now(),
                "continuing": isinstance(error, AccessRestriction),
                "run_id": os.environ.get("GITHUB_RUN_ID"),
            }
    except (OSError, RuntimeError, ValueError, LookupError, TypeError) as error:
        reason = str(error)[:240] or type(error).__name__
        result.update(state="failed", error=reason)
    result["stats"]["publisher_requests"] = timer.requests
    result["pacing"] = timer.retained()
    return result


def report(result):
    lines = [f"Mercedes-Benz — {result['state']}"]
    if result["state"] != "success":
        lines.append(f"Stage {result['stage']}: {result['error']}")
    lines.append(json.dumps(result["stats"], sort_keys=True))
    if result.get("revision"):
        lines.append(f"Data-source revision {result['revision']}")
    if result.get("group_restriction"):
        lines.append("Group access stopped: " + result["group_restriction"])
    if result["stats"]["publisher_requests"]:
        lines.append("Publisher pacing: " + json.dumps(result["pacing"]))
    for line in lines:
        print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            print("\n".join(lines), file=file)


def main():
    """Pass only a publishable result to the separate credentialed step."""
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE_ID}.json"
    if sys.argv[1:] == ["collect"]:
        result = collect()
        has_pair = result.get("baseline", {}).get("files")
        if result["state"] == "success" or has_pair:
            handoff.write_text(json.dumps(result), encoding="utf-8")
            with open(os.environ["GITHUB_OUTPUT"], "a",
                      encoding="utf-8") as output:
                print("publish=true", file=output)
            return
    elif sys.argv[1:] == ["publish"]:
        try:
            result = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish(result)
            except (OSError, RuntimeError, ValueError, LookupError, TypeError,
                    AttributeError, OverflowError) as error:
                result.update(
                    state="failed", stage="publish", error=type(error).__name__
                )
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")
    report(result)
    if result["state"] != "success":
        sys.exit(1)


if __name__ == "__main__":
    main()
