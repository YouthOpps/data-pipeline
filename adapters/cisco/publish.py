"""Classify Cisco job postings and prepare the source pair."""

from collections import Counter
from datetime import datetime, time, timezone
import html
from html.parser import HTMLParser
import json
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from adapters.cisco import get_data
from common import data_source

ATTRIBUTION = "Cisco official early-career job listings"
DATE_ZONE = ZoneInfo("America/Los_Angeles")


class Node:

    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, attrs or {}, []

    def nodes(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Node):
                result.extend(child.nodes(predicate))
        return result

    def text(self):
        if self.tag in {
                "script", "style", "template", "noscript"
        } or self.attrs.get(
                "aria-hidden") == "true" or "display:none" in self.attrs.get(
                    "style", "").replace(" ", ""):
            return ""
        return " ".join(" ".join(c.text() if isinstance(c, Node) else c
                                 for c in self.children).split())


class Document(HTMLParser):
    VOID = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"
    }

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack[-1].tag == tag and tag not in self.VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)



def is_youth_vacancy(title, category):
    """Exclude management and recruitment roles for youth programmes."""
    if re.search(
            r"\b(?:internship|apprenticeship)\s+(?:program(?:me)?\s+)?"
            r"(?:manager|director|lead|recruiter|coordinator)\b",
            title, re.I):
        return False
    placement = re.search(
        r"\b(?:intern|internship|apprentice|apprenticeship|co[ -]op)\b", title,
        re.I)
    if placement:
        return category == "Internships, Apprenticeships, and Co-Ops"
    if re.search(
            r"\b(?:senior|staff|principal|lead|head|director|manager|"
            r"recruiter)\b",
            title, re.I):
        return False
    return bool(re.search(
        r"\b(?:graduate|new[ -]grad(?:uate)?)\b", title, re.I))


def timestamp(value, field):
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise ValueError("Unsupported Cisco " + field)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise ValueError("Invalid Cisco calendar date") from error
        return value
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            raise ValueError()
    except ValueError as error:
        raise ValueError("Unsupported Cisco " + field) from error
    return stamp.isoformat().replace("+00:00", "Z")


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def job_postings(document):
    """Inspect JSON-LD nodes and explicit graphs, never arbitrary subobjects."""
    nodes = document if isinstance(document, list) else [document]
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("Invalid Cisco structured node")
        types = node.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if not isinstance(types, list) or not all(
                isinstance(value, str) for value in types):
            raise ValueError("Invalid Cisco structured type")
        if any(value in {"JobPosting", "https://schema.org/JobPosting",
                         "http://schema.org/JobPosting"} for value in types):
            yield node
        if "@graph" in node:
            yield from job_postings(node["@graph"])


def application_detail(text):
    assignments = list(re.finditer(r"phApp\.ddo\s*=\s*", text))
    if len(assignments) != 1:
        return {}
    try:
        payload = json.JSONDecoder().raw_decode(text[assignments[0].end():])[0]
        detail = payload["jobDetail"]
    except (ValueError, KeyError, TypeError):
        return {}
    return detail if isinstance(detail, dict) else {}


def excluded(card, deadline, reason):
    """Supersede a prior deadline even when the current role is ineligible."""
    if card["prior"]:
        return dict(card["prior"], deadline=deadline, status="closed"), reason
    return None, reason


def us_locations(job):
    locations = job.get("jobLocation")
    locations = locations if isinstance(locations, list) else [locations]
    if not locations:
        raise ValueError("Cisco job country is unassessed")
    result = []
    for location in locations:
        if not isinstance(location, dict) or not isinstance(
                location.get("address"), dict):
            raise ValueError("Cisco job address missing")
        address = location["address"]
        country = address.get("addressCountry")
        if isinstance(country, dict):
            country = country.get("name")
        if not isinstance(country, str) or not country.strip():
            raise ValueError("Cisco job country is unassessed")
        if country not in {
                "United States of America", "United States", "US", "USA"
        }:
            continue
        parts = [address.get(k) for k in ("addressLocality", "addressRegion")]
        if any(v is not None and not isinstance(v, str) for v in parts):
            raise ValueError("Cisco job locality is malformed")
        result.append(", ".join([v for v in parts if v] + ["United States"]))
    return result


