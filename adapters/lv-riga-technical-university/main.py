"""Run RTU's four collection steps in the ordinary source workflow."""

from hashlib import sha256
from io import BytesIO
import json
from math import isfinite
from zipfile import ZipFile
from http.client import HTTPException
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from common import data_source, timing
from common.http_access import Client, USER_AGENT
from common.robots import Blocked, Robots
from get_data import (
    MissingPage, PageError, PublisherHTML, SOURCE_ID, WEBSITE_URL, get_data, utc_now,
)

# These refusals survive archive expiry. Removal requires evidence resolving both
# the content restriction and the later robots challenge under issue #16.
# Before removing it, independently reconcile the latest host and Action
# budgets. A known collection requires its matching timing handoff.
HOLD = {
    "state": "active",
    "reason": "RTU content HTTP 403 and robots HTTP 403 with challenge",
    "evidence": "https://github.com/YouthOpps/data-pipeline/issues/16#issuecomment-8136890692",
}


class Publisher(Client):
    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        self.legacy = None
        self.limiter.collect_until = time.monotonic() + 25 * 60
        self.limiter.physical_gap = 12.2
        timing.apply(self.limiter, *sources)

    def check_robots(self, response):
        body = response[0]
        if body.strip() and not re.search(r"(?im)^\s*(?:user-agent|sitemap)\s*:", body):
            raise ValueError("Unrecognized RTU robots policy")
        super().check_robots(response)
        if re.search(r"(?im)^\s*user-agent\s*:\s*youthopp\s*(?:#.*)?$", body):
            self.legacy = Robots(body, "YouthOpp")
            self.limiter.robots_delay = max(self.limiter.robots_delay, self.legacy.delay)

    def _request(self, url, inventory):
        path = urlsplit(url).path
        if self.rules is None and path != "/robots.txt":
            raise Blocked("Robots redirect outside the policy route")
        if self.rules and re.search(r"privacy|cookies|policy|login|sign.in|terms", path, re.I):
            raise Blocked("Unexpected policy or login redirect")
        if self.legacy:
            self.legacy.check(url)
        limit = self.limiter
        limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, getattr(limit, "inventory_at", 0) + 30)
            limit.wait(inventory)
            print("GET", path, "attempt", attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    prior_gap, prior_until = limit.quota_interval, limit.quota_until
                    limit.observe(status, headers)
                    if prior_until > time.time():
                        limit.quota_until = max(prior_until, limit.quota_until)
                        limit.quota_interval = max(prior_gap or 0, limit.quota_interval or 0)
                    if status == 429:
                        limit.physical_gap *= 2
                        limit.retry_at = max(
                            limit.retry_at, time.time() + 1800 * 2 ** min(limit.strikes - 1, 20)
                        )
                    if headers.get("cf-mitigated", "").strip().lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if status == 429:
                        raise RuntimeError(f"HTTP 429 at {path} — publisher cooldown")
                    body = response.read()
                if body:
                    PublisherHTML(body.decode("utf-8", errors="replace"), challenge_only=True)
                if self.rules and status in (404, 410):
                    raise MissingPage(path)
                if status in (500, 502, 503, 504) and not attempt:
                    continue
                return status, headers, body
            except (OSError, HTTPException) as error:
                if attempt:
                    raise PageError(path) from error
            finally:
                limit.complete(inventory)
                ended = time.time()
                if len(limit.starts) == 5:
                    limit.retry_at = max(
                        limit.retry_at, ended + limit.starts[0] + 60 - time.monotonic()
                    )
                if inventory:
                    limit.inventory_at = ended
                limit.retry_at = max(
                    limit.retry_at, ended + limit.robots_delay,
                    ended + (limit.quota_interval or 0)
                )

    def get(self, url, inventory=False):
        try:
            return super().get(url, inventory)
        except (Blocked, PageError):
            raise
        except RuntimeError as error:
            if str(error).startswith(("HTTP 429", "Publisher requests deferred")):
                raise
            raise PageError(urlsplit(url).path) from error


def legacy_timing(state):
    """Retain the strongest wait from the old RTU budget."""
    starts = sorted(state["starts"])
    interval = state["interval"]
    strikes = state.get("rate_failures", 0)
    completed = state.get("completed_at", 0)
    if (type(strikes) is not int or strikes < 0 or type(state.get("blocked", False)) is not bool
            or any(type(n) not in (int, float) or not isfinite(n) or n < 0
                   for n in [interval, completed, state["until"], *starts])):
        raise ValueError("Invalid RTU timing")
    retry = max(state["until"], completed + interval)
    if starts:
        retry = max(retry, starts[-1] + interval)
    if len(starts) >= 5:
        retry = max(retry, starts[-5] + 60)
    result = dict(retry_at=retry, strikes=strikes, physical_gap=interval)
    if state.get("blocked"):
        result["publisher_refusal"] = HOLD or {"reason": "Retained RTU refusal"}
    return result


def latest_receipt(attempts):
    """Choose the last completed collection by step time, including reruns."""
    latest = None
    for completed, run_id, attempt in attempts:
        if not completed:
            raise Blocked("Unfinished RTU collection handoff")
        if latest and completed == latest[0] and [run_id, attempt] != latest[1]:
            raise Blocked("Ambiguous RTU collection chronology")
        if not latest or completed > latest[0]:
            latest = completed, [run_id, attempt]
    return latest[1] if latest else None


def collection_attempts(workflow):
    current = int(os.environ.get("GITHUB_RUN_ID", 0))
    current_attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    page = 1
    while True:
        runs = timing.api(
            f"/workflows/{workflow}/runs?branch=main&per_page=100&page={page}"
        )["workflow_runs"]
        for run in runs:
            run_id = run["id"]
            if run_id == current:
                last = current_attempt - 1
            else:
                last = run["run_attempt"] - (run["status"] != "completed")
            for attempt in range(last, 0, -1):
                jobs = timing.api(f"/runs/{run_id}/attempts/{attempt}/jobs")["jobs"]
                for job in jobs:
                    for step in job["steps"]:
                        if (step["name"] == "Collect public funding records"
                                and step.get("started_at") and step.get("conclusion") != "skipped"):
                            yield step.get("completed_at"), run_id, attempt
        if len(runs) < 100:
            return
        page += 1


def verify_handoff(receipt, *sources):
    if receipt is None:
        return
    valid = [source for source in sources
             if all(type(source.get(key)) in (int, float)
                    and isfinite(source[key]) and 0 <= source[key] < 253402300799
                    for key in ("retry_at", "physical_gap"))
             and source["physical_gap"] >= 12.2
             and type(source.get("strikes")) is int and source["strikes"] >= 0]
    if not any(source.get("receipt") == receipt for source in valid):
        raise Blocked("Missing timing handoff after RTU publisher collection")


def legacy_backup(workflow):
    """Import an available authenticated legacy budget without requiring old runs."""
    name = "rtu-pacing-state-"
    repository = int(os.environ["GITHUB_REPOSITORY_ID"])
    page = 1
    while True:
        batch = timing.api(f"/workflows/{workflow}/runs?branch=main&per_page=100&page={page}")["workflow_runs"]
        for run in batch:
            if (run["workflow_id"] != workflow or run["head_branch"] != "main"
                    or run["repository"]["id"] != repository
                    or (run.get("head_repository") or {}).get("id") != repository
                    or run["event"] not in ("push", "schedule", "workflow_dispatch")):
                continue
            run_id = run["id"]
            items = timing.api(f"/runs/{run_id}/artifacts")["artifacts"]
            for item in items:
                suffix = item["name"].removeprefix(name)
                if (item["expired"] or not item["name"].startswith(name)
                        or not suffix.isdecimal() or int(suffix) > run["run_attempt"]):
                    continue
                try:
                    with urlopen(timing.github_request(f"/artifacts/{item['id']}/zip"),
                                 timeout=30) as response:
                        raw = response.read(32769)
                except HTTPError as error:
                    if error.code in (404, 410):
                        continue
                    raise
                if len(raw) > 32768 or item["digest"] != "sha256:" + sha256(raw).hexdigest():
                    raise ValueError("Invalid legacy timing digest")
                with ZipFile(BytesIO(raw)) as archive:
                    entry = archive.getinfo("pacing-state.json")
                    if entry.file_size > 16384:
                        raise ValueError("Oversized legacy timing")
                    envelope = json.loads(archive.read(entry))
                if envelope.get("schema") != 1:
                    raise ValueError("Invalid legacy timing schema")
                if (envelope["repository"], envelope["source"], envelope["run_id"],
                        envelope["run_attempt"], envelope["head_sha"]) != (
                        "YouthOpps/data-pipeline", SOURCE_ID, run_id, int(suffix), run["head_sha"]):
                    raise ValueError("Invalid legacy timing ownership")
                return legacy_timing(envelope["state"])
        if len(batch) < 100:
            return {}
        page += 1


def collect(client, *sources, previous=(), receipt=None):
    verify_handoff(receipt, *sources)
    refusal = HOLD or next((source["publisher_refusal"] for source in sources
                           if source.get("publisher_refusal")), None)
    if refusal:
        raise Blocked(refusal["reason"])
    require_actions()
    if client.limiter.retry_at > time.time():
        raise RuntimeError("Retained publisher cooldown")
    response = client.check_access()
    client.check_robots(response)
    return get_data(client, previous)


def require_actions():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise Blocked("RTU publisher access requires the shared production budget")


def run():
    require_actions()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    workflow = timing.api(f"/workflows/fetch-{SOURCE_ID}.yml")["id"]
    backup = timing.restore(workflow, SOURCE_ID + "-timing")
    legacy = legacy_backup(workflow) if not backup and not previous.get("timing") else {}
    receipt = latest_receipt(collection_attempts(workflow))
    sources = (previous.get("timing", {}), backup, legacy)
    client = Publisher(*sources)
    records = data_source.read(SOURCE_ID, baseline, "data.json", [])
    result = dict(state="success", attempt=utc_now(), baseline=baseline, previous=previous)
    try:
        result["records"] = collect(
            client, previous, *sources,
            previous=records, receipt=receipt,
        )
    except Exception as error:
        blocked = isinstance(error, Blocked)
        result.update(state="blocked" if blocked else "failed",
                      error=str(error)[:250] if blocked else type(error).__name__)
        if blocked:
            result["publisher_refusal"] = HOLD or {"state": "active", "reason": str(error)}
        print(result["state"], result["error"])
    result["timing"] = timing.snapshot(client.limiter)
    if "publisher_refusal" in result:
        result["timing"]["publisher_refusal"] = result["publisher_refusal"]
    result["timing"]["receipt"] = [int(os.environ["GITHUB_RUN_ID"]),
                                   int(os.environ["GITHUB_RUN_ATTEMPT"])]
    folder = Path(os.environ["RUNNER_TEMP"])
    (folder / "timing.json").write_text(json.dumps(result["timing"]), encoding="utf-8")
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    run()
