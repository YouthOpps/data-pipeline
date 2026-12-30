"""Collect the public inventory before formatting and publication."""

from importlib import import_module
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from common import data_source, timing
from common.robots import Blocked

source = import_module("adapters.hr-university-of-zagreb.get_data")
access = import_module("adapters.hr-university-of-zagreb.access")


def collect(client):
    client.stage = "HTTP access"
    print("1 HTTP access")
    response = client.check_access()
    client.stage = "robots"
    print("2 Robots")
    client.check_robots(response)
    client.stage = "collection"
    print("3 Collection")
    return source.get_data(client)


def restore_timing(limiter):
    for name in ("unizg-inventory-timing", "unizg-documents-timing"):
        timing.apply(limiter, timing.restore(380241508, name))


def run():
    client = access.University(source.WEBSITE_URL)
    folder = Path(os.environ["RUNNER_TEMP"])
    inventory = folder / "zagreb.json"
    final = folder / "publication.json"
    payload = {}
    gap_path = None
    stage = os.environ["ZAGREB_STAGE"]
    client.stage = "restore timing"
    try:
        if stage == "inventory":
            restore_timing(client.limiter)
            baseline = data_source.snapshot(source.SOURCE_ID)
            previous = data_source.read(
                source.SOURCE_ID, baseline, "metadata.json", {}
            )
            timing.apply(client.limiter, previous.get("timing", {}))
            payload.update(
                baseline=baseline, previous=previous, attempt=source.utc_now()
            )
            records, documents, gaps, delayed, pending = collect(client)
            payload.update(
                records=records, documents=documents, gaps=gaps,
                delayed=delayed, pending=pending,
            )
        else:
            payload = json.loads(inventory.read_text("utf8"))
            timing.apply(client.limiter, payload["timing"])
            restore_timing(client.limiter)
            if "failure" in payload:
                return
            client.stage = "document access"
            client.check_robots(client.check_access())
            records = payload["records"]
            documents = payload.pop("documents")
            gaps = payload.pop("gaps")
            delayed = payload.pop("delayed")
            pending = payload.pop("pending")
            client.stage = "notice collection"
            print(f"Notice part 2: {len(pending)} URLs")
            delayed.update(source.collect_notices(
                client, pending, records, documents, gaps
            ))
            print(f"Part 2 complete: {len(delayed)} delayed across both parts")
            if delayed:
                client.stage = "notice recovery"
                print(f"Rechecking {len(delayed)} interrupted notices")
                client.delayed.update(delayed)
                source.collect_notices(client, delayed, records, documents, gaps)
            print(f"Queued {len(documents)} document references")
            client.stage = "documents"
            records = source.document_terms(client, records, documents)
            if gaps:
                client.stage = "inventory"
                gap_path = urlsplit(gaps[0]).path
                raise source.AdapterError(f"{len(gaps)} incomplete resources")
            client.stage = "formatting"
            print("4 Format and publish")
            publisher = import_module(
                "adapters.hr-university-of-zagreb.publish"
            )
            old = data_source.read(
                source.SOURCE_ID, payload["baseline"], "data.json", []
            )
            payload["records"] = publisher.format_records(
                records, old, payload["attempt"], source.utc_now()
            )
    except Exception as error:
        state = "blocked" if isinstance(error, Blocked) else "failed"
        print(state, type(error).__name__)
        if payload:
            cause = type(error).__name__
            if isinstance(error, (Blocked, source.AdapterError, RuntimeError)):
                cause = str(error).split("?", 1)[0][:180]
            path_hint = gap_path or getattr(client, "last_path", "")
            message = f"{client.stage} {path_hint}: {cause}"
            payload.update(records=[], failure=state, message=message)
            payload.pop("documents", None)
            payload.pop("gaps", None)
            payload.pop("delayed", None)
            payload.pop("pending", None)
        raise
    finally:
        payload["timing"] = timing.snapshot(client.limiter)
        (folder / "timing.json").write_text(
            json.dumps(payload["timing"]), "utf8"
        )
        if "baseline" in payload:
            output = inventory if stage == "inventory" else final
            output.write_text(json.dumps(payload), "utf8")


if __name__ == "__main__":
    run()
