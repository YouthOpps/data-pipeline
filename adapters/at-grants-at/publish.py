"""Format the reconciled grants.at index and publish its source pair."""

import base64
import datetime
import html.parser
import re
import zoneinfo

from common import data_source
import get_data

SOURCE = "at-grants-at"
ATTRIBUTION = "Source: grants.at / OeAD (© OeAD)"
FH_EVIDENCE = "Call deadline and prior acceptance: " + get_data.FAQ


def timestamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def clean(value):
    text = " ".join(html.unescape(value).split())
    if not text or re.search(r"<[^>]+>", text):
        raise ValueError("Invalid STIMA text")
    return text


class FAQText(html.parser.HTMLParser):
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
        r"\bdeadline\b.{0,100}?(\d{4})\s*/\s*(\d{4}|\d{2})\b"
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
    closing = datetime.datetime.strptime(
        f"{month} {day} {year} {hour}:{minute}", "%B %d %Y %H:%M"
    )
    offset = 1 if zone.upper() == "CET" else 2
    zone = datetime.timezone(datetime.timedelta(hours=offset))
    closing = closing.replace(tzinfo=zone)
    utc = closing.astimezone(datetime.timezone.utc)
    record["deadline"] = utc.isoformat().replace("+00:00", "Z")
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
    record["classification"]["evidence"].append(FH_EVIDENCE)


CLOSED = re.compile(
    r"(?:[-–—]\s*|\()(?:discontinued|closed|terminated|expired)"
    r"(?:\s*\))?(?:\s*\([^)]*\))?$", re.I
)


def format_record(identifier, native, facts, labels):
    title, institution = facts
    record = {
        "id": identifier, "title": title,
        "url": get_data.SOURCE_URL + "?=" + native,
        "source": SOURCE, "source_url": get_data.SOURCE_URL,
        "published_at": None,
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
    return record


class Inventory:
    """Keep finished programmes available even if a later request stops."""

    def __init__(self, previous):
        self.prior = {item["id"]: item for item in previous}
        self.categories = {}
        self.combined = set()
        self.parts = set()
        self.programmes = {}
        self.records = {}
        self.failures = []
        self.invalid = set()
        self.fh = {}

    def category(self, item):
        key = item.get("ID") if isinstance(item, dict) else None
        try:
            if type(key) is not int or key <= 0:
                raise ValueError
            label = clean(item["T"])
            if self.categories.setdefault(key, label) != label:
                self.categories[key] = None
                raise ValueError
        except (KeyError, ValueError, AttributeError, TypeError):
            self.failures.append("Invalid STIMA category")

    def add(self, row, partition):
        identifier = None
        try:
            number, group = row["StipFoeID"], row["HZGID"]
            if (type(number) is not int or number <= 0
                    or type(group) is not int or group < 0):
                raise ValueError
            identifier = f"{SOURCE}-{number}-{group}"
            if identifier in self.invalid:
                return
            category = row["FoerderArtID"]
            label = clean(row["FoerderArtText"])
            if (type(category) is not int
                    or partition is not None and partition != category
                    or label != self.categories[category]):
                raise ValueError
            title = clean(row["StipName"])
            facts = title, " ".join(row.get("PubOrgName", "").split())
            known, keys = self.programmes.setdefault(identifier, (facts, set()))
            if facts != known:
                raise ValueError
            target = self.combined if partition is None else self.parts
            target.add((identifier, category))
            if category in keys:
                return
            keys.add(category)
            labels = [self.categories[key] for key in sorted(keys)]
            native = base64.b64encode(f"{number}_{group}_0".encode()).decode()
            record = format_record(identifier, native, facts, labels)
            old = self.prior.get(identifier, {})
            evidence = old.get("classification", {}).get("evidence", [])
            if (re.search(r"Ernst Mach.*Fachhochschule", title, re.I)
                    or FH_EVIDENCE in evidence):
                self.fh[identifier] = record
            else:
                self.save(record)
        except (KeyError, ValueError, TypeError, AttributeError) as error:
            self.failures.append(
                f"Invalid or conflicting STIMA row {identifier} "
                f"({type(error).__name__})"
            )
            if identifier:
                self.invalid.add(identifier)
                self.records.pop(identifier, None)
                self.fh.pop(identifier, None)

    def apply_faq(self, html):
        if len(self.fh) != 1:
            raise ValueError("Ambiguous Ernst Mach FH programme")
        record = next(iter(self.fh.values()))
        apply_faq(record, html)
        self.save(record)

    def save(self, record):
        identifier = record["id"]
        old = self.prior.get(identifier, {})
        title = record["title"]
        deadline = old.get("deadline")
        if deadline:
            current = record["deadline"]
            prior = datetime.datetime.fromisoformat(deadline)
            if prior.tzinfo is None:
                vienna = zoneinfo.ZoneInfo("Europe/Vienna")
                prior = prior.replace(tzinfo=vienna)
                prior += datetime.timedelta(days=1)
            if not current or datetime.datetime.fromisoformat(current) < prior:
                raise ValueError("Unconfirmed earlier deadline")
        if CLOSED.search(title):
            if not old:
                return
            if (CLOSED.sub("", title).strip() != old["title"]
                    or deadline and deadline != record["deadline"]):
                raise ValueError("Unconfirmed closure period")
            record["status"] = "closed"
        if len(record["summary"]) > 600:
            raise ValueError("Summary exceeds site limit")
        checked = timestamp()
        unchanged = all(old.get(k) == v for k, v in record.items())
        unchanged &= ("institution" in old) == ("institution" in record)
        record.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            updated_at=old.get("updated_at", checked) if unchanged else checked,
            last_seen_at=checked, last_checked_at=checked,
        )
        self.records[identifier] = record


def admission_records(result, now, zone):
    """Check new calls by Vienna day without changing their closing instant."""
    existing = set(result["existing"])
    for row in result["records"]:
        if row["id"] not in existing and row["deadline"]:
            closing = datetime.datetime.fromisoformat(row["deadline"])
            day = row["deadline"]
            if closing.tzinfo is not None:
                day = closing.astimezone(zone).date().isoformat()
            if data_source.near_deadline({"deadline": day}, now, zone):
                continue
        yield row


def publish(result):
    """Submit verified rows and run expiry cleanup on every attempt."""
    metadata = result["previous"]
    state = result["state"]
    success = state == "success"
    attempt = result["attempt"]
    metadata.update(
        display_name="OeAD", source=SOURCE, name="grants.at / OeAD",
        source_url=get_data.SOURCE_URL, website_url="https://grants.at/",
        language="und", publisher_country="AT",
        publisher_type="public-institution", attribution=ATTRIBUTION,
        status="success" if success else "fail", state=state,
        last_attempt_at=attempt, last_checked_at=timestamp(),
        message=result["message"], error=None if success else result["message"],
    )
    if result["timing"] is not None:
        metadata["timing"] = result["timing"]
    if success:
        metadata["last_success_at"] = attempt
    zone = zoneinfo.ZoneInfo("Europe/Vienna")
    now = datetime.datetime.now(datetime.timezone.utc)
    records = list(admission_records(result, now, zone))
    files = {"metadata.json": metadata, "data.json": records}
    revision = data_source.commit(
        SOURCE, result["baseline"], files,
        date_zone=zone, partial=not success,
    )
    print("Publication", revision, state)
    if not success:
        raise SystemExit(result["message"])
