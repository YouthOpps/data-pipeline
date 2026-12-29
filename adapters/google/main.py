"""Run Google HTTP access, robots, paced collection and publication."""

from copy import copy
from http.client import HTTPException
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import quote, urlsplit
from urllib.request import BaseHandler

from common import data_source
from common.http_access import Client
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked, Robots, _normalize
from get_data import (HUBS, ORIGIN, SOURCE, challenge_page, content_path,
                      get_data)
from publish import publish, utc_now

POLICY_NOTE = (
    "Google's terms require compliance with machine-readable restrictions. "
    "IIE is an external administrator and its pages are not requested."
)
REPOSITORY = "YouthOpps/data-pipeline"
COLLECTION_STEP = "Check HTTP and robots, then collect Google programmes"
RESTRICTIONS_MARKER = "Google publisher restrictions v1 "


class _GoogleRateLimit(RateLimit):
    """Keep the established Google floors even when a header grants more."""

    def __init__(self, retry_at, strikes):
        super().__init__(retry_at, strikes)
        self.request_count = 0

    def wait(self, inventory):
        if self.request_count >= 100:
            raise RuntimeError("Google publisher request limit exceeded")
        now = time.monotonic()
        earliest = self.last + 12.2
        if len(self.starts) == 5:
            earliest = max(earliest, self.starts[0] + 60)
        if inventory:
            earliest = max(earliest, self.last_page + 30)
        if earliest > now:
            self.retry_at = max(self.retry_at, time.time() + earliest - now)
        super().wait(inventory)
        self.request_count += 1

    def observe(self, status, headers):
        delays = []
        for value in headers.get_all("Retry-After", []):
            # Several numeric instructions can arrive separately or combined.
            if re.fullmatch(r"\s*\d+(?:\s*,\s*\d+)*\s*", value):
                delays.extend(_retry_delay(item) for item in value.split(","))
            else:
                delays.append(_retry_delay(value))
        valid = [delay for delay in delays if delay is not None]
        if valid:
            headers = copy(headers)
            del headers["Retry-After"]
            # Round HTTP-date delays upwards before using the shared limiter.
            headers["Retry-After"] = str(math.ceil(max(valid)))
        super().observe(status, headers)


class _GoogleRobots(Robots):
    def __init__(self, content):
        super().__init__(content)
        self.legacy = Robots(content, "YouthOpps")
        self.delay = max(self.delay, self.legacy.delay)

    def check(self, url):
        parts = urlsplit(url)
        if parts.fragment or not content_path(parts.path):
            raise ValueError("Google redirected outside the programme scope "
                             f"at {parts.path}")
        path = (parts.path or "/") + ("?" + parts.query if "?" in url else "")
        target = self._escaped(path)
        for rules in (self.rules, self.legacy.rules):
            winner = (-1, True)
            for pattern, allow in rules:
                literal = self._escaped(pattern.removesuffix("$"))
                expression = re.escape(literal).replace(r"\*", ".*")
                if pattern.endswith("$"):
                    expression += "$"
                if re.match(expression, target):
                    octets = len(literal.replace("*", ""))
                    octets -= 2 * len(re.findall(r"%[A-F0-9]{2}", literal))
                    winner = max(winner, (octets, allow))
            if not winner[1]:
                raise Blocked(f"robots.txt disallows {parts.path}")

    @staticmethod
    def _escaped(value):
        return re.sub(r"[^\x00-\x7f]+", lambda match: quote(match[0]),
                      _normalize(value))


class _ThrottledResponse(BaseHandler):
    """Keep explicit verification signals even on HTTP 429."""

    def __init__(self, limiter):
        self.limiter = limiter

    def https_response(self, request, response):
        if response.status != 429:
            return response
        self.limiter.observe(response.status, response.headers)
        path = urlsplit(request.full_url).path
        mitigation = response.headers.get("Cf-Mitigated", "").strip().casefold()
        challenge = mitigation == "challenge"
        with response:
            if not challenge:
                try:
                    markup = response.read(65536).decode("utf-8", "replace")
                    challenge = challenge_page(markup)
                except (OSError, HTTPException):
                    pass
        if challenge:
            raise Blocked(f"Publisher challenge at {path} (HTTP 429)")
        raise RuntimeError(f"HTTP 429 at {path} — publisher cooldown")


