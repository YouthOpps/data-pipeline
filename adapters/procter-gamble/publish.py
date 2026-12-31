"""Map P&G JobPosting fields to the website and publish one source pair."""

import datetime
import html
import html.parser
import json
import re
import zoneinfo

from common import data_source
import get_data

SOURCE = "procter-gamble"
DATE_ZONE = zoneinfo.ZoneInfo("America/New_York")
ATTRIBUTION = "Procter & Gamble official early-career listings"
DISPLAY_NAME = "Procter & Gamble US internships and early-career opportunities"
YOUTH_TITLE = re.compile(
    r"\b(?:interns?(?:ships?)?|co[ -]?ops?|graduates?|grads?|"
    r"apprentice(?:ships?)?|entry[ -]level|early[ -]careers?|"
    r"working[ -]students?|trainees?|high[ -]school[ -]work[ -]based"
    r"[ -]learning"
    r"|20\d\d[ -]first[ -]conference[ -]phd)\b", re.I
)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


class PostingMarkup(html.parser.HTMLParser):
    """Read canonical links, indexing directives and embedded JobPosting."""

    def __init__(self, read_postings=True):
        super().__init__(convert_charrefs=False)
        self.read_postings = read_postings
        self.parts = None
        self.postings = []
        self.canonicals = []
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and self.read_postings:
            if (values.get("type") or "").casefold() == "application/ld+json":
                self.parts = []
        elif tag == "link":
            if "canonical" in (values.get("rel") or "").casefold().split():
                href = values.get("href")
                if href not in self.canonicals:
                    self.canonicals.append(href)
        elif tag == "meta":
            name = (values.get("name") or "").casefold()
            if name in {"robots", "youthoppsbot", "youthopps"}:
                content = (values.get("content") or "").casefold()
                self.noindex |= bool(re.search(r"\b(noindex|none)\b", content))

    def handle_data(self, value):
        if self.parts is not None:
            self.parts.append(value)

    def handle_endtag(self, tag):
        if tag != "script" or self.parts is None:
            return
        value = json.loads("".join(self.parts))
        self.parts = None
        queue = list(value) if isinstance(value, list) else [value]
        while queue:
            node = queue.pop()
            if isinstance(node, dict):
                types = node.get("@type", [])
                if isinstance(types, str):
                    types = [types]
                if "JobPosting" in types and node not in self.postings:
                    self.postings.append(node)
                if isinstance(node.get("@graph"), list):
                    queue.extend(node["@graph"])


def embedded_job(key, document):
    # P&G embeds the current requisition even on pages without JSON-LD.
    match = re.search(r"\bphApp\.ddo\s*=\s*", document)
    if not match:
        raise ValueError(f"{key}: missing job detail")
    payload, _ = json.JSONDecoder().raw_decode(document, match.end())
    job = payload["jobDetail"]["data"]["job"]
    if (job["reqId"] != key or job["jobId"] != key
            or job["company"] != "Procter & Gamble"):
        raise ValueError(f"{key}: inconsistent publisher job identity")
    if job["postingStatus"] not in {"OPEN", "CLOSED"}:
        raise ValueError(f"{key}: unknown job status")
    return job


def parse_markup(document, read_postings=True):
    parsed = PostingMarkup(read_postings)
    parsed.feed(document)
    parsed.close()
    return parsed


def posting_for(key, url, document):
    parsed = parse_markup(document)
    if parsed.noindex:
        return None
    job = embedded_job(key, document)
    closed = job["postingStatus"] == "CLOSED"
    if closed and not any(item.get("validThrough") for item in parsed.postings):
        return {
            "closed": True, "description": job.get("description") or "",
            "datePosted": job.get("postedDate"),
        }
    if not parsed.postings:
        return {
            "title": job["title"], "datePosted": job["postedDate"],
            "description": job["description"],
            "jobLocation": [
                {"address": {
                    "addressCountry": place["country"],
                    "addressLocality": place.get("city"),
                    "addressRegion": place.get("state"),
                }} for place in job["multi_location"]
            ],
        }
    if len(parsed.postings) != 1 or len(parsed.canonicals) != 1:
        raise ValueError(f"{key}: ambiguous canonical JobPosting")
    posting = parsed.postings[0]
    employer = posting["hiringOrganization"]
    if (get_data.job_url(parsed.canonicals[0].strip()) != (key, url)
            or posting["identifier"]["value"] != key
            or employer["name"] != "Procter & Gamble"):
        raise ValueError(f"{key}: inconsistent requisition or employer")
    if employer.get("url") and (
            get_data.job_url(employer["url"].strip()) != (key, url)):
        raise ValueError(f"{key}: inconsistent employer URL")
    posting["description"] = (
        (job.get("description") or "") if closed else job["description"]
    )
    posting["closed"] = closed
    return posting


