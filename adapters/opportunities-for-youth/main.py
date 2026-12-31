"""Run the Opportunities for Youth production Action in four stages."""

from hashlib import sha256
from http.client import HTTPException
import json
import math
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

from common import data_source, timing
from common.http_access import Client
from common.rate_limit import CollectionStopped, RateLimit, collection_window
from common.robots import Blocked, Robots
from get_data import IncompleteCoverage, POSTS, SOURCE, WEBSITE, get_data
from publish import publish, utc_now

# Production observed a stronger floor than the last successful snapshot.
MIN_GAP = 840
MIN_STRIKES = 5
WORKFLOW = 384711022
ARTIFACT = f"{SOURCE}-timing"


class PublisherLimit(RateLimit):
    """Preserve the observed gap and the strongest outstanding restriction."""

    def __init__(self, previous, backup=None):
        retry_at = previous.get("retry_at", 0)
        strikes = max(MIN_STRIKES, previous.get("rate_limit_strikes", 0))
        super().__init__(retry_at, strikes)
        self.retry_at = max(self.retry_at, retry_at, time.time() + 60)
        self.robots_delay = max(MIN_GAP, previous.get("physical_gap_seconds", 0))
        if previous.get("quota_until", 0) > time.time():
            self.quota_until = previous["quota_until"]
            self.quota_interval = previous["quota_interval"]
        if backup:
            timing.apply(self, backup)
            self.robots_delay = max(self.robots_delay, backup["physical_gap"])
            self.retry_at = max(self.retry_at, backup["retry_at"])
            if backup["quota_until"] > time.time():
                self.quota_until = max(self.quota_until, backup["quota_until"])
                self.quota_interval = max(
                    self.quota_interval or 0, backup["quota_interval"]
                )

    def wait(self, inventory, timeout=30):
        super().wait(inventory, timeout)

    def observe(self, status, headers):
        super().observe(status, headers)
        # Preserve numeric delays beyond the shared parser's integer range.
        delay = headers.get("Retry-After", "").strip()
        if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", delay):
            self.retry_at = max(self.retry_at, time.time() + float(delay))
        if status == 429:
            self.robots_delay = max(
                self.robots_delay, self.quota_interval or 0
            ) + 120
            # Bound only the fallback, never an explicit publisher delay.
            exponent = min(self.strikes - 1, 28)
            fallback = min(253402300798, time.time() + 1800 * 2 ** exponent)
            self.retry_at = max(self.retry_at, fallback)


class PublisherOpener:
    """Keep the original 30-second timeout on this client's requests."""

    def __init__(self, opener):
        self.opener = opener

    def open(self, request, timeout):
        try:
            response = self.opener.open(request, timeout=min(timeout, 30))
        except HTTPError as error:
            response = error
        return PublisherResponse(response)


class PublisherResponse:
    """Expose the response to the shared client and prevent close retries."""

    def __init__(self, response):
        self.response = response
        self.status = response.status
        self.headers = response.headers

    def read(self):
        body = self.response.read()
        if self.headers.get_content_type() == "text/html" and re.search(
            rb"<(?:title|h1|h2)\b[^>]*>\s*(?:Security Check|"
            rb"Verify (?:that )?you are human|Just a moment\.\.\.|"
            rb"Access denied|Request blocked)\s*</(?:title|h1|h2)>",
            body,
            re.I,
        ):
            raise Blocked(
                f"Publisher challenge at {urlsplit(self.response.url).path}"
            )
        return body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        path = urlsplit(self.response.url).path
        try:
            if self.headers.get("cf-mitigated", "").lower() == "challenge":
                raise Blocked(
                    f"Publisher challenge HTTP {self.status} at {path}"
                )
            if (
                self.status == 429
                and self.headers.get_content_type() == "text/html"
            ):
                try:
                    self.read()
                except (OSError, HTTPException) as error:
                    raise RuntimeError(
                        f"Unreadable HTTP 429 response at {path}"
                    ) from error
        finally:
            pending = sys.exception() or args[1]
            try:
                self.response.close()
            except Exception as error:
                if isinstance(pending, Blocked):
                    raise pending from error
                if self.status in (401, 403, 451):
                    raise Blocked(f"HTTP {self.status} at {path}") from error
                raise RuntimeError(
                    f"Publisher response close failed at {path}"
                ) from error


