"""Reconcile Cloudflare eligibility and prepare the source pair."""

from collections import Counter
from datetime import datetime, timezone
import re
from urllib.parse import urlsplit

from common import data_source

SOURCE = "cloudflare"
WEBSITE = "https://www.cloudflare.com/careers/jobs/"
ATTRIBUTION = "Cloudflare official early-career job listings"


def _values(job, name):
    fields = [field for field in job["metadata"] if field.get("name") == name]
    if len(fields) != 1 or fields[0]["value_type"] != "multi_select":
        raise ValueError(f"Ambiguous {name}")
    values = fields[0]["value"]
    if (not isinstance(values, list) or not values
            or any(not isinstance(v, str) or not v.strip() for v in values)
            or len(set(values)) != len(values)):
        raise ValueError(f"Invalid {name}")
    return sorted(values)


def _instant(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Missing timezone")
    return parsed.astimezone(timezone.utc)


def _expired(deadline, now):
    if deadline is None:
        return False
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
        return datetime.fromisoformat(deadline).date() < now.astimezone(
            data_source.LATEST_DAY).date()
    return _instant(deadline) <= now


def _classify(rows, now, previous):
    selected = {}
    expired = {}
    counts = Counter()
    for number, job in rows.items():
        url = urlsplit(job["absolute_url"])
        title = job["title"].strip()
        if (job["company_name"] != "Cloudflare" or not title
                or url.scheme != "https"
                or url.netloc != "boards.greenhouse.io"
                or url.path != f"/cloudflare/jobs/{number}"
                or url.query != f"gh_jid={number}" or url.fragment):
            raise ValueError("Invalid Cloudflare listing identity")
        published = _instant(job["first_published"])
        departments = _values(job, "Career Site Department")
        locations = _values(job, "Job Posting Location")
        us = [value for value in locations if re.fullmatch(r".+, US", value)]
        if "Early Talent" not in departments:
            counts["other department"] += 1
        elif not us:
            counts["outside US"] += 1
        elif re.search(r"\b(talent pool|talent community|register interest|"
                       r"expression of interest|talent network)\b",
                       title, re.I):
            counts["registration"] += 1
        else:
            prior = previous.get(f"{SOURCE}-{number}")
            closed = job.get("closed_at") or job.get("status") in (
                "closed", "archived")
            if closed:
                counts["closed"] += 1
                if not prior:
                    continue
                if job.get("application_deadline") is None:
                    job = dict(job, application_deadline=prior.get("deadline"))
            deadline = job["application_deadline"]
            elapsed = _expired(deadline, now)
            if closed or elapsed:
                if not closed:
                    counts["expired"] += 1
                if prior and deadline is not None:
                    expired[number] = (job, us, published)
            else:
                selected[number] = (job, us, published)
    early = len(rows) - counts["other department"]
    print(f"Early Talent {early}; excluded {dict(counts)}; "
          f"eligible {len(selected)}")
    return selected, expired


def format_records(pages, previous, now):
    """Require agreement on every eligible posting, allowing unrelated churn."""
    first, last = pages
    old = {record["id"]: record for record in previous}
    opening = _classify(first, now, old)
    closing, expired = _classify(last, now, old)
    if (opening != (closing, expired) or not last
            or (not closing and first != last)):
        raise ValueError("Unstable or empty Cloudflare board")
    checked = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    records = []
    for number, (job, us, published) in sorted((closing | expired).items()):
        key = f"{SOURCE}-{number}"
        prior = old.get(key, {})
        title = job["title"].strip()
        url = job["absolute_url"]
        internship = re.search(r"\bintern(?:ship)?\b", title, re.I)
        record = {
            "id": key,
            "source": SOURCE,
            "source_url": WEBSITE,
            "title": title,
            "url": url,
            "category": "internships" if internship else "jobs",
            "summary": (
                "Cloudflare lists this role in its Early Talent department "
                "with a United States location. Check the original listing "
                "for qualifications, application details and "
                "work-authorization requirements."
            ),
            "status": "expired" if number in expired else "open",
            "deadline": job["application_deadline"],
            "published_at": published.isoformat().replace("+00:00", "Z"),
            "host_countries": ["US"],
            "eligible_countries": [],
            "location": "; ".join(us),
            "employer": "Cloudflare",
            "publisher_country": "US",
            "attribution": ATTRIBUTION,
            "source_documents": [WEBSITE, url],
        }
        unchanged = all(prior.get(k) == v for k, v in record.items())
        updated = prior.get("updated_at", checked) if unchanged else checked
        record.update(
            created_at=prior.get("created_at", checked),
            first_seen_at=prior.get("first_seen_at", checked),
            updated_at=updated,
            last_seen_at=checked,
            last_checked_at=checked,
        )
        records.append(record)
    return records


def publish(result):
    """Commit the complete pair or a failure notice for an existing pair."""
    baseline = result["baseline"]
    state = result["state"]
    success = state == "success"
    if not success and not baseline["files"]:
        return
    metadata = result["metadata"]
    metadata.update(
        source=SOURCE,
        display_name="Cloudflare US early-career vacancies",
        website_url=WEBSITE,
        source_url=WEBSITE,
        publisher_country="US",
        attribution=ATTRIBUTION,
        state=state,
        status="success" if success else "fail",
        last_attempt_at=result["attempt"],
        message=result["message"],
        error=None if success else result["message"],
        pacing=result["pacing"],
    )
    files = {"metadata.json": metadata}
    if success:
        records = result["records"]
        metadata.update(last_success_at=result["attempt"],
                        last_checked_at=result["attempt"],
                        record_count=len(records))
        metadata.pop("failure_stage", None)
        files["data.json"] = records
        revision = data_source.commit(
            SOURCE, baseline, files, date_zone=data_source.LATEST_DAY)
        print("Published revision", revision, "records",
              files["metadata.json"]["record_count"])
    else:
        print("Published revision", data_source.commit(SOURCE, baseline, files))