def locations_for(posting):
    places = posting["jobLocation"]
    places = places if isinstance(places, list) else [places]
    locations = set()
    if not places:
        raise ValueError("Missing workplace")
    for place in places:
        address = place["address"]
        country = address["addressCountry"]
        if isinstance(country, dict):
            country = country["name"]
        if not country.strip():
            raise ValueError("Missing workplace country")
        if country.casefold() in {
            "united states of america", "united states", "usa", "us"
        }:
            parts = [address.get("addressLocality"),
                     address.get("addressRegion"), "United States"]
            locations.add(", ".join(str(part) for part in parts if part))
    return "; ".join(sorted(locations))


def validity(value, now):
    if not value:
        return None, False
    end = datetime.datetime.fromisoformat(value)
    if end.tzinfo:
        return end.isoformat(), end <= now
    local = now.astimezone(DATE_ZONE)
    if "T" in value or " " in value:
        end = end.replace(tzinfo=local.tzinfo)
        return end.isoformat(), end <= now
    return end.date().isoformat(), end.date() < local.date()


def describe(title, plain, segment):
    category = "jobs"
    if re.search(r"\b(?:interns?(?:ships?)?|co[ -]?ops?)\b", title, re.I):
        category = "internships"
    elif re.search(r"\bconference\b", title, re.I):
        category = "other"
    elif re.search("apprentic|work[ -]based learning|trainee", title, re.I):
        category = "training"
    elif "aviation seminar" in title.casefold():
        category = "training"
    elif segment == "internships":
        category = "internships"
    summary = "Procter & Gamble lists this US early-career opportunity."
    if "aviation seminar" in title.casefold():
        summary = "P&G offers aviation training in Cincinnati."
        if "upcoming semester" in plain and "within six months" in plain:
            summary += (
                " Applicants must return to study next semester or be "
                "within six months of graduation."
            )
        if "all-expenses-paid" in plain:
            summary += " P&G covers expenses."
        if "FAA Aircraft Dispatcher Certificate" in plain:
            summary += " Applicants must hold or be pursuing an FAA aircraft "
            summary += "dispatcher certificate."
        elif "FAA pilot certificate" in plain:
            summary += " Applicants must hold or be pursuing an FAA pilot "
            summary += "certificate."
        elif "aviation maintenance certificate or degree" in plain:
            summary += (
                " Applicants must be pursuing or have recently completed "
                "an aviation maintenance certificate or degree."
            )
    elif category == "other":
        summary = (
            "Procter & Gamble accepts applications for this US recruitment "
            "conference."
        )
        if re.search(r"doctoral and postdoctoral scientists", plain, re.I):
            summary += (
                " The programme is aimed at doctoral and postdoctoral "
                "scientists."
            )
        if "doctoral degree within 0-12 months" in plain:
            summary += (
                " P&G invites candidates expecting a STEM doctorate within "
                "12 months, postdoctoral researchers and early-career PhDs."
            )
        if re.search(
            r"could leave this conference with an opportunity for an "
            r"on-site interview", plain, re.I
        ):
            summary += " Participants may be considered for an interview."
    if re.search(
        r"\bimmigration sponsorship is not available for this role\b",
        plain, re.I
    ):
        summary += (
            " The publisher says immigration sponsorship is unavailable "
            "for this role."
        )
    elif "does not sponsor candidates for nonimmigrant visas" in plain:
        summary += (
            " P&G generally does not sponsor nonimmigrant visas or "
            "permanent residency."
        )
    return category, summary


def application_deadline(posting, plain, now):
    value = posting.get("validThrough")
    if not value:
        application = re.search(
            r"\b(?:admissions basis through|apply by|applications? due by)"
            r"\s+(\d{1,2}/\d{1,2}/\d{4})\b", plain, re.I
        )
        if application:
            value = datetime.datetime.strptime(
                application[1], "%m/%d/%Y"
            ).date().isoformat()
    return validity(value, now)


