"""Run the P&G collection and publication steps in the ordinary Action."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import Careers, get_data
from publish import format_records, publish, SOURCE, utc_now

WORKFLOW = 442508504
ARTIFACT = "procter-gamble-timing"


def collect(directory):
    client = Careers()
    rate = client.limiter
    rate.collect_until = time.monotonic() + 6 * 3600 - (
        time.time() - float(os.environ["JOB_STARTED"])
    )
    attempt = utc_now()
    restored = False
    records = None
    state = "failed"
    try:
        backup = timing.restore(WORKFLOW, ARTIFACT)
        baseline = data_source.snapshot(SOURCE)
        metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(rate, backup, metadata.get("timing", {}))
        restored = True
        step = "HTTP access"
        policy = client.check_access()
        step = "robots"
        client.check_robots(policy)
        step = "collection"
        catalog = get_data(client)
        step = "formatting"
        previous = data_source.read(SOURCE, baseline, "data.json", [])
        records = format_records(catalog, previous)
        state = "success"
        message = f"Complete US inventory retains {len(records)} opportunities"
    except Exception as error:
        if not restored:
            raise
        if isinstance(error, Blocked):
            state = "blocked"
        reason = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError)):
            reason = str(error)
        elif isinstance(error, KeyError):
            reason = f"missing {error}"
        message = f"{step}: {reason}"
    finally:
        if restored:
            limits = timing.snapshot(rate)
            (directory / "timing.json").write_text(
                json.dumps(limits), encoding="utf-8"
            )
    print(state, message, flush=True)
    handoff = {
        "baseline": baseline, "previous": metadata, "records": records,
        "state": state, "message": message, "attempt": attempt,
        "timing": limits,
    }
    (directory / "result.json").write_text(
        json.dumps(handoff), encoding="utf-8"
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print("ready=true", file=output)


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads(
            (directory / "result.json").read_text(encoding="utf-8")
        )
        publish(**result)
        if result["state"] != "success":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
