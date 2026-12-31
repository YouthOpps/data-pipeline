"""Run Fulbright Bulgaria's access, robots, collection and publication steps."""

from copy import copy
import datetime
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common import data_source, rate_limit
from common.http_access import Client, USER_AGENT
from common.robots import Blocked, Robots
import get_data
import publish


class PublisherRate(rate_limit.RateLimit):
    """Retain the publisher's completion floors even with a quota header."""

    def __init__(self, previous):
        retry = max(previous.get("retry_at") or 0,
                    previous.get("not_before") or 0)
        super().__init__(retry, previous.get("rate_limit_strikes", 0))
        if self.retry_at != retry:
            raise ValueError("Invalid prior publisher timing")
        self.interval = max(12.2 * 2 ** self.strikes,
                            previous.get("interval", 0))
        self.page_interval = max(30 * 2 ** self.strikes,
                                 previous.get("page_interval", 0))
        self.robots_delay = previous.get("robots_delay", 0)
        if self.strikes != previous.get("rate_limit_strikes", 0):
            raise ValueError("Invalid prior publisher strikes")
        if previous.get("quota_until", 0) > time.time():
            self.quota_until = previous["quota_until"]
            self.quota_interval = previous["quota_interval"]
            if not self.quota_interval:
                raise ValueError("Invalid prior publisher quota")
        for value in (self.interval, self.page_interval, self.robots_delay,
                      self.quota_until, self.quota_interval or 0):
            if not math.isfinite(value) or value < 0:
                raise ValueError("Invalid prior publisher timing")

    def wait(self, inventory, timeout=30):
        now = time.monotonic()
        earliest = self.last + self.interval
        if len(self.starts) == 5:
            earliest = max(earliest, self.starts[0] + 60)
        if inventory:
            earliest = max(earliest, self.last_page + self.page_interval)
        self.retry_at = max(self.retry_at, time.time() + earliest - now)
        super().wait(inventory, timeout=timeout)

    def observe(self, status, headers):
        delays = []
        for value in headers.get_all("Retry-After", []):
            if re.fullmatch(r"\s*\d+(?:\s*,\s*\d+)*\s*", value):
                delays.extend(rate_limit._retry_delay(item)
                              for item in value.split(","))
            else:
                delays.append(rate_limit._retry_delay(value))
        valid = [delay for delay in delays if delay is not None]
        if valid:
            headers = copy(headers)
            del headers["Retry-After"]
            headers["Retry-After"] = str(math.ceil(max(valid)))
        super().observe(status, headers)
        if status == 429:
            self.interval = 2 * max(self.interval, self.robots_delay)
            self.page_interval *= 2
            minimum = 1800 * 2 ** (self.strikes - 1)
            self.retry_at = max(self.retry_at, time.time() + minimum)


class PublisherRules(Robots):
    """Apply the legacy group only if it is explicitly present."""

    def __init__(self, text):
        super().__init__(text)
        self.legacy = None
        if re.search(r"^\s*user-agent\s*:\s*YouthOpp\s*(?:#.*)?$",
                     text, re.I | re.M):
            self.legacy = Robots(text, "YouthOpp")
            self.delay = max(self.delay, self.legacy.delay)

    def check(self, url):
        if not get_data.public_path(url) and not re.fullmatch(
            r"https://www\.fulbright\.bg/(?:en/)?wp-json/"
            r"(?:wp/v2/pages\?slug=[a-zA-Z0-9_-]+)?", url
        ):
            raise ValueError("Redirect outside public programme scope")
        super().check(url)
        if self.legacy:
            self.legacy.check(url)


def check_challenge(body, path):
    """Inspect interstitials without treating ordinary form widgets as gates."""
    if not body:
        return
    text = body.decode("utf-8", "replace")
    if "<" not in text:
        if re.fullmatch(r"\s*(?:access denied|request blocked|"
                        r"verify (?:that )?you are human|security check)"
                        r"[\s.!]*", text, re.I):
            raise Blocked(f"Publisher challenge at {path}")
        return
    root = get_data.PublisherHTML(text).root
    if any(node.attrs.get("id") == "main-content" for node in root.walk()):
        return
    labels = [node.text() for node in root.walk()
              if node.tag in ("title", "h1")]
    pattern = (r"(?:just a moment|"
               r"checking your browser|access denied|request blocked|"
               r"verify (?:that )?you are human|human verification|"
               r"captcha verification|bot verification)")
    if any(re.match(pattern + r"(?:$|[\s.!|:–-])", label, re.I)
           for label in labels):
        raise Blocked(f"Publisher challenge at {path}")
    visible = root.text()
    if re.search(r"verify (?:that )?you are human|checking your browser|"
                 r"enable javascript and cookies to continue|"
                 r"complete the captcha|confirm you are not a robot",
                 visible, re.I):
        raise Blocked(f"Publisher challenge at {path}")


