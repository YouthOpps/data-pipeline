"""Collect DZS offers and stage publication under the ordinary Action."""

import argparse
from importlib import import_module
import json
import os
from pathlib import Path
import time
from zoneinfo import ZoneInfo

from common import data_source, timing
from common.robots import Blocked

source = import_module("adapters.cz-dzs.get_data")
publish = import_module("adapters.cz-dzs.publish")
SOURCE = source.SOURCE_ID


def collect(previous, client):
    attempt = source.utc_now()
    client.check_robots(client.check_access())
    records = source.get_data(client)
    result = publish.format_records(
        records, previous, attempt, source.utc_now()
    )
    print(f"Read {len(records)}, excluded {len(records) - len(result)}, "
          f"submitted {len(result)}")
    return result


def stage(directory):
    started = time.monotonic()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    sibling = "cz-study-in-czechia"
    family = data_source.read(
        sibling, {**baseline, "files": {"metadata.json": True}},
        "metadata.json", {}
    )
    client = source.Publisher(source.WEBSITE_URL)
    budget = client.limiter
    # Reserve time for the timing upload, token and atomic publication.
    budget.collect_until = started + 6 * 3600 - 10 * 60
    backup = timing.restore(378390058, "cz-dzs-publisher-timing")
    family_backup = timing.restore(
        378390060, "cz-study-in-czechia-publisher-timing"
    )
    timing.apply(
        budget, metadata.get("timing", {}), family.get("timing", {}),
        backup, family_backup
    )
    attempt = source.utc_now()
    state = "success"
    message = "Complete ESC and NET inventory"
    try:
        records = collect(previous, client)
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        message = str(error) if isinstance(error, RuntimeError) else (
            type(error).__name__
        )
        records = previous
    finally:
        waits = timing.snapshot(budget)
        (directory / "timing.json").write_text(json.dumps(waits))
    print(state, message)
    if state != "success" and not baseline["files"]:
        raise SystemExit(1)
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
    files = {"metadata.json": info}
    if state == "success":
        info.update(last_checked_at=source.utc_now(), last_success_at=attempt)
        files["data.json"] = records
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
    directory = Path(os.environ["RUNNER_TEMP"])
    if args.step == "collect":
        stage(directory)
    else:
        baseline, files = json.loads(
            (directory / "publication.json").read_text(encoding="utf-8")
        )
        if files["metadata.json"]["state"] != "success":
            print(data_source.commit(SOURCE, baseline, files))
            raise SystemExit(1)
        print(data_source.commit(
            SOURCE, baseline, files, date_zone=ZoneInfo("Europe/Prague")
        ))
        print(f"Published {files['metadata.json']['record_count']} records")


if __name__ == "__main__":
    main()
