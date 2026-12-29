"""Format the facts and atomically update the IKY source pair."""

from datetime import datetime, timezone
import re

from common import data_source

SOURCE = "gr-iky"
CATALOGUE = "https://www.iky.gr/ypotrofies/"


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def format_records(rows, previous, seen=None):
    old = {item["id"]: item for item in previous}
    checked = timestamp()
    records = []
    for native, title, url, published, groups, categories in rows:
        key = f"{SOURCE}-{native}"
        if re.search(r"\bολοκληρωμένη\s+πράξη\b", title, re.I):
            print("Completed operation", key)
            continue
        record = dict(
            id=key, title=title, url=url, source=SOURCE,
            source_url=CATALOGUE, published_at=published,
            summary="IKY lists this financial support or award programme. "
                    "Check the original source for current application "
                    "conditions and dates.",
            tags=list(groups), location=None, deadline=None, language="el",
            category=categories[0], categories=list(categories),
            kind="programme-overview", host_countries=[], eligible_countries=[],
            publisher_country="GR", status="unknown", summary_language="en",
            classification=dict(
                method="publisher-financial-programme-menu",
                status="classified",
                evidence=["IKY financial programme menu: " + g for g in groups],
            ),
        )
        prior = old.get(key, {})
        unchanged = all(prior.get(k) == v for k, v in record.items())
        created = prior.get("created_at") or checked
        record.update(
            created_at=created,
            first_seen_at=prior.get("first_seen_at") or created,
            updated_at=(prior.get("updated_at") or created)
            if unchanged else checked,
            last_seen_at=seen or checked, last_checked_at=checked,
        )
        records.append(record)
    return records


def publish(baseline, previous, attempt, timing, records, error):
    if records is None and not baseline["files"]:
        return
    metadata = dict(
        source=SOURCE, name="IKY / Greek State Scholarships Foundation",
        display_name="IKY", source_url=CATALOGUE,
        website_url="https://www.iky.gr/", language="el",
        publisher_country="GR", publisher_type="public-institution",
        attribution="Source: IKY / Greek State Scholarships Foundation",
        state=error.partition(":")[0] if error else "success",
        last_attempt_at=attempt, status="fail" if error else "success",
        last_success_at=previous.get("last_success_at"),
        last_checked_at=previous.get("last_checked_at"),
        record_count=previous.get("record_count"), error=error,
        message=error or "Complete IKY programme catalogue",
        **timing,
    )
    files = {"metadata.json": metadata}
    if records is not None:
        metadata.update(last_success_at=attempt, last_checked_at=timestamp(),
                        record_count=len(records))
        files["data.json"] = records
        data_source.commit(
            SOURCE, baseline, files, date_zone=data_source.LATEST_DAY
        )
    else:
        print("Published revision", data_source.commit(SOURCE, baseline, files))
