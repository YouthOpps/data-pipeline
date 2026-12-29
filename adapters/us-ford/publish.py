"""Map Ford's verified vacancies to the website input contract."""

from collections import Counter
from datetime import date, datetime, timezone
import html
import json
import re

from common import data_source, timing
from get_data import AdapterError, canonical_job, Document
from get_data import SOURCE_URL, WEBSITE_URL

SOURCE_ID = 'us-ford'
ATTRIBUTION = 'Ford official student and early-career job listings'


def timestamp(value):
    """Preserve calendar dates and require an offset for exact times."""
    if value is None or value == '':
        return None
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return date.fromisoformat(value).isoformat()
    stamp = datetime.fromisoformat(value)
    if stamp.utcoffset() is None:
        raise AdapterError('Missing Ford timestamp offset')
    return stamp.isoformat().replace('+00:00', 'Z')


def expired(deadline, now):
    """Compare the supplied closing instant or the last possible local day."""
    if not deadline:
        return False
    if len(deadline) == 10:
        # Without a stated zone, use the website's conservative end of day.
        return (date.fromisoformat(deadline)
                < now.astimezone(data_source.LATEST_DAY).date())
    return datetime.fromisoformat(deadline) < now


def posting(root, card):
    """Require the job advertised by the search card."""
    jobs = []
    for node in root.nodes(lambda n: n.tag == "script" and n.attrs.get("type")
                           == "application/ld+json"):
        raw = "".join(c for c in node.children if isinstance(c, str))
        try:
            item = json.loads(raw)
        except (ValueError, TypeError) as error:
            raise AdapterError("Invalid Ford structured data") from error
        for candidate in item if isinstance(item, list) else [item]:
            if isinstance(candidate,
                          dict) and candidate.get("@type") == "JobPosting":
                jobs.append(candidate)
    if len(jobs) != 1:
        raise AdapterError("Ford detail lacks one exact JobPosting")
    job = jobs[0]
    if canonical_job(job.get("url", "")) != (card["id"], card["url"]):
        raise AdapterError("Ford structured URL differs from current inventory")
    title = job.get("title")
    if not isinstance(title, str) or " ".join(title.split()) != card["title"]:
        raise AdapterError("Ford detail title differs from current inventory")
    return job


def us_locations(job):
    """Return US locations, an empty string for non-US or None if unknown."""
    locations = job.get("jobLocation")
    locations = locations if isinstance(locations, list) else [locations]
    if not locations:
        return None
    result = []
    for location in locations:
        if not isinstance(location, dict):
            return None
        address = location.get("address")
        if not isinstance(address, dict):
            return None
        country = address.get("addressCountry")
        if isinstance(country, dict):
            code = country.get("identifier")
            country = country.get("name")
            if not country and isinstance(code, str):
                country = code
        if not isinstance(country, str) or not country.strip():
            return None
        if country.strip().casefold() not in {
                "united states", "united states of america", "us", "usa"
        }:
            continue
        parts = [address.get(k) for k in ("addressLocality", "addressRegion")]
        if any(v is not None and not isinstance(v, str) for v in parts):
            return None
        result.append(", ".join([v for v in parts if v] + ["United States"]))
    return "; ".join(sorted(set(result)))


