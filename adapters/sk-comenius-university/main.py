"""Run FMFI collection separately from authenticated publication."""

import datetime
import importlib
import json
import os
import pathlib
import sys

from common import data_source
from common import rate_limit
from common import robots
from common import timing

source = importlib.import_module("adapters.sk-comenius-university.get_data")
publication = importlib.import_module("adapters.sk-comenius-university.publish")
SOURCE = publication.SOURCE
BACKUP = "sk-comenius-university-publisher-timing"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def collect(previous, metadata, directory):
    records = {}
    waits = metadata.get("timing", {})
    failure = None
    handoff_error = None
    with rate_limit.collection_window() as window:
        try:
            budget = source.Budget()
            timing.apply(budget, waits)
            window.check()
            backup = timing.restore(380148551, BACKUP)
            timing.apply(budget, backup)
        except rate_limit.CollectionStopped as error:
            failure = error
        except Exception as error:
            failure = RuntimeError(
                f"Timing recovery failed: {type(error).__name__}"
            )
        else:
            try:
                window.check()
                client = source.Faculty(window, budget)
                source.get_data(client, records)
                window.check()
            except Exception as error:
                failure = error
            finally:
                budget.retry_at = max(
                    budget.retry_at, budget.next_request_at(inventory=True)
                )
                waits = timing.snapshot(budget)
                try:
                    (directory / "timing.json").write_text(json.dumps(waits))
                except OSError as error:
                    handoff_error = f"Timing handoff: {type(error).__name__}"

    errors = []
    result = publication.format_records(
        records, previous, now(), partial=bool(failure or handoff_error),
        errors=errors
    )
    if handoff_error:
        errors.append(handoff_error)
    print(f"Read {len(records)}, formatted {len(result)}")
    state = "success"
    message = "FMFI student and doctoral opportunities. Staff grants excluded."
    if failure:
        reason = (str(failure) if isinstance(failure, RuntimeError)
                  else type(failure).__name__)
        errors.insert(0, reason)
    if errors:
        state = "failed"
        if isinstance(failure, robots.Blocked):
            state = "blocked"
        elif result and not handoff_error and isinstance(
            failure, (source.CoverageGap, rate_limit.CollectionStopped)
        ):
            state = "partial"
        message = "; ".join(errors)
    return result, waits, state, message


def stage(directory):
    attempt = now()
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    records, waits, state, message = collect(previous, metadata, directory)
    print(state, message)
    info = {
        "source": SOURCE, "display_name": "Comenius University",
        "name": "FMFI student and doctoral opportunities",
        "source_url": source.MAP, "website_url": source.SITE,
        "description": "Student and doctoral opportunities at FMFI. "
                       "The restricted employee grant archive is excluded.",
        "language": "sk", "publisher_country": "SK",
        "publisher_type": "university",
        "attribution": publication.ATTRIBUTION,
        "state": state, "status": "success" if state == "success" else "fail",
        "last_attempt_at": attempt, "record_count": len(records),
        "message": message, "timing": waits,
    }
    files = {"metadata.json": info, "data.json": records}
    if state == "success":
        info.update(last_checked_at=now(), last_success_at=attempt)
    else:
        info.update(last_checked_at=metadata.get("last_checked_at"),
                    last_success_at=metadata.get("last_success_at"),
                    error=message)
    (directory / "publication.json").write_text(
        json.dumps([baseline, files]), encoding="utf-8"
    )


if __name__ == "__main__":
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        stage(directory)
    elif sys.argv[1:] == ["publish"]:
        path = directory / "publication.json"
        baseline, files = json.loads(path.read_text(encoding="utf-8"))
        publication.publish(baseline, files)
        if files["metadata.json"]["status"] == "fail":
            raise SystemExit(1)
    else:
        raise SystemExit("Expected collect or publish")