def format_posting(key, url, posting, previous, now):
    old = previous.get(f"{SOURCE}-{key}")
    closed = posting.get("closed", False)
    if closed and not old:
        return None, "closed"
    description = html.unescape(posting["description"])
    text = html.unescape(re.sub(r"<[^>]*>", " ", description))
    plain = " ".join(text.split())
    if closed:
        deadline, _ = application_deadline(posting, plain, now)
        posted = posting.get("datePosted")
        if posted:
            posted = datetime.datetime.fromisoformat(posted).date().isoformat()
        return dict(old, status="closed", deadline=deadline, url=url,
                    published_at=posted), "closed"
    title = posting["title"].strip()
    if not title:
        raise ValueError(f"{key}: missing role title")
    registration = r"talent (?:community|pool)|register your interest"
    if re.match(registration, title, re.I):
        return None, "talent registration"
    if not plain:
        raise ValueError(f"{key}: missing description")
    normalized = re.sub(r"[\s_–—-]+", " ", title)
    label = re.search(
        r"Job Segmentation\s*</b>\s*</p>\s*([^<]+)", description, re.I
    )
    segment = label[1].strip().casefold() if label else ""
    if not segment and "job segmentation" in plain.casefold():
        raise ValueError(f"{key}: unreadable job segment")
    hiring = re.search(
        r"\b(?:hire (?:you )?at|looking for) (?:the )?entry[ -]level\b",
        plain, re.I
    )
    if (segment not in {"entry level", "internships"}
            and not YOUTH_TITLE.search(normalized) and not hiring):
        return None, "other roles"
    location = locations_for(posting)
    if not location:
        return None, "outside US"
    deadline, ended = application_deadline(posting, plain, now)
    if not old and data_source.near_deadline(
            {"deadline": deadline}, now, date_zone=DATE_ZONE):
        return None, "near deadline"
    category, summary = describe(title, plain, segment)
    posted = datetime.datetime.fromisoformat(posting["datePosted"]).date()
    record = {
        "id": f"{SOURCE}-{key}", "source": SOURCE,
        "source_url": get_data.SOURCE_URL,
        "title": title, "url": url, "category": category, "summary": summary,
        "status": "expired" if ended else "open" if deadline else "unknown",
        "deadline": deadline,
        "published_at": posted.isoformat(),
        "host_countries": ["US"], "eligible_countries": [],
        "location": location, "employer": "P&G", "publisher_country": "US",
        "attribution": ATTRIBUTION,
        "source_documents": [get_data.SOURCE_URL, url],
    }
    stamp = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    old = old or {}
    changed = any(old.get(field) != value for field, value in record.items())
    record.update(
        created_at=old.get("created_at", stamp),
        first_seen_at=old.get("first_seen_at", stamp),
        updated_at=stamp if changed else old.get("updated_at", stamp),
        last_seen_at=stamp, last_checked_at=stamp,
    )
    return record, "expired" if ended else "included"


def format_detail(key, url, page, previous):
    """Format one requisition, including positive evidence of withdrawal."""
    old = previous.get(f"{SOURCE}-{key}")
    if page is None:
        if old and old["url"] == url:
            return dict(old, status="closed", deadline=None)
        return None
    posting = posting_for(key, url, page)
    if posting is None:
        return None
    now = datetime.datetime.now(datetime.timezone.utc)
    record, reason = format_posting(key, url, posting, previous, now)
    print(key, reason, flush=True)
    return record


def closing_time(value):
    """Compare date-only deadlines at the start of the next local day."""
    end = datetime.datetime.fromisoformat(value)
    if end.tzinfo is None:
        end = (end + datetime.timedelta(days=1)).replace(tzinfo=DATE_ZONE)
    return end.astimezone(datetime.timezone.utc)


def safe_partial(record, previous):
    """Keep a known extension when the detail only shows an earlier period."""
    old = previous.get(record["id"])
    if not old:
        return True
    if record["status"] in {"closed", "expired"}:
        if old["url"] != record["url"]:
            return False
        if record.get("published_at") not in (None, old.get("published_at")):
            return False
    if not old.get("deadline"):
        return True
    try:
        now = datetime.datetime.now(datetime.timezone.utc)
        if old.get("status") in {"closed", "expired"} or validity(
                old["deadline"], now)[1]:
            return True
        if not record.get("deadline"):
            return False
        return closing_time(record["deadline"]) >= closing_time(
            old["deadline"]
        )
    except (ValueError, TypeError, OverflowError):
        return False


def publish(baseline, previous, records, state, message, attempt, timing):
    success = state == "success"
    if baseline is None:
        baseline = data_source.snapshot(SOURCE)
    if timing is None:
        previous = data_source.read(SOURCE, baseline, "metadata.json", {})
        timing = previous.get("timing", {})
    metadata = {
        "source": SOURCE, "display_name": DISPLAY_NAME,
        "source_url": get_data.SOURCE_URL, "website_url": get_data.WEBSITE,
        "publisher_country": "US", "attribution": ATTRIBUTION,
        "status": "success" if success else "fail", "state": state,
        "last_attempt_at": attempt, "last_checked_at": utc_now(),
        "last_success_at": (
            attempt if success else previous.get("last_success_at")
        ),
        "record_count": len(records),
        "message": message, "error": None if success else message,
        "timing": timing,
    }
    files = {"metadata.json": metadata, "data.json": records}
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=DATE_ZONE, partial=not success
    )
    print("Data revision", revision)
