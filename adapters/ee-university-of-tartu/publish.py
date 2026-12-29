"""Format Tartu exchange rounds and publish a complete source pair."""

from datetime import datetime, timezone
import hashlib
import re
from zoneinfo import ZoneInfo

from common import data_source
from .get_data import (
    SOURCE_URL, _ENLIGHT_URL, _PARTNER_ANCHOR, _PARTNERS_URL,
)

SOURCE_ID = "ee-university-of-tartu"
WEBSITE_URL = "https://ut.ee/en/scholarships-and-other-stipends"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "EE"
PUBLISHER_TYPE = "university"
ATTRIBUTION = "University of Tartu"
DATE_ZONE = ZoneInfo("Europe/Tallinn")
_COUNTRIES = {
    "Australia": "AU", "Chile": "CL", "Georgia": "GE", "Japan": "JP",
    "Mexico": "MX", "South Korea": "KR", "USA": "US",
}


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def make_record(
    title,
    url,
    categories,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    return {
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": LANGUAGE,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "classified",
            "evidence": evidence or [],
        },
    }


def date_deadline(value, year=None):
    """Use an explicit contextual year when needed."""
    pattern = r"(\d{1,2}) ([A-Za-z]+)(?: (\d{4}))?"
    match = re.fullmatch(pattern, value.strip())
    if not match or not (match[3] or year):
        raise ValueError("Deadline lacks a supported calendar year")
    value = f"{match[1]} {match[2]} {match[3] or year}"
    date = datetime.strptime(value, "%d %B %Y")
    return date.date().isoformat()


def finish_record(record, identity, deadline, summary):
    digest = hashlib.sha256(f"{SOURCE_ID}|{identity}".encode())
    record["id"] = digest.hexdigest()[:24]
    record["deadline"] = deadline
    record["summary"] = (
        summary if len(summary) <= 600
        else summary[:596].rsplit(" ", 1)[0] + "..."
    )
    record["status"] = "open" if deadline else "unknown"
    return record


_PARTNER_DATE = (
    r"(?:\d{1,2}\.?\s+(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|"
    r"Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|"
    r"Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?),?\s+20\d{2}|\d{1,2}\.\d{1,2}\.20\d{2}|"
    r"20\d{2}-\d{2}-\d{2})\b"
)
_PARTNER_CLOSE = re.compile(
    r"\b(?:(?:application|submission) deadline|deadline for "
    r"(?:applications|applying)|"
    r"apply (?:by|until)|applications? (?:close|accepted until))"
    r"(?: is| on)?\s*[:–-]?\s*(" + _PARTNER_DATE + ")", re.I
)


def partner_deadline(value):
    """Parse complete advertised dates."""
    for pattern in ("%d.%m.%Y", "%Y-%m-%d", "%d %B %Y", "%d %b %Y"):
        try:
            token = value
            if " " in value:
                token = value.replace(".", "").replace(",", "")
            return datetime.strptime(token, pattern).date().isoformat()
        except ValueError:
            continue
    return None


