"""Run the ABB refresh and preserve timing before creating a write token."""

import json
import os
import pathlib
import sys

from adapters.abb import get_data, publish
from common import data_source, rate_limit, robots, timing

SOURCE = "abb"
WORKFLOW = 442524449
ARTIFACT = "abb-careers-timing"


def collect(temporary):
    result = dict(state="failed", message="Snapshot unavailable",
                  records=[], timing={})
    documents = {}
    postings = None
    old = []
    limiter = None
    try:
        with rate_limit.collection_window() as window:
            baseline = data_source.snapshot(SOURCE)
            result.update(baseline=baseline, previous={})
            previous = data_source.read(SOURCE, baseline, "metadata.json", {})
            result.update(previous=previous, timing=previous.get("timing", {}),
                          message="ABB timing recovery failed")
            backup = timing.restore(WORKFLOW, ARTIFACT)
            window.check()
            client = get_data.Careers()
            timing.apply(client.limiter, result["timing"], backup)
            limiter = client.limiter
            result["message"] = "ABB snapshot data unavailable"
            old = data_source.read(SOURCE, baseline, "data.json", [])
            result["message"] = "ABB collection failed"
            postings = get_data.get_data(
                client, old, documents=documents, window=window)
        result.update(state="success", message="Completed US Discovery scan")
    except robots.Blocked as error:
        result.update(state="blocked", message=str(error))
        raise
    except Exception as error:
        result["message"] += f" ({type(error).__name__})"
        if isinstance(error, rate_limit.CollectionStopped) or (
                isinstance(error, RuntimeError) and documents):
            result["message"] += f": {error}"
        raise
    finally:
        if limiter is not None:
            limiter.retry_at = max(
                limiter.next_request_at(inventory=True), limiter.inventory_at)
            result["timing"] = timing.snapshot(limiter)
        try:
            if postings is None:
                postings = get_data.reconcile(documents)
            publish.format_records(postings, old, result["records"])
        except Exception as error:
            if result["state"] == "success":
                result.update(state="failed", message="ABB formatting failed")
            if isinstance(error, ValueError) and str(error).startswith(
                    "ABB formatting failed for "):
                result["message"] += f": {error}"
            else:
                result["message"] += f" ({type(error).__name__})"
            raise
        finally:
            if result["state"] == "failed" and result["records"]:
                result["state"] = "partial"
            temporary.write_text(json.dumps(result), encoding="utf-8")
            with open(os.environ["GITHUB_OUTPUT"], "a",
                      encoding="utf-8") as file:
                print("ready=true", file=file, flush=True)
                if limiter is not None:
                    artifact = pathlib.Path(os.environ["ABB_TIMING"])
                    artifact.write_text(
                        json.dumps(result["timing"]), encoding="utf-8")
                    print("timing=true", file=file)


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Use the ABB workflow on main")
    temporary = pathlib.Path(os.environ["RUNNER_TEMP"]) / "abb-result.json"
    if sys.argv[1:] == ["collect"] and "DATA_SOURCE_TOKEN" not in os.environ:
        collect(temporary)
    elif sys.argv[1:] == ["publish"]:
        publish.publish(json.loads(temporary.read_text(encoding="utf-8")))
    else:
        raise ValueError("Invalid ABB workflow step")


if __name__ == "__main__":
    main()
