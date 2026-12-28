"""Refresh the StipendiumPlus source pair on the ordinary Action."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from get_data import get_data, start
from publish import SOURCE, format_records

BACKUP = "stipendiumplus-timing"


def main():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise SystemExit("Use get_data and format_records for host checks")
    saved = timing.restore(378390314, BACKUP)
    baseline = data_source.snapshot(SOURCE)
    meta = data_source.read(SOURCE, baseline, "metadata.json", {})
    old = data_source.read(SOURCE, baseline, "data.json", [])
    client = start(saved, meta)
    attempt = datetime.now(timezone.utc).isoformat()
    files = {"metadata.json": meta}
    try:
        records = format_records(get_data(client), old)
        files["data.json"] = records
        meta.update(
            status="success", state="success", error=None,
            last_success_at=attempt, record_count=len(records),
            message=f"Collected {len(records)} current programmes",
        )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        meta.update(status="fail", state=state, error=type(error).__name__,
                    message=f"Collection {state}: {type(error).__name__}")
    finally:
        waits = timing.snapshot(client.limiter)
        Path(os.environ["RUNNER_TEMP"], "timing.json").write_text(
            json.dumps(waits), encoding="utf-8"
        )
    meta.update(waits, last_attempt_at=attempt,
                last_checked_at=datetime.now(timezone.utc).isoformat())
    print(meta["message"], waits)
    if meta.get("last_success_at"):
        path = Path(os.environ["RUNNER_TEMP"], "source.json")
        path.write_text(json.dumps([baseline, files]), encoding="utf-8")
    if meta["status"] != "success":
        raise SystemExit(1)


def publish():
    path = Path(os.environ["RUNNER_TEMP"], "source.json")
    baseline, files = json.loads(path.read_text(encoding="utf-8"))
    print(data_source.commit(SOURCE, baseline, files))


if __name__ == "__main__":
    main()
