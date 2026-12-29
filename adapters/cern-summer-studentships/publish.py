"""Map CERN application details to the website input."""

from datetime import datetime, timezone
import re

from .get_data import ALLOWANCE, DEADLINE, ENTRY, HOST_ZONE, START, finish
from .get_data import REFERENCE, read_page

SOURCE = "cern-summer-studentships"


def facts(call, body):
    """Check the advertised cycle against the application page."""
    page = read_page(body)
    text = finish(page.vacancy)
    references = {match.group() for match in REFERENCE.finditer(text)}
    if page.titles[:1] != [call.title] or references != {call.reference}:
        raise ValueError(f"Conflicting detail for {call.reference}")
    closed = re.search(r"\b(?:applications? (?:are |is )?closed|"
                       r"no longer accepting applications)\b", text, re.I)
    dates = set(DEADLINE.findall(text))
    if closed and not dates:
        print("Closed", call.reference)
        return None
    starts = set(START.findall(text))
    if len(dates) > 1 or len(starts) > 1:
        raise ValueError(f"Conflicting dates for {call.reference}")
    deadline = None
    if dates:
        day, hour = dates.pop()
        deadline = datetime.strptime(f"{day} {hour}", "%d/%m/%Y %H:%M")
        deadline = deadline.replace(tzinfo=HOST_ZONE)
    elif re.search(r"\b(?:before|deadline|closing date)\s*:?\s*\d", text, re.I):
        raise ValueError(f"Unreadable deadline for {call.reference}")
    start = None
    if starts:
        start = datetime.strptime(starts.pop(), "%d/%m/%Y").date()
        if start.year != call.year or (deadline and deadline.date() >= start):
            raise ValueError(f"Conflicting cycle for {call.reference}")
    if not closed and not re.search(r"\bapply now\b", text, re.I):
        raise ValueError(f"Missing application for {call.reference}")

    track = ("research and technical projects" if call.programme == "SUMM"
             else "computing research projects")
    summary = f"CERN summer studentship in Geneva for {track}."
    amounts = set(ALLOWANCE.findall(text))
    if len(amounts) == 1:
        summary += (f" The official call lists a net allowance of CHF "
                    f"{amounts.pop()} per calendar day.")
    eligibility = text.casefold().replace("’", "'")
    if (re.search(r"\bbachelor(?:'s)? or master(?:'s)? student", eligibility)
            and re.search(r"\b(?:6|six) semesters", eligibility)
            and re.search(r"\bremain (?:enrolled|registered)", eligibility)):
        summary += (" Applicants need bachelor's or master's studies, "
                    "six semesters and continued enrolment.")
    if "member and non-member state" in call.title.casefold():
        summary += (" CERN lists applications from both member and "
                    "non-member states.")
    return deadline, start, summary, bool(closed)


def format_records(details, previous, checked):
    """Preserve identity and update timestamps only when facts change."""
    old = {item["id"]: item for item in previous}
    stamp = checked.astimezone(timezone.utc).isoformat(timespec="seconds")
    records = []
    for call, body in details:
        result = facts(call, body)
        if result is None:
            continue
        deadline, start, summary, closed = result
        identifier = f"{SOURCE}-{call.reference.lower()}"
        prior = old.get(identifier, {})
        expired = closed or (deadline is not None and checked >= deadline)
        if expired and not prior:
            print("Excluded expired", call.reference)
            continue
        record = {
            "id": identifier,
            "title": call.title,
            "source": SOURCE,
            "source_url": ENTRY,
            "url": call.url,
            "summary": summary,
            "category": "internships",
            "categories": ["internships"],
            "kind": "opportunity",
            "location": "Geneva, Switzerland",
            "host_countries": ["CH"],
            "eligible_countries": [],
            "publisher_country": "CH",
            "attribution": "CERN Careers",
            "published_at": None,
            "language": "en",
            "summary_language": "en",
            "status": "expired" if expired else ("open" if deadline else "unknown"),
            "deadline": (deadline.astimezone(timezone.utc).isoformat()
                         if deadline else None),
            "start_date": start.isoformat() if start else None,
            "classification": {
                "method": "publisher-detail",
                "evidence": [ENTRY, call.url],
            },
        }
        changed = any(prior.get(k) != v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", stamp),
            first_seen_at=prior.get("first_seen_at", stamp),
            updated_at=stamp if changed else prior.get("updated_at", stamp),
            last_seen_at=stamp,
            last_checked_at=stamp,
        )
        records.append(record)
    for identifier in old.keys() - {row["id"] for row in records}:
        print("Absent from collection", identifier)
    print("Read", len(details), "Excluded", len(details) - len(records),
          "Submitted", len(records))
    return records


def metadata(previous, records, attempt, state, message, timing):
    """Keep the last successful check when collection is incomplete."""
    result = dict(
        previous, source=SOURCE, display_name="CERN Summer Studentship",
        source_url=ENTRY, website_url="https://careers.cern/",
        language="en", publisher_type="organization", publisher_country="CH",
        attribution="CERN Careers", last_attempt_at=attempt, state=state,
        message=message, timing=timing,
    )
    if state == "success":
        checked = datetime.now(timezone.utc).isoformat()
        result.update(status="success", record_count=len(records),
                      last_success_at=checked, last_checked_at=checked,
                      failure_stage=None, error=None)
    else:
        result.update(status="fail", failure_stage=message, error=message)
    return result
