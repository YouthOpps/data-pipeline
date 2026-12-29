"""Format Luxembourg opportunities and publish the source pair on Actions."""

from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from common import data_source
from get_data import CALLS, HUB, WEBSITE, one

SOURCE = "lu-luxembourg-cooperation"
DATE_ZONE = ZoneInfo("Europe/Luxembourg")
ATTRIBUTION = (
    "Luxembourg Directorate for Development Cooperation and "
    "Humanitarian Affairs"
)
CATEGORIES = {
    "directorate-internships": "internships",
    "enda-sante-internships": "internships",
    "jta": "jobs",
    "jpo": "jobs",
    "unv": "volunteering",
    "jpd": "jobs",
    "vcs": "volunteering",
}


def programme_summary(key, panel, content):
    """Summarise the current terms, falling back to the publisher's wording."""
    body = content.casefold()
    clauses = [
        n.text() for n in panel.walk()
        if n.tag in ("li", "p") and n.text() and "@" not in n.text()
    ]
    amounts = [
        line for line in clauses
        if re.search(r"€|\b(?:eur|euros?)\b", line, re.I)
    ]
    relevant = [
        line for line in clauses if re.search(
            r"€|\b(?:eur|euros?|age|years?|months?|resident|nationality|"
            r"allowance|insurance|expenses|paid|degree|experience|eligible|"
            r"eligibility|student|employee|benefits?)\b", line, re.I
        )
    ]
    relevant = amounts + [line for line in relevant if line not in amounts]
    fallback = " ".join(relevant or clauses or [content])[:600]
    if amounts or re.search(
        r"\b(?:unpaid|no longer|not provided|not covered|discontinued)\b",
        body,
    ):
        return fallback

    def includes(*terms):
        return all(term in body for term in terms)

    residence = re.search(r"luxembourg for (\w+) years", body)
    if key == "directorate-internships":
        duration = re.search(r"(\d+) (?:to|and) (\d+) months", body)
        if duration and includes(
            "paid internship", "master", "luxembourg citizen or resident",
            "english and french", "speak luxembourgish", "availability",
        ):
            return (
                f"Paid {duration[1]}–{duration[2]} month placements for "
                "Master's students with Luxembourg citizenship or residence. "
                "English, French and spoken Luxembourgish are required. "
                "Availability varies."
            )
    if key == "enda-sante-internships" and includes(
        "dakar, senegal", "mfa contributes to the travel expenses",
        "detailed internship report",
    ):
        return (
            "Internships in Dakar, Senegal. Luxembourg contributes to travel "
            "costs when the intern submits a detailed report; other "
            "eligibility and availability are unspecified."
        )
    if key == "jta" and residence and includes(
        "luxdev", "post-secondary", "luxembourg nationality", "each may",
    ):
        age = re.search(r"not having exceeded the age of (\d+)", body)
        if age:
            return (
                "LuxDev early-career placements for post-secondary graduates "
                f"aged {age[1]} or younger. Luxembourg citizenship or "
                f"{residence[1]} years' residence is required. Recruitment "
                "uses a separate annual call."
            )
    if key == "jpo" and residence and includes(
        "un partner agencies", "master", "luxembourg nationality",
        "not being over",
    ):
        experience = re.search(r"at least (\w+) years", body)
        if experience:
            return (
                "UN placements for Master's graduates with at least "
                f"{experience[1]} years' experience. Luxembourg citizenship "
                f"or {residence[1]} years' residence and age conditions "
                "apply; specific vacancies govern selection."
            )
    if key == "unv" and includes(
        "unv youth", "unv specialist", "bachelor", "luxembourg nationality",
        "no professional experience is required", "resident in luxembourg",
    ):
        return (
            "Standing UN volunteer programme with youth and specialist "
            "routes. The youth route requires a Bachelor's degree and no "
            "work experience; nationality or residence rules depend on the "
            "route. Current calls govern actual selection."
        )
    if key == "jpd" and residence and includes(
        "eu delegations", "master", "luxembourg nationality",
        "no more than one year of professional experience in an eu "
        "institution",
    ):
        years = "five" if residence[1] == "5" else residence[1]
        return (
            "EU delegation placements for Master's graduates with Luxembourg "
            f"nationality or {years} years' residence and no more than "
            "one year of EU-institution experience. Separate recruitment "
            "calls govern availability."
        )
    if key == "vcs" and includes(
        "luxembourg resident",
        "not having the status of a student or employee",
    ):
        duration = re.search(r"between (\d+) and (\d+) months", body)
        age = re.search(r"between (\d+) and (\d+) years old", body)
        if age and duration:
            summary = (
                f"Supported {duration[1]}–{duration[2]} month development "
                "volunteering for Luxembourg residents aged "
                f"{age[1]}–{age[2]} who are neither students nor employees "
                "when applying."
            )
            if includes("a subsistence allowance", "social insurance coverage"):
                return summary + (
                    " A subsistence allowance and social insurance are "
                    "provided."
                )
    return fallback


