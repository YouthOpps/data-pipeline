"""Run the SAIA collector and stage its result for the publication step."""

from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from time import time
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile

from common.data_source import read, snapshot
from common.robots import Blocked
from common.timing import api, github_request, restore
from common.timing import snapshot as timing_snapshot
from get_data import Catalogue, PublisherDeferred, get_data, utc_now
from publish import SOURCE, format_records

SIBLING = "sk-national-scholarship-programme"
REPOSITORY = "YouthOpps/data-pipeline"


def legacy_timing(state):
    """Translate only timing. A historical refusal is origin-specific."""
    starts = state["starts"]
    gap = state["interval"]
    page_gap = state.get("page_gap", 30)
    retry = max(state["until"], state.get("rate_limit_until", 0))
    if starts:
        retry = max(retry, starts[-1] + gap)
    if len(starts) >= 5:
        retry = max(retry, starts[-5] + 60)
    observed = max(state.get("observed_at", 0), starts[-1] if starts else 0)
    return dict(
        retry_at=retry, physical_gap=gap,
        inventory_gap=page_gap, inventory_at=observed,
        strikes=state.get("rate_limit_count", 0),
    )


def pages(path, key):
    """Read available metadata without a fixed run or attempt cutoff."""
    page = 1
    while True:
        separator = "&" if "?" in path else "?"
        batch = api(f"{path}{separator}per_page=100&page={page}")[key]
        yield from batch
        if len(batch) < 100:
            return
        page += 1


def restore_legacy():
    """Order backups by upload, independently of later empty reruns."""
    candidates = []
    for run in pages("/workflows/379149745/runs?branch=main", "workflow_runs"):
        if (run["workflow_id"] != 379149745 or run["head_branch"] != "main"
                or (run.get("head_repository") or {}).get("full_name")
                != REPOSITORY
                or run["repository"]["full_name"] != REPOSITORY
                or run["event"] not in (
                    "push", "schedule", "workflow_dispatch"
                )):
            continue
        completed = run["run_attempt"] - (run["status"] != "completed")
        if not completed:
            continue
        run_id = run["id"]
        for row in pages(f"/runs/{run_id}/artifacts", "artifacts"):
            name, _, suffix = row["name"].rpartition("-")
            owner = row.get("workflow_run") or {}
            if (name != "saia-pacing-state" or not suffix.isdecimal()
                    or row["expired"] or owner.get("id") != run_id
                    or owner.get("head_sha") != run["head_sha"]
                    or owner.get("head_branch") != "main"
                    or owner.get("repository_id") != run["repository"]["id"]
                    or owner.get("head_repository_id")
                    != run["repository"]["id"]):
                continue
            attempt = int(suffix)
            if 1 <= attempt <= completed:
                candidates.append((row, run, attempt))
    candidates.sort(
        key=lambda item: (item[0]["created_at"], item[0]["id"]), reverse=True
    )
    for row, run, attempt in candidates:
        run_id = run["id"]
        request = github_request(f"/artifacts/{row['id']}/zip")
        try:
            with urlopen(request, timeout=30) as response:
                archive = response.read(32769)
        except HTTPError as error:
            if error.code in (404, 410):
                continue
            raise
        if (len(archive) > 32768 or row["digest"] !=
                "sha256:" + sha256(archive).hexdigest()):
            raise ValueError("Invalid legacy timing digest")
        with ZipFile(BytesIO(archive)) as bundle:
            if bundle.namelist() != ["pacing-state.json"]:
                raise ValueError("Unexpected legacy timing archive")
            item = bundle.getinfo("pacing-state.json")
            if item.file_size > 16384:
                raise ValueError("Oversized legacy timing")
            data = json.loads(bundle.read(item))
        if (data["schema"], data["repository"], data["source"],
                data["run_id"], data["run_attempt"], data["head_sha"]) != (
                1, REPOSITORY, SIBLING, run_id, attempt, run["head_sha"]):
            raise ValueError("Invalid legacy timing ownership")
        return legacy_timing(data["state"])
    return {}


def legacy_envelope(client, blocked):
    """Export the current run's real timing for the paused NSP reader."""
    limit = client.limiter
    now = time()
    until = limit.retry_at
    if limit.inventory_at:
        until = max(until, limit.inventory_at + limit.inventory_gap)
    if limit.quota_interval and limit.quota_until > now:
        until = max(until, limit.quota_until)
    state = dict(
        starts=[stamp for stamp in client.epoch_starts if now - stamp < 60],
        interval=limit.physical_gap, page_gap=limit.inventory_gap,
        until=until, observed_at=now, blocked=blocked,
        rate_limit_until=limit.quota_until if limit.quota_until > now else 0,
        rate_limit_count=limit.strikes,
    )
    return dict(
        schema=1, repository=REPOSITORY, source=SOURCE,
        run_id=int(os.environ["GITHUB_RUN_ID"]),
        run_attempt=int(os.environ["GITHUB_RUN_ATTEMPT"]),
        head_sha=os.environ["GITHUB_SHA"], state=state,
    )


def collect():
    folder = Path(os.environ["RUNNER_TEMP"])
    head = snapshot(SOURCE)
    previous = read(SOURCE, head, "metadata.json", {})
    old = read(SOURCE, head, "data.json", [])
    sibling = dict(head, files={"metadata.json": True})
    try:
        other = read(SIBLING, sibling, "metadata.json", {})
    except HTTPError as error:
        if error.code != 404:
            raise
        other = {}
    client = Catalogue(
        previous.get("timing", {}), other.get("timing", {}),
        restore(379149745, SIBLING + "-publisher-timing"),
        restore(380684485, SOURCE + "-publisher-timing"),
        restore_legacy(),
    )
    attempt = utc_now()
    stage = "collection"
    blocked = False
    try:
        pages = {}
        withdrawn = set()
        entries = get_data(client, pages, withdrawn=withdrawn)
        stage = "format"
        records = format_records(entries, pages, old, withdrawn=withdrawn)
        result = dict(state="success", records=records)
        print("Read", len(entries), "Published candidates", len(records))
    except Exception as error:
        blocked = isinstance(error, Blocked)
        state = "blocked" if blocked else "failed"
        reason = type(error).__name__
        if isinstance(error, (Blocked, PublisherDeferred)):
            reason = str(error)
        result = dict(state=state, error=reason, failure_stage=stage)
        print(state, stage, result["error"])
    finally:
        timing = timing_snapshot(client.limiter)
        timing["slovak_gap"] = client.slovak_gap
        (folder / "timing.json").write_text(json.dumps(timing))
        legacy = legacy_envelope(client, blocked)
        (folder / "pacing-state.json").write_text(json.dumps(legacy))
    result.update(head=head, attempt=attempt, timing=timing)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    collect()
