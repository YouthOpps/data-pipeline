"""Run one Cloudflare refresh in the ordinary main workflow."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time

from adapters.cloudflare.get_data import BOARD, Board, BoardError, get_data
from adapters.cloudflare.publish import SOURCE, format_records, publish
from common import data_source, timing
from common.robots import Blocked

ARTIFACT = "cloudflare-operating-timing"
WORKFLOW = 442518393


def collect(directory):
    """Prepare a local handoff and preserve timing before token creation."""
    board = Board()
    rate = board.limiter
    backup = timing.restore(WORKFLOW, ARTIFACT)
    timing.apply(rate, backup)
    rate.collect_until = time.monotonic() + 350 * 60
    result = {
        "attempt": datetime.now(timezone.utc).isoformat(),
        "state": "failed",
    }
    step = "read previous snapshot"
    try:
        baseline = data_source.snapshot(SOURCE)
        metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing.apply(rate, metadata.get("pacing", {}))
        previous = data_source.read(SOURCE, baseline, "data.json", [])
        result.update(baseline=baseline, metadata=metadata)
        step = "HTTP access /robots.txt"
        policy = board.check_access()
        step = "robots /robots.txt"
        board.check_robots(policy)
        step = f"board collection {BOARD}"
        pages = get_data(board)
        step = f"reconciliation {BOARD}"
        records = format_records(pages, previous, datetime.now(timezone.utc))
        rate.strikes = 0
        result.update(state="success", records=records,
                      message=f"Complete board; {len(records)} US vacancies")
    except Blocked as error:
        result.update(state="blocked", message=f"{step}: {error}")
    except BoardError as error:
        result["message"] = f"{step}: {error}"
    except RuntimeError as error:
        status = re.match(r"HTTP \d{3}\b", str(error))
        reason = status.group() if status else "request failed"
        result["message"] = f"{step}: {reason}"
    except Exception as error:
        result["message"] = f"{step}: {type(error).__name__}"
    finally:
        result["pacing"] = timing.snapshot(rate)
        (directory / "timing.json").write_text(
            json.dumps(result["pacing"]), encoding="utf-8")
        outputs = Path(os.environ["GITHUB_OUTPUT"])
        with outputs.open("a", encoding="utf-8") as output:
            print("timing_ready=true", file=output)
    print(result["state"], result["message"], result["pacing"])
    if "baseline" not in result:
        raise RuntimeError(result["message"])
    path = directory / "cloudflare-result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    with outputs.open("a", encoding="utf-8") as output:
        print("ready=true", file=output)


def main():
    directory = Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        path = directory / "cloudflare-result.json"
        result = json.loads(path.read_text(encoding="utf-8"))
        publish(result)
        if result["state"] != "success":
            raise SystemExit(result["message"])
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
