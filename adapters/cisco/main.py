"""Run one Cisco refresh, saving publisher timing before publication."""

import argparse
import json
import os
from pathlib import Path
import time

from adapters.cisco.get_data import Cisco, get_data
from adapters.cisco.publish import format_records, publish, utc_now
from common import data_source, timing
from common.robots import Blocked

SOURCE = "cisco"
ARTIFACT = "cisco-publisher-timing"


def collect(directory):
    client = Cisco()
    timing.apply(client.limiter, timing.restore(442431956, ARTIFACT))
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(client.limiter, previous.get("timing", {}))
    step = "HTTP access"
    state = "failed"
    message = ""
    records = None
    try:
        old = data_source.read(SOURCE, baseline, "data.json", [])
        response = client.check_access()
        step = "robots"
        client.check_robots(response)
        step = "inventory"
        details = get_data(client, old)
        step = "format"
        records = format_records(details, old)
        state = "success"
        active = sum(row["status"] == "open" for row in records)
        message = f"Complete Cisco inventory retains {active} open vacancies"
    except Exception as error:
        if isinstance(error, Blocked):
            state = "blocked"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, (Blocked, RuntimeError)):
            message += f" {error}"
        elif isinstance(error, ValueError) and str(error).startswith((
                "Unreconciled Cisco ", "Unresolved Cisco ",
                "Incomplete Cisco ",
                "Unexpected Cisco search ", "Invalid Cisco search ",
                "Missing Cisco search ")):
            message += f" {error}"
        print(message, flush=True)
    finally:
        limits = timing.snapshot(client.limiter)
        limits["retry_at"] = max(limits["retry_at"], time.time())
        (directory / "timing.json").write_text(json.dumps(limits))
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            print("timing_ready=true", file=out)
    result = dict(state=state, message=message, checked=utc_now(),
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
        publish(result)


if __name__ == "__main__":
    main()
