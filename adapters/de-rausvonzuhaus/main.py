"""Collect anonymously before requesting publication credentials."""

import json
import re
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Publisher, SOURCE_ID, get_data, utc_now
from .publish import metadata, prepare_records


def collect(client):
    client.stage = "HTTP /robots.txt"
    response = client.check_access()
    client.stage = "robots /robots.txt"
    client.check_robots(response)
    client.stage = "inventory /lastminute"
    return get_data(client)


def main(directory):
    attempt = utc_now()
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    records = data_source.read(SOURCE_ID, baseline, "data.json", [])
    saved = timing.restore(378390311, "de-rausvonzuhaus-timing")
    client = Publisher(previous.get("timing", {}), saved)
    files = {}
    references = None
    try:
        page = collect(client)
        client.stage = "format /lastminute"
        records, references, pending = prepare_records(
            page, records, baseline, previous, attempt
        )
        files["data.json"] = records
        state = "success"
        message = "Validated complete vacancy inventory"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        cause = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError, ValueError)):
            detail = str(error)
            if re.fullmatch(r"[a-zA-Z0-9 .:/_-]{1,140}", detail):
                cause = detail
        message = f"{state}: {client.stage}: {cause}"
        print(message, flush=True)
        if not previous.get("last_success_at"):
            raise
    finally:
        waits = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(waits))

    files["metadata.json"] = metadata(
        previous, attempt, state, len(records), message, waits
    )
    if state == "success":
        files["metadata.json"]["pending_expiry"] = pending
    payload = dict(baseline=baseline, files=files, retention_history=references)
    prepared = directory / "prepared.json"
    prepared.write_text(
        json.dumps(payload), encoding="utf-8"
    )
    prepared.replace(directory / "publication.json")
    if state != "success":
        raise SystemExit(1)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