class _GoogleClient(Client):
    def __init__(self, retry_at, strikes):
        super().__init__(ORIGIN)
        self.limiter = _GoogleRateLimit(retry_at, strikes)
        self.opener.add_handler(_ThrottledResponse(self.limiter))

    def check_robots(self, response):
        body, headers = response
        if body and headers.get_content_type() != "text/plain":
            raise ValueError("Google robots.txt is not plain text")
        self.rules = _GoogleRobots(body)
        self.limiter.robots_delay = self.rules.delay

    def _get(self, url, inventory, policy):
        try:
            return super()._get(url, inventory, policy)
        except RuntimeError as error:
            if not str(error).startswith(("HTTP 408 at ", "HTTP 500 at ",
                                          "HTTP 502 at ",
                                          "HTTP 503 at ", "HTTP 504 at ")):
                raise
            return super()._get(url, inventory, policy)


def _github_cli(*args):
    # gh handles the GitHub job-log download with the workflow's read token.
    result = subprocess.run(["gh", *args], check=True, capture_output=True,
                            text=True, timeout=8)
    return result.stdout


def _marker(log, run, attempt):
    for line in reversed(log.splitlines()):
        timestamp, _, message = line.partition(" ")
        if not (re.fullmatch(r"\d{4}-\d{2}-\d{2}T[\d:.]+Z", timestamp)
                and message.startswith(RESTRICTIONS_MARKER)):
            continue
        encoded = message.removeprefix(RESTRICTIONS_MARKER)
        if len(encoded) > 1024:
            continue
        state = json.loads(encoded)
        if not isinstance(state, dict) or (
            state.get("source"), state.get("run"), state.get("attempt")
        ) != (SOURCE, run, attempt):
            continue
        retry_at = state.get("retry_at")
        strikes = state.get("rate_limit_strikes")
        refusal = state.get("publisher_refusal")
        if (type(retry_at) not in {int, float}
                or not 0 <= retry_at < 253402300799):
            continue
        if type(strikes) is not int or strikes < 0:
            continue
        if refusal is not None and (
            not isinstance(refusal, dict) or refusal.get("state") != "active"
        ):
            continue
        return state
    return None


def _last_restrictions():
    """Recover the last collector marker even if publication failed."""
    run = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    until = time.monotonic() + 40
    try:
        endpoint = (f"repos/{REPOSITORY}/actions/workflows/fetch-google.yml/"
                    "runs?branch=main&status=completed&per_page=8")
        snapshots = json.loads(_github_cli("api", endpoint))["workflow_runs"]
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print("Previous Google restriction logs unavailable. "
              "Using source metadata.")
        return {}
    identities = [(row["updated_at"], row["id"], row["run_attempt"])
                  for row in snapshots if row["id"] != run]
    identities.extend(("9999", run, number)
                      for number in range(attempt - 1, max(0, attempt - 4), -1))
    latest, newest = {}, ""
    for modified, previous_run, previous_attempt in sorted(identities,
                                                           reverse=True):
        if time.monotonic() > until:
            break
        if modified < newest:
            break
        endpoint = (f"repos/{REPOSITORY}/actions/runs/{previous_run}/"
                    f"attempts/{previous_attempt}/jobs?per_page=10")
        try:
            jobs = json.loads(_github_cli("api", endpoint))["jobs"]
            previous = next((job for job in jobs if job["name"] == "collect"
                             and job["run_id"] == previous_run
                             and job["status"] == "completed" and any(
                                 step["name"] == COLLECTION_STEP
                                 and step["conclusion"] not in {None, "skipped"}
                                 for step in job["steps"])), None)
            if previous is None or previous["completed_at"] <= newest:
                continue
            endpoint = f"repos/{REPOSITORY}/actions/jobs/{previous['id']}/logs"
            state = _marker(_github_cli("api", endpoint),
                            previous_run, previous_attempt)
            if state is not None:
                latest, newest = state, previous["completed_at"]
        except (OSError, ValueError, subprocess.SubprocessError, KeyError):
            continue
    return latest


