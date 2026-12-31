"""Run one Cisco refresh, saving publisher timing before publication."""

import argparse
import json
import os
from pathlib import Path
import time

from adapters.cisco import get_data
from adapters.cisco import publish
from common import data_source
from common import rate_limit
from common import robots
from common import timing

SOURCE = "cisco"
ARTIFACT = "cisco-publisher-timing"


def collect(directory):
    previous = {}
    old = []
    baseline = None
    limits = {}
    progress = {}
    records = []
    periods = {}
    inventory = None
    limiter = None
    state = "failed"
    message = ""
    step = "snapshot"
    with rate_limit.collection_window() as window:
        try:
            baseline = data_source.snapshot(SOURCE)
            previous = data_source.read(SOURCE, baseline, "metadata.json", {})
            limits = previous.get("timing", {})
            step = "timing restore"
            saved = timing.restore(442431956, ARTIFACT)
            step = "client setup"
            client = get_data.Cisco(window)
            timing.apply(client.limiter, limits, saved)
            limiter = client.limiter
            step = "prior records"
            old = data_source.read(SOURCE, baseline, "data.json", [])
            step = "HTTP access"
            window.check()
            response = client.check_access()
            step = "robots"
            window.check()
            client.check_robots(response)
            step = "inventory"
            inventory = get_data.get_data(client, old, progress)
        except Exception as error:
            if isinstance(error, robots.Blocked):
                state = "blocked"
            message = f"{step}: {type(error).__name__}"
            if isinstance(error, rate_limit.CollectionStopped) or (
                    step in ("HTTP access", "robots", "inventory") and (
                        isinstance(error, RuntimeError) or
                        str(error).startswith("Unreconciled Cisco "))):
                message += f" {error}"
        finally:
            if limiter is not None:
                limits = timing.snapshot(limiter)
                limits["retry_at"] = max(
                    time.time(), limiter.next_request_at(inventory=True),
                    limiter.inventory_at + limiter.inventory_gap)
                try:
                    (directory / "timing.json").write_text(json.dumps(limits))
                    with open(os.environ["GITHUB_OUTPUT"], "a",
                              encoding="utf-8") as out:
                        print("timing_ready=true", file=out)
                except OSError as error:
                    inventory = None
                    message += f" timing handoff: {type(error).__name__}"

    complete = inventory is not None
    if not complete:
        details = {key: value[:4] for key, value in progress.items()}
        pending = {key for key, value in progress.items() if value[4]}
        inventory = details, pending, None
    try:
        publish.format_records(inventory, old, records, periods)
    except Exception as error:
        complete = False
        reason = f"format: {type(error).__name__}"
        if str(error).startswith(("Unresolved Cisco ", "Unreconciled Cisco ")):
            reason += f" {error}"
        message = f"{message}; {reason}" if message else reason
    if complete:
        state = "success"
        active = sum(row["status"] == "open" for row in records)
        message = f"Complete Cisco inventory retains {active} open vacancies"
    else:
        records = publish.verified_subset(records, old, periods)
        if records and state != "blocked":
            state = "partial"
    result = dict(state=state, message=message, checked=publish.utc_now(),
                  records=records, baseline=baseline, previous=previous,
                  timing=limits)
    (directory / "result.json").write_text(json.dumps(result), encoding="utf-8")
    print(state, message, flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["collect", "publish"])
    options = parser.parse_args()
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            os.environ.get("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline" or
            os.environ.get("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Run the ordinary Cisco workflow on main")
    directory = Path(os.environ["RUNNER_TEMP"])
    if options.step == "collect":
        collect(directory)
    else:
        result = json.loads(
            (directory / "result.json").read_text(encoding="utf-8"))
        if result["baseline"] is None:
            result["baseline"] = data_source.snapshot(SOURCE)
        publish.publish(result)


if __name__ == "__main__":
    main()
