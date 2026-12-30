"""Run FRSE collection and publication as distinct Action steps."""

import json
import os
from pathlib import Path

from common import data_source, timing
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
    saved = timing.restore(378391590, ARTIFACT)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, "metadata.json", {})
    old = data_source.read(SOURCE_ID, baseline, "data.json", [])
    publisher = Publisher(saved, previous)
    attempt = utc_now()
    try:
        records = format_records(get_data(publisher, old), old, attempt,
                                 utc_now())
        restore_provenance(records, old, baseline)
    except Exception as error:
        records = old
        failure = error
    else:
        failure = None
    finally:
        path = Path(os.environ["RUNNER_TEMP"]) / "timing.json"
        path.write_text(json.dumps(timing.snapshot(publisher.limit)))
    info = metadata(attempt, previous, records, failure, utc_now())
    info.update(timing.snapshot(publisher.limit))
    result = {"baseline": baseline, "metadata": info}
    if failure is None:
        result["records"] = records
    return result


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
