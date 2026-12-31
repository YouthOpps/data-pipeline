"""Run the four collection stages and publish only after collection."""

import argparse
import json
import os
import pathlib
import re

from common import data_source, rate_limit, timing
from common.robots import Blocked

from . import get_data as source
from . import publish

SOURCE = source.SOURCE_ID


def collect(previous, metadata):
    """Return a publishable subset and timing even when collection stops."""
    records = {}
    errors = []
    restored = False
    budget = metadata.get("timing", {})
    state = "success"
    message = "Complete global Explore inventory"
    with rate_limit.collection_window() as window:
        try:
            window.check()
            client = source.Publisher(source.WEBSITE_URL)
            backup = timing.restore(384792184, "yfe-publisher-timing")
            timing.apply(client.limiter, budget, backup)
            restored = True
            window.check()
            client.check_robots(client.check_access())
            window.check()
            source.get_data(client, previous, window, records, errors)
        except Blocked as error:
            state, message = "blocked", str(error)
        except rate_limit.CollectionStopped as error:
            state, message = "partial", str(error)
        except Exception as error:
            state = "partial" if records else "failed"
            step = "Collection" if restored else "Timing recovery"
            message = f"{step}: {type(error).__name__}"
            if restored and isinstance(error, (RuntimeError, ValueError)):
                message += f": {error}"
        finally:
            if restored:
                limit = client.limiter
                limit.retry_at = max(
                    limit.retry_at, limit.next_request_at(inventory=True))
                budget = timing.snapshot(limit)
    formatted = publish.format_records(records.values(), previous, errors)
    if errors:
        if state == "success":
            state = "partial" if formatted else "failed"
            message = ""
        message += f" {len(errors)} gaps. {errors[0]}"
    if state != "success":
        formatted = publish.protect_extensions(formatted, previous)
    message = re.sub(r"[?][^\s]+", "", message)
    message = " ".join(message.split())[:300]
    print(f"Read {len(formatted)} projects. {state}: {message}")
    return formatted, state, message, budget, restored


def stage(directory):
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    attempt = source.utc_now()
    records, state, message, budget, restored = collect(previous, metadata)
    info = {
        "source": SOURCE, "display_name": "Associazione Joint",
        "source_url": source.SOURCE_URL, "website_url": source.WEBSITE_URL,
        "language": source.LANGUAGE, "publisher_country": None,
        "publisher_type": source.PUBLISHER_TYPE,
        "attribution": source.ATTRIBUTION,
        "inventory_scope": "complete-publisher-browse-opportunities",
        "state": state, "status": "success" if state == "success" else "fail",
        "last_attempt_at": attempt, "record_count": len(records),
        "message": message, "timing": budget,
    }
    files = {"metadata.json": info, "data.json": records}
    if state == "success":
        info.update(last_checked_at=attempt, last_success_at=attempt)
    else:
        info.update(last_checked_at=metadata.get("last_checked_at"),
                    last_success_at=metadata.get("last_success_at"),
                    error=message)
    (directory / "publication.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8")

    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        print("publication_ready=true", file=out, flush=True)
        # A failed restore must leave the previous artifact available.
        if restored:
            (directory / "timing.json").write_text(json.dumps(budget))
            print("timing_ready=true", file=out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["collect", "publish"])
    args = parser.parse_args()
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if args.step == "collect":
        stage(directory)
    else:
        baseline, files = json.loads(
            (directory / "publication.json").read_text(encoding="utf-8"))
        metadata = files["metadata.json"]
        incomplete = metadata["state"] != "success"
        data_source.commit(SOURCE, baseline, files,
                           date_zone=data_source.LATEST_DAY,
                           partial=incomplete)
        if incomplete:
            raise SystemExit(1)
        print(f"Published {metadata['record_count']} records")


if __name__ == "__main__":
    main()
