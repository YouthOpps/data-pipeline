"""Run FRSE collection and publication as distinct Action steps."""

import json
import os
from pathlib import Path

from common import data_source, timing
from common.rate_limit import collection_window
from common.robots import Blocked
from .get_data import Publisher, SOURCE_ID, get_data, utc_now
from .publish import format_records, metadata, publish

ARTIFACT = "pl-frse-timing"
PROVENANCE_REVISION = "e049074693747581a49b2ad7c19400ab596e17a2"


def restore_provenance(records, old, baseline):
    """Recover timestamps only for freshly verified returning identities."""
    known = {item["id"] for item in old}
    new = [item for item in records if item["id"] not in known]
    if not new:
        return
    history = data_source.read(
        SOURCE_ID, dict(baseline, head=PROVENANCE_REVISION), "data.json", [])
    stamps = {
        (item["id"], item["url"]): (item["created_at"], item["first_seen_at"])
        for item in history if item["source"] == SOURCE_ID
    }
    for item in new:
        key = (item["id"], item["url"])
        if item["source"] == SOURCE_ID and key in stamps:
            item["created_at"], item["first_seen_at"] = stamps[key]
            print("Restored provenance:", item["id"], item["first_seen_at"])


def collect():
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    attempt = utc_now()
    try:
        saved = timing.restore(378391590, ARTIFACT)
        if not isinstance(saved, dict):
            raise ValueError("Invalid publisher timing record")
    except Exception as error:
        # An unreadable backup may conceal a longer publisher wait.
        # Leave the artifact untouched and let publication clean the baseline.
        failure = RuntimeError(f"Timing restore failed: {type(error).__name__}")
        info = metadata(attempt, previous, [], failure)
        info["failure_stage"] = "timing"
        for key in ("retry_at", "strikes", "physical_gap", "inventory_gap",
                    "inventory_at", "quota_interval", "quota_until"):
            if key in previous:
                info[key] = previous[key]
        return {"baseline": baseline, "metadata": info, "records": []}
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    raw, records = [], []
    failure = None
    with collection_window() as window:
        publisher = Publisher(saved, previous)
        try:
            window.check()
            get_data(publisher, old, raw)
        except Exception as error:
            failure = error
        finally:
            limit = publisher.limit
            limit.retry_at = max(
                limit.next_request_at(inventory=True),
                getattr(limit, "inventory_at", 0) + getattr(limit, "inventory_gap", 30))
            waits = timing.snapshot(limit)
    path = Path(os.environ["RUNNER_TEMP"]) / "timing.json"
    path.write_text(json.dumps(waits))
    checked = utc_now()
    try:
        format_records(raw, old, attempt, checked, records)
        restore_provenance(records, old, baseline)
    except Exception as error:
        print("Incomplete formatting:", error)
        if not isinstance(failure, Blocked):
            failure = error
    info = metadata(attempt, previous, records, failure, checked)
    info.update(waits)
    return {"baseline": baseline, "metadata": info, "records": records}


def main():
    if (os.getenv("GITHUB_ACTIONS") != "true"
            or os.getenv("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
            or os.getenv("GITHUB_REF") != "refs/heads/main"):
        raise RuntimeError("Publication requires the main production Action")
    path = Path(os.environ["RUNNER_TEMP"]) / "pl-frse-result.json"
    if os.getenv("FRSE_STEP") == "collect":
        result = collect()
        path.write_text(json.dumps(result), encoding="utf-8")
    elif os.getenv("FRSE_STEP") == "publish":
        publish(json.loads(path.read_text(encoding="utf-8")))
    else:
        raise ValueError("Expected collect or publish step")


if __name__ == "__main__":
    main()
