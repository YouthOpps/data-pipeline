"""Map Fulbright awards and retain record history."""

import datetime
import re
import urllib.parse
from zoneinfo import ZoneInfo

from .get_data import (
    AdapterError, ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, SOURCE_ID,
    SOURCE_URL, INCOMING, PARTNERS, literal_links,
    clean_text, WEBSITE_URL, PUBLISHER_TYPE,
)


DATE_ZONE = ZoneInfo("Europe/Brussels")


def utc_now():
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def current_cycle(page):
    """Read the commission's explicit cohort and open/closed call banner."""
    pattern = (
        r"(20\d{2})[-–](\d{2}) Application Call "
        r"(open until (\d{1,2}) ([A-Za-z]+) (20\d{2})\b|closed\b)"
    )
    matches = list(re.finditer(pattern, page["text"], re.I))
    values = set()
    for match in matches:
        if int(match[2]) != (int(match[1]) + 1) % 100:
            raise AdapterError("Current commission cohort is inconsistent")
        closed = match[3].lower() == "closed"
        closing = None if closed else datetime.datetime.strptime(
            " ".join(match.group(i) for i in (4, 5, 6)), "%d %B %Y"
        ).date()
        values.add((f"{match[1]}-{match[2]}", closing, closed))
    if len(values) != 1:
        raise AdapterError("Current commission application cycle is unclear")
    return values.pop()


def check_application_label(page, cycle):
    """Match the live application channel to the directory cohort."""
    text = page["text"]
    active = set(re.findall(r"Start Application \((20\d{2}[-–]\d{2})\)", text))
    if active and cycle not in active:
        raise AdapterError("Application cohort conflicts with the directory")


def commission_deadline(page, cycle, closing):
    """Use the stated clock only where the award specifies a timezone."""
    check_application_label(page, cycle)
    date = closing.strftime("%B ") + str(closing.day)
    text = page["text"]
    if not re.search(re.escape(date) + r"\b", text, re.I):
        raise AdapterError("Award closing date conflicts with the directory")
    if not re.search(re.escape(date) + r".{0,30}noon CET", text, re.I):
        return closing.isoformat()
    noon = datetime.datetime.combine(
        closing, datetime.time(12),
        datetime.timezone(datetime.timedelta(hours=1)),
    )
    return noon.astimezone(datetime.timezone.utc).isoformat()


