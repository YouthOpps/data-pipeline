"""Map programme notices to YouthOpps records and retain their history."""

from datetime import datetime, timezone
import hashlib
import re
from zoneinfo import ZoneInfo

from get_data import (
    INCOMING_URL,
    WEBSITE_URL,
    content,
    nodes,
    one,
    sections,
)

SOURCE_ID = "pl-fulbright-poland"
WARSAW = ZoneInfo("Europe/Warsaw")
SOURCE_URL = "https://fulbright.edu.pl/junior-research/"
LANGUAGE = "pl"
PUBLISHER_COUNTRY = "PL"
PUBLISHER_TYPE = "scholarship-commission"
ATTRIBUTION = "Polish-U.S. Fulbright Commission (CC BY-NC 4.0)"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"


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
    now = utc_now()
    return {
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": "en",
        "summary_language": "en",
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }


_MONTHS = {
    "stycznia": 1,
    "lutego": 2,
    "marca": 3,
    "kwietnia": 4,
    "maja": 5,
    "czerwca": 6,
    "lipca": 7,
    "sierpnia": 8,
    "września": 9,
    "października": 10,
    "listopada": 11,
    "grudnia": 12,
}
_EU_COUNTRIES = [
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "GR",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
]


def closing_date(text):
    """Require an explicit closing day, Polish month and year."""
    match = re.search(
        r"\bdo (\d{1,2}) (" + "|".join(_MONTHS) + r") (20\d{2})\b",
        text,
        re.I,
    )
    if not match:
        return None
    day, month, year = match.groups()
    date = datetime(int(year), _MONTHS[month.lower()], int(day))
    clock = re.search(
        r"(?:godziny|godz\.)\s*(\d{1,2}):(\d{2}) czasu polskiego",
        text,
        re.I,
    )
    if clock:
        local = date.replace(
            hour=int(clock.group(1)),
            minute=int(clock.group(2)),
            tzinfo=WARSAW,
        )
        return (
            local.astimezone(timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
    return date.date().isoformat()


def programme_deadline(body):
    # Current opening/closure notices take priority over old FAQ/calendar text.
    paragraphs = [n.text() for n in nodes(body, "p") if n.text()]
    for text in paragraphs[:3]:
        if re.search(r"wniosk|zgłoszen|[Nn]abór", text):
            result = closing_date(text)
            if result:
                return result
    for heading, children in sections(body):
        if not heading.text().startswith("Termin składania wniosków"):
            continue
        for child in children:
            text = child.text()
            if re.search(r"wniosk|[Nn]abór|rekrut", text):
                result = closing_date(text)
                if result:
                    return result
    return None


def status_for(deadline, text):
    if re.search(r"nabór (?:został zakończony|jest zamknięty)|"
                 r"applications (?:are closed|have closed)", text, re.I):
        return "expired"
    if deadline:
        if len(deadline) == 10:
            today = datetime.now(WARSAW).date().isoformat()
            # A calendar date is not a fabricated end-of-day timestamp.
            if deadline < today:
                return "expired"
        elif deadline <= utc_now():
            return "expired"
        if re.search(r"nabór (?:jest otwarty|[^.]*trwa)", text, re.I):
            return "open"
    return "unknown"


def local_programme(root, path):
    body = content(root)
    title = one(nodes(root, "h1"), "programme title").text()
    text = body.text()
    if not title or not text:
        raise ValueError("Incomplete programme notice")
    url = WEBSITE_URL + path + "/"
    institutional = path in ("eta", "specialist", "inter-country", "sir")
    categories = ["grants"] if institutional else ["scholarships"]
    if path == "biolab":
        categories = ["internships"]
    elif path == "topminds":
        categories = ["training"]
    record = make_record(
        title,
        url,
        categories,
        kind="institutional-grant" if institutional else "opportunity",
        method="publisher-programme-content",
        evidence=[url],
    )
    if path == "topminds":
        record["kind"] = "programme-overview"
    record["deadline"] = programme_deadline(body)
    record["status"] = status_for(record["deadline"], text)
    # Only positive requirements populate citizenship, never residency or names.
    if path not in ("biolab", "sir") and re.search(
        r"polskim obywatelstw|polskie obywatelstwo|polski[emgo]+ obywatelstw",
        text,
        re.I,
    ):
        record["eligible_countries"] = ["PL"]
    if path == "biolab" or re.search(r"[ąćęłńóśźż]", title, re.I):
        record["language"] = LANGUAGE
    if path == "sir":
        record["host_countries"] = ["US"]
    elif institutional and re.search(r"polskich|w Polsce|terytorium RP", text):
        record["host_countries"] = ["PL"]
    elif re.search(r"\bUSA\b|Stanach Zjednoczonych", text):
        record["host_countries"] = ["US"]
    summary = (
        "Official programme; individual degree, affiliation and "
        "application conditions apply."
    )
    if institutional:
        summary = (
            "Institutional application for hosting an academic visitor in "
            "Poland; this is not an individual student application."
        )
    if path == "sir":
        summary = (
            "A US university submits the institutional request, not an "
            "individual. Polish nominees require Polish citizenship; "
            "nominee recruitment occurs only if the administrator requests "
            "candidates. No current individual nomination call is identified."
        )
    elif path == "biolab":
        summary = (
            "One research internship across four US institutions. Polish "
            "citizenship is not required; US citizenship or permanent "
            "residency disqualifies applicants. Active master's/doctoral "
            "status in a Polish institution must be maintained; non-Polish "
            "applicants must also have completed a bachelor's in Poland."
        )
    elif path == "topminds":
        summary = (
            "Mentoring programme for doctoral candidates and final-year "
            "master's students in Polish institutions. The published "
            "closing day has no explicit year (October 29, 16:00 CEST)."
        )
    if record["eligible_countries"] == ["PL"]:
        summary += " Polish citizenship is required."
    if re.search(
        r"(?:brak|nie masz) podwójnego obywatelstwa polsko-amerykańskiego",
        text,
        re.I,
    ):
        summary += (
            " Dual Polish-US citizenship and US permanent residency are "
            "excluded."
        )
    for heading, children in sections(body):
        if not heading.text().startswith("Długość"):
            continue
        duration = " ".join(n.text() for n in children)
        interval = re.search(r"od (\d+) do (\d+) (miesięcy|tygodni)", duration)
        single = re.search(r"okres (\d+) miesięcy", duration)
        if interval:
            unit = "months" if interval.group(3) == "miesięcy" else "weeks"
            summary += (
                f" Published duration: {interval.group(1)}–"
                f"{interval.group(2)} {unit}."
            )
        elif single:
            summary += f" Published duration: {single.group(1)} months."
        elif "Jeden rok akademicki" in duration:
            summary += " Published duration: one academic year."
        elif "pierwszy rok studiów" in duration:
            summary += " Initial funding is for the first study year."
        break
    if record["deadline"]:
        summary += " Published closing date: " + record["deadline"] + "."
    elif path == "inter-country" and "od 1 października do 1 czerwca" in text:
        summary += " Applications run from October 1 to June 1 each year."
    elif path in ("sir", "inter-country"):
        summary += (
            " No complete dated closing instant is published in the "
            "reviewed programme section."
        )
    record["summary"] = summary
    return record


_NATO_COUNTRIES_EXCLUDING_US = [
    "AL",
    "BE",
    "BG",
    "CA",
    "HR",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "GR",
    "HU",
    "IS",
    "IT",
    "LV",
    "LT",
    "LU",
    "ME",
    "NL",
    "MK",
    "NO",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
    "TR",
    "GB",
]


def schuman_variants(root):
    """Preserve named variants with their separate qualifications."""
    body = content(root)
    text = body.text()
    common_deadline = programme_deadline(body)
    records = []
    for heading, children in sections(body):
        title = heading.text()
        if heading.tag != "h3" or not re.search(r"Award|Fulbright", title):
            continue
        anchor = heading.attrs.get("id")
        if not anchor:
            raise ValueError("Missing Schuman variant identity")
        variant = " ".join(n.text() for n in children)
        url = WEBSITE_URL + "schuman-award/#" + anchor
        record = make_record(
            title,
            url,
            ["scholarships"],
            kind="programme-overview",
            method="publisher-named-schuman-variant",
            evidence=[url],
        )
        record["eligible_countries"] = sorted(_EU_COUNTRIES)
        record["host_countries"] = ["US"]
        if "NATO Security" in title:
            if "NATO" not in text:
                raise ValueError("Missing NATO eligibility")
            record["eligible_countries"] = sorted(_NATO_COUNTRIES_EXCLUDING_US)
            summary = (
                "NATO citizens with a PhD undertake three months of "
                "NATO-related research/teaching at a US academic "
                "institution."
            )
        elif title == "Fulbright Schuman Doctoral Research Award":
            summary = (
                "EU citizens with at least a bachelor's degree undertake "
                "doctoral study/research in the US. Projects must address "
                "EU-US relations or EU policy and at least two EU member "
                "states."
            )
        elif "Post-Doctoral" in title:
            summary = (
                "EU citizens with a PhD undertake US research/teaching "
                "addressing EU-US relations or EU policy and at least two "
                "EU member states."
            )
        elif "International Educator" in title:
            summary = (
                "EU citizens with at least a bachelor's degree and "
                "international-education employment at a European "
                "university conduct US research; a US affiliation letter is "
                "required."
            )
        elif "Innovation" in title:
            record["host_countries"] = []
            summary = (
                "EU citizens, with or without a PhD, research the "
                "policy-technology interface and EU-US relations. This "
                "variant states research in one or two EU member states, "
                "without naming specific host countries."
            )
        else:
            raise ValueError("Unreviewed Schuman variant")
        if not variant:
            raise ValueError("Missing substantive Schuman variant")
        record["deadline"] = closing_date(variant) or common_deadline
        record["status"] = status_for(record["deadline"], variant)
        record["summary"] = summary + (
            " US citizenship or US permanent residency disqualifies "
            "applicants."
        )
        if not record["deadline"] and "do 1 grudnia" in text:
            record["summary"] += " The annual December 1 deadline has no year."
        records.append(record)
    if not records:
        raise ValueError("Missing Schuman variants")
    return records


def partner_awards(children):
    """Isolate a partner's list item or paragraph from the parent notice."""
    parent = []
    awards = []
    for child in children:
        links = [
            a for a in nodes(child, "a")
            if a.text() and "/award/" in (a.attrs.get("href") or "")
        ]
        if not links:
            parent.append(child.text())
            continue
        for link in links:
            target = link.attrs["href"]
            if not target.startswith("https://fulbrightscholars.org/award/"):
                raise ValueError("Unrecognized partner award destination")
            notice = link.text()
            for item in child.walk():
                if item.tag in ("li", "p") and link in nodes(item, "a"):
                    if len(nodes(item, "a")) == 1:
                        notice = item.text()
                    break
            awards.append((link, notice))
    return " ".join(parent), awards


def incoming_programmes(root):
    body = content(root)
    index = {
        link.text() for toc in nodes(body, class_name="cnvs-block-toc")
        for link in nodes(toc, "a")
        if (link.attrs.get("href") or "").startswith("#")
    }
    records = []
    for heading, children in sections(body):
        title = heading.text()
        if heading.tag != "h2":
            continue
        if title not in index and not re.search(r"Program|Fulbright", title):
            continue
        index.discard(title)
        text, awards = partner_awards(children)
        anchor = heading.attrs.get("id")
        if not anchor or not text:
            raise ValueError("Incomplete incoming programme")
        url = INCOMING_URL + "#" + anchor
        record = make_record(
            title,
            url,
            ["scholarships"],
            kind="programme-overview",
            method="publisher-incoming-programme",
            evidence=[url],
        )
        if re.search(
            r"obywatel[ie].*Stanów Zjednoczonych|obywatelstwem amerykańskim",
            text,
        ):
            record["eligible_countries"] = ["US"]
        if re.search(r"w Polsce|do Polski", text):
            record["host_countries"] = ["PL"]
        record["summary"] = (
            "Published individual exchange programme. Qualifications and "
            "institutional invitation requirements depend on the programme; "
            "no dated deadline is stated here."
        )
        if "U.S. Scholar" in title:
            record["summary"] = (
                "US citizens with a PhD or terminal degree undertake 3–10 "
                "months of teaching/research in Poland. The annual "
                "February–September calendar has no exact current year."
            )
        elif "U.S. Student" in title:
            record["summary"] = (
                "US citizens with a bachelor's degree before the grant, "
                "but before a PhD, undertake 9–10 months of research in "
                "Poland. A Polish host-institution invitation letter is "
                "required. No dated application round is stated here."
            )
        elif "English Teaching Assistant" in title:
            record["summary"] = (
                "US citizens with a bachelor's degree, before a PhD, teach "
                "English in Poland for nine months. No invitation letter "
                "is required; the Commission allocates host universities. "
                "The institutional host application is a separate call."
            )
        if "Specialist" in title:
            record["summary"] = (
                "American specialist visits to invited Polish institutions for "
                "14–42 days. Host-institution application is a separate call. "
                "No dated individual deadline is stated here."
            )
        if "Schuman" in title:
            record["summary"] = (
                "US-citizen research in the European Union; the reverse "
                "EU-citizen US research call has its own programme page. No "
                "complete dated deadline or specific host-country list is "
                "stated here."
            )
        record["deadline"] = closing_date(text)
        record["status"] = status_for(record["deadline"], text)
        records.append(record)
        for link, notice in awards:
            target = link.attrs["href"]
            partner = make_record(
                link.text().removesuffix(" NEW"),
                target,
                ["scholarships"],
                kind="programme-overview",
                host_countries=["PL"],
                method="publisher-named-partner-programme",
                evidence=[url, target],
            )
            partner["eligible_countries"] = record["eligible_countries"]
            partner["deadline"] = closing_date(notice)
            partner["status"] = status_for(partner["deadline"], notice)
            partner["summary"] = (
                "Named Polish partner award in the US Scholar programme. "
                "US citizenship and a PhD or terminal degree apply. "
                "Teaching or research lasts 3–10 months."
            )
            records.append(partner)
    if not records or index:
        raise ValueError("Incomplete incoming programme directory")
    expected = {
        link.attrs["href"] for link in nodes(body, "a")
        if link.text() and "/award/" in (link.attrs.get("href") or "")
    }
    if expected.difference(record["url"] for record in records):
        raise ValueError("Unmatched partner awards")
    return records


def format_records(pages, previous):
    """Filter only after a complete scan and preserve unchanged timestamps."""
    candidates = {}
    errors = []
    for url, root in pages:
        path = url.removeprefix(WEBSITE_URL).strip("/")
        try:
            if url == INCOMING_URL:
                records = incoming_programmes(root)
            elif path == "schuman-award":
                records = schuman_variants(root)
            else:
                records = [local_programme(root, path)]
        except ValueError as error:
            print(f"{url}: {error}")
            errors.append(url)
            continue
        for record in records:
            key = record["id"]
            if key in candidates:
                prior = candidates[key]
                if any(record[field] != prior[field] for field in record
                       if field not in ("created_at", "updated_at", "first_seen_at",
                                        "last_seen_at", "last_checked_at")):
                    errors.append(f"Conflicting programme at {url}")
                continue
            candidates[key] = record
    if errors:
        raise RuntimeError("Incomplete formatting: " + ", ".join(errors))
    old = {item["id"]: item for item in previous}
    retained = []
    for key, record in sorted(candidates.items()):
        if record["status"] == "expired" and key in old and not record["deadline"]:
            record["deadline"] = old[key].get("deadline")
        if record["status"] == "expired" and (
            key not in old or not record["deadline"]
        ):
            reason = record["deadline"] or "closed"
            print(f"Excluded {record['url']} ({reason})")
            continue
        if key in old:
            prior = old[key]
            for field in ("first_seen_at", "created_at"):
                record[field] = prior[field]
            record["updated_at"] = prior["updated_at"]
            prior = dict(prior, last_checked_at=record["last_checked_at"],
                         last_seen_at=record["last_seen_at"])
            if record != prior:
                record["updated_at"] = record["last_seen_at"]
        retained.append(record)
    print(f"{len(candidates)} candidates, {len(retained)} submitted")
    return retained


def metadata(previous, attempt, state, message, records, waits):
    """Preserve the previous success information on incomplete collection."""
    result = dict(previous)
    if records is not None:
        result.update(
            display_name="Fulbright Poland",
            source=SOURCE_ID,
            source_url=SOURCE_URL,
            website_url=WEBSITE_URL,
            language=LANGUAGE,
            publisher_country=PUBLISHER_COUNTRY,
            publisher_type=PUBLISHER_TYPE,
            attribution=ATTRIBUTION,
            license="CC BY-NC 4.0",
            license_url=LICENSE_URL,
            changes="Factual selection and normalization; YouthOpps summaries.",
            last_success_at=attempt,
            last_checked_at=attempt,
            record_count=len(records),
        )
    result.update(
        state=state,
        status="success" if records is not None else "fail",
        last_attempt_at=attempt,
        message=message,
        error=None if records is not None else message,
        timing=waits,
    )
    return result
