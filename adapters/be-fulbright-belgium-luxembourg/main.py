"""Run the Fulbright collection and publication steps in Actions."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from .get_data import (
    AdapterError, IsolatedRefusal, Publisher, SOURCE_ID, get_data,
)
from .publish import DATE_ZONE, format_records, metadata, utc_now

ARTIFACT = "be-fulbright-belgium-luxembourg-timing"


def collect(folder):
    """Save timing before the workflow requests a publication credential."""
    # Leave room for the workflow to retain timing after a deferred request.
    deadline = time.monotonic() + 6 * 3600 - 300
    client = Publisher(deadline)
    previous = timing.restore(385542555, ARTIFACT)
    baseline = data_source.snapshot(SOURCE_ID)
    info = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    saved = info.get("timing", {})
    timing.apply(client.limiter, previous, info, saved)
    refusal = previous.get("refusal") or saved.get("refusal")
    attempt = utc_now()
    step = "HTTP access"
    state = "failed"
    result = {"baseline": baseline, "attempt": attempt}
    try:
        if refusal:
            raise Blocked("Retained publisher restriction: " + refusal)
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "collection"
        inventory = get_data(client)
        step = "formatting"
        old = data_source.read(SOURCE_ID, baseline, "data.json", [])
        result["records"] = format_records(inventory, old)
        state = "success"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
            if not isinstance(error, IsolatedRefusal):
                refusal = refusal or str(error)
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, (AdapterError, Blocked)):
            message += f" ({error})"
        result["error"] = message
        print(state, message, flush=True)
    finally:
        backup = timing.snapshot(client.limiter)
        if refusal:
            backup["refusal"] = refusal
        (folder / "timing.json").write_text(json.dumps(backup))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing=ready", file=out)
    result.update(state=state, timing=backup)
    (folder / "result.json").write_text(json.dumps(result), encoding="utf-8")


def publish(folder):
    """Commit a complete pair or preserve the previous successful records."""
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    baseline = result["baseline"]
    state = result["state"]
    success = state == "success"
    if not success and not baseline["files"]:
        sys.exit(state)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    info = metadata(result, previous)
    files = {"metadata.json": info}
    if success:
        files["data.json"] = result["records"]
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=DATE_ZONE if success else None
    )
    print(state, files["metadata.json"]["record_count"], "records", revision)
    if not success:
        sys.exit(state)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true":
        sys.exit("Use the collector and formatter directly for host checks")
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        publish(directory)
    else:
        sys.exit("Expected collect or publish")
