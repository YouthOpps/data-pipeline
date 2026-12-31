"""Format linked scholarship programmes for the YouthOpps source pair."""

from collections import Counter
from datetime import date, datetime, timezone
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from .get_data import (
    APPLY, HOSTS, HUB, MASTER, POLICIES, US, WEBSITE, CoverageGap,
)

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


def closure(programme_id, url, deadline):
    """Carry only the evidence needed to update a previously published call."""
    return dict(
        id=programme_id, url=url, status="expired", deadline=deadline
    )


# "Open to applications" describes intake. "Open to citizens" is eligibility.
OPEN_STATUS = (
    r"(?<!no longer )(?<!not )open\b"
    r"(?=\s+to\s+applications?\b|(?!\s+to\b))"
)
RENEWAL = re.compile(rf"\b(?:{OPEN_STATUS}|reopen\w*)\b", re.I)


def closed(text, *, joint=False, qualifier=None):
    subject = (r"Fulbright (?:applications?|call)" if joint else
               r"(?:call|applications?|fellowships?|programmes?|programs?)")
    if qualifier:
        subject += rf"(?: for (?:the )?{qualifier})?"
    match = re.search(
        rf"\b{subject} "
        r"(?:is |are )?(?:now |currently )?"
        r"(?:closed|cancelled|suspended|no longer open)\b"
        r"(?!\s+(?:until|from|on|to|for|in|by)\b)", text, re.I,
    )
    if match and not joint and not match.groups() and re.search(
        rf"\b(?:(?:is|are) (?:now |currently )?{OPEN_STATUS}|reopened)\b",
        text, re.I,
    ):
        raise ValueError("Conflicting programme status")
    return match


