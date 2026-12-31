"""Collect verified Zagreb offers under one cooperative publisher budget."""

from importlib import import_module
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from common import data_source, timing
from common.rate_limit import CollectionStopped, collection_window
from common.robots import Blocked

source = import_module("adapters.hr-university-of-zagreb.get_data")
access = import_module("adapters.hr-university-of-zagreb.access")
publisher = import_module("adapters.hr-university-of-zagreb.publish")


class IncompleteCoverage(source.AdapterError):
    """Some independently collected resources remain unresolved."""


def restore_timing(limiter):
    for name in ("unizg-inventory-timing", "unizg-documents-timing"):
        timing.apply(limiter, timing.restore(380241508, name))


def collect(client, progress, window):
    """Return only verified offers and the reason for incomplete coverage."""
    records, documents, errors, verified = [], [], [], []
    stopped = None
    try:
        window.check()
        client.stage = "HTTP access"
        response = client.check_access()
        client.stage = "robots"
        client.check_robots(response)
        client.stage = "collection"
        source.get_data(client, records, documents, errors, progress, window)
    except Exception as error:
        stopped = error
    if not stopped:
        client.stage = "documents"
    stopped = source.document_terms(
        client, records, documents, errors, verified, stopped
    )
    if stopped:
        return verified, stopped
    if errors:
        path = urlsplit(errors[0]).path
        return verified, IncompleteCoverage(
            f"{len(errors)} incomplete resources: {path}"
        )
    return verified, None


def prepare(client, payload, old, window):
    """Format a complete or partial scan without publishing it."""
    verified, stopped = collect(client, payload, window)
    payload["records"] = publisher.format_records(
        verified, old, payload["attempt"], source.utc_now()
    )
    if stopped:
        raise stopped


def failure_state(error, records):
    if isinstance(error, Blocked):
        return "blocked"
    if records and isinstance(error, (IncompleteCoverage, CollectionStopped)):
        return "partial"
    return "failed"


def run():
    folder = Path(os.environ["RUNNER_TEMP"])
    payload = {}
    restored = False
    with collection_window() as window:
        client = access.University(source.WEBSITE_URL)
        try:
            baseline = data_source.snapshot(source.SOURCE_ID)
            previous = data_source.read(
                source.SOURCE_ID, baseline, "metadata.json", {}
            )
            payload.update(
                baseline=baseline, previous=previous, attempt=source.utc_now(),
                records=[], resume=previous.get("resume"),
                timing=previous.get("timing", {}),
            )
            client.stage = "restore timing"
            timing.apply(client.limiter, payload["timing"])
            restore_timing(client.limiter)
            restored = True
            old = data_source.read(
                source.SOURCE_ID, baseline, "data.json", []
            )
            prepare(client, payload, old, window)
        except Exception as error:
            state = failure_state(error, payload.get("records"))
            if payload:
                cause = type(error).__name__
                if isinstance(error, (Blocked, source.AdapterError, RuntimeError)):
                    cause = str(error).split("?", 1)[0][:180]
                stage = getattr(client, "stage", "setup")
                payload.update(failure=state, message=f"{stage}: {cause}")
            print(state, type(error).__name__)
            raise
        finally:
            if restored:
                client.limiter.retry_at = client.limiter.next_request_at(
                    inventory=True
                )
                payload["timing"] = timing.snapshot(client.limiter)
            if "baseline" in payload:
                (folder / "publication.json").write_text(
                    json.dumps(payload), "utf8"
                )
            if restored:
                (folder / "timing.json").write_text(
                    json.dumps(payload["timing"]), "utf8"
                )
                output_path = Path(os.environ["GITHUB_OUTPUT"])
                with output_path.open("a", encoding="utf8") as output:
                    output.write("timing_ready=true\n")


if __name__ == "__main__":
    run()
