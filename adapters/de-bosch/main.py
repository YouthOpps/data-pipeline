"""Run access, robots, collection and publication in a single Actions job."""

import json
import os
from pathlib import Path
import sys
import time

from common import data_source
from common.http_access import Blocked, Client
from common.rate_limit import RateLimit
from get_data import HUBS, SOURCE, IncompleteMarket, get_data, read_response
from publish import publish, utc_now


def collect():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "metadata.json", {})
    timer = RateLimit(previous.get("retry_at"), previous.get("rate_limit_strikes", 0))
    timer.collect_until = time.monotonic() + 50 * 60
    rows = []
    gone = []
    gaps = []
    scanned = 0
    result = {"baseline": baseline, "previous": previous, "attempt": utc_now()}
    stage = "http"
    try:
        for market, hubs in HUBS.items():
            stage = "http"
            # Finish each origin in one pass. Keep the shared starts and cooldown,
            # but a faster header on the previous host cannot authorize this one.
            if timer.quota_interval and timer.quota_until > time.time():
                timer.retry_at = max(timer.retry_at, time.time() + timer.quota_interval)
            timer.quota_interval = None
            timer.quota_until = 0
            timer.explicit_delay = False
            client = Client(hubs[0])
            client.limiter = timer
            print(f"Checking {client.host}", flush=True)
            previous_delay = timer.robots_delay
            try:
                response = read_response(client)
                stage = "robots"
                client.check_robots(response)
            except (ValueError, LookupError) as error:
                reason = f"{client.host} {stage}: {error}"
                gaps.append(reason)
                print(f"Skipping {reason}", flush=True)
                continue
            timer.robots_delay = max(previous_delay, timer.robots_delay)
            for hub in hubs:
                client.rules.check(hub)
            print(f"robots.txt permits programme hubs at {client.host}", flush=True)
            stage = "get_data"
            try:
                programmes, pages, missing_urls = get_data(client, market)
            except IncompleteMarket as error:
                print(f"Incomplete inventory: {error}", flush=True)
                gaps.append(str(error))
                continue
            rows.extend(programmes)
            gone.extend(missing_urls)
            scanned += pages
        if gaps:
            stage = "get_data"
            raise IncompleteMarket("; ".join(gaps))
        print(f"Scanned {scanned} pages, identified {len(rows)} programmes", flush=True)
        result.update(rows=rows, gone=gone, state="success")
    except Exception as error:
        result.update(state="blocked" if isinstance(error, Blocked) else "failed",
                      stage=stage, error=" ".join(str(error).split())[:250])
    gap = timer.quota_interval or (0 if timer.explicit_delay else 30)
    result["retry_at"] = max(timer.retry_at, time.time() + max(timer.robots_delay, gap))
    result["rate_limit_strikes"] = timer.strikes
    return result


def report(result):
    line = f"Bosch — {result['state']}"
    if result["state"] == "success":
        line += f", stored {result['record_count']} records"
    else:
        line += f" during {result['stage']}: {result['error']}"
    print(line)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print("    " + line, file=summary)


def main():
    handoff = Path(os.environ["RUNNER_TEMP"]) / "de-bosch.json"
    if sys.argv[1:] == ["collect"]:
        outcome = collect()
        handoff.write_text(json.dumps(outcome), encoding="utf-8")
    elif sys.argv[1:] == ["publish"]:
        try:
            outcome = json.loads(handoff.read_text(encoding="utf-8"))
            publish(outcome)
            report(outcome)
            if outcome["state"] != "success":
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit("Expected collect or publish")


if __name__ == "__main__":
    main()
