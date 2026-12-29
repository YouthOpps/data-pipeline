"""Refresh Study in Flanders in the ordinary source workflow."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Publisher, get_data
from .publish import DATE_ZONE, IDENTITY, SOURCE, format_records, timestamp

WORKFLOW = 378390050
ARTIFACT = "studyinflanders-timing-v1"


def collect(directory):
    """Prepare a source-only update before requesting credentials."""
    client = Publisher()
    limit = client.limiter
    prior = timing.restore(WORKFLOW, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(limit, prior, metadata.get("timing", {}))
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    if baseline["files"] and (
        not metadata.get("last_success_at") or not isinstance(previous, list)
        or metadata.get("record_count") != len(previous)
    ):
        raise ValueError("Invalid previous source pair")
    attempt = timestamp()
    step = "HTTP access"
    files = {}
    try:
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        articles = get_data(client)
        step = "formatting"
        records = format_records(articles, previous, attempt, timestamp())
        state = "success"
        message = f"Read {len(articles)} pages"
        files["data.json"] = records
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = str(error) if isinstance(error, (Blocked, RuntimeError)) \
            else type(error).__name__
        message = f"{step}: {reason[:240]}"
        records = previous
    finally:
        waits = timing.snapshot(limit)
        (directory / "timing.json").write_text(json.dumps(waits))
    print(state, message, flush=True)
    if state != "success" and not baseline["files"]:
        raise RuntimeError(message)
    files["metadata.json"] = dict(
        IDENTITY, state=state,
        status="success" if state == "success" else "fail",
        last_attempt_at=attempt, last_checked_at=timestamp(),
        last_success_at=attempt if state == "success" else metadata[
            "last_success_at"
        ],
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
        if "data.json" in files:
            revision = data_source.commit(
                SOURCE, baseline, files, date_zone=DATE_ZONE
            )
        else:
            revision = data_source.commit(SOURCE, baseline, files)
    except Exception:
        if baseline["files"] and "data.json" in files:
            current = data_source.snapshot(SOURCE)
            if current["files"] == baseline["files"]:
                previous = data_source.read(
                    SOURCE, current, "metadata.json", {}
                )
                limit = Publisher().limiter
                timing.apply(
                    limit, timing.restore(WORKFLOW, ARTIFACT),
                    previous.get("timing", {}), metadata["timing"],
                )
                failure = dict(
                    metadata, state="failed", status="fail",
                    last_success_at=previous["last_success_at"],
                    record_count=previous["record_count"],
                    message="Publication failed", error="Publication failed",
                    timing=timing.snapshot(limit),
                )
                data_source.commit(
                    SOURCE, current, {"metadata.json": failure}
                )
        raise
    metadata = files["metadata.json"]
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