def parse_detail(text, card, old):
    """Classify a vacancy by location, application action and eligibility."""
    root = Document(text).root
    job = posting(root, card)
    title = card["title"]
    location = us_locations(job)
    if location == '':
        return None, "outside-united-states"
    applies = list(
        root.nodes(lambda n: n.tag == "a" and n.attrs.get("data-selector-name")
                   == "job-apply-link"))
    unrelated_title = re.search(
        r"\b(?:senior|principal|staff|director|chief|recruiter|recruiting)\b|"
        r"\bintern(?:ship)?\s+(?:program(?:me)?\s+)?manager\b", title, re.I)
    if unrelated_title:
        return None, "senior-or-internship-administration-role"
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        if not applies:
            return None, "no-current-application-action"
        raise AdapterError("Ford qualification facts are missing")
    plain = Document(html.unescape(description)).root.text()
    if re.search(
            r"talent (?:pipeline|community|pool)|register (?:your )?interest",
            title, re.I):
        return None, "standing-talent-pool"
    if re.search(
            r"not (?:an |a )?(?:active|current) "
            r"vacancy|no longer accepting applications|"
            r"position has been filled",
            plain, re.I):
        if old:
            deadline = timestamp(job.get('validThrough')) or old.get('deadline')
            return dict(old, status='expired', deadline=deadline), 'expired'
        return None, "not-current-vacancy"
    if not applies:
        return None, "no-current-application-action"
    if re.search(r"exact role may not be open", plain, re.I):
        return None, "not-current-vacancy"
    explicit = bool(
        re.search(
            r"\b(?:intern(?:ship)?|co[ -]?op|early[ -]career|"
            r"new grad(?:uate)?)\b",
            title, re.I))
    enrolled = bool(
        re.search(
            r"currently (?:pursuing|enrolled)|current(?:ly)? enrolled student",
            plain, re.I))
    role = bool(
        re.search(
            r"as an? intern|(?:this|the) internship|early career program|"
            r"co[ -]?op (?:position|program)",
            plain, re.I))
    if not explicit and not (enrolled and role):
        return None, "no-explicit-student-or-early-career-role"
    if location is None:
        raise AdapterError(f"Unresolved country for job {card['id']}")
    organization = job.get("hiringOrganization")
    if (not isinstance(organization, dict) or
            not isinstance(organization.get("name"), str)):
        raise AdapterError("Ford structured employer is missing or malformed")
    employer = " ".join(organization["name"].split())
    if not employer:
        raise AdapterError("Ford structured employer is empty")
    identifier = job.get("identifier")
    if (not isinstance(identifier, dict) or
            identifier.get("name") != "Job ID" or
            not re.fullmatch(r"[1-9][0-9]*", str(identifier.get("value", "")))):
        raise AdapterError("Ford application identifier is unassessed")
    application_id = str(identifier["value"])
    expected_apply = (
        f"https://apply.ford.com/en/sites/CX_1/job/{application_id}/apply/email"
    )
    if any(
            n.attrs.get("data-job-id") != card["id"] or n.attrs.get(
                "data-job-organization-id") != "48560" or n.attrs.get("href") !=
            expected_apply or n.attrs.get("data-apply-url") != expected_apply
            for n in applies):
        raise AdapterError("Ford current application action identity differs")
    no_sponsorship = bool(
        re.search(
            r"visa sponsorship is not available|not offer visa sponsorship",
            plain, re.I))
    requires_authorization = bool(
        re.search(r"must be legally authorized to work in the United States",
                  plain, re.I))
    summary = ("Ford advertises this student or early-career opportunity "
               "in the United States.")
    if enrolled:
        summary += (" The listing mentions current degree enrollment; "
                    "check the stated requirements.")
    if requires_authorization:
        summary += " US work authorization is required."
    if no_sponsorship:
        summary += " Visa sponsorship is explicitly unavailable."
    summary += (" See the official listing for complete eligibility and "
                "application details.")
    category = 'training'
    if (re.search(r'\bintern(?:ship)?\b', title, re.I)
            or re.search(r'\b(?:as an intern|(?:this|the) internship)\b',
                         plain, re.I)):
        category = 'internships'
    return {
        'id': SOURCE_ID + '-' + card['id'],
        'source': SOURCE_ID,
        'source_url': SOURCE_URL,
        'title': title,
        'url': card['url'],
        'category': category,
        'summary': summary,
        'status': 'open',
        'deadline': timestamp(job.get('validThrough')),
        'published_at': timestamp(job.get('datePosted')),
        'host_countries': ['US'],
        'eligible_countries': [],
        'location': location,
        'employer': employer,
        'publisher_country': 'US',
        'attribution': ATTRIBUTION,
        'source_documents': [SOURCE_URL, card['url']],
    }, 'included'


def format_records(catalog, previous, now):
    """Preserve identity and update the change time only for changed facts."""
    cards, details = catalog
    prior = {item['id']: item for item in previous}
    checked = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    counts = Counter()
    records = []
    for key, card in cards.items():
        old = prior.get(SOURCE_ID + '-' + card['id'], {})
        try:
            record, reason = parse_detail(details[key], card, old)
        except (ValueError, KeyError, TypeError) as error:
            raise AdapterError(f'Unresolved Ford job {key}: {error}') from error
        if record is None:
            counts[reason] += 1
            continue
        if expired(record['deadline'], now):
            if not old:
                counts['expired'] += 1
                continue
            record['status'] = 'expired'
        unchanged = all(old.get(k) == v for k, v in record.items())
        record.update(
            created_at=old.get('created_at', checked),
            first_seen_at=old.get('first_seen_at', checked),
            updated_at=old.get('updated_at', checked) if unchanged else checked,
            last_seen_at=checked,
            last_checked_at=checked,
        )
        records.append(record)
    print(f'Details: {len(cards)}, included: {len(records)}, excluded: '
          f'{dict(counts)}')
    return records


def metadata(prior, state, message, count, limit):
    """Keep the previous successful snapshot time on incomplete runs."""
    now = datetime.now(timezone.utc)
    checked = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    success = state == 'success'
    return {
        'source': SOURCE_ID,
        'display_name': 'Ford US early-career vacancies',
        'source_url': SOURCE_URL,
        'website_url': WEBSITE_URL,
        'publisher_country': 'US',
        'attribution': ATTRIBUTION,
        'status': 'success' if success else 'fail',
        'state': state,
        'last_attempt_at': checked,
        'last_success_at': checked if success else prior['last_success_at'],
        'last_checked_at': checked if success else prior.get('last_checked_at'),
        'record_count': count,
        'message': message,
        'error': None if success else message,
        'timing': timing.snapshot(limit),
    }
