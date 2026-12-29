"""Format the reconciled grants.at index and publish its source pair."""

import base64
from datetime import datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
import re
from zoneinfo import ZoneInfo

from common import data_source
from get_data import FAQ, FH, SOURCE_URL

SOURCE = "at-grants-at"
ATTRIBUTION = "Source: grants.at / OeAD (© OeAD)"


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def clean(value):
    text = " ".join(unescape(value).split())
    if not text or re.search(r"<[^>]+>", text):
        raise ValueError("Invalid STIMA text")
    return text


def partition(rows, categories):
    if not isinstance(rows, list):
        raise ValueError("Expected STIMA result array")
    result = {}
    for row in rows:
        key = row["StipFoeID"], row["HZGID"], row["FoerderArtID"]
        if (any(type(n) is not int or n < 0 for n in key)
                or not key[0]
                or clean(row["FoerderArtText"]) != categories[key[2]]):
            raise ValueError("Invalid STIMA result")
        title = clean(row["StipName"])
        institution = " ".join(row.get("PubOrgName", "").split())
        facts = title, institution
        if result.setdefault(key, facts) != facts:
            raise ValueError("Conflicting STIMA results")
    return result


class FAQText(HTMLParser):
    """Read FAQ prose, including collapsed answers."""

    def __init__(self):
        super().__init__()
        self.text = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template", "nav", "footer", "aside"}:
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template", "nav", "footer", "aside"}:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.text.append(data)


def apply_faq(record, html):
    """Use the exchange call's explicit academic year and closing instant."""
    parser = FAQText()
    parser.feed(html)
    parser.close()
    text = " ".join(" ".join(parser.text).split())
    matches = set(re.findall(
        r"\bdeadline\b.{0,100}?(\d{4})\s*/\s*(\d{2}|\d{4})"
        r".{0,30}?([A-Za-z]+) (\d{1,2})(?:st|nd|rd|th)?,?\s*"
        r"(\d{4}),?\s*(\d{2}):(\d{2})\s*\(?(CET|CEST)\b",
        text, re.I,
    ))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous Ernst Mach FH deadline")
    start, end, month, day, year, hour, minute, zone = matches.pop()
    following = str(int(start) + 1)
    if start != year or end not in (following, following[-2:]):
        raise ValueError("Inconsistent Ernst Mach FH academic year")
    closing = datetime.strptime(
        f"{month} {day} {year} {hour}:{minute}", "%B %d %Y %H:%M"
    )
    offset = 1 if zone.upper() == "CET" else 2
    closing = closing.replace(tzinfo=timezone(timedelta(hours=offset)))
    record["deadline"] = closing.astimezone(timezone.utc).isoformat().replace(
        "+00:00", "Z"
    )
    record["host_countries"] = ["AT"]
    semesters = re.search(r"bachelor.{0,100}?(\d+) semesters", text, re.I)
    age = re.search(r"maximum age\D{0,15}(\d+)", text, re.I)
    if not (semesters and age and re.search(
        r"master.{0,80}bachelor.{0,100}countries of origin", text, re.I
    ) and re.search(r"accepted as exchange", text, re.I)):
        raise ValueError("Unverified Ernst Mach FH eligibility")
    record["summary"] = (
        f"Funding for a {start}/{following} exchange or visiting stay at an "
        "Austrian university of applied sciences. Applicants must study for "
        "a bachelor's or master's degree at a university in an eligible "
        "country of origin and secure acceptance from an Austrian host. "
        f"Bachelor's students need {semesters[1]} completed semesters. "
        f"The maximum age is {age[1]}."
    )
    record["classification"]["evidence"].append(
        "Call deadline and prior acceptance: " + FAQ
    )
    return closing


