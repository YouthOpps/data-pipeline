"""Run FRSE collection and publication as distinct Action steps."""

import json
import os
from pathlib import Path

from common import data_source, timing
from .get_data import Publisher, SOURCE_ID, get_data, utc_now
from .publish import format_records, metadata, publish

ARTIFACT = "pl-frse-timing"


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
