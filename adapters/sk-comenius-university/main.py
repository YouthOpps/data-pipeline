"""Run FMFI collection separately from authenticated publication."""

from datetime import datetime, timezone
from importlib import import_module
import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked

source = import_module("adapters.sk-comenius-university.get_data")
publication = import_module("adapters.sk-comenius-university.publish")
SOURCE = publication.SOURCE
BACKUP = "sk-comenius-university-publisher-timing"


def now():
    return datetime.now(timezone.utc).isoformat()


def collect(client, previous):
    records = source.get_data(client)
    result = publication.format_records(records, previous, now())
    print(f"Read {len(records)}, excluded {len(records) - len(result)}, "
          f"retained {len(result)}")
    return result


def stage(directory):
    client = source.Faculty()
    budget = client.limiter
    budget.collect_until = time.monotonic() + 6 * 3600 - 600
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(budget, metadata.get("timing", {}),
                 timing.restore(380148551, BACKUP))
    attempt = now()
    state = "success"
    message = "FMFI student and doctoral opportunities. Staff grants excluded."
    try:
        records = collect(client, previous)
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = str(error) if isinstance(error, RuntimeError) else (
            type(error).__name__
        )
        records = previous
    finally:
        waits = timing.snapshot(budget)
        (directory / "timing.json").write_text(json.dumps(waits))
    print(state, message)
    if state != "success" and not baseline["files"]:
        raise SystemExit(1)
    info = {
        "source": SOURCE, "display_name": "Comenius University",
        "name": "FMFI student and doctoral opportunities",
        "source_url": source.MAP, "website_url": source.SITE,
        "description": "Student and doctoral opportunities at FMFI. "
                       "The restricted employee grant archive is excluded.",
        "language": "sk", "publisher_country": "SK",
        "publisher_type": "university",
        "attribution": "Comenius University, Faculty of Mathematics, "
                       "Physics and Informatics (FMFI)",
        "state": state, "status": "success" if state == "success" else "fail",
        "last_attempt_at": attempt, "record_count": len(records),
        "message": message, "timing": waits,
    }
    files = {"metadata.json": info}
    if state == "success":
        info.update(last_checked_at=now(), last_success_at=attempt)
        files["data.json"] = records
    else:
        info.update(last_checked_at=metadata.get("last_checked_at"),
                    last_success_at=metadata.get("last_success_at"),
                    error=message)
    (directory / "publication.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8"
    )


if __name__ == "__main__":
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        stage(directory)
    elif sys.argv[1:] == ["publish"]:
        path = directory / "publication.json"
        baseline, files = json.loads(path.read_text(encoding="utf-8"))
        publication.publish(baseline, files)
        if files["metadata.json"]["status"] == "fail":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")
