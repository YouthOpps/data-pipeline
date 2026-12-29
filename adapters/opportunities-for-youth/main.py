"""Run the Opportunities for Youth production Action in four stages."""

from http.client import HTTPException
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit

from common import data_source
from common.http_access import Client
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots
from get_data import PAGE_SIZE, POSTS, SOURCE, WEBSITE, get_data
from publish import publish, utc_now

# Production observed a stronger floor than the last successful snapshot.
MIN_GAP = 600
MIN_STRIKES = 5
NOT_BEFORE = 1798461920.2210562
WORKERS = 7
JOB_SECONDS = 6 * 3600
HANDOFF_SECONDS = 300


class Deferred(RuntimeError):
    """The next request needs a fresh hosted job."""


class PublisherLimit(RateLimit):
    """Keep the known interval even when a header supplies shorter timing."""

    def __init__(self, retry_at, strikes, gap, workers_left):
        super().__init__(retry_at, strikes)
        # The shared limiter rejects epochs beyond year 9999. Keep a
        # longer outstanding delay so the capacity check fails safely.
        self.retry_at = max(self.retry_at, retry_at)
        self.robots_delay = gap
        self.workers_left = workers_left
        now = time.time()
        self.startup = now + 60
        started = float(os.environ.get("PUBLISHER_JOB_START", now))
        elapsed = max(0, now - started)
        self.collect_until = time.monotonic() + JOB_SECONDS - elapsed

    def next_request(self):
        """Keep the deadline anchored to the last physical response."""
        gap = max(self.robots_delay, self.quota_interval or 0)
        return max(
            self.retry_at, time.time() + (self.last + gap - time.monotonic())
        )

    def remaining_seconds(self):
        return self.collect_until - time.monotonic() - HANDOFF_SECONDS

    def wait(self, inventory):
        # A wait-only worker must carry the original absolute deadline.
        remaining = self.remaining_seconds()
        delay = max(self.startup, self.next_request()) - time.time()
        if delay >= remaining:
            capacity = remaining + self.workers_left * (
                JOB_SECONDS - HANDOFF_SECONDS
            )
            if delay >= capacity:
                raise RuntimeError(
                    "Publisher wait exceeds remaining workflow capacity"
                )
            if remaining > 0 and (
                not self.starts or delay >= JOB_SECONDS - HANDOFF_SECONDS
            ):
                time.sleep(remaining)
            raise Deferred("Publisher wait exceeds this job's remaining time")
        self.retry_at = max(self.retry_at, self.startup)
        super().wait(inventory)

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
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    if baseline["files"] and (
        previous.get("source") != SOURCE
        or previous.get("source_url") != POSTS
        or not previous.get("last_success_at")
        or type(previous.get("record_count")) is not int
        or previous["record_count"] < 0
    ):
        raise ValueError("Invalid previous Opportunities for Youth metadata")
    strikes = max(MIN_STRIKES, previous.get("rate_limit_strikes", 0))
    gap = max(MIN_GAP, previous.get("physical_gap_seconds", 0))
    retry_at = max(NOT_BEFORE, previous.get("retry_at", 0))
    result = {
        "attempt": attempt,
        "baseline": baseline,
        "previous": previous,
        "retry_at": retry_at,
        "rate_limit_strikes": strikes,
        "physical_gap_seconds": gap,
        "taxonomy": None,
        "rows": [],
        "excluded": {},
        "ids": [],
        "gaps": [],
        "failed_gaps": 0,
        "next_page": 1,
        "total": 0,
        "last_id": 0,
    }
    return result