def parse_detail(text, card, now):
    root = Document(text).root
    job = None
    fingerprint = None
    for node in root.nodes(lambda n: n.tag == "script"):
        mime = (node.attrs.get("type") or "").partition(";")[0].strip().lower()
        if mime != "application/ld+json":
            continue
        raw = "".join(c for c in node.children if isinstance(c, str))
        try:
            document = json.loads(raw, object_pairs_hook=unique_fields)
            for item in job_postings(document):
                encoded = json.dumps(item, sort_keys=True, allow_nan=False)
                if fingerprint is not None and encoded != fingerprint:
                    raise ValueError("Conflicting Cisco JobPosting objects")
                job, fingerprint = item, encoded
        except (ValueError, TypeError) as error:
            raise ValueError("Invalid Cisco structured data") from error
    detail = application_detail(text)
    current = detail.get("data", {}).get("job")
    if (not isinstance(current, dict) or
            str(current.get("jobId")) != card["id"] or
            str(current.get("reqId")) != card["id"] or current.get("jobSeqNo")
            != "CISCISGLOBAL" + card["id"] + "EXTERNALENGLOBAL"):
        raise ValueError(f"Missing application identity for {card['id']}")
    if job is None:
        if card["pending"]:
            raise ValueError("Unresolved Cisco search location")
        if current.get("postingStatus") == "CLOSED":
            return excluded(card, None, "closed")
        raise ValueError(f"Missing JobPosting for {card['id']}")
    identifier = job.get("identifier")
    if (not isinstance(identifier, dict) or
            identifier.get("name") != "Cisco" or
            str(identifier.get("value")) != card["id"]):
        raise ValueError("Cisco job identifier differs from inventory")
    employer = job.get("hiringOrganization")
    if (not isinstance(employer, dict) or employer.get("name") != "Cisco" or
            get_data.canonical_job(employer.get("url", "")) != card["id"]):
        raise ValueError(
            "Cisco structured employer or detail identity changed")
    title = job.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Missing Cisco job title")
    if (detail.get("status") != 200 or detail.get("hits") != 1 or
            detail.get("totalHits") != 1 or
            current.get("title") != title):
        raise ValueError("Cisco current application identity differs")
    if card["pending"]:
        card["locations"] = us_locations(job)
    deadline = timestamp(job.get("validThrough"), "closing date")
    posted = timestamp(job.get("datePosted"), "posting date")
    card["posted"] = posted
    if current.get("postingStatus") == "CLOSED":
        return excluded(card, deadline, "not-open-current-application")
    if expired(deadline, now):
        if card["prior"]:
            return dict(card["prior"], deadline=deadline,
                        status="expired"), "expired"
        return None, "expired"
    if current.get("postingStatus") != "OPEN":
        raise ValueError("Unassessed Cisco posting status")
    generic = not is_youth_vacancy(title, job.get("occupationalCategory"))
    if generic and not card["entry"] and not card["prior"]:
        return None, "title-signal-not-confirmed-youth-role"
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Cisco eligibility description missing")
    plain = Document(html.unescape(description)).root.text()
    if re.search(
            r"\b(?:this |the )?(?:exact )?(?:role|position|job) "
            r"(?:may not be|is not) (?:currently )?open\b|"
            r"\b(?:future|potential) opportunities only\b|"
            r"^potential job opportunities\b|"
            r"\bthis (?:posting|listing|advertisement) "
            r"(?:is (?:to advertise|for|about)|advertises) "
            r"potential job opportunities\b|"
            r"^(?:join|register for) (?:our |the )?talent "
            r"(?:community|pool)\b",
            plain, re.I):
        return excluded(card, deadline, "potential-only-registration")
    apply = urlsplit(current.get("applyUrl", ""))
    if (apply.scheme != "https" or
            apply.hostname != "cisco.wd5.myworkdayjobs.com" or apply.username or
            apply.password or apply.port or apply.query or apply.fragment or
            not apply.path.startswith("/Cisco_Careers/job/") or
            not apply.path.endswith("_" + card["id"] + "/apply")):
        raise ValueError(
            "Cisco application action missing or identity changed")
    # Inspect the advertised action only; no request is made to Workday.
    locations = card["locations"] if card["pending"] else us_locations(job)
    if not locations:
        return excluded(card, deadline, "outside-united-states")
    if generic and not card["entry"]:
        prior = card["prior"]
        # Preserve prior eligibility while the entry search is inconclusive.
        extension = None
        if (posted and posted == prior.get("published_at") and deadline and
                prior.get("deadline") and
                closing_time(deadline) > closing_time(prior["deadline"])):
            extension = dict(prior, deadline=deadline, status="open")
        return extension, "unresolved-entry-level-evidence"
    category = "internships" if re.search(r"\b(intern|internship|co[ -]op)\b",
                                          title, re.I) else "training"
    record = {
        "id": "cisco-" + card["id"],
        "source": "cisco",
        "source_url": get_data.SOURCE_URL,
        "title": title,
        "url": card["url"],
        "category": category,
        "summary": (
            "Cisco advertises this early-career vacancy in the United States. "
            "Check the original listing for degree, enrollment and "
            "work-authorization requirements."
        ),
        "status": "open",
        "deadline": deadline,
        "published_at": posted,
        "host_countries": ["US"],
        "eligible_countries": [],
        "location": "; ".join(sorted(set(locations))),
        "employer": "Cisco",
        "publisher_country": "US",
        "attribution": ATTRIBUTION,
        "source_documents": [card["url"]],
    }
    if card["sitemap"]:
        record["source_documents"].insert(0, get_data.SOURCE_URL)
    if card["entry"]:
        record["source_documents"].append(get_data.ENTRY_URL)
        if generic:
            record["category"] = "jobs"
            record["summary"] = (
                "Cisco lists this US role under entry-level jobs. "
                "Check the listing for qualifications and availability."
            )
        if re.search(r"\bPhD\s*\+\s*0 years\b", plain, re.I):
            record["summary"] = (
                "Cisco lists this US role under entry-level jobs. "
                "The PhD track requires no prior years of related experience. "
                "Check the listing for other qualifications and availability."
            )
    return record, "included-us-vacancy"


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")


