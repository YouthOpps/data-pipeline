"""Run the ordinary main-branch CampusBourses refresh."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import Budget, get_data
from publish import SOURCE, format_records, now, publish

ARTIFACT = "fr-campus-france-timing"


def collect():
    attempt = now()
    budget = Budget()
    # Leave room for the last request and timing upload on hosted runners.
    budget.collect_until = time.monotonic() + 6 * 3600 - 120
    restored = timing.restore(378390756, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(budget, restored, previous.get("timing", {}))
    report = dict(attempt=attempt, state="failed", checked=None, error=None)
    report["baseline"] = baseline["files"]
    step = "collection"
    try:
        first, second, deadlines = get_data(budget)
        step = "formatting"
        old = data_source.read(SOURCE, baseline, "data.json", [])
        checked = now()
        records = format_records(first, second, old, checked, deadlines)
        Path("data.json").write_text(
            json.dumps(records, ensure_ascii=False), encoding="utf-8"
        )
        report.update(state="success", checked=checked)
        print(f"Formatted {len(records)} programmes")
    except Exception as error:
        if isinstance(error, Blocked):
            report["state"] = "blocked"
        message = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError)):
            message = str(error)[:180]
        report["error"] = f"{step}: {message}"
        print(report["error"])
    finally:
        report["timing"] = timing.snapshot(budget)
        Path("timing.json").write_text(
            json.dumps(report["timing"]), encoding="utf-8"
        )
    Path("report.json").write_text(json.dumps(report), encoding="utf-8")


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise SystemExit("Requires the ordinary production Action")
    if sys.argv[1:] == ["collect"]:
        collect()
    elif sys.argv[1:] == ["publish"]:
        report = json.loads(Path("report.json").read_text(encoding="utf-8"))
        publish(report)
        if report["state"] != "success":
            raise SystemExit(report["state"])
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
