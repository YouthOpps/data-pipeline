"""Read the public snapshot and publish only one source's JSON pair."""

from calendar import monthrange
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
    """Return whether a deadline has elapsed and whether it qualifies for retention."""
    value = row.get("deadline")
    if not isinstance(value, str):
        return False, False
    try:
        closing = datetime.fromisoformat(value)
    except ValueError:
        return False, False
    date_only = closing.tzinfo is None
    if date_only:
        if value != closing.date().isoformat():
            return False, False
        closing = closing.date()
        zone = date_zone(row) if callable(date_zone) else date_zone
        today = now.astimezone(zone).date()
        if today <= closing:
            return False, True
        now = today
    elif now < closing:
        return False, True

    years, month = divmod(closing.month - 1 + 6, 12)
    year = closing.year + years
    month += 1
    day = min(closing.day, monthrange(year, month)[1])
    cutoff = closing.replace(year=year, month=month, day=day)
    return True, now <= cutoff if date_only else now < cutoff


def retain_expired(records, previous, now, date_zone=LATEST_DAY):
    """Keep only previously published expiries, after the current inventory.

    Current records take precedence, including undated renewals. Missing
    records qualify only on their own deadline. For date-only deadlines,
    date_zone is a tzinfo or a callable taking a record and returning its
    tzinfo. Use LATEST_DAY for an unspecified timezone. Aware timestamps
    retain their stated offset.
    """
    if now.utcoffset() is None:
        raise ValueError("Retention requires an aware timestamp")
    prior = {row["id"]: row for row in previous or ()}
    current = {}
    for row in records:
        key = row["id"]
        if key in current:
            raise ValueError("Duplicate opportunity ID")
        current[key] = row

    candidates = current.copy()
    for key, row in prior.items():
        candidates.setdefault(key, row)
    active = []
    expired = []
    for key, row in candidates.items():
        old = prior.get(key)
        if old:
            row = dict(row)
            for stamp in ("created_at", "first_seen_at"):
                if old.get(stamp):
                    row[stamp] = old[stamp]
        elapsed, retain = _expiry(row, now, date_zone)
        # A confirmed early closure keeps its status and original deadline.
        if elapsed or row.get("status") == "expired":
            if retain and old and re.fullmatch(
                    r"[a-zA-Z0-9]+(?:-[a-zA-Z0-9]+)*", key):
                expired.append(dict(row, status="expired"))
        elif key in current and row.get("status") != "closed":
            active.append(row)
    return active + expired


def _index_history(source, rows):
    if not isinstance(rows, list):
        raise ValueError("Invalid historical source data")
    prior = {}
    for row in rows:
        if row["source"] != source or row["id"] in prior:
            raise ValueError("Invalid historical source identity")
        prior[row["id"]] = row
    return prior


def _restore_provenance(source, records, revision):
    """Recover earlier timestamps only for exact, surviving identities."""
    prior = _index_history(source, _read_records(source, revision))
    restored = 0
    for row in records:
        old = prior.get(row["id"])
        if not old or row["source"] != source or any(
                row[key] != old[key] for key in ("url", "title")):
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
           retention_history=None):
    """Update main without force and reflect the confirmed result in files.

    A source opts into retention by passing a date_zone as in retain_expired.
    Omitted date_zone preserves the original publication path during migration.
    Optional retention_history references supply missing prior identities only.
    """
    if not os.environ.get("DATA_SOURCE_TOKEN"):
        raise RuntimeError("Missing data-source publication token")
    if retention_history is not None and (
            date_zone is None or "data.json" not in files):
        raise ValueError("Retention history requires a retained refresh")
    if history_revision is not None and (
            date_zone is None or "data.json" not in files
            or not re.fullmatch(r"[0-9a-f]{40}", history_revision)):
        raise ValueError("Historical provenance requires a pinned retained refresh")
    report = None
    outgoing = files
    if date_zone is not None and "data.json" in files:
        submitted = files["metadata.json"]
        if (submitted.get("status") != "success"
                or submitted.get("state", "success") != "success"):
            raise ValueError("Only a successful refresh may replace source data")
        previous = read(source, baseline, "data.json", []) or []
        prior = previous
        if retention_history:
            history = retention_records(source, retention_history)
            prior = merge_history(previous, history)
        records = retain_expired(
            files["data.json"], prior, datetime.now(timezone.utc), date_zone
        )
        if history_revision is not None:
            records = deepcopy(records)
            restored = _restore_provenance(source, records, history_revision)
        stored = {row["id"] for row in records}
        expired = sum(row["status"] == "expired" for row in records)
        removed = sum(row["id"] not in stored for row in previous)
        report = (f"Stored {len(records)} records, {len(records) - expired} "
                  f"current, {expired} retained as expired, "
                  f"{removed} previous IDs removed")
        metadata = dict(submitted, record_count=len(records))
        if records != files["data.json"]:
            metadata["message"] = report
        outgoing = {"data.json": records, "metadata.json": metadata}
    entries = [
        {"path": f"datas/{source}/{name}", "mode": "100644", "type": "blob",
         "content": json.dumps(value, ensure_ascii=False, indent=2) + "\n"}
        for name, value in outgoing.items()
    ]
    for attempt in range(3):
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
    if report:
        submitted.update(metadata)
        files["data.json"] = records
        print(f"{source} at {candidate['sha']}. {report}.", flush=True)
        if history_revision is not None:
            print(f"Restored earlier provenance for {restored} records")
    return candidate["sha"]
