"""Run the four collection stages and publish only after collection."""

import argparse
from importlib import import_module
import json
import os
import time
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked

source = import_module("adapters.youth-for-europe.get_data")
publish = import_module("adapters.youth-for-europe.publish")
SOURCE = source.SOURCE_ID


def collect(previous, client):
    # The shared wait guard uses the remaining Actions job window.
    if os.getenv("GITHUB_ACTIONS"):
        client.limiter.collect_until = time.monotonic() + 6 * 3600
    else:
        client.limiter.collect_until = float("inf")
    client.check_robots(client.check_access())
    records = source.get_data(client, previous)
    print(f"Read {len(records)} projects")
    return publish.format_records(records, previous)


def stage(directory):
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    client = source.Publisher(source.WEBSITE_URL)
    backup = timing.restore(384792184, "yfe-publisher-timing")
    timing.apply(client.limiter, metadata.get("timing", {}), backup)
    attempt = source.utc_now()
    state = "success"
    message = "Complete global Explore inventory"
    try:
        records = collect(previous, client)
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = type(error).__name__
        if isinstance(error, RuntimeError) or type(error) is ValueError:
            message = str(error)
        records = previous
    finally:
        budget = timing.snapshot(client.limiter)
        (directory / "timing.json").write_text(json.dumps(budget))
    print(state, message)
    if state != "success" and not baseline["files"]:
        raise SystemExit(1)
    info = {
        "source": SOURCE, "display_name": "Associazione Joint",
        "source_url": source.SOURCE_URL, "website_url": source.WEBSITE_URL,
        "language": source.LANGUAGE, "publisher_country": None,
        "publisher_type": source.PUBLISHER_TYPE, "attribution": source.ATTRIBUTION,
        "inventory_scope": "complete-publisher-browse-opportunities",
        "state": state, "status": "success" if state == "success" else "fail",
        "last_attempt_at": attempt, "record_count": len(records),
        "message": message, "timing": budget,
    }
    files = {"metadata.json": info}
    if state == "success":
        info.update(last_checked_at=attempt, last_success_at=attempt)
        files["data.json"] = records
    else:
        info.update(last_checked_at=metadata.get("last_checked_at"),
                    last_success_at=metadata.get("last_success_at"), error=message)
    (directory / "publication.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["collect", "publish"])
    args = parser.parse_args()
    directory = Path(os.environ["RUNNER_TEMP"])
    if args.step == "collect":
        stage(directory)
    else:
        baseline, files = json.loads(
            (directory / "publication.json").read_text(encoding="utf-8"))
        metadata = files["metadata.json"]
        if metadata["state"] != "success":
            print(data_source.commit(SOURCE, baseline, files))
            raise SystemExit(1)
        data_source.commit(SOURCE, baseline, files, date_zone=data_source.LATEST_DAY)
        print(f"Published {metadata['record_count']} records")


if __name__ == "__main__":
    main()