def programme_key(title, body):
    """Use the programme mechanism independently of its accordion anchor."""
    heading = title.casefold()
    if "intern" in heading:
        if "enda" in heading:
            return "enda-sante-internships"
        if "directorate" in heading:
            return "directorate-internships"
    for key in ("jta", "jpo", "jpd", "unv", "vcs"):
        if re.search(rf"\b{key}\b", heading):
            return key
    if "ngo" in heading and ("cercle.lu" in body or "ong-partenaires" in body):
        return None
    if "leave" in heading and "reimbursement" in body:
        return None
    raise ValueError(f"Unclassified programme: {title}")


def record_id(identity):
    return SOURCE + "-" + sha256(identity.encode()).hexdigest()[:24]


def record(identity, title, url, category, summary, programme=False):
    """Build the existing public envelope with the original identity scheme."""
    source = HUB if programme else url
    method = "publisher-programme" if programme else "publisher-call"
    return {
        "id": record_id(identity),
        "title": title,
        "url": url,
        "source": SOURCE,
        "source_url": HUB,
        "published_at": None,
        "summary": summary,
        "attribution": ATTRIBUTION,
        "tags": (
            ["standing-programme", "availability-unconfirmed"]
            if programme else ["grouped-recruitment-call"]
        ),
        "location": None,
        "deadline": None,
        "language": "en",
        "category": category,
        "categories": [category],
        "kind": "programme-overview" if programme else "opportunity",
        "host_countries": [],
        "eligible_countries": [],
        "publisher_country": "LU",
        "status": "unknown",
        "classification": {
            "method": method, "status": "classified", "evidence": [source],
        },
    }


def programmes(hub):
    panels = [node for node in hub.walk() if node.tag == "details"]
    if not panels:
        raise ValueError("Missing programme accordions")
    for panel in panels:
        title = one(
            [n for n in panel.walk() if n.tag == "summary"], "programme title"
        ).text()
        hrefs = [n.attrs.get("href", "") for n in panel.walk() if n.tag == "a"]
        content = panel.text().removeprefix(title).strip()
        key = programme_key(title, " ".join(hrefs) + " " + content.lower())
        if key is None:
            print("Excluded referral or leave:", title)
            continue
        anchor = panel.attrs.get("id")
        if not anchor or not hrefs or not content:
            raise ValueError(f"Incomplete programme: {title}")
        category = CATEGORIES[key]
        summary = programme_summary(key, panel, content)
        item = record(
            "programme|" + key, title, HUB + "#" + anchor,
            category, summary, programme=True,
        )
        if key == "enda-sante-internships" and "Dakar, Senegal" in content:
            item.update(location="Dakar, Senegal", host_countries=["SN"])
        yield item


def deadline(text):
    """Parse application dates, skipping update and publication dates."""
    dates = set()
    for match in re.finditer(
        r"(?:deadline|closing date|applications? (?:close|due)|"
        r"apply (?:by|before|until)|submit (?:by|before)|no later than|"
        r"applications? (?:accepted |open )?until|closing on)"
        r"\s*(?:is|of|on|by|until|:|-)?\s*"
        r"(\d{1,2}\s+[A-Za-z]+\s+\d{4}|\d{4}-\d\d-\d\d|"
        r"\d\d?\.\d\d?\.\d{4})"
        r"(?:\s*(?:at|,|T)?\s*(\d{1,2}:\d\d(?::\d\d(?:\.\d+)?)?)"
        r"(?:\s*(Z|[+-]\d\d(?::?\d\d)?))?)?",
        text, re.I,
    ):
        value, clock, offset = match.groups()
        if re.match(r"[:.]\d|[+-]\d|T\d|\d", text[match.end():], re.I):
            raise ValueError("Incomplete closing instant")
        for pattern in ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%d.%m.%Y"):
            try:
                day = datetime.strptime(value, pattern).date()
                break
            except ValueError:
                continue
        else:
            raise ValueError("Unreadable application date")
        if clock:
            hour, rest = clock.split(":", 1)
            stamp = datetime.fromisoformat(
                f"{day}T{int(hour):02d}:{rest}{(offset or '').upper()}"
            )
            if not offset:
                stamp = stamp.replace(tzinfo=DATE_ZONE)
            dates.add(stamp)
        else:
            dates.add(day)
    if len(dates) > 1:
        raise ValueError("Conflicting closing dates")
    return next(iter(dates), None)


