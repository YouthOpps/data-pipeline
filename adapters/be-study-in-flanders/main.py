"""Refresh Study in Flanders in the ordinary source workflow."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.rate_limit import CollectionStopped, RateLimit, collection_window
from common.robots import Blocked
from .get_data import CoverageGap, Publisher, get_data
from .publish import DATE_ZONE, IDENTITY, SOURCE, format_records, timestamp

WORKFLOW = 378390050
ARTIFACT = "studyinflanders-timing-v1"


def collect(directory):
    """Prepare a source-only update before requesting credentials."""
    baseline = data_source.snapshot(SOURCE)
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    if baseline["files"] and (
        not isinstance(previous, list)
        or metadata.get("record_count") != len(previous)
    ):
        raise ValueError("Invalid previous source pair")
    attempt = timestamp()
    articles = {}
    records = {}
    state = "success"
    gap = False
    with collection_window() as window:
        limit = None
        prior = None
        step = "timing restore"
        try:
            restored = timing.restore(WORKFLOW, ARTIFACT)
            if not isinstance(restored, dict):
                raise ValueError("Invalid publisher timing record")
            prior = restored
            step = "HTTP access"
            client = Publisher()
            limit = client.limiter
            timing.apply(limit, prior, metadata.get("timing", {}))
            window.check()
            response = client.check_access()
            step = "robots"
            client.check_robots(response)
            step = "collection"
            get_data(client, window, articles)
            message = f"Read {len(articles)} pages"
        except Exception as error:
            state = "blocked" if isinstance(error, Blocked) else "failed"
            gap = isinstance(error, (CoverageGap, CollectionStopped))
            reason = type(error).__name__
            if isinstance(error, (RuntimeError, CoverageGap)):
                reason = str(error)
            message = f"{step}: {reason[:240]}"
        finally:
            if prior is None:
                waits = metadata.get("timing", {})
            else:
                if limit is None:
                    limit = RateLimit()
                    timing.apply(limit, prior, metadata.get("timing", {}))
                limit.retry_at = max(
                    limit.retry_at, getattr(limit, "inventory_at", 0),
                    limit.next_request_at(inventory=True),
                )
                waits = timing.snapshot(limit)
                (directory / "timing.json").write_text(json.dumps(waits))
    if articles:
        try:
            format_records(articles, previous, attempt, timestamp(), records)
        except Exception as error:
            formatting_gap = isinstance(error, CoverageGap)
            if state == "success" or (gap and not formatting_gap):
                state = "failed"
                gap = formatting_gap
                reason = str(error) if isinstance(error, ValueError) else (
                    type(error).__name__
                )
                message = f"formatting: {reason[:240]}"
    if gap and records:
        state = "partial"
    print(state, message, flush=True)
    files = {"data.json": [records[key] for key in sorted(records)]}
    files["metadata.json"] = dict(
        IDENTITY, state=state,
        status="success" if state == "success" else "fail",
        last_attempt_at=attempt, last_checked_at=timestamp(),
        last_success_at=(attempt if state == "success"
                         else metadata.get("last_success_at")),
        record_count=len(records), message=message, timing=waits,
        error=None if state == "success" else message,
    )
    payload = dict(baseline=baseline, files=files)
    (directory / "update.json").write_text(json.dumps(payload))


def publish(directory):
    payload = json.loads((directory / "update.json").read_text())
    baseline = payload["baseline"]
    files = payload["files"]
    metadata = files["metadata.json"]
    try:
        revision = data_source.commit(
            SOURCE, baseline, files, date_zone=DATE_ZONE,
            partial=metadata["state"] != "success",
        )
    except Exception:
        if baseline["files"]:
            current = data_source.snapshot(SOURCE)
            if current["files"] == baseline["files"]:
                previous = data_source.read(
                    SOURCE, current, "metadata.json", {}
                )
                limit = RateLimit()
                timing.apply(
                    limit,
                    previous.get("timing", {}), metadata["timing"],
                )
                message = "Publication failed"
                if metadata["status"] == "fail":
                    message += f" after {metadata['message']}"
                failure = dict(
                    metadata, status="fail",
                    state=("blocked" if metadata["state"] == "blocked"
                           else "failed"),
                    last_success_at=previous.get("last_success_at"),
                    record_count=previous["record_count"],
                    message=message, error=message,
                    timing=timing.snapshot(limit),
                )
                data_source.commit(
                    SOURCE, current,
                    {"data.json": files["data.json"],
                     "metadata.json": failure},
                    date_zone=DATE_ZONE, partial=True,
                )
        raise
    if revision is None:
        raise SystemExit("No verified records for first partial publication")
    print(f"Published {revision}, {metadata['record_count']} records")
    if metadata["state"] != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(directory)
    else:
        raise SystemExit("Expected collect or publish")