def funded_record(
    page,
    identity,
    title,
    category,
    summary,
    countries,
    eligible,
    deadline=None,
    kind="programme-overview",
):
    return {
        "id": SOURCE_ID + "-" + identity,
        "title": title,
        "url": page["url"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": summary,
        "summary_language": "en",
        "attribution": ATTRIBUTION,
        "tags": [],
        "location": None,
        "deadline": deadline,
        "language": LANGUAGE,
        "category": category,
        "categories": [category],
        "kind": kind,
        "host_countries": countries,
        "eligible_countries": eligible,
        "publisher_country": PUBLISHER_COUNTRY,
        "status": "unknown",
        "classification": {
            "method": "official-commission-award",
            "status": "classified",
            "evidence": [
                SOURCE_URL,
                page["url"],
                "Facts from the commission's own award page; external "
                "award conditions and admission remain authoritative.",
            ],
        },
    }


def require_terms(page, patterns):
    for pattern in patterns:
        if not re.search(pattern, page["text"], re.I):
            raise AdapterError("Required award facts changed: " + page["url"])


def outgoing_record(page, cycle, closing):
    slug = (
        urllib.parse.urlsplit(page["url"]).path.rstrip("/").rsplit("/", 1)[-1]
    )
    if slug == "summer-institute-for-students":
        require_terms(page, [r"Belgian citizenship", r"student leaders"])
        return funded_record(
            page, page["native"], page["title"], "training",
            "A U.S. institute for Belgian student leaders. Check the "
            "commission's current programme for age, enrolment and "
            "application requirements.",
            ["US"], ["BE"], page["deadline"],
        )
    if slug == "graduate-studies-pre-doctoral-research":
        require_terms(
            page,
            [
                r"bachelor",
                r"Belgian or Luxembourgish citizenship",
            ],
        )
        summary = (
            "Graduate study award in the U.S. for Belgian or Luxembourgish "
            "citizens with at least a bachelor's degree. The commission lists "
            "funding, eligibility exclusions, required documents and separate "
            "host-admission conditions at the official application link."
        )
        category = "scholarships"
    elif slug == "doctoral-research":
        require_terms(
            page,
            [
                r"bachelor",
                r"doctoral research",
            ],
        )
        summary = (
            "Doctoral research award in the U.S. for Belgian or Luxembourgish "
            "citizens with at least a bachelor's degree. Consult the official "
            "page for current funding, research eligibility, host affiliation "
            "and application requirements."
        )
        category = "fellowships"
    elif slug == "post-doctoral-research":
        require_terms(
            page,
            [
                r"PhD diploma before departure",
            ],
        )
        summary = (
            "Postdoctoral research or lecturing award in the U.S. for Belgian "
            "or Luxembourgish citizens; a PhD before departure is required. "
            "The official page provides current funding, eligibility, "
            "host-affiliation and application conditions."
        )
        category = "fellowships"
    elif slug == "teachers":
        require_terms(
            page,
            [
                r"Belgian citizenship",
                r"experienced secondary school teacher",
                r"Not a U.S. citizen or permanent resident",
            ],
        )
        record = funded_record(
            page,
            page["native"],
            page["title"],
            "training",
            "U.S. institute opportunity for experienced Belgian "
            "secondary-school educators. U.S. citizens and permanent "
            "residents are excluded. "
            "Consult the official page for funding, J-1 eligibility and "
            "application conditions.",
            ["US"],
            ["BE"],
        )
        if page["deadline"]:
            forms = [
                link for source in [page, *page["calls"]]
                for link in literal_links(source)
                if re.search(r"application.*\.(?:docx?|pdf)$", link, re.I)
            ]
            if not forms:
                raise AdapterError("Missing educator application form")
            record["deadline"] = page["deadline"]
            cohort = re.search(
                r"\b(20\d{2}) Study of the U\.S\. Institute", page["text"]
            )
            if cohort and not any(cohort[1] in form for form in forms):
                raise AdapterError("Educator form and cohort disagree")
            programme = (
                f"The {cohort[1]} programme" if cohort else "The programme"
            )
            record["summary"] = (
                f"{programme} is for experienced Belgian secondary "
                "school teachers and administrators. U.S. citizens and "
                "permanent residents are excluded. Submit the application "
                "form, essay and recommendation to the commission."
            )
        return record
    else:
        raise AdapterError("New outgoing award needs classification: " + slug)
    require_terms(page, [r"Belgian or Luxembourgish citizenship"])
    record = funded_record(
        page,
        page["native"],
        page["title"] + " " + cycle,
        category,
        summary,
        ["US"],
        ["BE", "LU"],
        commission_deadline(page, cycle, closing),
        kind="opportunity",
    )
    return record


def incoming_record(page):
    slug = (
        urllib.parse.urlsplit(page["url"]).path.rstrip("/").rsplit("/", 1)[-1]
    )
    if slug == "students":
        require_terms(
            page,
            [
                r"at least a bachelor",
            ],
        )
        summary = (
            "Study or research grants in Belgium or Luxembourg for "
            "American students with at least a bachelor's degree. The "
            "official commission page provides current eligibility, "
            "funding, host-affiliation and application conditions. No "
            "year-specific closing date is supplied."
        )
        category, kind, eligible = "scholarships", "programme-overview", ["US"]
    elif slug == "scholars":
        require_terms(
            page,
            [
                r"holding a PhD",
                r"appropriately qualified professionals",
            ],
        )
        summary = (
            "Research or lecturing grants in Belgium or Luxembourg for "
            "American PhD holders or appropriately qualified "
            "professionals. Consult the official page for current "
            "funding, affiliation and application conditions. No "
            "year-specific closing date is supplied."
        )
        category, kind, eligible = "fellowships", "programme-overview", ["US"]
    elif slug == "eta":
        require_terms(
            page,
            [
                r"English Teaching Assistant",
                r"American students",
            ],
        )
        summary = (
            "English Teaching Assistant grants for American students in "
            "Belgium or Luxembourg. Consult the official commission page "
            "and its application links for current country-specific "
            "eligibility, funding and host conditions. No year-specific "
            "closing date is supplied."
        )
        category, kind, eligible = "fellowships", "programme-overview", ["US"]
    elif slug == "inter-country":
        require_terms(
            page,
            [
                r"rolling basis",
            ],
        )
        summary = (
            "Institutional travel support for Belgian or Luxembourgish "
            "hosts inviting a U.S. Fulbright scholar already in Europe. "
            "Applications are considered on a rolling basis. The official"
            " page explains host responsibilities, eligible visits, "
            "available funding and application conditions."
        )
        category, kind, eligible = "grants", "institutional-grant", []
    elif slug == "specialist-program":
        require_terms(
            page,
            [
                r"applications are accepted year-round",
            ],
        )
        summary = (
            "Institutional project support in Belgium or Luxembourg "
            "through the Fulbright Specialist Program. Applications are "
            "accepted year-round. Consult the official page for eligible "
            "projects, specialist matching, approvals, funding and host "
            "responsibilities."
        )
        category, kind, eligible = "grants", "institutional-grant", []
    else:
        raise AdapterError("New incoming award needs classification: " + slug)
    if eligible == ["US"]:
        require_terms(page, [r"American (?:students|scholars)"])
    return funded_record(
        page,
        page["native"],
        page["title"],
        category,
        summary,
        ["BE", "LU"],
        eligible,
        kind=kind,
    )


def partner_benefit(text):
    """Normalize only the publisher's explicit amount/tuition terms."""
    amounts = list(dict.fromkeys(re.findall(r"\$([\d,]+)", text)))
    if "Tuition Equalization" in text and amounts:
        return "Tuition equalization support worth about USD" + amounts[0]
    if "grant minimum" in text and amounts:
        return "At least USD" + amounts[0] + ", potentially near full tuition"
    percentages = re.findall(r"(\d{1,3})%", text)
    if percentages:
        percent = percentages[0]
        if not 0 < int(percent) <= 100:
            raise AdapterError("Invalid partner tuition percentage")
        if percent == "75" and amounts:
            return "About 75% tuition support (about USD" + amounts[0] + ")"
        return percent + "% tuition support"
    if re.search(r"half (?:of )?the tuition|half the tuition", text, re.I):
        return "Half-tuition support"
    if len(amounts) == 2 and "between" in text:
        return "USD" + amounts[0] + "–" + amounts[1] + " support"
    if len(amounts) == 1:
        qualifier = "About " if re.search(r"approximately\s*\$", text) else ""
        count = "Two grants of " if re.search(r"two \$", text) else ""
        return qualifier + count + "USD" + amounts[0] + " support"
    if not amounts and re.search(r"merit and need-based", text, re.I):
        return "Merit- and need-based tuition reduction; amount not stated"
    raise AdapterError("Partner funding needs review")


def partner_records(page):
    """Expand the LL.M. institution sections."""
    sections, active, current = [], False, None
    for node in page["root"].find(lambda n: n.tag in {"h2", "p"}):
        if node.tag == "h2":
            title = clean_text(node.text())
            if title == "LL.M. Awards":
                active = True
                continue
            if not active:
                continue
            widget = node
            while (
                widget
                and widget.attrs.get("data-widget_type") != "heading.default"
            ):
                widget = widget.parent
            native = widget.attrs.get("data-id", "") if widget else ""
            if not re.fullmatch(r"[a-f0-9]+", native):
                raise AdapterError("Missing stable partner component ID")
            current = {"title": title, "native": native, "paragraphs": []}
            sections.append(current)
        elif active and current:
            current["paragraphs"].append(clean_text(node.text()))
    if not sections:
        raise AdapterError("No current partner award sections")
    records = []
    for section in sections:
        text = " ".join(section["paragraphs"])
        if not re.search(r"LL\.M\.?|Master of Laws", text):
            raise AdapterError("Incomplete partner degree information")
        benefit = partner_benefit(text)
        law = (
            "A first law degree from outside the U.S. is required. "
            if re.search(
                r"first degree in law.*(?:non-U\.S\.|foreign)",
                text,
            )
            else "Check the university's degree/admission requirements. "
        )
        extra = ""
        if "General LL.M in Ithaca" in text:
            extra = "General LL.M. in Ithaca only. "
        if "Dispute Resolution" in text:
            extra = (
                "Dispute Resolution tracks, including International "
                "Commercial Arbitration. "
            )
        if "any of their three" in text:
            extra = "Any of the university's three LL.M. degrees. "
        summary = (
            benefit
            + " for LL.M. study at "
            + section["title"]
            + ". "
            + law
            + extra
            + "BE/LU applicants are considered through Fulbright selection; "
            "separate university admission is required. This is partner "
            "support, not a separate automatic award. Current university "
            "deadlines and conditions must be checked at the source."
        )
        records.append(
            funded_record(
                page,
                page["native"] + "-" + section["native"],
                "Fulbright LL.M. partner award — " + section["title"],
                "scholarships",
                summary,
                ["US"],
                ["BE", "LU"],
            )
        )
    return records


def boas_records(page, cycle, closing):
    require_terms(
        page,
        [
            r"Frank Boas Scholarship for Graduate Study",
            r"Frank Boas Scholarship (?:in|for) International Legal Studies",
            r"full scholarship",
            r"partial scholarship based on financial need",
            r"bachelor",
            r"Belgian or Luxembourgish citizenship",
        ],
    )
    deadline = commission_deadline(page, cycle, closing)
    common = (
        " Belgian or Luxembourgish citizens with at least a bachelor's degree "
        "may apply. Separate Harvard admission and commission selection "
        "conditions apply; consult the official page for current eligibility, "
        "funding and application requirements."
    )
    records = [
        funded_record(
            page,
            page["native"] + "-graduate-study",
            "Frank Boas Scholarship for Graduate Study at Harvard " + cycle,
            "scholarships",
            "A full scholarship for graduate study at Harvard." + common,
            ["US"],
            ["BE", "LU"],
            deadline,
            "opportunity",
        ),
        funded_record(
            page,
            page["native"] + "-international-legal-studies",
            "Frank Boas Scholarship for International Legal Studies " + cycle,
            "scholarships",
            "Partial Harvard Law School support based on financial need."
            + common,
            ["US"],
            ["BE", "LU"],
            deadline,
            "opportunity",
        ),
    ]

    return records


def application_info(page):
    """Use dated application notices, keeping historical closures separate."""
    texts = [page["text"], *(call["text"] for call in page["calls"])]
    text = " ".join(texts)
    dates = set()
    for label in re.findall(
        r"(?:call open until|application deadline (?:is|of)|"
        r"deadline to apply for [^.]{0,100} is) "
        r"(?:[A-Za-z]+day )?(\d{1,2} [A-Za-z]+ 20\d{2})", text, re.I,
    ):
        dates.add(datetime.datetime.strptime(label, "%d %B %Y").date())
    if len(dates) > 1:
        raise AdapterError("Conflicting deadlines at " + page["url"])
    deadline = dates.pop().isoformat() if dates else None
    opened = re.search(
        r"\b(?:call open|start application|applications are open)\b", text, re.I
    )
    editions = set()
    for source in texts:
        for notice in re.finditer(
            r"\b(?:(20\d{2})(?:[-–]\d{2,4})? )?"
            r"(?:application call|call|competition|applications?) "
            r"(?:is |are )?closed\b(?: for (?:the )?(20\d{2})\b)?",
            source, re.I,
        ):
            years = set(filter(None, notice.groups()))
            if len(years) > 1:
                raise AdapterError("Conflicting editions at " + page["url"])
            year = next(iter(years), None)
            if deadline and not year:
                # A programme name may separate the older year from the notice.
                prefix = source[max(0, notice.start() - 70):notice.start()]
                older = re.search(
                    r"\b(20\d{2})(?:[-–]\d{2,4})? [^.!?]{0,40}$", prefix
                )
                if older and older[1] < deadline[:4]:
                    continue
            if year and deadline and year < deadline[:4]:
                continue
            editions.add(year)
    if editions and (
        len(editions) > 1 or opened or (deadline and deadline[:4] not in editions)
    ):
        raise AdapterError("Conflicting call information at " + page["url"])
    return deadline, editions, bool(opened)


def closed_records(page, old, cycle, editions):
    """Reuse a verified cutoff only for the same award and edition."""
    key = SOURCE_ID + "-" + page["native"]
    keys = [key]
    if page["url"].rstrip("/").endswith("/harvard-boas-awards"):
        keys = [key + "-graduate-study", key + "-international-legal-studies"]
    for key in keys:
        prior = old.get(key)
        if not prior or not (page["deadline"] or prior.get("deadline")):
            continue
        if prior["url"] != page["url"]:
            continue
        if cycle:
            if not prior["title"].endswith(" " + cycle):
                continue
        elif prior["title"] != page["title"]:
            continue
        else:
            year = next(iter(editions))
            if not year:
                raise AdapterError("Unclear closure edition at " + page["url"])
            if prior.get("deadline") and year != prior["deadline"][:4]:
                raise AdapterError("Different closure edition at " + page["url"])
        deadline = page["deadline"] or prior["deadline"]
        yield dict(prior, status="expired", deadline=deadline)


def format_records(inventory, previous):
    """Map current calls and updated deadlines for previously published IDs."""
    directories, details = inventory
    cycle, closing, closed = current_cycle(directories[SOURCE_URL])
    records = partner_records(directories[PARTNERS])
    old = {r["id"]: r for r in previous}
    closures = {}
    for page in details:
        url = page["url"]
        directory = page["directory"]
        deadline, ended, opened = application_info(page)
        page["deadline"] = deadline
        slug = url.rstrip("/").rsplit("/", 1)[-1]
        commission = slug in {
            "graduate-studies-pre-doctoral-research", "doctoral-research",
            "post-doctoral-research", "harvard-boas-awards",
        }
        if commission and (
            closed and (opened or deadline or ended - {None, cycle[:4]})
            or not closed and ended
        ):
            raise AdapterError("Conflicting commission state " + url)
        if ended or (commission and closed):
            print("Closed", url)
            edition = cycle if commission else None
            for record in closed_records(page, old, edition, ended):
                closures[record["id"]] = record
            continue
        start = len(records)
        if directory == INCOMING:
            record = incoming_record(page)
            record["deadline"] = deadline
            records.append(record)
        elif directory == PARTNERS:
            if slug != "harvard-boas-awards":
                raise AdapterError("Unclassified partner award " + url)
            records.extend(boas_records(page, cycle, closing))
        else:
            records.append(outgoing_record(page, cycle, closing))
        for record in records[start:]:
            if deadline and record["deadline"][:10] != deadline:
                raise AdapterError("Conflicting linked deadline at " + url)
            evidence = record["classification"]["evidence"]
            evidence[0] = directories[directory]["url"]
            evidence.extend(call["url"] for call in page["calls"])

    current = {record["id"] for record in records}
    records.extend(row for key, row in closures.items() if key not in current)
    now = datetime.datetime.now(datetime.timezone.utc)
    checked = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    today = now.astimezone(DATE_ZONE).date().isoformat()
    result = {}
    timestamps = {
        "created_at", "first_seen_at", "updated_at", "last_checked_at",
        "last_seen_at",
    }
    for record in records:
        key = record["id"]
        deadline = record["deadline"]
        if deadline and record["status"] != "expired":
            expired = (
                today > deadline if len(deadline) == 10
                else now >= datetime.datetime.fromisoformat(deadline)
            )
            if expired and key not in old:
                print("Expired", key, deadline)
                continue
            record["status"] = "expired" if expired else "open"
        if key in result:
            raise AdapterError("Duplicate award " + key)
        for field in timestamps:
            record[field] = checked
        if key in old:
            prior = old[key]
            for field in ("created_at", "first_seen_at"):
                record[field] = prior.get(field, checked)
            fields = (record.keys() | prior.keys()) - timestamps
            if all(record.get(k) == prior.get(k) for k in fields):
                record["updated_at"] = prior.get("updated_at", checked)
        result[key] = record
    print(len(records), "mapped,", len(result), "submitted for publication")
    return [result[key] for key in sorted(result)]


def metadata(result, previous):
    """Keep the success time and count on incomplete scans."""
    state = result["state"]
    success = state == "success"
    attempt = result["attempt"]
    checked = attempt if success else previous["last_success_at"]
    count = len(result["records"]) if success else previous["record_count"]
    return {
        "display_name": "Fulbright Belgium and Luxembourg",
        "name": "Fulbright Belgium and Luxembourg",
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "status": "success" if success else "fail",
        "state": state,
        "last_attempt_at": attempt,
        "last_success_at": checked,
        "last_checked_at": checked,
        "record_count": count,
        "inventory_scope": "complete-fulbright.be-own-awards",
        "description": "Commission-published outgoing, incoming and partner "
        "award information; delegated external catalogs excluded.",
        "message": f"Retained {count} records" if success else result["error"],
        "error": result.get("error"),
        "attribution": ATTRIBUTION,
        "timing": result["timing"],
    }