def partner_records(content, cells, anchors=()):
    """Expand the current exchange call into explicitly dated universities."""
    nodes = list(content.walk())
    by_id = {n.attrs["id"]: n for n in nodes if n.attrs.get("id")}
    buttons = {}
    for anchor in anchors:
        targets = [n for n in nodes if n.attrs.get("id") == anchor]
        if len(targets) != 1:
            continue
        contained = [n for n in targets[0].walk() if n.tag == "button"]
        direct = [n for n in nodes if n.tag == "button"
                  and n.attrs.get("aria-controls") == anchor]
        candidates = set(direct or contained)
        if len(candidates) == 1:
            button = candidates.pop()
            target = button.attrs.get("aria-controls")
            panels = [n for n in nodes
                      if target and n.attrs.get("id") == target]
            if len(panels) != 1 or (
                not direct and panels[0] not in targets[0].walk()
            ):
                continue
            if button in buttons:
                raise ValueError("Multiple partner targets for one button")
            buttons[button] = anchor
    country = None
    records = []
    for node in nodes:
        if node.tag in ("h2", "h3"):
            country = _COUNTRIES.get(node.text())
        if node.tag != "button" or (anchors and node not in buttons):
            continue
        titles = [
            n.text()
            for n in node.walk()
            if "collapsible__title" in n.attrs.get("class", "").split()
        ]
        if len(titles) != 1:
            continue
        target = node.attrs.get("aria-controls")
        anchor = buttons.get(node, target)
        body = by_id.get(target)
        title = titles[0]
        match = re.fullmatch(
            r"(.+?)\s*[(–—-]\s*(?:application )?deadline(?: is)?\s*:?\s*("
            + _PARTNER_DATE + r")\s*\)?\.?", title, re.I,
        )
        values = [match[2]] if match else []
        if anchors and body and (match or "deadline" not in title.casefold()):
            values.extend(_PARTNER_CLOSE.findall(body.text()))
        dates = {partner_deadline(value) for value in values}
        if len(dates) != 1 or None in dates:
            continue
        deadline = dates.pop()
        date = datetime.strptime(deadline, "%Y-%m-%d")
        published = date.strftime("%d %B %Y").lstrip("0")
        # The current parent listing, not an old accordion, decides inclusion.
        stated = cells[3].text()
        if not stated and not anchors:
            continue
        stated = stated.replace(".", "").replace(",", "").lstrip("0")
        if stated and not published.startswith(stated):
            continue
        if not body or not body.text() or not country:
            raise ValueError("Dated exchange call has no detail or country")
        title = match[1] if match else title
        url = _PARTNERS_URL + "#" + anchor
        record = make_record(
            "Exchange studies: " + title,
            url,
            ["training"],
            tags=["exchange", "tuition-waiver"],
            host_countries=[country],
            method="tartu-current-call-and-dated-partner",
            evidence=[SOURCE_URL, url],
        )
        summary = "University of Tartu students only. " + body.text()
        records.append(
            finish_record(
                record, f"exchange|{title}|{deadline[:4]}", deadline, summary
            )
        )
    if anchors:
        expected = {_PARTNERS_URL + "#" + anchor for anchor in anchors}
        if {r["url"] for r in records} != expected:
            raise ValueError("Current partner anchor inventory differs")
        return records
    # Every named destination in the parent call must be represented.
    names = re.split(
        r",\s*| and ", next(n.text() for n in cells[0].walk() if n.tag == "a")
    )
    for name in names:
        key = name.lower().replace("-", " ").strip()
        key = key.removesuffix(" universities")
        tokens = key.split()
        if not any(
            all(
                token in r["title"].lower().replace("-", " ").split()
                for token in tokens
            )
            for r in records
        ):
            raise ValueError(
                "Current exchange destination is missing: " + name
            )
    if len(records) != len(names):
        raise ValueError(
            "Exchange detail inventory differs from current call"
        )
    return records


def enlight_records(content, cells):
    """Expand the current course list, preserving course UUID URLs."""
    dates = [
        n.text()
        for n in content.walk()
        if re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", n.text())
    ]
    dates = set(dates)
    if len(dates) != 1:
        raise ValueError("ENLIGHT article publication date changed")
    published_date = datetime.strptime(dates.pop(), "%d.%m.%Y")
    deadline = date_deadline(cells[3].text(), published_date.year)
    if deadline[:10] < published_date.date().isoformat():
        raise ValueError("ENLIGHT deadline precedes publication")
    if "The application deadline is " + cells[3].text() not in content.text():
        raise ValueError("ENLIGHT parent and article deadlines disagree")
    host = ""
    records = []
    for node in content.walk():
        if node.tag == "h2":
            host = node.text()
        if node.tag != "h3":
            continue
        links = [n for n in node.walk() if n.tag == "a"]
        if not links:
            continue
        if len(links) != 1:
            raise ValueError("Course heading has ambiguous links")
        url = links[0].attrs.get("href", "")
        if (
            not re.fullmatch(
                r"https://courses\.enlight-eu\.org/joint-courses/[0-9a-f-]{36}",
                url,
            )
            or not host
        ):
            raise ValueError("Unexpected ENLIGHT course URL or host")
        record = make_record(
            links[0].text(),
            url,
            ["training"],
            tags=["ENLIGHT", "Erasmus+", "blended-mobility"],
            method="tartu-current-enlight-course-list",
            evidence=[SOURCE_URL, _ENLIGHT_URL, url],
        )
        nodes = list(content.walk())
        position = nodes.index(node)
        details = []
        for sibling in nodes[position + 1 :]:
            if sibling.tag in ("h2", "h3"):
                break
            if sibling.tag == "p":
                detail = sibling.text()
                if detail.startswith(("Level:", "Entry requirements:")):
                    details.append(detail.split("Departmental Coordinator:")[0])
        if not details:
            raise ValueError("Course eligibility details missing")
        summary = (
            f"University of Tartu students only. Host: {host}. "
            + " ".join(details)
            + " Erasmus+ mobility grant; apply through UT SoleMOVE."
        )
        records.append(finish_record(record, url, deadline, summary))
    all_course_links = [
        n
        for n in content.walk()
        if n.tag == "a"
        and "courses.enlight-eu.org/joint-courses/" in n.attrs.get("href", "")
    ]
    if not records or len(all_course_links) != len(records):
        raise ValueError("ENLIGHT course coverage incomplete")
    return records