def master_mind(articles):
    text = articles[MASTER].text
    year_pair = r"(20\d\d)\s*[-–/]\s*(20\d\d)"
    editions = re.findall(
        r"\b(?:academic year|call|master mind scholarship)\b[^.]{0,45}"
        rf"\b{year_pair}\b", text, re.I,
    )
    if not editions or int(editions[0][1]) != int(editions[0][0]) + 1:
        raise CoverageGap("Missing Master Mind academic year")
    year = "–".join(editions[0])
    key = "master-mind-" + "-".join(editions[0])
    notice = closed(text, qualifier=year_pair)
    pages = [articles[url] for url in (MASTER, APPLY) if url in articles]
    dates = master_deadlines(pages, year_pair, editions[0])
    if notice and notice[1] and notice.groups() != editions[0]:
        renewed = re.search(
            rf"\b(?:call|applications?) for (?:the )?{year_pair} "
            rf"(?:(?:is|are) (?:now )?{OPEN_STATUS}|(?:has|have) reopened)\b",
            text, re.I,
        )
        if not renewed or renewed.groups() != editions[0]:
            raise ValueError("Master Mind closure refers to another edition")
        yield closure(SOURCE + "-master-mind-" + "-".join(notice.groups()),
                      MASTER, dates.get(notice.groups()))
    elif notice:
        if RENEWAL.search(text):
            raise ValueError("Conflicting Master Mind status")
        if len(set(editions)) > 1:
            raise ValueError("Ambiguous closed Master Mind edition")
        yield closure(SOURCE + "-" + key, MASTER, dates.get(editions[0]))
        return
    title = f"Master Mind Scholarship {year}"
    if not all(word in text.lower() for word in (
        "master mind", "tuition", "host institution",
    )):
        raise CoverageGap("Incomplete Master Mind eligibility or tuition")
    if not all(url in articles for url in (HOSTS, APPLY)):
        raise CoverageGap("Missing Master Mind host or application page")
    hosts = articles[HOSTS].text.lower()
    apply = articles[APPLY].text.lower()
    if "institution" not in hosts or "application" not in apply:
        raise CoverageGap("Incomplete Master Mind instructions")
    status = "open" if notice or re.search(
        r"\b(?:call|applications?)\b[^.]{0,80}\b"
        rf"(?:is|are)\s+(?:now\s+)?{OPEN_STATUS}", text, re.I,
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
    yield award(
        key, title, MASTER, summary,
        "Study in Flanders Master Mind call, host institutions and application "
        "instructions. Institution dates apply to individual hosts.",
        status=status, deadline=dates.get(editions[0]),
    )


def master_deadlines(articles, year_pair, current):
    """Only a shared cutoff can expire the entire Master Mind edition."""
    dates = {}
    editions = {current}
    for article in articles:
        editions.update(re.findall(year_pair, article.text))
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
                if not day:
                    continue
                scope = set(re.findall(year_pair, sentence))
                if not scope:
                    scope = set(re.findall(year_pair, heading)) or editions
                if len(scope) != 1:
                    raise ValueError("Ambiguous Master Mind deadline edition")
                edition = scope.pop()
                if dates.setdefault(edition, day) != day:
                    raise ValueError("Conflicting Master Mind programme deadlines")
    return dates


def us_tracks(article, previous, errors):
    """Match each award section to its own provider and application links."""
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
        try:
            if re.search(r"Belgian American Education Foundation|"
                         r"\bB\.?A\.?E\.?F\.?", heading, re.I):
                awards = baef_awards(text, providers)
            elif "fulbright" in heading.lower():
                awards = fulbright_awards(parts, providers, previous, errors)
            elif providers or re.search(
                r"\b(?:fellowships?|programs?|scholarships?|awards?)\b",
                heading, re.I,
            ):
                raise CoverageGap("Unmapped US funding section")
            else:
                continue
            yield from awards
        except (ValueError, OverflowError) as error:
            errors.append(error)


def baef_awards(baef, providers):
    if closed(baef, qualifier=r"B\.?A\.?E\.?F\.?(?: fellowships?)?"):
        yield closure(SOURCE + "-baef-fellowships", US, closing(baef))
        return
    if not providers:
        raise CoverageGap("Missing BAEF provider link")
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


def fulbright_key(track):
    return "fulbright-us-" + track.lower().replace(" ", "-")


def fulbright_awards(parts, providers, previous, errors):
    fulbright = " ".join(parts)
    joint_closed = closed(fulbright, joint=True)
    if not joint_closed and "American citizens" not in fulbright:
        raise ValueError("Unclear Fulbright eligibility")
    names = list(re.finditer(
        r"\bFulbright U\.S\. ([A-Za-z]+(?:[ -][A-Za-z]+)*) Programs?\b",
        fulbright, re.I,
    ))
    common = fulbright[:names[0].start()] if names else fulbright
    if joint_closed and RENEWAL.search(common):
        raise ValueError("Conflicting joint Fulbright status")
    if not names:
        if not joint_closed or re.search(
            r"\b(?:student|scholar|track|individual|only|except|unless|"
            r"some|certain|specific)\b", fulbright, re.I,
        ):
            raise CoverageGap("Missing or ambiguous Fulbright programmes")
        deadline = closing(fulbright)
        for row in previous:
            if row["url"] == US and row["id"].startswith(
                SOURCE + "-fulbright-us-"
            ):
                yield closure(row["id"], US, deadline)
        return
    tracks = Counter(
        fulbright_key(match[1].title()) for match in names
        if not match[0].lower().endswith("programs")
    )
    applications = {}
    named = set()
    resolved = set()
    expected = set()
    for i, match in enumerate(names):
        end = names[i + 1].start() if i + 1 < len(names) else len(fulbright)
        section = fulbright[match.end():end]
        track = match[1].title()
        if match[0].lower().endswith("programs"):
            if joint_closed and RENEWAL.search(section):
                raise ValueError("Conflicting joint Fulbright status")
            common = section
            expected.update(re.split(r"\s+and\s+", track, flags=re.I))
            continue
        named.add(track)
        key = fulbright_key(track)
        if tracks[key] > 1:
            continue
        title = f"Fulbright U.S. {track} Program"
        try:
            track_closed = closed(
                match[0] + section, qualifier=re.escape(match[0]),
            )
            reopened = re.match(
                r"\s+(?:has |have |is |are )?(?:now )?reopened\b", section, re.I,
            )
            if joint_closed and not reopened and RENEWAL.search(section):
                raise ValueError("Conflicting Fulbright track status")
            if reopened and "American citizens" not in fulbright:
                raise ValueError("Unclear reopened Fulbright eligibility")
            if track_closed or (joint_closed and not reopened):
                yield closure(SOURCE + "-" + key, US,
                              closing(section) or closing(common))
                resolved.add(track)
                continue
        except (ValueError, OverflowError) as error:
            errors.append(error)
            continue
        for url, index in providers:
            # Include the separator before the anchor in the joined text.
            position = sum(len(part) + 1 for part in parts[:index])
            if match.start() <= position < end and not re.search(
                r"[.!?]", fulbright[match.end():position]
            ):
                applications.setdefault(url, []).append(
                    (key, track, title, section, common)
                )
                break

    for candidates in applications.values():
        if len(candidates) != 1:
            continue
        key, track, title, section, common = candidates[0]
        try:
            deadline = closing(section) or (
                None if joint_closed else closing(common)
            )
        except (ValueError, OverflowError) as error:
            errors.append(error)
            continue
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
            key,
            title, US, summary,
            "Study in Flanders US funding overview and separate "
            f"{track} application link.", countries=["US"],
            deadline=deadline,
        )
    if any(len(group) > 1 for group in applications.values()):
        raise CoverageGap("Shared Fulbright application link")
    if any(count > 1 for count in tracks.values()):
        raise CoverageGap("Conflicting Fulbright track entries")
    if joint_closed:
        if named - resolved:
            raise CoverageGap("Unresolved reopened Fulbright track")
        for track in expected - named:
            key = fulbright_key(track)
            yield closure(SOURCE + "-" + key, US, closing(common))
        return
    if expected - named or named - resolved:
        raise CoverageGap("Unresolved track in joint Fulbright overview")


