"""Collect anonymously before requesting publication credentials."""

import json
import re
from pathlib import Path
import sys

from common import data_source, rate_limit, timing
from common.robots import Blocked
from .get_data import CoverageGap, Publisher, SOURCE_ID, get_data, utc_now
from .publish import format_card, metadata


def collect(client, window, records, prior, attempt):
    client.stage = "HTTP /robots.txt"
    response = client.check_access()
    client.stage = "robots /robots.txt"
    client.check_robots(response)
    client.stage = "inventory /lastminute"
    get_data(
        client, window, records, lambda card: format_card(card, prior, attempt)
    )


def main(directory):
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    prior = {
        row["id"]: row
        for row in data_source.read(SOURCE_ID, baseline, "data.json", [])
    }
    records = {}
    waits = previous.get("timing", {})
    stage = "restore timing"
    try:
        saved = timing.restore(378390311, "de-rausvonzuhaus-timing")
        with rate_limit.collection_window() as window:
            client = Publisher(waits, saved)
            try:
                window.check()
                collect(client, window, records, prior, attempt)
            finally:
                stage = client.stage
                limiter = client.limiter
                limiter.retry_at = limiter.next_request_at(inventory=True)
                waits = timing.snapshot(limiter)
                (directory / "timing.json").write_text(json.dumps(waits))
        state = "success"
        message = "Validated complete vacancy inventory"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        elif records and isinstance(error, (CoverageGap, rate_limit.CollectionStopped)):
            state = "partial"
        else:
            state = "failed"
        cause = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError, ValueError)):
            detail = str(error)
            if re.fullmatch(r"[a-zA-Z0-9 .:/_-]{1,140}", detail):
                cause = detail
        message = f"{state}: {stage}: {cause}"
        print(message, flush=True)
    rows = sorted(records.values(), key=lambda row: row["id"])
    files = {
        "data.json": rows,
        "metadata.json": metadata(
            previous, attempt, state, len(rows), message, waits
        ),
    }
    # Use legacy references only for timestamps on verified returning cards.
    returning = {row["id"] for row in rows if row["status"] != "expired"}
    returning.difference_update(prior)
    provenance = {}
    for revision, ids in previous.get("pending_expiry", {}).items():
        matches = sorted(returning.intersection(ids))
        if matches:
            provenance[revision] = matches
    payload = dict(baseline=baseline, files=files, provenance=provenance)
    prepared = directory / "prepared.json"
    prepared.write_text(
        json.dumps(payload), encoding="utf-8"
    )
    prepared.replace(directory / "publication.json")
    if state != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