class PublisherClient(Client):
    def _request(self, url, inventory):
        if re.search(r"/(?:wp-login\.php|login|sign-in)(?:[/?]|$)", url, re.I):
            raise Blocked(f"Publisher login required at {urlsplit(url).path}")
        if self.rules is None and url != WEBSITE + "robots.txt":
            raise ValueError("Robots redirect outside the policy route")
        while True:
            result = super()._request(url, inventory)
            if result[0] != 429:
                return result
            print(
                f"HTTP 429 at {urlsplit(url).path}. "
                f"Next request after {self.limiter.retry_at} UTC epoch.",
                flush=True,
            )

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except Blocked:
            raise
        except RuntimeError as error:
            if not re.match(r"HTTP 5[0-9]{2} at ", str(error)):
                raise
            self.limiter.retry_at = max(
                self.limiter.retry_at, time.time() + 120
            )
            return super()._get(url, inventory, policy)


class PublisherRules:
    """Keep distinct crawler groups independent when their rules conflict."""

    def __init__(self, response, current):
        self.groups = [current]
        if re.search(
            r"^\s*user-agent\s*:\s*youthopp\s*(?:#.*)?$", response, re.I | re.M
        ):
            self.groups.append(Robots(response, agent="youthopp"))
        self.delay = max(group.delay for group in self.groups)

    def check(self, url):
        for group in self.groups:
            group.check(url)


def initial_state():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    if baseline["files"] and (
        previous.get("source") != SOURCE
        or previous.get("source_url") != POSTS
        or type(previous.get("record_count")) is not int
        or previous["record_count"] < 0
    ):
        raise ValueError("Invalid previous Opportunities for Youth metadata")
    return {
        "attempt": utc_now(), "baseline": baseline, "previous": previous,
        "rows": {}, "excluded": {}, "cursor": previous.get("cursor", {}),
    }


def record_failure(result, stage, error, refusal=None):
    """Distinguish a cooperative stop from an error or an access refusal."""
    if isinstance(error, Blocked):
        reason = " ".join(str(error).split())[:250]
        result.update(
            state="blocked", stage=stage, error=reason,
            publisher_refusal={
                "state": "active",
                "restriction": not reason.startswith(("HTTP ", "robots.txt ")),
                "stage": stage, "observed_at": utc_now(), "reason": reason,
            },
        )
    elif isinstance(error, (CollectionStopped, IncompleteCoverage)):
        progress = result["rows"] or "gone-article" in result["excluded"].values()
        result.update(
            state="partial" if progress else "failed", stage=stage, error=str(error),
        )
    else:
        reason = (
            str(error) if isinstance(error, RuntimeError) else type(error).__name__
        )
        result.update(state="failed", stage=stage, error=reason)
    if refusal and stage in ("http", "robots") and result["state"] != "blocked":
        result["publisher_refusal"] = refusal


def normalize_quota(record):
    """Clear expired windows without shortening an independent retry deadline."""
    if record["quota_until"] <= time.time():
        record.update(quota_until=0, quota_interval=None)


def collect(result, window, backup=None):
    previous = result["previous"]
    refusal = previous.get("publisher_refusal") or {}
    if backup and backup.get("publisher_refusal") and not refusal.get("restriction"):
        refusal = backup["publisher_refusal"]
    timer = PublisherLimit(previous, backup)
    stage = "http"
    try:
        if (
            refusal.get("state") == "active"
            and refusal.get("restriction")
            and not refusal["reason"].startswith("robots.txt ")
        ):
            result.update(
                state="blocked", stage=refusal["stage"],
                error=refusal["reason"], publisher_refusal=refusal,
            )
            return
        window.check()
        client = PublisherClient(WEBSITE)
        client.opener = PublisherOpener(client.opener)
        client.limiter = timer
        response = client.check_access()
        stage = "robots"
        gap = timer.robots_delay
        client.check_robots(response)
        client.rules = PublisherRules(response[0], client.rules)
        timer.robots_delay = max(gap, client.rules.delay)
        stage = "get_data"
        get_data(client, result, window)
        result.update(state="success", stage=stage, error=None)
    except Exception as error:
        record_failure(result, stage, error, refusal)
    finally:
        result.update(
            retry_at=max(timer.next_request_at(inventory=True), timer.quota_until),
            rate_limit_strikes=timer.strikes,
            physical_gap_seconds=timer.robots_delay,
            quota_until=timer.quota_until, quota_interval=timer.quota_interval,
        )
        normalize_quota(result)