def closing_time(value):
    cutoff = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if cutoff.tzinfo is None:
        cutoff = datetime.combine(cutoff.date(), time.max, DATE_ZONE)
    return cutoff


def expired(value, now):
    return bool(value) and closing_time(value) <= now


def format_records(inventory, previous, records=None, periods=None):
    """Use one cutoff and keep original discovery and content change times."""
    details, pending, missing_us = inventory
    recovered = set()
    checked = utc_now()
    now = datetime.fromisoformat(checked.replace("Z", "+00:00"))
    old = {row["id"]: row for row in previous}
    counts = Counter()
    if records is None:
        records = []
    if periods is None:
        periods = {}
    errors = []
    for key, (url, text, entry, sitemap) in sorted(details.items()):
        prior = old.get("cisco-" + key, {})
        card = {"id": key, "url": url, "entry": entry, "prior": prior,
                "sitemap": sitemap, "pending": key in pending}
        try:
            record, reason = parse_detail(text, card, now)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError,
                RecursionError, AssertionError) as error:
            print("Cisco classification", key, type(error).__name__, flush=True)
            errors.append(key)
            continue
        if key in pending and card["locations"]:
            recovered.add(key)
        counts[reason] += 1
        if reason == "unresolved-entry-level-evidence":
            errors.append(key)
        if not record:
            continue
        same = all(prior.get(k) == v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", checked),
            first_seen_at=prior.get("first_seen_at", checked),
            updated_at=prior.get("updated_at", checked) if same else checked,
            last_seen_at=checked,
            last_checked_at=checked,
        )
        periods[record["id"]] = card.get("posted")
        records.append(record)
    print("Classified", len(details), dict(counts), "retained", len(records))
    if errors:
        raise ValueError(f"Unresolved Cisco classifications: {len(errors)}")
    if missing_us is not None and len(recovered) != missing_us:
        print("Cisco US location checks", sorted(recovered),
              "expected", missing_us)
        raise ValueError("Unreconciled Cisco US location coverage")
    return records


def newer_posting(posted, previous):
    """Require a strictly later posting before accepting a new period."""
    if not posted or not previous:
        return False
    try:
        current = datetime.fromisoformat(posted)
        prior = datetime.fromisoformat(previous)
        if current.tzinfo is None or prior.tzinfo is None:
            return current.date() > prior.date()
        return current > prior
    except (TypeError, ValueError, OverflowError):
        return False


def verified_subset(records, previous, periods):
    """Require matching period evidence before removing a prior posting."""
    old = {row["id"]: row for row in previous}
    verified = []
    for row in records:
        prior = old.get(row["id"])
        if prior:
            posted = periods[row["id"]]
            deadline = prior.get("deadline")
            if row["status"] != "open":
                if (not posted or posted != prior.get("published_at") or
                        deadline != row.get("deadline")):
                    continue
            elif (deadline and row.get("deadline") != deadline and
                  not newer_posting(posted, prior.get("published_at"))):
                # A stale alias can still advertise the original deadline.
                try:
                    if not row.get("deadline") or expired(
                            row["deadline"], closing_time(deadline)):
                        continue
                except (TypeError, ValueError, OverflowError):
                    print("Unresolved prior Cisco deadline", row["id"])
                    continue
        verified.append(row)
    return verified


def publish(result):
    """Submit verified progress and report incomplete coverage to Actions."""
    previous = result["previous"]
    state = result["state"]
    success = state == "success"
    checked = result["checked"]
    message = result["message"]
    records = result["records"]
    metadata = {
        "source": "cisco",
        "display_name": "Cisco US early-career vacancies",
        "source_url": get_data.SOURCE_URL,
        "website_url": get_data.WEBSITE_URL,
        "publisher_country": "US",
        "attribution": ATTRIBUTION,
        "status": "success" if success else "fail",
        "state": state,
        "last_attempt_at": checked,
        "last_success_at": checked if success else previous.get(
            "last_success_at"),
        "last_checked_at": checked,
        "record_count": len(records),
        "message": message,
        "error": None if success else message,
        "timing": result["timing"],
    }
    files = {"metadata.json": metadata, "data.json": records}
    revision = data_source.commit(
        "cisco", result["baseline"], files, date_zone=DATE_ZONE,
        partial=not success)
    print("Cisco data-source revision", revision)
    if not success:
        raise RuntimeError(f"{state}: {message}")
    print("Cisco published records", files["metadata.json"]["record_count"])