def format_records(data, previous, checked):
    categories, rows, parts, faq = data
    categories = {key: clean(value) for key, value in categories.items()}
    combined = partition(rows, categories)
    if not combined:
        raise ValueError("Empty STIMA search without programme evidence")
    verified = {}
    for key in categories:
        verified.update(partition(parts[key], {key: categories[key]}))
    if combined != verified:
        raise ValueError("STIMA inventory differs from category union")
    programmes = {}
    for (number, group, category), facts in sorted(combined.items()):
        entry = programmes.setdefault((number, group), (facts, []))
        if entry[0] != facts:
            raise ValueError("Conflicting programme details")
        entry[1].append(categories[category])

    prior = {item["id"]: item for item in previous}
    records = []
    for (number, group), ((title, institution), labels) in programmes.items():
        native = base64.b64encode(f"{number}_{group}_0".encode()).decode()
        identifier = f"{SOURCE}-{number}-{group}"
        old = prior.get(identifier, {})
        closed = re.search(
            r"(?:[-–—]\s*|\()(?:discontinued|closed|terminated|expired)"
            r"(?:\s*\))?(?:\s*\([^)]*\))?$", title, re.I
        )
        if closed:
            print("Closed", identifier)
            if not old or ((number, group) != FH and not old.get("deadline")):
                continue
        record = {
            "id": identifier, "title": title, "url": SOURCE_URL + "?=" + native,
            "source": SOURCE, "source_url": SOURCE_URL, "published_at": None,
            "summary": (
                "Funding programme listed in grants.at. Categories: "
                + "; ".join(labels)
                + ". Check the original publisher for current application "
                "conditions."
            ),
            "tags": labels, "location": None, "deadline": None,
            "language": "und", "category": "grants", "categories": ["grants"],
            "kind": "programme-overview", "host_countries": [],
            "eligible_countries": [], "publisher_country": "AT",
            "status": "unknown", "summary_language": "en",
            "classification": {
                "method": "publisher-funding-index", "status": "classified",
                "evidence": ["Funding category: " + label for label in labels],
            },
        }
        if institution:
            record["institution"] = institution
        if closed:
            record["status"] = "expired"
            record["deadline"] = old.get("deadline")
        if (number, group) == FH:
            closing = apply_faq(record, faq)
            if closing <= datetime.fromisoformat(checked):
                print("Expired", identifier, record["deadline"])
                if identifier not in prior:
                    continue
                record["status"] = "expired"
        if len(record["summary"]) > 600:
            raise ValueError("Summary exceeds site limit")
        unchanged = all(old.get(key) == value for key, value in record.items())
        unchanged &= ("institution" in old) == ("institution" in record)
        record.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            updated_at=old.get("updated_at", checked) if unchanged else checked,
            last_seen_at=checked, last_checked_at=checked,
        )
        records.append(record)
    print("Programmes", len(programmes), "Submitted", len(records))
    return records


def publish(result):
    """Only replace data after a complete refresh."""
    metadata = result["previous"]
    state = result["state"]
    success = state == "success"
    if not success and not metadata.get("last_success_at"):
        raise SystemExit(result["message"])
    attempt = result["attempt"]
    metadata.update(
        display_name="OeAD", source=SOURCE, name="grants.at / OeAD",
        source_url=SOURCE_URL, website_url="https://grants.at/",
        language="und", publisher_country="AT",
        publisher_type="public-institution", attribution=ATTRIBUTION,
        status="success" if success else "fail", state=state,
        last_attempt_at=attempt, last_checked_at=timestamp(),
        message=result["message"], error=None if success else result["message"],
        timing=result["timing"],
    )
    files = {"metadata.json": metadata}
    if success:
        records = result["records"]
        metadata.update(last_success_at=attempt, record_count=len(records))
        files["data.json"] = records
    revision = data_source.commit(
        SOURCE, result["baseline"], files,
        date_zone=ZoneInfo("Europe/Vienna") if success else None,
    )
    print("Published", revision, state, metadata["record_count"])
    if not success:
        raise SystemExit(result["message"])