def verify_inventory(scan, complete=False):
    """Reject missing, duplicated or out-of-order checkpoint records."""
    ids = scan["ids"]
    rows = scan["rows"]
    excluded = scan["excluded"]
    total = scan["total"]
    page = scan["next_page"]
    covered = [r["native"] for r in rows] + [int(i) for i in excluded]
    known = [native for native in ids if native is not None]
    gaps = scan["gaps"]
    failed_gaps = scan["failed_gaps"]
    covered_pages = max(1, (len(ids) + PAGE_SIZE - 1) // PAGE_SIZE)
    if (
        page < 1
        or total < 0
        or known != sorted(set(known))
        or any(type(i) is not int or i <= 0 for i in known)
        or scan["last_id"] != (known[-1] if known else 0)
        or gaps != sorted(set(gaps))
        or type(failed_gaps) is not int
        or not 0 <= failed_gaps <= len(gaps)
        or any(type(gap) is not int or not 1 <= gap < page for gap in gaps)
        or any(
            (native is None) != (index // PAGE_SIZE + 1 in gaps)
            for index, native in enumerate(ids)
        )
        or len(ids) != min(total, (page - 1) * PAGE_SIZE)
        or (page > 1 and scan["taxonomy"] is None)
        or (page == 1 and total != 0)
        or (page > 1 and page != 1 + covered_pages)
        or scan["physical_gap_seconds"] < MIN_GAP
        or scan["rate_limit_strikes"] < MIN_STRIKES
        or scan["retry_at"] < NOT_BEFORE
        or sorted(covered) != known
        or any(
            set(r) != {
                "native", "title", "url", "date_gmt", "tags", "categories",
                "deadlines", "open_evidence", "explicitly_closed",
            }
            or type(r["explicitly_closed"]) is not bool
            for r in rows
        )
        or (complete and (gaps or len(ids) != total or page == 1))
        or (not complete and page > 1 and len(ids) >= total and not gaps)
    ):
        raise ValueError("Incomplete WordPress checkpoint")


def collect(result=None, part=1):
    if result is None:
        result = initial_state()
    else:
        verify_inventory(result)
        if result["state"] != "continue":
            raise ValueError("Expected a resumable checkpoint")
    previous = result["previous"]
    strikes = result["rate_limit_strikes"]
    retry_at = result["retry_at"]
    gap = result["physical_gap_seconds"]
    refusal = previous.get("publisher_refusal") or {}
    if (
        refusal.get("state") == "active"
        and refusal.get("restriction")
        and not refusal["reason"].startswith("robots.txt ")
    ):
        result.update(
            state="blocked",
            stage=refusal["stage"],
            error=refusal["reason"],
            publisher_refusal=refusal,
        )
        return result

    timer = PublisherLimit(retry_at, strikes, gap, WORKERS - part)
    if part == 1 and retry_at - time.time() >= timer.remaining_seconds():
        # A fresh scan has no verified pages to transfer. Preserve the
        # published hold exactly and let the next scheduled run reassess it.
        result.update(
            state="failed",
            stage="http",
            error="Persisted publisher cooldown exceeds the first job's remaining time",
        )
        if refusal:
            result["publisher_refusal"] = refusal
        return result
    client = PublisherClient(WEBSITE)
    client.opener = PublisherOpener(client.opener)
    client.limiter = timer
    stage = "http"
    try:
        response = client.check_access()
        stage = "robots"
        gap = timer.robots_delay
        client.check_robots(response)
        # Keep the legacy crawler group's restrictions alongside YouthOppsBot.
        client.rules = PublisherRules(response[0], client.rules)
        timer.robots_delay = max(gap, client.rules.delay)
        # The client checks each full URL, including its query and redirects.
        stage = "get_data"
        get_data(client, result)
        verify_inventory(result, complete=True)
        result.update(state="success", stage=stage, error=None)
    except Blocked as error:
        reason = " ".join(str(error).split())[:250]
        result.update(
            state="blocked",
            stage=stage,
            error=reason,
            publisher_refusal={
                "state": "active",
                "restriction": not reason.startswith(("HTTP ", "robots.txt ")),
                "stage": stage,
                "observed_at": utc_now(),
                "reason": reason,
            },
        )
    except Deferred as error:
        try:
            verify_inventory(result)
        except ValueError:
            result.update(
                state="failed", stage=stage, error="Incomplete page at handoff"
            )
        else:
            result.update(state="continue", stage=stage, error=str(error))
    except Exception as error:
        reason = (
            str(error) if isinstance(error, RuntimeError)
            else type(error).__name__
        )
        if timer.strikes > strikes:
            reason += " Publisher cooldown retained."
        result.update(state="failed", stage=stage, error=reason)
    result.update(
        retry_at=max(timer.next_request(), timer.quota_until),
        rate_limit_strikes=timer.strikes,
        physical_gap_seconds=timer.robots_delay,
    )
    if result["state"] in ("failed", "blocked"):
        for key in ("rows", "excluded", "ids", "taxonomy"):
            result.pop(key, None)
    return result


def report(line):
    print(line, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(
            os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8"
        ) as summary:
            print(line, file=summary)


def checkpoint_identity():
    return [
        os.environ[key]
        for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA")
    ]


def verify_identity(outcome, part):
    if outcome["identity"] != checkpoint_identity() or outcome["part"] != part:
        raise ValueError("Unexpected WordPress checkpoint identity")
    if outcome["state"] not in ("continue", "success", "failed", "blocked"):
        raise ValueError("Unexpected WordPress checkpoint state")


def read_checkpoint(path, part):
    outcome = json.loads(path.read_text(encoding="utf-8"))
    verify_identity(outcome, part)
    return outcome


def fallback_state(outcome):
    """Carry timing and the publication baseline without inventory data."""
    keys = (
        "identity", "part", "state", "stage", "attempt", "baseline",
        "retry_at", "rate_limit_strikes", "physical_gap_seconds",
        "publisher_refusal",
    )
    fallback = {key: outcome[key] for key in keys if key in outcome}
    previous = outcome["previous"]
    fallback["previous"] = {
        key: previous[key]
        for key in ("record_count", "last_success_at", "last_checked_at")
        if key in previous
    }
    return fallback


def writer_outcome(path, part, fallback, restored):
    """Only a successful transfer of a complete inventory can replace data."""
    if fallback:
        outcome = json.loads(fallback)
        verify_identity(outcome, part)
    elif part:
        raise ValueError("Missing worker timing and publication baseline")
    else:
        outcome = initial_state()
        refusal = outcome["previous"].get("publisher_refusal")
        if refusal and refusal.get("restriction"):
            outcome.update(state="blocked", publisher_refusal=refusal)

    if restored:
        try:
            checkpoint = read_checkpoint(path, part)
            if fallback_state(checkpoint) != outcome:
                raise ValueError("Worker output and checkpoint disagree")
            if checkpoint["state"] == "success":
                verify_inventory(checkpoint, complete=True)
            if checkpoint["state"] != "continue":
                return checkpoint
            outcome.update(
                state="failed", error="Collection needs another job"
            )
            return outcome
        except (OSError, ValueError, KeyError, TypeError) as error:
            report(f"Invalid terminal checkpoint: {type(error).__name__}")

    if outcome.get("state") == "blocked":
        refusal = outcome["publisher_refusal"]
        outcome.update(stage=refusal["stage"], error=refusal["reason"])
    else:
        outcome.update(
            state="failed", stage="handoff",
            error="Worker failed or inventory transfer was incomplete",
        )
    return outcome


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    part = int(os.environ["PART"])
    if sys.argv[1:] == ["collect"]:
        previous = read_checkpoint(handoff, part - 1) if part > 1 else None
        outcome = collect(previous, part)
        outcome.update(identity=checkpoint_identity(), part=part)
        fallback = json.dumps(fallback_state(outcome), separators=(",", ":"))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"fallback={fallback}", file=output)
            print(f"part={part}", file=output)
            print(f"state={outcome['state']}", file=output)
        handoff.write_text(
            json.dumps(outcome, ensure_ascii=False), encoding="utf-8"
        )
        pages = outcome["next_page"] - 1 - len(outcome["gaps"])
        report(
            f"Part {part}: {outcome['state']}, {pages} pages, "
            f"next allowed {outcome['retry_at']}, "
            f"gap {outcome['physical_gap_seconds']}, "
            f"strikes {outcome['rate_limit_strikes']}."
        )
        return
    if sys.argv[1:] != ["publish"]:
        sys.exit("Expected collect or publish")
    try:
        outcome = writer_outcome(
            handoff, part, os.environ.get("FALLBACK"),
            os.environ.get("RESTORE_RESULT") == "success",
        )
        try:
            publish(outcome)
        except Exception as error:
            report(f"Publication failed: {type(error).__name__}")
            raise
        line = f"Opportunities for Youth — {outcome['state']}"
        if outcome["state"] != "success":
            line += f" during {outcome['stage']}: {outcome['error']}"
        report(line)
        if outcome["state"] != "success":
            sys.exit(1)
    finally:
        handoff.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