def calls(pages, now, prior):
    for url, root in pages.items():
        title = one([n for n in root.walk() if n.tag == "h1"], "title").text()
        paragraphs = [
            n.text() for n in root.walk()
            if n.tag in ("p", "li")
            and "cmp-lastupdate" not in n.attrs.get("class", "")
        ]
        body = " ".join(paragraphs)
        children = root.application_links - {CALLS}
        notice = re.search(
            r"\b(?:apply|deadline|eligible|recruitment notice|"
            r"applications? (?:are )?open|candidates must)\b", body, re.I
        )
        if not notice:
            if children or root.next_pages:
                continue
            if url == CALLS:
                if re.search(r"\bno (?:current |open )?calls\b", body, re.I):
                    continue
                raise ValueError("Application index lacks notices or links")
        if not body or not title:
            raise ValueError(f"Missing call content at {urlsplit(url).path}")
        closing = deadline(body)
        expired = (
            now >= closing if isinstance(closing, datetime)
            else closing is not None and now.date() > closing
        )
        closed = re.search(
            r"applications? (?:are |have )?closed|no longer accepting "
            r"applications|call (?:is |has been )?(?:closed|cancelled)",
            body, re.I,
        )
        if expired or closed:
            print("Expired:" if expired else "Closed:", title, closing)
            old = prior.get(record_id(f"{SOURCE}|{url}"))
            if old:
                date = closing.isoformat() if closing else old.get("deadline")
                if date:
                    yield dict(old, deadline=date, status="expired")
            continue
        category = "jobs"
        if re.search(r"volunteers?|\bUNV\b", title, re.I):
            category = "volunteering"
        elif re.search("internship|traineeship", title, re.I):
            category = "internships"
        elif re.search("grants?|funding", title, re.I):
            category = "grants"
        elif not re.search(
            r"junior|jobs?|recruitment|vacanc|application", title + body, re.I
        ):
            raise ValueError(f"Unclassified application page: {title}")
        eligibility = [
            p for p in paragraphs
            if re.search(
                r"eligible|eligibility|candidates must|applicants must",
                p, re.I,
            )
        ]
        if category == "volunteering":
            tracks = [
                n.text() for n in root.walk() if n.tag in ("h2", "h3")
                and re.search(r"associate|specialist", n.text(), re.I)
            ]
            eligibility = tracks + eligibility
        summary = " ".join(eligibility or paragraphs)[:600]
        item = record(f"{SOURCE}|{url}", title, url, category, summary)
        if closing:
            item.update(deadline=closing.isoformat(), status="open")
        yield item


def format_records(inventory, previous, checked):
    hub, pages = inventory
    current = datetime.fromisoformat(checked)
    local = current.astimezone(DATE_ZONE)
    prior = {item["id"]: item for item in previous}
    result = {}
    for item in [*programmes(hub), *calls(pages, local, prior)]:
        key = item["id"]
        if key in result and result[key] != item:
            raise ValueError("Conflicting opportunity identity")
        result[key] = item
    for key, item in result.items():
        old = prior.get(key, {})
        item.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            last_seen_at=checked,
            last_checked_at=checked,
        )
        unchanged = all(
            old.get(field) == value for field, value in item.items()
            if field not in ("last_checked_at", "last_seen_at")
        )
        item["updated_at"] = (
            old.get("updated_at", checked) if unchanged else checked
        )
    return sorted(result.values(), key=lambda item: item["id"])


def metadata(previous, records, attempt, state, message, waits):
    info = {
        "display_name": "Luxembourg Development Cooperation",
        "source": SOURCE,
        "source_url": HUB,
        "website_url": WEBSITE,
        "language": "en",
        "publisher_country": "LU",
        "publisher_type": "government",
        "status": "success" if state == "success" else "fail",
        "state": state,
        "last_attempt_at": attempt,
        "last_success_at": previous.get("last_success_at"),
        "last_checked_at": previous.get("last_checked_at"),
        "record_count": previous.get("record_count", 0),
        "inventory_scope": (
            "complete-advertised-youth-programmes-and-linked-calls"
        ),
        "message": message,
        "error": None if state == "success" else message,
        "attribution": ATTRIBUTION,
        "timing": waits,
    }
    if state == "success":
        info.update(
            last_success_at=attempt,
            last_checked_at=attempt,
            record_count=len(records),
        )
    return info


def publish():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Publication requires GitHub Actions")
    path = Path(os.environ["RUNNER_TEMP"]) / "result.json"
    result = json.loads(path.read_text(encoding="utf8"))
    files = {"metadata.json": result["metadata"]}
    if result["metadata"]["state"] == "success":
        files["data.json"] = result["records"]
        revision = data_source.commit(
            SOURCE, result["baseline"], files, date_zone=DATE_ZONE
        )
    else:
        revision = data_source.commit(SOURCE, result["baseline"], files)
    count = files["metadata.json"]["record_count"]
    print("Published", revision, count, "records")


if __name__ == "__main__":
    publish()