def restore_timing(result):
    """Fail closed on an unreadable backup and still run expiry cleanup."""
    try:
        backup = timing.restore(WORKFLOW, ARTIFACT)
        if not isinstance(backup, dict):
            raise ValueError("Invalid publisher timing")
        if backup and any(
            type(backup.get(key)) not in (int, float)
            or not math.isfinite(backup[key]) or backup[key] < 0
            for key in ("retry_at", "physical_gap", "strikes", "quota_until")
        ):
            raise ValueError("Incomplete publisher timing")
        if backup:
            normalize_quota(backup)
        if backup and (
            type(backup["strikes"]) is not int
            or not isinstance(backup.get("publisher_refusal", {}), dict)
            or (backup["quota_until"] and (
                type(backup.get("quota_interval")) not in (float, int)
                or not math.isfinite(backup["quota_interval"])
                or backup["quota_interval"] <= 0
            ))
        ):
            raise ValueError("Invalid publisher quota")
        return backup
    except Exception as error:
        previous = result["previous"]
        result.update(
            state="failed", stage="timing",
            error=f"Timing restore failed ({type(error).__name__})",
            retry_at=previous.get("retry_at", 0),
            rate_limit_strikes=max(MIN_STRIKES, previous.get("rate_limit_strikes", 0)),
            physical_gap_seconds=max(MIN_GAP, previous.get("physical_gap_seconds", 0)),
            quota_until=previous.get("quota_until", 0),
            quota_interval=previous.get("quota_interval"),
        )
        normalize_quota(result)
        refusal = previous.get("publisher_refusal")
        if refusal:
            result["publisher_refusal"] = refusal
            if refusal.get("state") == "active" and refusal.get("restriction"):
                result.update(
                    state="blocked", stage=refusal["stage"], error=refusal["reason"]
                )
        return None


def timing_record(result):
    """Keep only publisher restrictions in the cross-run artifact."""
    record = {
        "retry_at": result["retry_at"],
        "physical_gap": result["physical_gap_seconds"],
        "strikes": result["rate_limit_strikes"],
        "quota_until": result["quota_until"],
        "quota_interval": result["quota_interval"],
    }
    if result.get("publisher_refusal"):
        record["publisher_refusal"] = result["publisher_refusal"]
    normalize_quota(record)
    return record


def fallback_state(result):
    """Preserve restrictions and the pinned publication baseline independently."""
    keys = (
        "attempt", "baseline", "state", "stage", "error", "retry_at",
        "physical_gap_seconds", "rate_limit_strikes", "quota_until",
        "quota_interval", "publisher_refusal",
    )
    fallback = {key: result[key] for key in keys if key in result}
    previous = result["previous"]
    fallback["previous"] = {
        key: previous[key]
        for key in ("record_count", "last_success_at", "last_checked_at")
        if key in previous
    }
    return fallback


def writer_outcome(fallback, content):
    """An unavailable or damaged inventory cannot authorize full publication."""
    try:
        outcome = json.loads(content)
        if (
            sha256(content.encode()).hexdigest() != fallback["digest"]
            or fallback_state(outcome) != {
                key: value for key, value in fallback.items() if key != "digest"
            }
            or not isinstance(outcome["rows"], dict)
            or not isinstance(outcome["excluded"], dict)
            or not isinstance(outcome["cursor"], dict)
        ):
            raise ValueError("Invalid collection handoff")
        return outcome
    except (ValueError, KeyError, TypeError):
        outcome = dict(fallback, rows={}, excluded={}, cursor={})
        outcome.pop("digest", None)
        if outcome["state"] != "blocked":
            outcome.update(
                state="failed", stage="handoff", error="Inventory handoff unavailable"
            )
        return outcome


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        result = initial_state()
        backup = restore_timing(result)
        if backup is not None:
            with collection_window() as window:
                collect(result, window, backup)
        fallback = fallback_state(result)
        content = json.dumps(result, ensure_ascii=False)
        fallback["digest"] = sha256(content.encode()).hexdigest()
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"fallback={json.dumps(fallback, separators=(',', ':'))}", file=output)
            if backup is not None:
                print("timing_ready=true", file=output)
        if backup is not None:
            handoff.with_name("timing.json").write_text(
                json.dumps(timing_record(result)), encoding="utf-8"
            )
        handoff.write_text(content, encoding="utf-8")
        print(
            f"{result['state']}: {len(result['rows'])} verified calls, "
            f"{len(result['excluded'])} exclusions, next allowed {result['retry_at']}, "
            f"gap {result['physical_gap_seconds']}, strikes {result['rate_limit_strikes']}.",
            flush=True,
        )
        return
    if sys.argv[1:] != ["publish"]:
        sys.exit("Expected collect or publish")
    fallback = json.loads(os.environ["FALLBACK"])
    try:
        content = handoff.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        content = None
    outcome = writer_outcome(fallback, content)
    publish(outcome)
    if outcome["state"] != "success":
        sys.exit(f"{outcome['stage']}: {outcome['error']}")


if __name__ == "__main__":
    main()
