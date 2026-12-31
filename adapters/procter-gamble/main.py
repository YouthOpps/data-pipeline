"""Run the P&G collection and publication steps in the ordinary Action."""

import json
import os
import pathlib
import sys

from common import data_source, rate_limit, robots, timing
import get_data
import publish

WORKFLOW = 442508504
ARTIFACT = "procter-gamble-timing"


def collect(directory):
    attempt = publish.utc_now()
    baseline = None
    metadata = {}
    limits = None
    previous = {}
    records = {}
    restored = False
    step = "snapshot"
    with rate_limit.collection_window() as window:
        try:
            baseline = data_source.snapshot(publish.SOURCE)
            metadata = data_source.read(
                publish.SOURCE, baseline, "metadata.json", {}
            )
            limits = metadata.get("timing", {})
            step = "timing restore"
            backup = timing.restore(WORKFLOW, ARTIFACT)
            window.check()
            client = get_data.Careers()
            rate = client.limiter
            timing.apply(rate, backup, limits)
            restored = True
            step = "previous records"
            rows = data_source.read(
                publish.SOURCE, baseline, "data.json", []
            )
            previous = {row["id"]: row for row in rows}
            step = "HTTP access"
            window.check()
            policy = client.check_access()
            step = "robots"
            window.check()
            client.check_robots(policy)
            step = "collection"

            def formatter(key, url, page):
                return publish.format_detail(key, url, page, previous)

            get_data.get_data(client, window, records, formatter)
            state = "success"
            message = f"Complete US inventory retains {len(records)} offers"
        except Exception as error:
            if isinstance(error, robots.Blocked):
                state = "blocked"
            elif records or isinstance(error, rate_limit.CollectionStopped):
                state = "partial"
            else:
                state = "failed"
            reason = type(error).__name__
            if isinstance(error, robots.Blocked) or (
                    step in {"collection", "HTTP access", "robots"}
                    and isinstance(error, RuntimeError)):
                reason = str(error)
            message = f"{step}: {reason}"
    if restored:
        rate.retry_at = max(
            rate.retry_at, rate.next_request_at(inventory=True)
        )
        limits = timing.snapshot(rate)
        (directory / "timing.json").write_text(
            json.dumps(limits), encoding="utf-8"
        )
    if state != "success":
        for key, row in list(records.items()):
            if not publish.safe_partial(row, previous):
                print(key, "Preserving prior period", flush=True)
                del records[key]
    print(state, message, len(records), "verified", flush=True)
    handoff = {
        "baseline": baseline, "previous": metadata,
        "records": [records[key] for key in sorted(records)],
        "state": state, "message": message, "attempt": attempt,
        "timing": limits,
    }
    (directory / "result.json").write_text(
        json.dumps(handoff), encoding="utf-8"
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        if restored:
            print("timing=true", file=output)


def main():
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        collect(directory)
    elif sys.argv[1:] == ["publish"]:
        result = json.loads(
            (directory / "result.json").read_text(encoding="utf-8")
        )
        publish.publish(**result)
        if result["state"] != "success":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")


if __name__ == "__main__":
    main()