def _emit_restrictions(outcome):
    marker = {
        "source": SOURCE, "run": int(os.environ["GITHUB_RUN_ID"]),
        "attempt": int(os.environ["GITHUB_RUN_ATTEMPT"]),
        "retry_at": outcome["retry_at"],
        "rate_limit_strikes": outcome["rate_limit_strikes"],
        "publisher_refusal": outcome.get("publisher_refusal"),
    }
    print(RESTRICTIONS_MARKER + json.dumps(marker, ensure_ascii=True),
          flush=True)


def _collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    outcome = {
        "baseline": baseline, "previous": previous, "attempt": utc_now(),
        "stats": {"inventory_pages": 0, "detail_pages": 0, "excluded_scope": 0,
                  "records_read": 0},
        "policy": [POLICY_NOTE],
    }
    restriction = _last_restrictions()
    retry_at = max(previous.get("retry_at") or 0,
                   restriction.get("retry_at") or 0)
    strikes = max(previous.get("rate_limit_strikes") or 0,
                  restriction.get("rate_limit_strikes") or 0)
    client = _GoogleClient(retry_at, strikes)
    timer = client.limiter
    timer.collect_until = time.monotonic() + 22 * 60
    stage = "http"
    try:
        refusal = previous.get("publisher_refusal")
        if not isinstance(refusal, dict) or refusal.get("state") != "active":
            refusal = restriction.get("publisher_refusal")
        if isinstance(refusal, dict) and refusal.get("state") == "active":
            outcome["publisher_refusal"] = refusal
            raise Blocked("Recorded Google publisher refusal remains active")
        response = client.check_access()
        stage = "robots"
        client.check_robots(response)
        for path in HUBS:
            client.rules.check(ORIGIN + path)
        outcome["policy"].append(
            "Current robots.txt permits the programme hubs. "
            f"Applicable crawl delay: {timer.robots_delay:g}s."
        )
        stage = "get_data"
        outcome.update(rows=get_data(client, outcome["stats"]), state="success")
    except (RuntimeError, ValueError, OSError) as error:
        message = " ".join(str(error).split())[:250]
        state = "blocked" if isinstance(error, Blocked) else "failed"
        outcome.update(state=state, stage=stage, error=message)
        if state == "blocked":
            outcome["policy"].append(message)
            if message.startswith(("HTTP 401", "HTTP 403", "HTTP 451",
                                   "Publisher challenge",
                                   "Google returned an access",
                                   "Google page explicitly prohibits",
                                   "Google explicitly disallows")):
                outcome["publisher_refusal"] = {
                    "state": "active", "reason": message,
                    "observed_at": utc_now(),
                    "run_id": os.environ.get("GITHUB_RUN_ID"),
                }
    if timer.quota_until > time.time():
        timer.retry_at = max(timer.retry_at, timer.quota_until)
    if timer.starts:
        # The next workflow may start immediately after this one completes.
        next_request = time.time() + max(timer.robots_delay, 30)
        timer.retry_at = max(timer.retry_at, next_request)
    outcome["retry_at"] = timer.retry_at
    outcome["rate_limit_strikes"] = (
        0 if outcome["state"] == "success" else timer.strikes
    )
    return outcome


def _report(outcome):
    lines = [f"Google — {outcome['state']}"]
    if outcome["state"] != "success":
        lines.append(f"Stage {outcome['stage']}: {outcome['error']}")
    lines.append(f"Coverage: {json.dumps(outcome['stats'], sort_keys=True)}")
    if outcome.get("data_revision"):
        lines.append(f"Data-source revision: {outcome['data_revision']}")
    lines.extend(f"Publisher policy: {note}" for note in outcome["policy"])
    for line in lines:
        print(line)
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            for line in lines:
                print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / f"{SOURCE}.json"
    if sys.argv[1:] == ["collect"]:
        outcome = _collect()
        _emit_restrictions(outcome)
        handoff.write_text(json.dumps(outcome, ensure_ascii=False),
                           encoding="utf-8")
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            try:
                publish(outcome)
            except (RuntimeError, ValueError, OSError) as error:
                message = " ".join(str(error).split())[:250]
                outcome.update(state="failed", stage="publish", error=message)
            _report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
