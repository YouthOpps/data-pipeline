"""Refresh the StipendiumPlus source pair on the ordinary Action."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re

from common import data_source, timing
from common.robots import Blocked
from get_data import get_data, start
from publish import DATE_ZONE, SOURCE, format_records

BACKUP = "stipendiumplus-timing"


def failure_message(client, error):
    """Report only trusted labels and HTTP codes, never response text."""
    reason = type(error).__name__
    status = re.match(r"HTTP (\d{3})\b", str(error))
    if status:
        reason = "HTTP " + status.group(1)
    elif isinstance(error, Blocked):
        reason = ("robots disallow" if str(error).startswith("robots.txt")
                  else "publisher challenge")
    elif client.stage == "formatting":
        reason = "unreadable programme details"
    elif client.stage == "inventory reconciliation":
        reason = "missing or duplicate pages"
    elif isinstance(error, json.JSONDecodeError):
        reason = "invalid JSON"
    elif isinstance(error, (KeyError, ValueError)):
        reason = "invalid response or pagination"
    elif str(error).startswith("Publisher requests deferred"):
        reason = "publisher wait exceeds remaining job time"
    return f"{client.stage} {client.route}: {reason}"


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
        pages = get_data(client)
        client.stage = "formatting"
        records = format_records(pages, old)
        files["data.json"] = records
        meta.update(
            status="success", state="success", error=None,
            last_success_at=attempt, record_count=len(records),
            last_checked_at=datetime.now(timezone.utc).isoformat(),
            message=f"Collected {len(records)} programme records",
        )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        reason = failure_message(client, error)
        meta.update(status="fail", state=state, error=reason,
                    message=f"Collection {state}: {reason}")
    finally:
        waits = timing.snapshot(client.limiter)
        Path(os.environ["RUNNER_TEMP"], "timing.json").write_text(
            json.dumps(waits), encoding="utf-8"
        )
    meta.update(waits, last_attempt_at=attempt)
    print(meta["message"], waits)
    if meta.get("last_success_at"):
        path = Path(os.environ["RUNNER_TEMP"], "source.json")
        path.write_text(json.dumps([baseline, files]), encoding="utf-8")
    if meta["status"] != "success":
        raise SystemExit(1)


def publish():
    path = Path(os.environ["RUNNER_TEMP"], "source.json")
    baseline, files = json.loads(path.read_text(encoding="utf-8"))
    if "data.json" in files:
        revision = data_source.commit(
            SOURCE, baseline, files, date_zone=DATE_ZONE)
        count = files["metadata.json"]["record_count"]
        print(f"Published {count} records at {revision}")
    else:
        print(data_source.commit(SOURCE, baseline, files))


if __name__ == "__main__":
    main()
