"""Run the ABB refresh and preserve timing before creating a write token."""

import json
import os
from pathlib import Path
import sys

from adapters.abb import get_data, publish
from common import data_source, timing
from common.robots import Blocked

SOURCE = "abb"
WORKFLOW = 442524449
ARTIFACT = "abb-careers-timing"


def collect(temporary):
    client = get_data.Careers()
    backup = timing.restore(WORKFLOW, ARTIFACT)
    timing.apply(client.limiter, backup)
    result = {"state": "failed", "message": "Snapshot unavailable"}
    try:
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(client.limiter, previous.get("timing", {}))
        old = data_source.read(SOURCE, baseline, "data.json", [])
        result.update(baseline=baseline, previous=previous)
        result["message"] = "ABB collection failed"
        postings = get_data.get_data(client, old)
        records = publish.format_records(postings, old)
        result.update(state="success", records=records,
                      message=f"Collected {len(records)} US Discovery calls")
    except Blocked as error:
        result.update(state="blocked", message=str(error))
        raise
    except Exception as error:
        result["message"] += f" ({type(error).__name__})"
        raise
    finally:
        result["timing"] = timing.snapshot(client.limiter)
        Path(os.environ["ABB_TIMING"]).write_text(
            json.dumps(result["timing"]), encoding="utf-8")
        temporary.write_text(json.dumps(result), encoding="utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
            print("ready=true", file=file)


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Use the ABB workflow on main")
    temporary = Path(os.environ["RUNNER_TEMP"]) / "abb-result.json"
    if sys.argv[1:] == ["collect"] and "DATA_SOURCE_TOKEN" not in os.environ:
        collect(temporary)
    elif sys.argv[1:] == ["publish"]:
        publish.publish(json.loads(temporary.read_text(encoding="utf-8")))
    else:
        raise ValueError("Invalid ABB workflow step")


if __name__ == "__main__":
    main()
