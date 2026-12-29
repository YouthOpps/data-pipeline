"""Format linked scholarship programmes for the YouthOpps source pair."""

from datetime import date, datetime, timezone
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .get_data import APPLY, HOSTS, HUB, MASTER, POLICIES, US, WEBSITE

SOURCE = "be-study-in-flanders"
DATE_ZONE = ZoneInfo("Europe/Brussels")
ATTRIBUTION = (
    "Study in Flanders (VLUHR) https://www.studyinflanders.be/ "
    "and the named programme administrators"
)
IDENTITY = dict(
    source=SOURCE, source_url=MASTER, website_url=WEBSITE,
    name="Study in Flanders — official scholarship calls and programme "
         "overviews",
    display_name="VLUHR", language="en", publisher_country="BE",
    publisher_type="education-network", attribution=ATTRIBUTION,
)


def timestamp():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")


def closing(text):
    """Only take explicit programme-wide dates from the award description."""
    dates = set()
    for match in re.finditer(
        r"\b(?:application deadline|deadline for applications|apply by|"
        r"applications close(?: on)?)\s*(?:is|:|on)?\s*"
        r"(\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d))?"
        r"|\d{1,2} [A-Za-z]+ \d{4}|[A-Za-z]+ \d{1,2},? \d{4})",
        text, re.I,
    ):
        value = match[1]
        if re.match(r"[T ]\d", text[match.end():], re.I):
            continue
        if "T" in value and value[0].isdigit():
            datetime.fromisoformat(value)
        elif value[0].isdigit() and "-" in value:
            date.fromisoformat(value)
        else:
            pattern = "%d %B %Y" if value[0].isdigit() else "%B %d %Y"
            value = datetime.strptime(
                value.replace(",", ""), pattern
            ).date().isoformat()
        dates.add(value)
    if len(dates) > 1:
        raise ValueError("Ambiguous programme deadline")
    return next(iter(dates), None)


def expired(deadline, now):
    if not deadline:
        return False
    if "T" in deadline:
        return now > datetime.fromisoformat(deadline)
    day = date.fromisoformat(deadline)
    return now.astimezone(DATE_ZONE).date() > day


def award(key, title, url, summary, evidence, *, countries=(),
          category="scholarships", status="unknown", deadline=None):
    return dict(
        id=SOURCE + "-" + key, title=title, url=url, source=SOURCE,
        source_url=MASTER, published_at=None, summary=summary, tags=[],
        location=None, deadline=deadline, language="en",
        category=category, categories=[category],
        kind="opportunity" if url == MASTER else "programme-overview",
        host_countries=["BE"], eligible_countries=list(countries),
        publisher_country="BE", status=status,
        classification=dict(
            method="publisher-evidence", status="classified",
            evidence=[ATTRIBUTION, evidence],
        ),
    )


def master_mind(articles):
    text = articles[MASTER].text
    if re.search(
        r"\b(?:call|applications?)\b[^.]{0,80}\b"
        r"(?:closed|cancelled|suspended|no longer open)\b", text, re.I,
    ):
        print("Excluded closed Master Mind call")
        return
    edition = re.search(
        r"\b(?:academic year|call|master mind scholarship)\b[^.]{0,45}"
        r"\b(20\d\d)\s*[-–/]\s*(20\d\d)\b", text, re.I,
    )
    if not edition or int(edition[2]) != int(edition[1]) + 1:
        raise ValueError("Missing Master Mind academic year")
    year = "–".join(edition.groups())
    title = f"Master Mind Scholarship {year}"
    if not all(word in text.lower() for word in (
        "master mind", "tuition", "host institution",
    )):
        raise ValueError("Incomplete Master Mind eligibility or tuition")
    if not all(url in articles for url in (HOSTS, APPLY)):
        raise ValueError("Missing Master Mind host or application page")
    hosts = articles[HOSTS].text.lower()
    apply = articles[APPLY].text.lower()
    if "institution" not in hosts or "application" not in apply:
        raise ValueError("Incomplete Master Mind instructions")
    status = "open" if re.search(
        r"\b(?:call|applications?)\b[^.]{0,80}\b"
        r"(?:is|are)\s+(?:now\s+)?open\b", text, re.I,
    ) else "unknown"
    grant = re.search(
        r"grant of €([\d. ]+?) or €([\d. ]+?) per academic year", text, re.I
    )
    summary = (
        f"Study in Flanders lists the {year} Master Mind Scholarship for "
        "international master’s students. Apply through a participating "
        "Flemish institution and check its deadline and eligibility rules."
    )
    if grant and "eea tuition" in text.lower():
        amounts = [int(re.sub(r"[. ]", "", value)) for value in grant.groups()]
        summary = (
            f"Apply directly to a participating Flemish institution for "
            f"{year} master’s study. The host sets its deadline and awards "
            f"€{amounts[0]:,} or €{amounts[1]:,} per academic year. "
            "Recipients pay EEA tuition rates."
        )
        if re.search(r"previous degree should not have been obtained at "
                     r"a Flemish higher education institution", text, re.I):
            summary += (
                " Your previous degree must come from outside Flemish higher "
                "education."
            )
        if "already enrolled" in text and "preparatory programme" in text:
            summary += (
                " Current enrolment generally rules out applicants, with an "
                "exception for a qualifying preparatory programme."
            )
    deadline = master_deadline(articles[MASTER], articles[APPLY])
    yield award(
        "master-mind-" + "-".join(edition.groups()), title, MASTER, summary,
        "Study in Flanders Master Mind call, host institutions and application "
        "instructions. Institution dates apply to individual hosts.",
        status=status, deadline=deadline,
    )