def programme(links, cells, upcoming):
    """Retain the link set and year across status changes."""
    period = cells[3].text()
    if not upcoming:
        if not re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", period):
            raise ValueError("Current programme needs a dated deadline")
        deadline = date_deadline(period)
        identity = "|".join(["announced-round", *sorted(links), deadline[:4]])
        record = make_record(
            "Exchange round: " + cells[0].text(), links[0], ["training"],
            tags=["exchange"], method="tartu-current-application-round",
            evidence=[SOURCE_URL, *links],
        )
        summary = (
            "Application deadline: " + period + "."
            + (" Target group: " + cells[1].text() + "."
               if cells[1].text() else "")
            + (" Published support: " + cells[2].text()
               if cells[2].text() else "")
        )
        return finish_record(record, identity, deadline, summary)
    try:
        if re.fullmatch(r"[A-Za-z]+ \d{4}", period):
            date = datetime.strptime(period, "%B %Y")
            deadline = None
        else:
            deadline = date_deadline(period)
            date = datetime.strptime(deadline, "%Y-%m-%d")
    except ValueError:
        raise ValueError("Upcoming round date is unsupported") from None
    identity = (
        "announced-round|" + "|".join(sorted(links)) + "|" + str(date.year)
    )
    categories = ["training"]
    if links == ["https://ut.ee/en/node/115099"]:
        categories = ["grants"]
    elif links == ["https://ut.ee/en/content/erasmus-traineeship-grant"]:
        categories = ["internships"]
    record = make_record(
        "Upcoming exchange round: " + cells[0].text(),
        links[0], categories, tags=["exchange", "upcoming"],
        method="tartu-announced-application-round",
        evidence=[SOURCE_URL, *links],
    )
    summary = (
        "University of Tartu students only. Upcoming application round. "
        "Publisher application deadline or period: " + period + ". "
        "Target group: " + cells[1].text() + ". "
        "Published support: " + cells[2].text() + ". "
        "Current application opening is not confirmed."
    )
    record = finish_record(record, identity, deadline, summary)
    record["status"] = "unknown"
    return record


def closed(value):
    """Recognize explicit closure separately from calendar dates."""
    return bool(re.search(
        r"\b(?:applications? (?:are |have |now |is )*closed|"
        r"call (?:is |has )?closed|no longer accepting applications)\b",
        value, re.I,
    ))


def notices(node):
    """Read each notice once, keeping inline emphasis with its context."""
    if node.tag in ("p", "li", "h1", "h2", "h3", "td", "strong"):
        yield node.tag, node.text()
        return
    for child in node.children:
        if not isinstance(child, str):
            yield from notices(child)


def programme_closed(record, pages, period):
    """Check each destination for closure of this round, ignoring old dates."""
    deadline = record["deadline"]
    year = period[-4:]
    for url in record["classification"]["evidence"][1:]:
        page = pages[url.split("#")[0]]
        headings = {"title": getattr(page, "page_title", "")}
        for tag, value in notices(page):
            if tag in ("h1", "h2", "h3"):
                headings = {
                    k: v for k, v in headings.items()
                    if k == "title" or k < tag
                }
                headings[tag] = value
            heading = " ".join(headings.values())
            context = f"{heading} {value}"
            if re.search(r"\b(?:previous|past|historical|archive|last year)\b",
                         context, re.I):
                continue
            if not closed(value):
                continue
            years = set(re.findall(r"\b\d{4}\b", value))
            if not years:
                for label in reversed(headings.values()):
                    years = set(re.findall(r"\b\d{4}\b", label))
                    if years:
                        break
            if years and year not in years:
                continue
            dates = {partner_deadline(d) for d in re.findall(
                _PARTNER_DATE, value, re.I
            )}
            if not years:
                title = record["title"].split(": ", 1)[-1]
                terms = set(re.findall(r"\w+", title.casefold()))
                terms -= {"programme", "program", "exchange", "round", "and"}
                words = re.findall(r"\w+", heading.casefold())
                relevant = terms.intersection(words)
                if not relevant and not re.search(
                    r"\b(?:current|this round|now|currently)\b", context, re.I
                ):
                    continue
            if deadline and dates and deadline not in dates:
                continue
            if not deadline and dates:
                month = datetime.strptime(period, "%B %Y").strftime("%Y-%m")
                if not any(d and d.startswith(month) for d in dates):
                    continue
            return True
    return False


