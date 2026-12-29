"""Refresh the KAUST source pair from the ordinary production Action."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Admissions, get_data
from .publish import DATE_ZONE, IDENTITY, SOURCE, format_records, timestamp

WORKFLOW = 432499407
ARTIFACT = "sa-kaust-vsrp-timing-v1"


def collect(directory):
    """Prepare a complete update and save timing before token creation."""
    client = Admissions()
    limit = client.limiter
    prior = timing.restore(WORKFLOW, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(limit, prior, previous.get("timing", {}))
    old = data_source.read(SOURCE, baseline, "data.json", [])
    if baseline["files"] and (
        not previous.get("last_success_at") or previous.get("source") != SOURCE
        or not isinstance(old, list) or previous.get("record_count") != len(old)
    ):
        raise ValueError("Invalid KAUST source pair")
    files = {}
    attempt = timestamp()
    step = "collection"
    try:
        projects, availability = get_data(client)
        step = "formatting"
        records = format_records(projects, availability, old, timestamp())
        state = "success"
        message = (
            f"Read one grid and {len(projects)} project pages, "
            f"excluded {len(projects) - len(records)}, formatted {len(records)}"
        )
        files["data.json"] = records
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = str(error) if isinstance(error, RuntimeError) else (
            type(error).__name__
        )
        message = f"{step}: {reason[:240]}"
        records = old
    finally:
        waits = timing.snapshot(limit)
        (directory / "timing.json").write_text(json.dumps(waits))
    print(state, message, flush=True)
    if state != "success" and not baseline["files"]:
        raise RuntimeError(message)
    files["metadata.json"] = dict(
        IDENTITY, state=state,
        status="success" if state == "success" else "fail",
        last_attempt_at=attempt,
        last_checked_at=timestamp(),
        last_success_at=attempt if state == "success" else previous[
            "last_success_at"
        ],
        record_count=len(records), message=message, timing=waits,
        failure_stage=None if state == "success" else step,
        error=None if state == "success" else message,
    )
    payload = dict(baseline=baseline, files=files)
    (directory / "update.json").write_text(json.dumps(payload))


def publish(directory):
    """Keep the previous records if the source update fails."""
    payload = json.loads((directory / "update.json").read_text())
    baseline = payload["baseline"]
    files = payload["files"]
    metadata = files["metadata.json"]
    try:
        revision = data_source.commit(
            SOURCE, baseline, files,
            date_zone=DATE_ZONE if metadata["state"] == "success" else None,
        )
    except Exception:
        if baseline["files"] and "data.json" in files:
            current = data_source.snapshot(SOURCE)
            if current["files"] == baseline["files"]:
                previous = data_source.read(
                    SOURCE, current, "metadata.json", {}
                )
                limit = Admissions().limiter
                timing.apply(
                    limit, timing.restore(WORKFLOW, ARTIFACT),
                    previous.get("timing", {}), metadata["timing"],
                )
                failure = dict(
                    metadata, state="failed", status="fail",
                    last_success_at=previous["last_success_at"],
                    record_count=previous["record_count"],
                    failure_stage="publication", message="Publication failed",
                    error="Publication failed", timing=timing.snapshot(limit),
                )
                data_source.commit(SOURCE, current, {"metadata.json": failure})
        raise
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