def master_deadline(*articles):
    """Only a shared cutoff can expire the entire Master Mind edition."""
    dates = set()
    for article in articles:
        for heading, parts, _ in article.sections():
            if re.search(r"\b(?:host|institution|university)\b", heading, re.I):
                continue
            for sentence in re.split(r"(?<=[.!?])\s+", " ".join(parts)):
                if not re.search(
                    r"\b(?:(?:central|common|programme-wide|"
                    r"scholarship-wide)"
                    r" (?:application )?(?:deadline|cutoff)|"
                    r"all (?:hosts|institutions|applicants)|"
                    r"every (?:host|institution|applicant))\b", sentence, re.I,
                ):
                    continue
                if re.search(
                    r"\b(?:each|individual|separate|different|own|vary|"
                    r"depending|respective|no common|no central|"
                    r"for your (?:host|institution)|at the university)\b",
                    sentence, re.I,
                ):
                    continue
                day = closing(sentence)
                if day:
                    dates.add(day)
    if len(dates) > 1:
        raise ValueError("Conflicting Master Mind programme deadlines")
    return next(iter(dates), None)


def us_tracks(article):
    """Match each award section to its own provider and application links."""
    seen = set()
    sections = set()
    for heading, parts, links in article.sections():
        section = (heading, tuple(parts), tuple(links))
        if section in sections:
            continue
        sections.add(section)
        text = " ".join(parts)
        providers = [(url, index) for url, index in links
                     if urlsplit(url).scheme in ("https", "http")
                     and urlsplit(url).netloc != urlsplit(US).netloc]
        if re.search(r"Belgian American Education Foundation|"
                     r"\bB\.?A\.?E\.?F\.?", heading, re.I):
            awards = baef_awards(text, providers)
        elif "fulbright" in heading.lower():
            awards = fulbright_awards(parts, providers)
        elif providers or re.search(
            r"\b(?:fellowships?|programs?|scholarships?|awards?)\b",
            heading, re.I,
        ):
            raise ValueError("Unmapped US funding section")
        else:
            continue
        for record in awards:
            if record["id"] in seen:
                raise ValueError("Duplicate US award section")
            seen.add(record["id"])
            yield record


def baef_awards(baef, providers):
    if re.search(r"\b(?:closed|cancelled|suspended)\b", baef, re.I):
        print("Excluded closed BAEF fellowships")
        return
    if not providers:
        raise ValueError("Missing BAEF provider link")
    if not re.search(r"citizens or permanent residents", baef, re.I):
        raise ValueError("Unclear BAEF eligibility")
    summary = (
        "U.S. citizens or permanent residents can apply for advanced "
        "study or research at a Belgian higher education institution."
    )
    terms = re.search(
        r"up to (\d+) fellowships.*?\$([\d ,]+) for master.*?"
        r"\$([\d ,]+) for postdoctoral", baef, re.I,
    )
    if terms and "one academic year" in baef:
        count, masters, postdoc = terms.groups()
        summary += (
            f" The overview lists up to {count} one-year fellowships "
            f"with ${masters.replace(' ', ',')} for master’s or PhD "
            f"students and ${postdoc.replace(' ', ',')} for "
            "postdoctoral fellows."
        )
    yield award(
        "baef-fellowships",
        "Belgian American Education Foundation Fellowships (B.A.E.F.)",
        US, summary, "Study in Flanders US funding overview and BAEF "
        "provider link.", category="fellowships", deadline=closing(baef),
    )

