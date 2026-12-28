"""Run NASA collection separately from the authorized publication step."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import NASAClient, WEBSITE, get_data
from publish import SOURCE, publish, stamp

BACKUP = "us-nasa-internships-timing"
WORKFLOW = 378391890


def collect(client):
    print("1. Check publisher access")
    response = client.check_access()
    print("2. Evaluate robots rules")
    client.check_robots(response)
    print("3. Read NASA internship programmes")
    return get_data(client)


def run():
    directory = Path(os.environ["RUNNER_TEMP"])
    handoff = directory / "nasa-result.json"
    backup = directory / "timing.json"
    client = NASAClient(WEBSITE)
    budget = client.limiter
    if sys.argv[1:] == ["collect"]:
        budget.collect_until = time.monotonic() + 6 * 3600 - 300
        baseline = data_source.snapshot(SOURCE)
        metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(
            budget, timing.restore(WORKFLOW, BACKUP),
            metadata.get("timing", {}),
        )
        result = {"attempt": stamp(datetime.now(timezone.utc))}
        try:
            result.update(
                topics=collect(client), state="success", message="Collected"
            )
        except Blocked as error:
            result.update(state="blocked", message=str(error))
        except RuntimeError as error:
            result.update(state="failed", message=str(error))
        except Exception as error:
            result.update(
                state="failed", message=f"Collection: {type(error).__name__}"
            )
        finally:
            backup.write_text(json.dumps(timing.snapshot(budget)))
        handoff.write_text(json.dumps(result), encoding="utf-8")
        print(result["state"], result["message"])
    elif sys.argv[1:] == ["publish"] and os.environ.get("DATA_SOURCE_TOKEN"):
        print("4. Format and publish")
        timing.apply(budget, json.loads(backup.read_text()))
        publish(json.loads(handoff.read_text(encoding="utf-8")), budget)
    else:
        raise SystemExit("Expected collect or authorized publish")


if __name__ == "__main__":
    run()
