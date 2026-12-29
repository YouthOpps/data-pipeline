"""Format the complete Qualcomm inventory and publish its source pair."""

from datetime import datetime, timezone

from adapters.qualcomm.get_data import ATTRIBUTION, INTERNSHIP, SOURCE_ID
from adapters.qualcomm.get_data import SOURCE_URL, WEBSITE_URL
from common import data_source


def format_records(records, previous):
    now = datetime.now(timezone.utc)
    checked = now.isoformat()
    prior = {item["id"]: item for item in previous}
    result = []
    for native_id, url, parsed in records:
        job = parsed["job"]
        title = job["title"]
        category = "other"
        if INTERNSHIP.search(title):
            category = "internships"
        elif "apprentice" in title.lower():
            category = "training"
        locations = job["jobLocation"]
        if isinstance(locations, dict):
            locations = [locations]
        addresses = set()
        for loc in locations:
            address = loc["address"]
            country = address["addressCountry"]
            if isinstance(country, dict):
                country = country["name"]
            if country in ("US", "USA", "United States",
                           "United States of America"):
                values = [address.get("addressLocality"),
                          address.get("addressRegion")]
                parts = [v.removesuffix(",US") for v in values if v]
                addresses.add(", ".join(parts + ["United States"]))
        summary = "Qualcomm lists this US early-career opportunity."
        if parsed["kind"] == "program-application":
            summary = ("Qualcomm accepts applications for this dated US "
                       "internship programme across multiple projects.")
        if parsed["no_sponsorship"]:
            summary += (" Qualcomm says the potential role linked to this "
                        "internship is ineligible for immigration "
                        "sponsorship.")
        if parsed["us_citizenship_required"]:
            summary += " The publisher requires US citizenship."
        validity = job.get("validThrough")
        if validity:
            valid = datetime.fromisoformat(validity)
            if valid.tzinfo and valid < now:
                print(native_id, "expired listing")
                continue
            if not valid.tzinfo and valid.date() < now.date():
                print(native_id, "expired listing")
                continue
            summary += f" Publisher listing validity: {valid.date()}."
        published = job.get("datePosted")
        if published:
            published = datetime.fromisoformat(published).date().isoformat()
        identity = f"{SOURCE_ID}-{native_id}"
        old = prior.get(identity, {})
        record = {
            "id": identity, "source": SOURCE_ID, "source_url": SOURCE_URL,
            "title": title, "url": url, "category": category,
            "summary": summary, "status": "unknown", "deadline": None,
            "published_at": published, "host_countries": ["US"],
            "eligible_countries": (
                ["US"] if parsed["us_citizenship_required"] else []),
            "location": "; ".join(sorted(addresses)), "employer": "Qualcomm",
            "publisher_country": "US", "attribution": ATTRIBUTION,
            "source_documents": [SOURCE_URL, url],
        }
        unchanged = all(old.get(key) == value for key, value in record.items())
        record.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            updated_at=(old.get("updated_at", checked) if unchanged
                        else checked),
            last_seen_at=checked, last_checked_at=checked,
        )
        result.append(record)
    return sorted(result, key=lambda item: item["id"])


def publish(baseline, previous, records, state, message, timing):
    checked = datetime.now(timezone.utc).isoformat()
    success = state == "success"
    metadata = {
        "source": SOURCE_ID, "website_url": WEBSITE_URL,
        "display_name": "Qualcomm US early-career programmes and vacancies",
        "source_url": SOURCE_URL, "publisher_country": "US",
        "attribution": ATTRIBUTION, "status": "success" if success else "fail",
        "state": state, "last_attempt_at": checked,
        "last_checked_at": (
            checked if success else previous.get("last_checked_at")),
        "last_success_at": (
            checked if success else previous.get("last_success_at")),
        "record_count": len(records), "message": message,
        "timing": timing,
    }
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = records
    if success or baseline["files"]:
        revision = data_source.commit(
            SOURCE_ID, baseline, files,
            date_zone=data_source.LATEST_DAY if success else None,
        )
        print(f"Published {revision} with {metadata['record_count']} records")