def fulbright_awards(parts, providers):
    fulbright = " ".join(parts)
    if re.search(r"\bFulbright (?:applications?|call) (?:is|are) closed\b",
                 fulbright, re.I):
        print("Excluded closed Fulbright call")
        return
    if "American citizens" not in fulbright:
        raise ValueError("Unclear Fulbright eligibility")
    names = list(re.finditer(
        r"\bFulbright U\.S\. ([A-Za-z]+(?:[ -][A-Za-z]+)*) Programs?\b",
        fulbright, re.I,
    ))
    if not names:
        raise ValueError("Missing Fulbright programmes")
    common = fulbright[:names[0].start()]
    targets = set()
    named = set()
    resolved = set()
    expected = set()
    for i, match in enumerate(names):
        end = names[i + 1].start() if i + 1 < len(names) else len(fulbright)
        section = fulbright[match.end():end]
        track = match[1].title()
        if match[0].lower().endswith("programs"):
            common = section
            expected.update(re.split(r"\s+and\s+", track, flags=re.I))
            continue
        named.add(track)
        title = f"Fulbright U.S. {track} Program"
        if re.search(r"\b(?:closed|cancelled|suspended)\b", section, re.I):
            print(f"Excluded closed {title}")
            resolved.add(track)
            continue
        links = []
        for url, index in providers:
            # Include the separator before the anchor in the joined text.
            position = sum(len(part) + 1 for part in parts[:index])
            if match.start() <= position < end and not re.search(
                r"[.!?]", fulbright[match.end():position]
            ):
                links.append(url)
        if not links:
            continue
        if links[0] in targets or track in resolved:
            raise ValueError(f"Missing distinct application link for {title}")
        targets.add(links[0])
        resolved.add(track)
        summary = (
            f"Study in Flanders lists the {title} for American citizens. "
        )
        if all(
            word in common.lower() for word in (
                "study", "research", "teaching", "flemish",
            )
        ):
            summary += (
                "The joint overview covers study, research and teaching at "
                "Flemish institutions. "
            )
        summary += (
            "Follow the individual application link for this track’s "
            "eligibility and deadlines."
        )
        yield award(
            "fulbright-us-" + track.lower().replace(" ", "-"),
            title, US, summary,
            "Study in Flanders US funding overview and separate "
            f"{track} application link.", countries=["US"],
            deadline=closing(section) or closing(common),
        )
    if expected - named or named - resolved:
        raise ValueError("Unresolved track in joint Fulbright overview")


def format_records(articles, previous, attempt, checked):
    """Refresh timestamps after reconciling all linked programmes."""
    hub = articles[HUB]
    if not hub.headings or "scholarship" not in hub.headings[0].lower():
        raise ValueError("Missing scholarship directory")
    for heading, _, links in hub.sections():
        if not re.search(
            r"\b(?:funding|scholarships?|fellowships?|awards?)\b", heading, re.I
        ):
            continue
        for target, _ in links:
            if (urlsplit(target).hostname == urlsplit(HUB).hostname
                    and target not in articles and target != WEBSITE):
                raise ValueError("Unresolved local funding link")
        if (heading != hub.headings[0] and not links
                and re.search(r"\b(?:scholarships?|fellowships?|awards?)\b",
                              heading, re.I)):
            raise ValueError("Unlinked funding section")
    records = []
    for url in articles:
        if url == MASTER:
            records.extend(master_mind(articles))
        elif url == US:
            records.extend(us_tracks(articles[url]))
        elif url not in (HUB, HOSTS, APPLY, *POLICIES):
            raise ValueError(f"Unmapped scholarship article at {url}")
    if not records and MASTER not in articles and US not in articles:
        if not re.search(
            r"\bno (?:current |available )?(?:scholarships|funding|calls)\b",
            hub.text, re.I,
        ) and not any(
            urlsplit(target).hostname not in (None, urlsplit(HUB).hostname)
            for target, _ in hub.links
        ):
            raise ValueError("No verified inventory or explicit empty notice")
    if US in articles and not any(
        row["url"] == US for row in records
    ) and not re.search(
        r"\b(?:closed|cancelled|suspended|no (?:current )?funding)\b",
        articles[US].text, re.I,
    ):
        raise ValueError("Missing US funding programmes")
    old = {row["id"]: row for row in previous}
    now = datetime.fromisoformat(checked)
    result = []
    for record in sorted(records, key=lambda row: row["id"]):
        prior = old.get(record["id"], {})
        if expired(record["deadline"], now):
            if not prior:
                continue
            record["status"] = "expired"
        same = all(prior.get(k) == v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", attempt),
            first_seen_at=prior.get("first_seen_at", attempt),
            updated_at=prior["updated_at"] if same else attempt,
            last_seen_at=attempt, last_checked_at=checked,
        )
        result.append(record)
    print(f"Read {len(records)} awards, skipped {len(records) - len(result)} "
          "previously unseen expiries")
    return result
