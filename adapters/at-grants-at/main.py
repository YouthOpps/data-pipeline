"""Run the grants.at refresh from the repository root."""

import json
import os
import pathlib
import sys

from common import data_source
from common import rate_limit
from common import robots
from common import timing
import get_data
import publish

BACKUP = "at-grants-at-timing"


def collect(folder):
    attempt = publish.timestamp()
    baseline = data_source.snapshot(publish.SOURCE)
    previous = data_source.read(publish.SOURCE, baseline, "metadata.json", {})
    old = data_source.read(publish.SOURCE, baseline, "data.json", [])
    inventory = publish.Inventory(old)
    client = None
    waits = None
    step = "timing restore"
    with rate_limit.collection_window() as window:
        try:
            window.check()
            backup = timing.restore(385560984, BACKUP)
            window.check()
            client = get_data.Publisher(
                window, backup, previous.get("timing", {})
            )
            step = "publisher access and collection"
            get_data.get_data(client, inventory)
            window.check()
            state = "success"
            message = (f"Reconciled {len(inventory.categories)} categories and "
                       f"{len(inventory.records)} programmes")
        except Exception as error:
            state = "partial" if inventory.records else "failed"
            if isinstance(error, robots.Blocked):
                state = "blocked"
            message = f"{step}: {type(error).__name__}"
            if step != "timing restore" and isinstance(
                    error, (robots.Blocked, RuntimeError, ValueError)):
                message += f" ({error})"
            gaps = "; ".join(inventory.failures)
            if gaps:
                message += "; " + gaps
    if client is not None:
        limit = client.limiter
        limit.retry_at = max(
            limit.retry_at, limit.next_request_at(inventory=True)
        )
        waits = timing.snapshot(limit)
    print(state, message, flush=True)
    result = dict(baseline=baseline, previous=previous, attempt=attempt,
                  state=state, message=message, timing=waits,
                  existing=list(inventory.prior),
                  records=list(inventory.records.values()))
    (folder / "refresh.json").write_text(json.dumps(result), encoding="utf-8")
    if waits is not None:
        (folder / "timing.json").write_text(json.dumps(waits), encoding="utf-8")


if __name__ == "__main__":
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads((directory / "refresh.json").read_text("utf-8"))
        publish.publish(result)
    else:
        raise SystemExit("Expected collect or publish")