def format_records(sections, pages, previous, checked):
    """Resolve monitored panels and preserve the original identity and dates."""
    records = []
    closures = {}
    for section, rows in sections.items():
        for links, cells in rows:
            period = cells[3].text()
            if closed(period):
                dates = {partner_deadline(value) for value in re.findall(
                    _PARTNER_DATE, period, re.I
                )}
                targets = [set(links)]
                if all(_PARTNER_ANCHOR.fullmatch(url) for url in links):
                    targets = [{url} for url in links]
                for target in targets:
                    matches = [
                        record for record in previous
                        if record.get("deadline")
                        and set(record["classification"]["evidence"][1:]) == target
                        and (not dates or record["deadline"] in dates)
                    ]
                    if len(matches) == 1:
                        match = matches[0]
                        closures[match["id"]] = dict(match, status="expired")
                continue
            if links == [_ENLIGHT_URL]:
                records.extend(enlight_records(pages[_ENLIGHT_URL], cells))
            elif any(url.startswith(_PARTNERS_URL) for url in links):
                anchors = []
                if links != [_PARTNERS_URL]:
                    anchors = [_PARTNER_ANCHOR.fullmatch(u)[1] for u in links]
                records.extend(
                    partner_records(pages[_PARTNERS_URL], cells, anchors)
                )
            else:
                record = programme(links, cells, section == "upcoming")
                if programme_closed(record, pages, period):
                    record["status"] = "expired"
                records.append(record)
    return refresh(records, previous, checked, closures)


def partner_identity(record, panels):
    """Match the latest panel or its latest name within one country and year."""
    candidates = [
        r for r in panels
        if r["deadline"][:4] == record["deadline"][:4]
        and r["host_countries"] == record["host_countries"]
    ]
    by_url = [r for r in candidates if r["url"] == record["url"]]
    by_name = [
        r for r in candidates
        if r["title"].casefold() == record["title"].casefold()
    ]
    if len(by_url) > 1 or len(by_name) > 1 or (
        by_url and by_name and by_url != by_name
    ):
        raise ValueError("Ambiguous partner identity")
    matches = by_url or by_name
    return matches[0] if matches else None


def refresh(records, previous, checked, closures):
    """Keep date-only deadlines through the last day in Estonia."""
    now = datetime.fromisoformat(checked)
    today = now.astimezone(DATE_ZONE).date().isoformat()
    old = {r["id"]: r for r in previous}
    panels = [
        r for r in previous
        if r["url"].startswith(_PARTNERS_URL) and r.get("deadline")
    ]
    result = {}
    for record in records:
        deadline = record["deadline"]
        prior = old.get(record["id"])
        if deadline and record["url"].startswith(_PARTNERS_URL):
            match = partner_identity(record, panels)
            if prior and match != prior:
                raise ValueError("Conflicting partner identity")
            prior = match
        if record["status"] == "expired" and not deadline and prior:
            deadline = record["deadline"] = prior.get("deadline")
        if deadline and deadline < today:
            if not prior:
                continue
            record["status"] = "expired"
        record.update(last_checked_at=checked, last_seen_at=checked,
                      updated_at=checked, first_seen_at=checked,
                      created_at=checked)
        if prior:
            for field in ("id", "first_seen_at", "created_at", "updated_at"):
                record[field] = prior[field]
            if any(value != prior.get(key) for key, value in record.items()
                   if key not in ("last_checked_at", "last_seen_at")):
                record["updated_at"] = checked
        if record["id"] in result and result[record["id"]] != record:
            raise ValueError("Repeated mobility round")
        result[record["id"]] = record
    for key, closure in closures.items():
        if key not in result:
            closure.update(last_checked_at=checked, last_seen_at=checked)
            if old[key]["status"] != "expired":
                closure["updated_at"] = checked
            result[key] = closure
    return [result[key] for key in sorted(result)]


def publish(baseline, previous, records, state, message, timing):
    """Write failure metadata only for an existing successful pair."""
    success = state == "success"
    if not success and not previous.get("last_success_at"):
        return
    now = utc_now()
    metadata = dict(
        display_name=ATTRIBUTION, source=SOURCE_ID, source_url=SOURCE_URL,
        website_url=WEBSITE_URL, language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY, publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION, state=state,
        status="success" if success else "fail", last_attempt_at=now,
        last_success_at=now if success else previous["last_success_at"],
        last_checked_at=now, message=message, timing=timing,
        record_count=len(records) if success else previous["record_count"],
        error=None if success else message,
    )
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = records
        data_source.commit(SOURCE_ID, baseline, files, date_zone=DATE_ZONE)
    else:
        print("Published", data_source.commit(SOURCE_ID, baseline, files))
