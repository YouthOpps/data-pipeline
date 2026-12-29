"""Refresh CERN summer studentships through the ordinary source workflow."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Careers, HOST_ZONE, get_data
from .publish import SOURCE, format_records, metadata

BACKUP = "cern-summer-studentships-timing-v1"


def collect(folder):
    saved = timing.restore(423703603, BACKUP)
    client = Careers(saved)
    stage = "snapshot"
    attempt = datetime.now(timezone.utc).isoformat()
    try:
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(client.limiter, previous.get("timing", {}))
        old = data_source.read(SOURCE, baseline, "data.json", [])
        stage = "HTTP access"
        policy = client.check_access()
        stage = "robots"
        client.check_robots(policy)
        stage = "collection"
        details = get_data(client)
        stage = "formatting"
        checked = datetime.now(timezone.utc)
        records = format_records(details, old, checked)
        state, message = "success", "Checked CERN summer studentships"
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = f"{stage}: {type(error).__name__}"
        if stage != "snapshot" and isinstance(error, (Blocked, RuntimeError)):
            message += f" {error}"
        print(state, message)
        if stage == "snapshot" or not previous.get("last_success_at"):
            raise
        records = None
    finally:
        waits = timing.snapshot(client.limiter)
        folder.joinpath("timing.json").write_text(json.dumps(waits))
    info = metadata(previous, records, attempt, state, message, waits)
    handoff = {"baseline": baseline, "metadata.json": info}
    if records is not None:
        handoff["data.json"] = records
    folder.joinpath("result.json").write_text(
        json.dumps(handoff, ensure_ascii=False), encoding="utf-8")


def publish(folder):
    result = json.loads(folder.joinpath("result.json").read_text("utf-8"))
    baseline = result.pop("baseline")
    revision = data_source.commit(SOURCE, baseline, result, date_zone=HOST_ZONE)
    if result["metadata.json"]["state"] != "success":
        raise SystemExit(1)
    print("Published", revision, "Records", result["metadata.json"]["record_count"])


if __name__ == "__main__":
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise SystemExit("Use the ordinary main workflow")
    directory = Path(os.environ["RUNNER_TEMP"]) / SOURCE
    directory.mkdir(exist_ok=True)
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(directory)
    else:
        raise SystemExit("Expected collect or publish")