class PublisherClient(Client):
    """Use shared access and pacing with strict response settlement."""

    def __init__(self, previous):
        super().__init__(get_data.WEBSITE_URL)
        self.limiter = PublisherRate(previous)
        self.refusal = None
        self.deferred_retry = False
        self.path = "/robots.txt"

    def check_robots(self, response):
        text, headers = response
        if text and headers.get_content_type() != "text/plain":
            raise ValueError("Expected plain text robots.txt")
        lines = [line.split("#", 1)[0].strip() for line in text.splitlines()]
        directives = [line for line in lines if line]
        if (directives and not any(re.match(r"user-agent\s*:", line, re.I)
                                   for line in directives)
                and not all(re.match(r"sitemap\s*:", line, re.I)
                            for line in directives)):
            raise ValueError("Unreadable robots.txt")
        self.rules = PublisherRules(text)
        self.limiter.robots_delay = max(self.limiter.robots_delay,
                                        self.rules.delay)

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except RuntimeError as error:
            if self.deferred_retry or not str(error).startswith((
                                          "HTTP 500 at ", "HTTP 502 at ",
                                          "HTTP 503 at ", "HTTP 504 at ")):
                raise
            return super()._get(url, inventory, policy)

    def _request(self, url, inventory):
        path = urlsplit(url).path
        self.path = path
        if self.rules is None and url != get_data.WEBSITE_URL + "robots.txt":
            raise ValueError("Unexpected robots redirect at /robots.txt")
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory, timeout=30)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                except (HTTPException, OSError) as error:
                    if attempt:
                        raise RuntimeError(
                            f"Connection failure at {path}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        self.refusal = f"HTTP {status} at {path}"
                        raise Blocked(self.refusal)
                    mitigation = headers.get("CF-Mitigated", "")
                    if mitigation.strip().lower() == "challenge":
                        self.refusal = f"Publisher challenge at {path}"
                        raise Blocked(self.refusal)
                    if status == 429:
                        raise RuntimeError(f"HTTP 429 at {path}")
                    body = self._body(response, path)
                    try:
                        check_challenge(body, path)
                    except Blocked as error:
                        self.refusal = str(error)
                        raise
                return status, headers, body
            except (HTTPException, OSError, ValueError) as error:
                if self.refusal:
                    raise Blocked(self.refusal) from error
                raise RuntimeError(
                    f"Incomplete response at {path} ({type(error).__name__})"
                ) from error
            finally:
                self.limiter.complete(inventory)

    @staticmethod
    def _body(response, path):
        headers = response.headers
        encoding = headers.get_all("Transfer-Encoding", [])
        lengths = headers.get_all("Content-Length", [])
        if (encoding and (lengths or len(encoding) != 1
                          or encoding[0].strip().lower() != "chunked")
                or len(lengths) > 1):
            raise RuntimeError(f"Ambiguous response framing at {path}")
        # HTTPResponse decodes chunked framing, including the final chunk.
        body = response.read(5_000_001)
        if (len(body) > 5_000_000 or lengths and
                (not lengths[0].isdigit() or int(lengths[0]) != len(body))):
            raise RuntimeError(f"Invalid response length at {path}")
        return body


def collect():
    with rate_limit.collection_window() as window:
        outcome = collect_source(window)
        outcome["remaining"] = window.remaining()
        return outcome


def collect_source(window):
    """Start a fresh publisher budget with every known active restriction."""
    outcome = {
        "rows": [],
        "attempt": publish.utc_now(),
        "stats": {
            "inventory_pages": 0, "detail_pages": 0, "records_read": 0,
            "excluded": 0, "published": 0,
        },
    }
    records = {}
    client = None
    stage = "snapshot"
    try:
        baseline = data_source.snapshot(get_data.SOURCE_ID)
        outcome["baseline"] = baseline
        previous = data_source.read(
            get_data.SOURCE_ID, baseline, "metadata.json", {}
        )
        outcome["previous"] = previous
        prior = data_source.read(get_data.SOURCE_ID, baseline, "data.json", [])
        window.check()
        client = PublisherClient(previous)
        timer = client.limiter
        stage = "http"
        refusal = previous.get("publisher_refusal")
        if isinstance(refusal, dict) and refusal.get("state") == "active":
            outcome["publisher_refusal"] = refusal
            raise Blocked("Recorded publisher refusal remains active")
        window.check(60)
        time.sleep(60)
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        client.rules.check(get_data.SOURCE_URL)
        print(f"Robots checked, delay {timer.robots_delay:g}s", flush=True)
        stage = "get_data"
        get_data.get_data(client, outcome["stats"], prior, records, window)
        window.check()
        outcome["state"] = "success"
    except Exception as error:
        state = "partial" if records else "failed"
        if isinstance(error, Blocked):
            state = "blocked"
        elif isinstance(error, rate_limit.CollectionStopped):
            state = "partial"
            outcome["budget_stop"] = True
        reason = " ".join(str(error).split())[:240]
        if not isinstance(error, RuntimeError):
            reason = type(error).__name__
            if client:
                reason += f" at {client.path}"
        if client and isinstance(error, Blocked) and reason.startswith(
                "Publisher prohibits automated collection"):
            client.refusal = reason
        outcome.update(state=state, stage=stage, error=reason)
    outcome["rows"] = list(records.values())
    outcome["stats"]["records_read"] = len(records)
    if not client:
        return outcome
    if client.refusal:
        outcome["publisher_refusal"] = {
            "state": ("observed" if client.refusal.startswith("HTTP ")
                      else "active"), "reason": client.refusal,
            "observed_at": publish.utc_now(),
            "run_id": os.environ.get("GITHUB_RUN_ID"),
        }
    retry_at = max(timer.next_request_at(inventory=True), timer.quota_until)
    if timer.quota_until > time.time():
        outcome.update(quota_until=timer.quota_until,
                       quota_interval=timer.quota_interval)
    if timer.starts:
        gap = max(timer.interval, timer.page_interval, timer.robots_delay)
        retry_at = max(retry_at, time.time() + gap)
    outcome.update(retry_at=retry_at, rate_limit_strikes=timer.strikes,
                   robots_delay=timer.robots_delay,
                   interval=timer.interval, page_interval=timer.page_interval)
    return outcome


def report(outcome):
    lines = [f"Fulbright Bulgaria — {outcome['state']}"]
    if outcome["state"] != "success":
        lines.append(f"Stage {outcome['stage']}: {outcome['error']}")
    lines.append(json.dumps(outcome["stats"], sort_keys=True))
    if outcome.get("revision"):
        lines.append(f"Data-source revision {outcome['revision']}")
    for line in lines:
        print(line)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            print("\n".join(lines), file=file)


def main():
    if sys.argv[1:] == ["verify"]:
        outcome = collect()
        print(outcome.get("baseline"), outcome.get("retry_at"))
        if "baseline" in outcome and outcome["rows"]:
            previous = data_source.read(
                get_data.SOURCE_ID, outcome["baseline"], "data.json", []
            )
            records = publish.format_records(
                outcome, previous, publish.utc_now()
            )
            records = data_source.retain_expired(
                records, previous, datetime.datetime.now(datetime.timezone.utc),
                partial=outcome["state"] != "success",
            )
            eligible = len(records)
            outcome["stats"]["eligible"] = eligible
            outcome["stats"]["excluded"] = len(outcome["rows"]) - eligible
            prior = {item["id"]: item for item in previous}
            current = {item["id"] for item in records}
            if any(item["first_seen_at"] != prior[item["id"]]["first_seen_at"]
                   for item in records if item["id"] in prior):
                raise ValueError("First-seen timestamp changed")
            print("Retained", len(current & prior.keys()),
                  "added", len(current - prior.keys()),
                  "removed", len(prior.keys() - current))
        report(outcome)
        sys.exit(outcome["state"] != "success")
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{get_data.SOURCE_ID}.json"
    if sys.argv[1:] == ["collect"]:
        try:
            outcome = collect()
            handoff.write_text(json.dumps(outcome), encoding="utf-8")
        except (RuntimeError, ValueError, OSError, TypeError,
                LookupError) as error:
            report({"state": "failed", "stage": "snapshot",
                    "error": type(error).__name__, "stats": {}})
            sys.exit(1)
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish.publish(outcome)
            except (OSError, RuntimeError, TypeError, ValueError,
                    LookupError) as error:
                outcome.update(state="failed", stage="publish",
                               error=type(error).__name__)
            report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
