"""Format NASA's standing programme and publish the source pair."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import unescape
import re

from common import data_source, timing
from get_data import PATHWAYS, URL, WEBSITE

SOURCE = "us-nasa-internships"


def text(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def calendar(section, checked):
    """Keep only future application dates, using NASA's stated offsets."""
    dates = []
    labels = re.findall(
        r"((?:Spring|Summer|Fall|Autumn|Winter) \d{4}) "
        r"Application Deadline\s*:\s*(\w+ \d{1,2}, \d{4})"
        r"(?: \((\d{1,2}:\d{2}) ([ap])\.m\. (EST|EDT)\))?",
        section, re.I,
    )
    if len(labels) != len(re.findall(r"application deadline", section, re.I)):
        raise ValueError("Unreadable NASA application deadline")
    for session, day, clock, meridiem, zone in labels:
        date = datetime.strptime(day, "%B %d, %Y")
        if clock:
            offset = -5 if zone.upper() == "EST" else -4
            closing = datetime.strptime(
                f"{day} {clock} {meridiem}M", "%B %d, %Y %I:%M %p"
            ).replace(tzinfo=timezone(timedelta(hours=offset)))
            label = f"{day} at {clock} {meridiem}.m. {zone}"
        else:
            closing = date.replace(tzinfo=data_source.LATEST_DAY) + timedelta(
                days=1, microseconds=-1
            )
            label = day
        if closing >= checked:
            dates.append(f"{session} by {label}")
    return dates


def summary(topics, checked):
    html = topics[URL]["content"]["rendered"]
    sections = re.split(r"<h2\b[^>]*>", html)
    ostem = next(text(s) for s in sections if text(s).startswith("OSTEM"))
    rows = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.S):
        cells = re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S)
        if len(cells) == 3:
            label, first, second = map(text, cells)
            rows[label] = (first, second)
    if rows["Citizenship"] != ("U.S. Citizen", "U.S. Citizen"):
        raise ValueError("NASA citizenship requirements changed")
    gateway, jobs = rows["Application System"]
    gpa = [value.split()[0] for value in rows["GPA"]]
    paid = "paid " if "paid internships" in ostem.lower() else ""
    result = (
        f"NASA offers {paid}internships for U.S. citizens. "
        f"OSTEM students work on short-term projects and apply via {gateway} "
        f"(GPA {gpa[0]}). Pathways prepares students for federal careers "
        f"and accepts applications via {jobs} (GPA {gpa[1]})."
    )
    dates = calendar(ostem, checked)
    if dates:
        result += " OSTEM deadlines: " + "; ".join(dates) + "."
    pathways = topics[PATHWAYS]["content"]["rendered"]
    section = next(
        text(s) for s in re.split(r"<h[1-3]\b[^>]*>", pathways)
        if text(s).startswith("Pathways Opportunities")
    )
    dates = calendar(section, checked)
    if dates:
        result += " Pathways deadlines: " + "; ".join(dates) + "."
    elif "will be posted" in section:
        result += " Pathways dates and positions will be announced."
    if len(result) > 600:
        raise ValueError("NASA programme summary exceeds website limit")
    return result


def stamp(value):
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def format_records(topics, previous, checked):
    topic = topics[URL]
    now = stamp(checked)
    identity = sha256(f"{SOURCE}|{URL}".encode()).hexdigest()[:24]
    old = next((r for r in previous if r["url"] == URL), {})
    record = {
        "id": old.get("id", identity),
        "title": text(topic["title"]["rendered"]) + " - NASA",
        "url": URL,
        "source": SOURCE,
        "source_url": URL,
        "published_at": stamp(datetime.fromisoformat(
            topic["date_gmt"]
        ).replace(tzinfo=timezone.utc)),
        "summary": summary(topics, checked),
        "tags": ["programme-overview"],
        "location": None,
        "deadline": None,
        "language": "en",
        "category": "internships",
        "categories": ["internships"],
        "kind": "programme-overview",
        "host_countries": [],
        "eligible_countries": ["US"],
        "publisher_country": "US",
        "status": "unknown",
        "classification": {
            "method": "editorial-review",
            "status": "classified",
            "evidence": [URL, PATHWAYS],
        },
    }
    changed = any(old.get(k) != v for k, v in record.items())
    record.update(
        created_at=old.get("created_at", now),
        first_seen_at=old.get("first_seen_at", now),
        updated_at=now if changed else old.get("updated_at", now),
        last_seen_at=now,
        last_checked_at=now,
    )
    return [record]


def publish(result, budget):
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    metadata = data_source.read(SOURCE, baseline, "metadata.json", {})
    timing.apply(budget, metadata.get("timing", {}))
    metadata.update(
        display_name="NASA", source=SOURCE, source_url=URL,
        website_url=WEBSITE, language="en", publisher_country="US",
        publisher_type="public-institution", timing=timing.snapshot(budget),
        last_attempt_at=result["attempt"],
    )
    files = {"metadata.json": metadata}
    state = result["state"]
    message = result["message"]
    if state == "success":
        try:
            records = format_records(
                result["topics"], previous, datetime.now(timezone.utc)
            )
        except (KeyError, ValueError, TypeError, StopIteration) as error:
            state = "failed"
            message = f"NASA formatting failed ({type(error).__name__})"
        else:
            files["data.json"] = records
            checked = records[0]["last_checked_at"]
            metadata.update(last_success_at=checked, last_checked_at=checked)
            message = f"Read {len(result['topics'])} topics"
    success = state == "success"
    metadata.update(
        state=state, status="success" if success else "fail",
        record_count=len(files.get("data.json", previous)),
        message=message, error=None if success else message,
    )
    if success:
        print(data_source.commit(
            SOURCE, baseline, files, date_zone=data_source.LATEST_DAY
        ))
        print(
            f"{state}: {metadata['message']} ({metadata['record_count']} records)"
        )
        return
    print(f"{state}: {message}")
    if metadata.get("last_success_at"):
        print(data_source.commit(SOURCE, baseline, files))
    raise SystemExit(1)
