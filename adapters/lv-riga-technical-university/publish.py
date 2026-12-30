"""Publish the verified RTU pair, retaining previous records on failure."""

import json
import os
from pathlib import Path
import sys

from common import data_source
from get_data import ATTRIBUTION, SOURCE_ID, SOURCE_URL, WEBSITE_URL, LATEST_DAY


def publish(result):
    previous = result["previous"]
    baseline = result["baseline"]
    success = result["state"] == "success"
    if not success and not previous:
        return
    attempt = result["attempt"]
    metadata = dict(
        source=SOURCE_ID, source_url=SOURCE_URL, website_url=WEBSITE_URL,
        display_name=ATTRIBUTION, attribution=ATTRIBUTION, language="en",
        publisher_country="LV", publisher_type="university",
        status="success" if success else "fail", state=result["state"],
        last_attempt_at=attempt, timing=result["timing"], error=result.get("error"),
        last_success_at=attempt if success else previous.get("last_success_at"),
        last_checked_at=attempt if success else previous.get("last_checked_at"),
        message="Complete funding inventory" if success else "Last good data retained",
        record_count=len(result["records"]) if success else previous["record_count"],
    )
    files = {"metadata.json": metadata}
    if success:
        prior = {row["id"]: row for row in data_source.read(
            SOURCE_ID, baseline, "data.json", []
        )}
        for row in result["records"]:
            if row["status"] == "expired" and not row["deadline"] and row["id"] in prior:
                row["deadline"] = prior[row["id"]].get("deadline")
        files["data.json"] = result["records"]
    elif result.get("publisher_refusal"):
        metadata["publisher_refusal"] = result["publisher_refusal"]
    revision = data_source.commit(SOURCE_ID, baseline, files, date_zone=LATEST_DAY)
    print("Publication", revision, "records", metadata["record_count"])


if __name__ == "__main__":
    result = json.loads((Path(os.environ["RUNNER_TEMP"]) / "result.json").read_text(
        encoding="utf-8"
    ))
    publish(result)
    if result["state"] != "success":
        sys.exit(result["state"])
