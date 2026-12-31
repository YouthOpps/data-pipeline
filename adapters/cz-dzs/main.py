"""Collect DZS offers and stage publication under the ordinary Action."""

import argparse
import importlib
import json
import os
import pathlib
import zoneinfo

from common import data_source, rate_limit, robots, timing

source = importlib.import_module("adapters.cz-dzs.get_data")
publish = importlib.import_module("adapters.cz-dzs.publish")
SOURCE = source.SOURCE_ID


def collect(directory, baseline, metadata, records, gaps):
    """Restore both publishers' waits before any request."""
    waits = metadata.get("timing", {})
    ready = False
    blocked = False
    with rate_limit.collection_window() as window:
        try:
            window.check()
            client = source.Publisher(source.WEBSITE_URL)
            limiter = client.limiter
            window.check(30)
            family = data_source.read(
                "cz-study-in-czechia",
                {**baseline, "files": {"metadata.json": True}},
                "metadata.json", {}
            )
            window.check(30)
            backup = timing.restore(378390058, "cz-dzs-publisher-timing")
            window.check(30)
            sibling = timing.restore(
                378390060, "cz-study-in-czechia-publisher-timing"
            )
            timing.apply(
                limiter, waits, family.get("timing", {}), backup, sibling
            )
            ready = True
            window.check()
            client.check_robots(client.check_access())
            source.get_data(client, window, records, gaps)
        except Exception as error:
            blocked = isinstance(error, robots.Blocked)
            reason = (str(error) if isinstance(error, RuntimeError)
                      else type(error).__name__)
            if not ready:
                reason = "Timing recovery: " + reason
            gaps.insert(0, reason)
        finally:
            if ready:
                limiter.retry_at = max(
                    limiter.retry_at, limiter.next_request_at(inventory=True)
                )
                waits = timing.snapshot(limiter)
    if ready:
        try:
            (directory / "timing.json").write_text(json.dumps(waits))
        except OSError as error:
            gaps.append(f"Timing handoff: {type(error).__name__}")
    return waits, blocked


def stage(directory):
    attempt = source.utc_now()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    collected = {}
    gaps = []
    waits, blocked = collect(directory, baseline, metadata, collected, gaps)
    records = publish.format_records(
        collected, previous, attempt, source.utc_now(), gaps
    )
    print(f"Read {len(collected)}, excluded {len(collected) - len(records)}, "
          f"submitted {len(records)}")
    state = "success"
    message = "Complete ESC and NET inventory"
    if gaps:
        state = "partial" if records else "failed"
        if blocked:
            state = "blocked"
        message = f"{len(gaps)} gaps. {gaps[0]}"
    print(state, message)
    info = {
        "source": SOURCE, "display_name": "DZS",
        "name": "DZS — European Solidarity Corps",
        "source_url": source.SOURCE_URL, "website_url": source.WEBSITE_URL,
        "language": source.LANGUAGE,
        "publisher_country": source.PUBLISHER_COUNTRY,
        "publisher_type": source.PUBLISHER_TYPE,
        "attribution": source.ATTRIBUTION,
        "state": state, "status": "success" if state == "success" else "fail",
        "last_attempt_at": attempt, "record_count": len(records),
        "message": message, "timing": waits,
    }
    files = {"metadata.json": info, "data.json": records}
    if state == "success":
        info.update(last_checked_at=source.utc_now(), last_success_at=attempt)
    else:
        info.update(last_checked_at=metadata.get("last_checked_at"),
                    last_success_at=metadata.get("last_success_at"),
                    error=message)
    (directory / "publication.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["collect", "publish"])
    args = parser.parse_args()
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if args.step == "collect":
        stage(directory)
    else:
        baseline, files = json.loads(
            (directory / "publication.json").read_text(encoding="utf-8")
        )
        partial = files["metadata.json"]["state"] != "success"
        print(data_source.commit(
            SOURCE, baseline, files,
            date_zone=zoneinfo.ZoneInfo("Europe/Prague"),
            partial=partial
        ))
        if partial:
            raise SystemExit(1)
        print(f"Published {files['metadata.json']['record_count']} records")


if __name__ == "__main__":
    main()
