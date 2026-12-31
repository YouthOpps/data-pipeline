"""Run the ordinary main-branch CampusBourses refresh."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.rate_limit import CollectionStopped, collection_window
from common.robots import Blocked
from get_data import Budget, CoverageGap, get_data
from publish import SOURCE, format_records, now, publish

ARTIFACT = "fr-campus-france-timing"


def collect():
    attempt = now()
    reads = []
    incomplete = False
    report = dict(attempt=attempt, state="failed", checked=None, error=None)
    baseline = data_source.snapshot(SOURCE)
    report["baseline"] = baseline["files"]
    with collection_window() as window:
        budget = Budget()
        restored = False
        try:
            previous = data_source.read(SOURCE, baseline, "metadata.json", {})
            timing.apply(budget, previous.get("timing", {}))
            timing.apply(budget, timing.restore(378390756, ARTIFACT))
            restored = True
            window.check()
            get_data(budget, reads)
            window.check()
        except Exception as error:
            incomplete = isinstance(error, (CoverageGap, CollectionStopped))
            if isinstance(error, Blocked):
                report["state"] = "blocked"
            report["error"] = f"collection: {type(error).__name__}: {error}"[:240]
        finally:
            budget.retry_at = budget.next_request_at(inventory=True)
            report["timing"] = timing.snapshot(budget)
            # A failed restore may hide a stronger wait in the last artifact.
            if restored:
                Path("timing.json").write_text(
                    json.dumps(report["timing"]), encoding="utf-8"
                )

    records = []
    try:
        old = data_source.read(SOURCE, baseline, "data.json", [])
        checked = now()
        format_records(reads, old, checked, records)
        if not report["error"]:
            report.update(state="success", checked=checked)
    except CoverageGap as error:
        if not report["error"]:
            incomplete = True
            report["error"] = f"formatting: {error}"[:240]
    except Exception as error:
        incomplete = False
        if report["state"] != "blocked":
            report["error"] = f"formatting: {type(error).__name__}: {error}"[:240]
    if incomplete and records:
        report["state"] = "partial"
    print(report["state"], report["error"] or "Complete inventory",
          len(records), "programmes")
    Path("data.json").write_text(
        json.dumps(records, ensure_ascii=False), encoding="utf-8"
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
