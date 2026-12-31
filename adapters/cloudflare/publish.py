"""Reconcile Cloudflare eligibility and prepare the source pair."""

import datetime
import re
from urllib import parse

from common import data_source, rate_limit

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
    parsed = datetime.datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Missing timezone")
    return parsed.astimezone(datetime.timezone.utc)


def _closing(deadline):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
        day = datetime.date.fromisoformat(deadline)
        return datetime.datetime.combine(
            day, datetime.time.min, data_source.LATEST_DAY
        ) + datetime.timedelta(days=1)
    return _instant(deadline)


def _format(number, job, prior, checked):
    url = parse.urlsplit(job["absolute_url"])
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
    if "Early Talent" not in departments or not us:
        return None
    if re.search(r"\b(talent pool|talent community|register interest|"
                 r"expression of interest|talent network)\b", title, re.I):
        return None

    deadline = job["application_deadline"]
    closing = _closing(deadline) if deadline is not None else None
    status = job.get("status")
    closed = status in ("closed", "archived")
    ended = None
    if job.get("closed_at"):
        if status in ("open", "active", "reopened"):
            raise ValueError("Conflicting closure status")
        ended = _instant(job["closed_at"])
        if not published <= ended <= _instant(checked):
            raise ValueError("Invalid closure period")
        closed = True
    if closed and not prior:
        return None
    if prior:
        previous = _instant(prior["published_at"])
        if published < previous or (closed and published != previous):
            raise ValueError("Conflicting publication period")
        if closed and prior.get("url") != job["absolute_url"]:
            raise ValueError("Conflicting closure identity")
        if ended and prior.get("last_seen_at"):
            if ended < _instant(prior["last_seen_at"]):
                raise ValueError("Stale closure")
        if published == previous and prior.get("deadline"):
            if closing is None and not closed:
                raise ValueError("Missing prior deadline")
            if closing and closing < _closing(prior["deadline"]):
                raise ValueError("Conflicting deadline")
    if closed:
        return {"id": f"{SOURCE}-{number}", "status": "closed"}

    key = f"{SOURCE}-{number}"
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
        "status": "open",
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
    return record


def format_records(pages, previous, records, gaps, window):
    """Keep verified jobs immediately and isolate disagreements by ID."""
    old = {row["id"]: row for row in previous}
    first = None
    for rows in pages:
        if first is None:
            now = datetime.datetime.now(datetime.timezone.utc)
            checked = now.isoformat(timespec="milliseconds").replace(
                "+00:00", "Z")
        for number, job in rows.items():
            window.check()
            key = f"{SOURCE}-{number}"
            try:
                record = _format(number, job, old.get(key, {}), checked)
            except rate_limit.CollectionStopped:
                raise
            except Exception as error:
                records.pop(number, None)
                reason = type(error).__name__
                gaps.append(f"Invalid or conflicting job {number} ({reason})")
                continue
            if first is not None and (record or number in records) and (
                    first.get(number) != job or record != records.get(number)):
                gaps.append(f"Unstable job {number}")
                if number in first:
                    records.pop(number, None)
                    continue
            if record:
                records[number] = record
        if first is None:
            first = rows
        else:
            for number in records.keys() - rows.keys():
                gaps.append(f"Missing confirmation for job {number}")
            if not records and first != rows:
                gaps.append("Unstable board with no eligible jobs")
        print(f"Verified jobs {len(records)}")
    window.check()


def publish(result):
    """Commit verified jobs and clean expiry even after zero progress."""
    baseline = result["baseline"]
    state = result["state"]
    success = state == "success"
    metadata = result.get("metadata")
    if metadata is None:
        metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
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
    )
    if "pacing" in result:
        metadata["pacing"] = result["pacing"]
    if success:
        metadata.update(last_success_at=result["attempt"],
                        last_checked_at=result["attempt"])
        metadata.pop("failure_stage", None)
    else:
        metadata["failure_stage"] = result["step"]
    files = {"metadata.json": metadata, "data.json": result["records"]}
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=not success)
    if revision:
        print("Published revision", revision, "records",
              metadata["record_count"])