def check_directory(articles, records):
    if HUB not in articles:
        raise CoverageGap("Missing scholarship directory")
    hub = articles[HUB]
    if not hub.headings or "scholarship" not in hub.headings[0].lower():
        raise CoverageGap("Missing scholarship directory")
    for heading, _, links in hub.sections():
        if not re.search(
            r"\b(?:funding|scholarships?|fellowships?|awards?)\b", heading, re.I
        ):
            continue
        for target, _ in links:
            if (urlsplit(target).hostname == urlsplit(HUB).hostname
                    and target not in articles and target != WEBSITE):
                raise CoverageGap("Unresolved local funding link")
        if (heading != hub.headings[0] and not links
                and re.search(r"\b(?:scholarships?|fellowships?|awards?)\b",
                              heading, re.I)):
            raise CoverageGap("Unlinked funding section")
    for url in articles:
        if url not in (HUB, MASTER, US, HOSTS, APPLY, *POLICIES):
            path = urlsplit(url).path
            raise CoverageGap(f"Unmapped scholarship article at {path}")
    if not records and MASTER not in articles and US not in articles:
        if not re.search(
            r"\bno (?:current |available )?(?:scholarships|funding|calls)\b",
            hub.text, re.I,
        ) and not any(
            urlsplit(target).hostname not in (None, urlsplit(HUB).hostname)
            for target, _ in hub.links
        ):
            raise CoverageGap("No verified inventory or explicit empty notice")
    if US in articles and not any(
        row["url"] == US for row in records
    ) and not re.search(
        r"\b(?:closed|cancelled|suspended|no (?:current )?funding)\b",
        articles[US].text, re.I,
    ):
        raise CoverageGap("Missing US funding programmes")


def format_records(articles, previous, attempt, checked, result):
    """Keep independent awards even when coverage checks fail."""
    errors = []
    seen = set()
    old = {row["id"]: row for row in previous}
    for url in (MASTER, US):
        if url not in articles:
            continue
        awards = (master_mind(articles) if url == MASTER else
                  us_tracks(articles[url], previous, errors))
        try:
            for record in awards:
                key = record["id"]
                if key in seen:
                    result.pop(key, None)
                    errors.append(CoverageGap("Duplicate award ID"))
                    continue
                seen.add(key)
                prior = old.get(key, {})
                if record["status"] == "expired":
                    if prior.get("url") != record["url"]:
                        continue
                    record = dict(
                        prior, status="expired",
                        deadline=record["deadline"] or prior.get("deadline"),
                    )
                same = all(prior.get(k) == v for k, v in record.items()
                           if k not in ("last_seen_at", "last_checked_at"))
                record.update(
                    created_at=prior.get("created_at", attempt),
                    first_seen_at=prior.get("first_seen_at", attempt),
                    updated_at=(prior.get("updated_at", attempt) if same
                                else attempt),
                    last_seen_at=attempt, last_checked_at=checked,
                )
                result[key] = record
        except (ValueError, OverflowError) as error:
            errors.append(error)
    if errors:
        reason = "; ".join(map(str, errors))
        if all(isinstance(error, CoverageGap) for error in errors):
            raise CoverageGap(reason)
        raise ValueError(reason)
    check_directory(articles, result.values())
