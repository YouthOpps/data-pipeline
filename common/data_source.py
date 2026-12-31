"""Read the public snapshot and publish only one source's JSON pair."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
import os
import re
from urllib.error import HTTPError
from urllib.request import Request, urlopen

API = "https://api.github.com/repos/YouthOpps/data-source"
LATEST_DAY = timezone(timedelta(hours=-12))


def _github(path, method="GET", body=None, raw=False):
    headers = {"Accept": "application/vnd.github.raw+json" if raw
               else "application/vnd.github+json"}
    token = os.environ.get("DATA_SOURCE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    request = Request(API + path, data=data, headers=headers, method=method)
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def snapshot(source):
    head = _github("/git/ref/heads/main")["object"]["sha"]
    try:
        folder = _github(f"/contents/datas/{source}?ref={head}")
    except HTTPError as error:
        if error.code != 404:
            raise
        folder = []
    files = {item["name"]: item["sha"] for item in folder
             if item["name"] in ("data.json", "metadata.json")}
    if len(files) == 1:
        raise RuntimeError("Incomplete source snapshot")
    return {"head": head, "files": files}


@lru_cache(maxsize=1)
def _read_records(source, head):
    """Reuse the pinned data read by the publisher in this process."""
    return _github(f"/contents/datas/{source}/data.json?ref={head}", raw=True)


def read(source, baseline, name, default):
    if name not in baseline["files"]:
        return default
    if name == "data.json":
        return deepcopy(_read_records(source, baseline["head"]))
    return _github(f"/contents/datas/{source}/{name}?ref={baseline['head']}", raw=True)


def _expiry(row, now, date_zone):
    """Return elapsed and near-deadline flags for the same closing time."""
    if now.utcoffset() is None:
        raise ValueError("Deadline checks require an aware timestamp")
    value = row.get("deadline")
    if not isinstance(value, str):
        return False, False
    try:
        closing = datetime.fromisoformat(value)
    except ValueError:
        return False, False
    if closing.tzinfo is None:
        if value != closing.date().isoformat():
            return False, False
        zone = date_zone(row) if callable(date_zone) else date_zone
        today = now.astimezone(zone).date()
        days = (closing.date() - today).days
        return days < 0, days <= 3

    local = now.astimezone(closing.tzinfo)
    days = (closing.date() - local.date()).days
    return now.astimezone(timezone.utc) >= closing, days <= 3


def near_deadline(row, now, date_zone=LATEST_DAY):
    """Return whether a known deadline falls on or before local day three."""
    return _expiry(row, now, date_zone)[1]


def retain_expired(records, previous, now, date_zone=LATEST_DAY, *,
                   partial=False, history=(), matches=None):
    """Merge verified rows by ID and remove closures and elapsed deadlines.

    The legacy name remains available to existing callers. Only incomplete scans
    keep unseen rows. Historical references establish identity and timestamps.
    """
    if now.utcoffset() is None:
        raise ValueError("Deadline checks require an aware timestamp")
    matches = matches or {}
    prior = {row["id"]: row for row in previous or ()}
    provenance = {row["id"]: row for row in history}
    provenance.update(prior)
    current = {}
    for row in records:
        key = row["id"]
        if key in current:
            raise ValueError("Duplicate opportunity ID")
        current[key] = row

    candidates = current.copy()
    if partial:
        for key, row in prior.items():
            candidates.setdefault(key, row)
    active = []
    for key, row in candidates.items():
        if row.get("status") in ("closed", "expired"):
            continue
        elapsed, near = _expiry(row, now, date_zone)
        if elapsed or (near and key not in provenance and key not in matches):
            continue
        if key in current and key in provenance:
            row = dict(row)
            for stamp in ("created_at", "first_seen_at"):
                if provenance[key].get(stamp):
                    row[stamp] = provenance[key][stamp]
        active.append(row)
    return active


def _index_history(source, rows):
    if not isinstance(rows, list):
        raise ValueError("Invalid historical source data")
    prior = {}
    for row in rows:
        if row["source"] != source or row["id"] in prior:
            raise ValueError("Invalid historical source identity")
        prior[row["id"]] = row
    return prior


def _historical_matches(source, records, revision):
    """Match verified identities before applying the new-ID cutoff."""
    prior = _index_history(source, _read_records(source, revision))
    matches = {}
    for row in records:
        if row.get("status") in ("closed", "expired"):
            continue
        old = prior.get(row["id"])
        if old and row.get("source") == source and all(
                key in row and row[key] == old[key] for key in ("url", "title")):
            matches[row["id"]] = old
    return matches


def _restore_provenance(records, matches):
    """Recover only earlier timestamps for admitted exact matches."""
    restored = 0
    for row in records:
        old = matches.get(row["id"])
        if not old:
            continue
        changed = False
        for key in ("created_at", "first_seen_at"):
            earlier = datetime.fromisoformat(old[key])
            current = datetime.fromisoformat(row[key])
            if earlier.utcoffset() is None or current.utcoffset() is None:
                raise ValueError("Expected timezone-aware provenance")
            if earlier < current:
                row[key] = old[key]
                changed = True
        restored += changed
    return restored


def select_history(source, rows, ids):
    """Select exact identities from one source publication."""
    indexed = _index_history(source, rows)
    if (not isinstance(ids, list)
            or not all(isinstance(key, str) for key in ids)
            or len(set(ids)) != len(ids)):
        raise ValueError("Invalid historical identity selection")
    if not set(ids).issubset(indexed):
        raise ValueError("Missing historical source identity")
    return [indexed[key] for key in ids]


def retention_records(source, references):
    """Resolve revision-to-ID references from the source's own data.json."""
    records = {}
    for revision, ids in references.items():
        if not re.fullmatch(r"[0-9a-f]{40}", revision):
            raise ValueError("Invalid historical source revision")
        rows = _read_records(source, revision)
        for row in select_history(source, rows, ids):
            if row["id"] in records:
                raise ValueError("Duplicate historical opportunity ID")
            records[row["id"]] = row
    return list(records.values())


