"""Run the FEBA Alumni collection and publication steps in Actions."""

import datetime as dt
import json
import os
import pathlib
import sys

from common import data_source, rate_limit, robots, timing
import get_data
import publish


def save(directory, name, value):
    path = directory / f"{name}.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        print(f"{name}=ready", file=output)


def collect(directory):
    """Restore timing before contact and save it even on collection failure."""
    source = publish.SOURCE_ID
    baseline = data_source.snapshot(source)
    metadata = {}
    posts = {}
    records = {}
    failures = []
    saved = {}
    state = "failed"
    step = "metadata"
    try:
        metadata = data_source.read(source, baseline, "metadata.json", {})
        saved = metadata.get("timing", {})
        step = "previous records"
        previous = data_source.read(source, baseline, "data.json", [])
        if not isinstance(previous, list):
            raise ValueError("Invalid previous FEBA records")
        with rate_limit.collection_window() as window:
            step = "timing restore"
            client = get_data.Publisher()
            timing.apply(client.limiter, saved)
            backup = timing.restore(378431598, "bg-feba-alumni-timing")
            timing.apply(client.limiter, backup)
            try:
                step = "HTTP access"
                window.check()
                response = client.check_access()
                step = "robots"
                client.check_robots(response)
                step = "collection"
                get_data.get_data(client, posts, window)
                state = "success"
            finally:
                limiter = client.limiter
                limiter.retry_at = limiter.next_request_at(inventory=True)
                saved = timing.snapshot(limiter)
                print(f"Publisher timing {saved}", flush=True)
                save(directory, "timing", saved)
    except Exception as error:
        state = "blocked" if isinstance(error, robots.Blocked) else "failed"
        message = f"{step}: {type(error).__name__}"
        if isinstance(error, RuntimeError):
            message += f" ({error})"
        failures.append(message)
    if posts:
        try:
            checked = dt.datetime.now(dt.timezone.utc)
            publish.format_records(
                posts.values(), previous, checked, records, failures
            )
        except Exception as error:
            failures.append(f"Formatting: {type(error).__name__}")
    if failures and state != "blocked":
        state = "partial" if records else "failed"
    message = "; ".join(failures) or (
        f"Read {len(posts)}, submitted {len(records)}"
    )
    print(f"{state}: {message}", flush=True)
    result = dict(
        baseline=baseline, records=list(records.values()), metadata=metadata,
        state=state, message=message, timing=saved,
    )
    save(directory, "result", result)
    return state == "success"


if __name__ == "__main__":
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise SystemExit("Use get_data and format_records for host checks")
    directory = pathlib.Path(os.environ["RUNNER_TEMP"])
    if sys.argv[1:] == ["collect"]:
        sys.exit(0 if collect(directory) else 1)
    if sys.argv[1:] == ["publish"]:
        result = json.loads((directory / "result.json").read_text("utf-8"))
        publish.publish(**result)
    else:
        raise SystemExit("Expected collect or publish")
