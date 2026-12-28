"""Format Luxembourg opportunities and publish the source pair on Actions."""

from datetime import datetime, timezone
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
ATTRIBUTION = (
    "Luxembourg Directorate for Development Cooperation and "
    "Humanitarian Affairs"
)
PROGRAMMES = {
    "directorate-internships": (
        "internships",
        "Paid 3–6 month placements for Master's students with Luxembourg "
        "citizenship or residence. English, French and spoken Luxembourgish "
        "are required. Availability varies.",
    ),
    "enda-sante-internships": (
        "internships",
        "Internships in Dakar, Senegal. Luxembourg contributes to travel "
        "costs when the intern submits a detailed report; other eligibility "
        "and availability are unspecified.",
    ),
    "jta": (
        "jobs",
        "LuxDev early-career placements for post-secondary graduates aged "
        "30 or younger. Luxembourg citizenship or five years' residence is "
        "required. Recruitment uses a separate annual call.",
    ),
    "jpo": (
        "jobs",
        "UN placements for Master's graduates with at least two years' "
        "experience. Luxembourg citizenship or five years' residence and "
        "age conditions apply; specific vacancies govern selection.",
    ),
    "unv": (
        "volunteering",
        "Standing UN volunteer programme with youth and specialist routes. "
        "The youth route requires a Bachelor's degree and no work experience; "
        "nationality or residence rules depend on the route. Current calls "
        "govern actual selection.",
    ),
    "jpd": (
        "jobs",
        "EU delegation placements for Master's graduates with Luxembourg "
        "nationality or five years' residence and no more than one year of "
        "EU-institution experience. Separate recruitment calls govern "
        "availability.",
    ),
    "vcs": (
        "volunteering",
        "Supported 6–12 month development volunteering for Luxembourg "
        "residents aged 18–30 who are neither students nor employees when "
        "applying. A subsistence allowance and social insurance are provided.",
    ),
}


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


def record(identity, title, url, category, summary, programme=False):
    """Build the existing public envelope with the original identity scheme."""
    source = HUB if programme else url
    method = "publisher-programme" if programme else "publisher-call"
    return {
        "id": SOURCE + "-" + sha256(identity.encode()).hexdigest()[:24],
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
        category, summary = PROGRAMMES[key]
        item = record(
            "programme|" + key, title, HUB + "#" + anchor,
            category, summary, programme=True,
        )
        if key == "enda-sante-internships":
            item.update(location="Dakar, Senegal", host_countries=["SN"])
        yield item


def deadline(text):
    """Parse application dates, skipping update and publication dates."""
    dates = set()
    for value, clock, offset in re.findall(
        r"(?:deadline|closing date|applications? (?:close|due)|"
        r"apply (?:by|before|until)|submit (?:by|before)|no later than|"
        r"applications? (?:accepted |open )?until|closing on)"
        r"\s*(?:is|of|on|by|until|:|-)?\s*"
        r"(\d{1,2}\s+[A-Za-z]+\s+\d{4}|\d{4}-\d\d-\d\d|"
        r"\d\d?\.\d\d?\.\d{4})"
        r"(?:\s*(?:at|,|T)?\s*(\d{1,2}:\d\d)(?:\s*(Z|[+-]\d\d:\d\d))?)?",
        text, re.I,
    ):
        for pattern in ("%d %B %Y", "%d %b %Y", "%Y-%m-%d", "%d.%m.%Y"):
            try:
                day = datetime.strptime(value, pattern).date()
                break
            except ValueError:
                continue
        else:
            raise ValueError("Unreadable application date")
        if clock:
            instant = datetime.strptime(clock, "%H:%M").time()
            stamp = datetime.combine(day, instant)
            if offset:
                stamp = datetime.fromisoformat(stamp.isoformat() + offset)
            else:
                stamp = stamp.replace(tzinfo=ZoneInfo("Europe/Luxembourg"))
            dates.add(stamp)
        else:
            dates.add(day)
    if len(dates) > 1:
        raise ValueError("Conflicting closing dates")
    return next(iter(dates), None)


def calls(pages, now):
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
        if re.search(
            r"applications? (?:are |have )?closed|no longer accepting "
            r"applications|call (?:is |has been )?(?:closed|cancelled)",
            body, re.I,
        ):
            print("Closed:", title)
            continue
        expired = (
            now >= closing if isinstance(closing, datetime)
            else closing is not None and now.date() > closing
        )
        if expired:
            print("Expired:", title, closing)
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
    local = current.astimezone(ZoneInfo("Europe/Luxembourg"))
    prior = {item["id"]: item for item in previous}
    result = {}
    for item in [*programmes(hub), *calls(pages, local)]:
        key = item["id"]
        if key in result:
            raise ValueError("Duplicate opportunity identity")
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
        result[key] = item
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
    revision = data_source.commit(SOURCE, result["baseline"], files)
    print("Published", revision)


if __name__ == "__main__":
    publish()