def merge_history(previous, history):
    """Keep the immediate baseline ahead of older evidence for each ID."""
    known = {row["id"] for row in previous}
    return previous + [row for row in history if row["id"] not in known]


def commit(source, baseline, files, *, date_zone=None, history_revision=None,
           retention_history=None, partial=False):
    """Publish one source pair and reflect the confirmed result in files.

    Pass date_zone on every attempt. For incomplete coverage, pass partial=True
    with verified records and attempt metadata. A metadata-only failure also
    cleans the previous snapshot. Unzoned callers retain the legacy path.
    """
    if not os.environ.get("DATA_SOURCE_TOKEN"):
        raise RuntimeError("Missing data-source publication token")
    if partial and date_zone is None:
        raise ValueError("Partial publication requires a date zone")
    if retention_history is not None and (
            date_zone is None or "data.json" not in files):
        raise ValueError("Historical identities require a dated refresh")
    if history_revision is not None and (
            date_zone is None or "data.json" not in files
            or not re.fullmatch(r"[0-9a-f]{40}", history_revision)):
        raise ValueError("Historical provenance requires a pinned refresh")
    if date_zone is not None:
        submitted = files["metadata.json"]
        state = submitted.get("state", "success")
        if submitted.get("status") == "fail" and state == "success":
            state = "failed"
        if not partial and "data.json" in files and (
                submitted.get("status") != "success" or state != "success"):
            raise ValueError("Incomplete records require partial=True")
        incomplete = partial or "data.json" not in files
        if incomplete and not partial and submitted.get("status") != "fail":
            raise ValueError("Metadata-only refresh requires failure status")
        previous = read(source, baseline, "data.json", [])
        old = read(source, baseline, "metadata.json", {}) if incomplete else {}
        history = []
        if retention_history:
            history = retention_records(source, retention_history)
        matches = {}
        if history_revision is not None:
            matches = _historical_matches(source, files["data.json"], history_revision)
    for attempt in range(3):
        outgoing = files
        if date_zone is not None:
            records = retain_expired(
                files.get("data.json", []), previous, datetime.now(timezone.utc),
                date_zone, partial=incomplete, history=history, matches=matches,
            )
            if incomplete and not baseline["files"] and not records:
                return None
            if history_revision is not None:
                records = deepcopy(records)
                restored = _restore_provenance(records, matches)
            progress = partial and bool(files.get("data.json"))
            metadata = dict(submitted, record_count=len(records), partial=progress)
            if incomplete:
                if "pending_expiry" in old:
                    metadata.setdefault("pending_expiry", old["pending_expiry"])
                metadata.update(status="fail",
                                state="failed" if state == "success" else state)
                for key in ("last_success_at", "last_checked_at"):
                    metadata[key] = old.get(key)
            stored = {row["id"] for row in records}
            removed = sum(row["id"] not in stored for row in previous)
            report = (f"{metadata.get('state', 'success')}, partial={progress}, "
                      f"stored {len(records)} records, {removed} previous IDs removed")
            if not incomplete and records != files["data.json"]:
                metadata["message"] = report
            outgoing = {"data.json": records, "metadata.json": metadata}
        entries = [
            {"path": f"datas/{source}/{name}", "mode": "100644", "type": "blob",
             "content": json.dumps(value, ensure_ascii=False, indent=2) + "\n"}
            for name, value in outgoing.items()
        ]
        head = baseline["head"]
        tree = _github("/git/commits/" + head)["tree"]["sha"]
        updated = _github("/git/trees", "POST", {"base_tree": tree, "tree": entries})
        candidate = _github("/git/commits", "POST", {
            "message": f"Refresh {source}", "parents": [head], "tree": updated["sha"],
        })
        try:
            _github("/git/refs/heads/main", "PATCH",
                    {"sha": candidate["sha"], "force": False})
        except OSError:
            current = snapshot(source)
            if current["head"] == candidate["sha"]:
                break
            if current["files"] != baseline["files"]:
                raise RuntimeError("Source changed during collection")
            if attempt == 2:
                raise
            baseline = current
        else:
            break
    if date_zone is not None:
        submitted.clear()
        submitted.update(metadata)
        files["data.json"] = records
        print(f"{source} at {candidate['sha']}. {report}.", flush=True)
        if history_revision is not None:
            print(f"Restored earlier provenance for {restored} records")
    return candidate["sha"]
