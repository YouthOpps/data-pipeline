"""Run one Cloudflare refresh in the ordinary main workflow."""

import datetime
import json
import os
import pathlib
import re
import sys

from adapters.cloudflare import get_data, publish
from common import data_source, rate_limit, robots, timing

ARTIFACT = "cloudflare-operating-timing"
WORKFLOW = 442518393


def _refresh(result, window):
    """Keep the pinned baseline and verified jobs across interruptions."""
    records = {}
    gaps = []
    rate = None
    step = "read previous snapshot"
    try:
        baseline = data_source.snapshot(publish.SOURCE)
        result["baseline"] = baseline
        metadata = data_source.read(
            publish.SOURCE, baseline, "metadata.json", {})
        result["metadata"] = metadata
        previous = data_source.read(
            publish.SOURCE, baseline, "data.json", [])
        step = "restore publisher timing"
        window.check()
        backup = timing.restore(WORKFLOW, ARTIFACT)
        window.check()
        board = get_data.Board()
        timing.apply(board.limiter, backup, metadata.get("pacing", {}))
        rate = board.limiter
        step = "HTTP access /robots.txt"
        window.check()
        policy = board.check_access()
        step = "robots /robots.txt"
        board.check_robots(policy)
        step = f"board collection {get_data.BOARD}"
        pages = get_data.get_data(board, window, gaps)
        publish.format_records(pages, previous, records, gaps, window)
        if gaps:
            raise get_data.BoardError(f"{gaps[0]} ({len(gaps)} gaps)")
        rate.strikes = 0
        result.update(state="success", message="Complete Cloudflare board")
    except robots.Blocked as error:
        result.update(state="blocked", message=f"{step}: {error}")
    except Exception as error:
        if isinstance(error, (get_data.BoardError,
                              rate_limit.CollectionStopped)):
            reason = str(error)
        else:
            status = re.match(r"HTTP \d{3}\b", str(error))
            reason = status.group() if status else type(error).__name__
        stopped = isinstance(error, rate_limit.CollectionStopped)
        state = "partial" if records or stopped else "failed"
        result.update(state=state, message=f"{step}: {reason}")
    finally:
        result.update(step=step, remaining=window.remaining(),
                      records=list(records.values()))
        if rate is not None:
            rate.retry_at = max(rate.retry_at, rate.inventory_at,
                                rate.next_request_at(inventory=True))
            result["pacing"] = timing.snapshot(rate)


def collect(directory):
    """Prepare a local handoff and preserve timing before token creation."""
    result = {
        "attempt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    with rate_limit.collection_window() as window:
        _refresh(result, window)
    outputs = pathlib.Path(os.environ["GITHUB_OUTPUT"])
    if "pacing" in result:
        (directory / "timing.json").write_text(
            json.dumps(result["pacing"]), encoding="utf-8")
        with outputs.open("a", encoding="utf-8") as output:
            print("timing_ready=true", file=output)
    print(result["state"], result["message"], result.get("pacing"))
    if "baseline" not in result:
        raise RuntimeError(result["message"])
    path = directory / "cloudflare-result.json"
    path.write_text(json.dumps(result), encoding="utf-8")
    with outputs.open("a", encoding="utf-8") as output:
        print("ready=true", file=output)


def main():
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        path = directory / "cloudflare-result.json"
        result = json.loads(path.read_text(encoding="utf-8"))
        publish.publish(result)
        if result["state"] != "success":
            raise SystemExit(result["message"])
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
