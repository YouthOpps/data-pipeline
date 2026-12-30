"""Collect official National Scholarship Programme mobility awards."""

import argparse
import contextlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import hashlib
import os
from html.parser import HTMLParser
from http.client import IncompleteRead
import ipaddress
import io
import json
import math
import re
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

from common import data_source
from common.rate_limit import RateLimit

if os.name == "posix":
    import fcntl

SOURCE_ID = "sk-national-scholarship-programme"
SOURCE_URL = "https://www.scholarships.sk/en/main/o-programe"
WEBSITE_URL = (
    "https://www.scholarships.sk/en/main/programme-terms-and-conditions/"
)
LANGUAGE = "en"
PUBLISHER_COUNTRY = "SK"
PUBLISHER_TYPE = "nonprofit"
ATTRIBUTION = "SAIA, n. o. – www.saia.sk"
MIN_PUBLISHER_INTERVAL = 12.2
TRANSPORT_ERRORS = (urllib.error.URLError, TimeoutError, OSError, IncompleteRead)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style", "noscript"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class PublisherHTML(HTMLParser):
    """Small structural parser retaining the publisher's content boundaries."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in (
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ):
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag=None, class_name=None):
    return [
        n
        for n in node.walk()
        if (tag is None or n.tag == tag)
        and (
            class_name is None or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


def page(url, inventory=False):
    delay = check_robots(url)
    for _ in range(2):
        document = fetch_source(url, min_interval=delay, inventory=inventory)
        complete = re.search(r"</body\s*>\s*(?:</html\s*>\s*)?$", document, re.I)
        if complete:
            break
    return PublisherHTML(document).root, bool(complete)


PAGES = {
    "home": "https://www.scholarships.sk/en",
    "slovak-home": "https://www.stipendia.sk/sk/",
    "legal": (
        "https://www.saia.sk/en/main/about-us-main/"
        "legal-information-and-data-protection/"
    ),
}
TERMS_PDF = (
    "https://www.saia.sk/_user/documents/SAIA/pravne-info/"
    "VZP-SAIA-weby2018-SK.pdf"
)
TERMS_HASH = "79426e09e2fa247e7a3e7dcfee669ad298b9eace24576c0e198582a90a8bb826"

# Separate robots refusals under #17. Release each only on evidence for
# that origin. The shared budget remains independent of these decisions.
ACCESS_HOLDS = {
    "scholarships.sk": "8140071086",
    "stipendia.sk": "8142775355",
}


def check_hold(url):
    host = urllib.parse.urlsplit(url).hostname.lower().removeprefix("www.")
    if host in ACCESS_HOLDS:
        raise PublisherBlocked(
            f"Unresolved robots refusal for {host} under #17 "
            f"(issuecomment-{ACCESS_HOLDS[host]})", "access", 403
        )


def content(root):
    """Select the actual article, excluding menus and personal testimonials."""
    return one(nodes(root, "div", "content-sm"), "NSP factual article")


def check_legal_restrictions(article):
    """Match explicit restrictions on collection or reuse in the legal article."""
    activity = (
        r"(?:automated (?:data |content )?(?:collection|extraction|scraping)"
        r"|(?:web |data )?scraping|redistribution|redistributing"
        r"|automatizovaný zber|ďalšie šírenie)"
    )
    subject = (
        r"(?: of (?:any |this |the |our |saia |website |public )*"
        r"(?:data|content|information|pages|materials|website)"
        r"| (?:údajov|informácií|obsahu))?"
    )
    prohibition = (
        r"(?:strictly |expressly )?"
        r"(?:prohibited|forbidden|not (?:allowed|permitted)|zakázan[ýéá])"
    )
    ban = r"(?:prohibit(?:s|ed)?|forbid(?:s)?|zakazuje sa|je zakázané)"
    restriction = re.compile(
        rf"\b{activity}{subject}(?: (?:and|or|a|alebo) {activity}{subject})? "
        rf"(?:is |are |je |sú ){prohibition}\b"
        rf"|\b{ban} "
        rf"(?:any |all )?{activity}\b"
        r"|\b(?:must not|may not|do not|cannot|are not permitted to) "
        r"(?:scrape|redistribute|automatically collect|"
        r"collect (?:data|content) automatically)\b"
    )
    for clause in re.split(r"[.!?;]+", article.text().casefold()):
        clause = clause.strip()
        # An unfamiliar qualifier can obscure the scope of an explicit ban.
        if not restriction.search(clause) and not (
            re.search(rf"\b{activity}\b", clause)
            and re.search(rf"\b(?:{prohibition}|{ban})\b", clause)
        ):
            continue
        # Clause 5 permits attributed, timestamped noncommercial distribution.
        if re.fullmatch(
            rf"commercial redistribution is {prohibition}"
            rf"|redistribution{subject} is {prohibition} "
            r"for commercial (?:purposes|use)(?: only)?",
            clause,
        ):
            continue
        if not restriction.fullmatch(clause):
            raise AdapterError(
                "SAIA restriction scope requires review", "access"
            )
        retain_refusal()
        raise PublisherBlocked(
            "SAIA prohibits automated collection or reuse", "access"
        )


def links(root, url):
    """Follow publisher links on this origin, retaining fragments for tracks."""
    base = next((node.attrs.get("href") for node in nodes(root, "base")), None)
    base = urllib.parse.urljoin(url, base or url)
    origin = urllib.parse.urlsplit(url).netloc
    for link in nodes(root, "a") + nodes(root, "link"):
        if link.tag == "link" and not (
            {"next", "canonical"} & set(link.attrs.get("rel", "").split())
        ):
            continue
        target = urllib.parse.urljoin(base, link.attrs.get("href", ""))
        parts = urllib.parse.urlsplit(target)
        if parts.scheme == "https" and parts.netloc == origin:
            yield target, link


def verify_legal(root):
    article = one(
        [n for n in root.walk() if n.attrs.get("id") == "contentcol"],
        "SAIA terms article",
    )
    check_legal_restrictions(article)
    if not any(url == TERMS_PDF for url, _ in links(root, PAGES["legal"])):
        raise AdapterError("Missing binding conditions", "parse")
    check_terms_policy()


def check_terms_policy():
    """Verify the reviewed binding public terms, without publishing the PDF."""
    delay = check_robots(TERMS_PDF)
    for attempt in range(2):
        try:
            status, _, document = request_bytes(TERMS_PDF, interval=delay)
        except TRANSPORT_ERRORS as error:
            budget_available()
            if attempt:
                raise AdapterError(
                    "SAIA binding terms unavailable", "fetch"
                ) from error
            continue
        if not 500 <= status < 600 or attempt:
            break
    if status != 200:
        raise AdapterError(
            f"SAIA binding terms returned HTTP {status}", "fetch"
        )
    if hashlib.sha256(document).hexdigest() != TERMS_HASH:
        raise AdapterError("SAIA binding terms require review", "parse")


MONTHS = (
    "január február marec apríl máj jún júl august september október "
    "november december"
).split()
CUTOFF = re.compile(
    r"\b(?:application deadline|deadline for (?:the )?(?:submission"
    r" of applications|applications)|apply by|submit applications by"
    r"|uzávierk[ay] (?:na podávanie )?žiadostí|termín (?:na )?podávania žiadostí"
    r"|(?:podávať|podať|predkladať) žiadosti)\s*"
    r"(?:(?:is|je|on|of|do|:|–|-)\s*)*"
    r"(?:(?P<day>\d{1,2})\.?\s*(?P<month>\d{1,2}|[^\W\d_]+)\.?\s*"
    r"|(?P<english>[a-z]+)\s+(?P<ordinal>\d{1,2})(?:st|nd|rd|th)?,?\s+)"
    r"(?P<year>\d{4})\b"
    r"(?:\s*,?\s*(?:at|o|do)?\s*(\d{1,2})[:.](\d{2})\s*(?:h(?:od)?\.?\s*)?"
    r"(CEST|CET|SEČ|SELČ)?)?",
    re.IGNORECASE,
)


def application_deadlines(text):
    """Use only dated application cutoffs, never mobility or delivery dates."""
    dates = set()
    for match in CUTOFF.finditer(text):
        month = (match["month"] or match["english"]).lower()
        day = int(match["day"] or match["ordinal"])
        if month.isdigit():
            month = int(month)
        elif month in MONTHS:
            month = MONTHS.index(month) + 1
        else:
            try:
                month = datetime.strptime(month, "%B").month
            except ValueError:
                continue
        hour, minute, zone = match.groups()[-3:]
        if not hour:
            dates.add(datetime(int(match["year"]), month, day))
            continue
        offset = {"CET": 1, "SEČ": 1, "CEST": 2, "SELČ": 2}.get(
            (zone or "").upper()
        )
        tz = (
            timezone(timedelta(hours=offset))
            if offset else ZoneInfo("Europe/Bratislava")
        )
        closing = datetime(
            int(match["year"]), month, day, int(hour), int(minute),
            tzinfo=tz,
        )
        dates.add(closing)
    timed_days = {value.date() for value in dates if value.tzinfo}
    return {
        value for value in dates if value.tzinfo or value.date() not in timed_days
    }


@dataclass(frozen=True)
class Notice:
    url: str
    intake: tuple
    tracks: frozenset
    closing: datetime
    closed_tracks: frozenset


CLOSED = re.compile(
    r"applications? (?:are |have )?closed|call (?:is |has been )?closed|"
    r"prijímanie žiadostí (?:je |bolo )?ukončené|výzva (?:je |bola )?uzavretá",
    re.I,
)


def applicant_groups(clause, direction):
    """Read the applicant list before instructions about supporting documents."""
    applicants = re.split(
        r"\b(?:must|should|need to|are required to|provide|submit|attach|"
        r"may apply|can apply|are eligible|require|supported by|"
        r"letters?|invitations?|references?|supervisors?|mentors?|"
        r"predložiť|priložiť|potvrdenie|pozvanie|odporúčanie)\b",
        clause, maxsplit=1,
    )[0]
    tracks = set()
    if re.search(
        r"\b(?:phd|doctoral (?:students|candidates)|doktorand\w*)\b", applicants
    ):
        tracks.add("phd")
    students = re.sub(
        r"\b(?:phd|doctoral|postdoctoral|doktorandsk\w+)\s+(?:students?|študent\w*)",
        "", applicants,
    )
    if re.search(r"\b(?:students?|študent\w*)\b", students):
        tracks.add("student")
    if direction == "incoming" and re.search(
        r"\b(?:teachers?|researchers?|artists?|učiteľ\w*|výskumn\w+ pracovník\w*|"
        r"umel\w+)\b", applicants,
    ):
        tracks.add("academic-artist")
    if direction == "outgoing" and re.search(
        r"\b(?:postdoctoral|postdoktorand\w*)\b", applicants
    ):
        tracks.add("postdoc")
    return tracks


def applicant_clauses(text, phrases):
    """Carry a closure predicate across a coordinated list of recipients."""
    for sentence in re.split(r"[;\n!?]|\.(?=\s|$)", text):
        parts = re.split(
            rf"((?:,?\s*\b(?:and|but|while|whereas|a|ale|or|alebo)\b|,)\s*)"
            rf"(?=(?:{phrases}|{CLOSED.pattern})\b)", sentence,
        )
        shared = False
        for index in range(0, len(parts), 2):
            clause = parts[index].strip()
            if index and re.search(
                r"\b(?:but|while|whereas|ale)\b", parts[index - 1]
            ):
                shared = False
            if re.search(r"\b(?:may|can) apply\b", clause):
                shared = False
            has_closure = bool(CLOSED.search(clause))
            if has_closure:
                shared = bool(
                    re.match(r"(?:all )?applications are closed for\b", clause)
                )
            yield clause, shared or has_closure


def application_scope(text, direction):
    """Bind eligibility and closure to the same directional applicant clause."""
    scope = {
        "incoming": r"foreign applicants|incoming|from abroad|to slovakia|"
                    r"zo zahraničia|zahraničn\w+ uchádzač\w*|na slovensko",
        "outgoing": r"outgoing|from slovakia|resident[s]? in slovakia|"
                    r"zo slovenska|do zahraničia",
    }
    phrases = "|".join(scope.values())
    text = re.sub(r"\bph\.d\.", "phd", text.casefold())
    tracks, closed, directions = set(), set(), set()
    unscoped = False
    all_closed = False
    for clause, is_closed in applicant_clauses(text, phrases):
        sides = {
            key for key, pattern in scope.items()
            if re.search(rf"\b(?:{pattern})\b", clause)
        }
        if len(sides) > 1:
            raise AdapterError("Ambiguous NSP mobility direction")
        directions.update(sides)
        if not sides and is_closed:
            statement = clause.strip()
            if any(applicant_groups(statement, side) for side in scope):
                raise AdapterError("Closure without mobility direction")
            if re.fullmatch(
                r"all applications (?:are|have) closed|"
                r"applications are closed (?:for all applicants|in both directions)|"
                r"všetky žiadosti sú uzavreté", statement
            ):
                all_closed = True
            elif CLOSED.fullmatch(statement):
                unscoped = True
            else:
                raise AdapterError("Ambiguous application closure")
        if direction not in sides:
            continue
        if re.search(r"\b(?:except|excluding|okrem|s výnimkou)\b", clause):
            raise AdapterError("Ambiguous applicant groups")
        groups = applicant_groups(clause, direction)
        tracks.update(groups)
        if is_closed:
            if not groups or re.search(r"\b(?:may|can) apply\b", clause):
                raise AdapterError("Missing affected applicant groups")
            closed.update(groups)
    if not tracks:
        raise AdapterError("Missing eligible applicant groups")
    if all_closed:
        closed.update(tracks)
    elif unscoped:
        if len(directions) != 1 or len(tracks) != 1:
            raise AdapterError("Ambiguous application closure")
        closed.update(tracks)
    return frozenset(tracks), frozenset(closed & tracks)


def intake_key(text):
    """Identify the advertised study period independently of the cutoff."""
    years = set(re.findall(r"\b(\d{4})\s*[/–-]\s*(\d{2,4})\b", text))
    if len(years) != 1:
        raise AdapterError("Missing or ambiguous academic year")
    first, second = years.pop()
    if int(first) + 1 != int(second) and str(int(first) + 1)[-2:] != second:
        raise AdapterError("Invalid academic year")
    terms = set()
    if re.search(r"(?:summer|spring|letn\w+)\s+semest", text, re.I):
        terms.add("summer")
    if re.search(r"(?:winter|autumn|zimn\w+)\s+semest", text, re.I):
        terms.add("winter")
    return int(first), tuple(sorted(terms))


def application_notice(text, url, direction, previous):
    """Use one verified cutoff, or the same published notice on early closure."""
    dates = application_deadlines(text)
    intake = intake_key(text)
    tracks, closed = application_scope(text, direction)
    if closed:
        anchors = {
            anchor for side, track, anchor, _ in TRACKS
            if side == direction and track in closed
        }
        originals = {
            datetime.fromisoformat(row["deadline"]) for row in previous
            if row.get("deadline") and "Application notice: " + url
            in row["classification"]["evidence"]
            and "Study period: " + str(intake) in row["classification"]["evidence"]
            and urllib.parse.urlsplit(row["url"]).fragment in anchors
        }
        if originals and closed == tracks:
            dates = originals
    if len(dates) != 1:
        raise AdapterError("Missing or conflicting NSP application cutoff")
    return Notice(url, intake, tracks, dates.pop(), closed)


def paired_rounds(incoming, outgoing):
    """Reconcile intake and times while keeping each notice's own eligibility."""
    rounds = []
    for day in sorted(incoming.keys() | outgoing.keys()):
        if day not in incoming or day not in outgoing:
            if datetime.fromisoformat(day).date() < datetime.now(
                ZoneInfo("Europe/Bratislava")
            ).date():
                continue
            raise AdapterError("Unpaired current application notice")
        notices = incoming[day], outgoing[day]
        if notices[0].intake != notices[1].intake:
            raise AdapterError("Conflicting NSP study periods")
        instants = {
            n.closing.astimezone(timezone.utc) for n in notices if n.closing.tzinfo
        }
        if len(instants) > 1:
            raise AdapterError("Conflicting NSP application times")
        closing = next(iter(instants), datetime.fromisoformat(day))
        rounds.append((day, closing, *notices))
    if not rounds:
        raise AdapterError("Incomplete two-way application rounds")
    return rounds


def discover_links(
    root, url, news_path, anchors, pending, seen, listing, candidates, next_links
):
    """Queue independent links before parsing this page's facts."""
    current = urllib.parse.urlsplit(url).path.rstrip("/")
    canonical = url
    next_targets = set()
    for target, link in links(root, url):
        target, fragment = urllib.parse.urldefrag(target)
        path = urllib.parse.urlsplit(target).path
        rel = link.attrs.get("rel", "").split()
        if re.search(r"/(?:login|register|account|prihlasenie)(?:/|$)", path, re.I):
            continue
        if "canonical" in rel:
            canonical = target
            if url in candidates:
                candidates.add(target)
            if target not in seen:
                pending[target] = listing
            continue
        if "next" in rel:
            next_targets.add(target)
        pagination = "next" in rel or (listing and link.text().strip().isdigit())
        inventory = pagination or path.rstrip("/").endswith(news_path)
        main = "/main/" in path and (
            url in PAGES.values() or path.startswith(current + "/")
        )
        candidate = listing and re.search(
            r"\b(?:call|apply|applications?|výzv\w*|žiadost\w*)\b",
            link.text(), re.I,
        )
        if candidate and not inventory:
            candidates.add(target)
        if target in seen:
            continue
        if news_path in path or inventory or fragment in anchors or main or candidate:
            pending[target] = inventory or pending.get(target, False)
    if len(next_targets) > 1:
        raise AdapterError("Ambiguous NSP inventory cursor")
    if next_targets:
        target = next_targets.pop()
        cursor = target
        visited = {url}
        while True:
            if cursor in visited:
                raise AdapterError("Repeated NSP inventory cursor")
            if cursor not in next_links:
                break
            visited.add(cursor)
            cursor = next_links[cursor]
        next_links[url] = target
    return canonical


def read_direction(home, direction, news_path, previous):
    """Discover conditions and dated notices from navigation and news pages."""
    anchors = {track[2] for track in TRACKS if track[0] == direction}
    pending = {home: True}
    next_links = {}
    seen, notices, gaps = set(), {}, []
    unreadable, verified = {}, set()
    candidates, excluded = set(), set()
    terms, rates = None, {}
    while pending:
        url, inventory = pending.popitem()
        if url in seen:
            continue
        seen.add(url)
        path = urllib.parse.urlsplit(url).path
        try:
            root, complete = page(url, inventory)
            canonical = discover_links(
                root, url, news_path, anchors, pending, seen, inventory,
                candidates, next_links,
            )
            if not complete:
                raise AdapterError("Incomplete publisher document")
            article = nodes(root, "div", "content-sm")
            if not article:
                if not inventory and "/main/" not in path:
                    raise AdapterError("Unreadable news article")
                continue
            body = one(article, "programme article")
            ids = {n.attrs.get("id") or n.attrs.get("name") for n in body.walk()}
            if anchors <= ids:
                if terms and content(terms[1]).text() != body.text():
                    raise AdapterError("Conflicting applicant conditions")
                terms = (url, root)
            if direction == "outgoing":
                for start, columns in outgoing_funding(body).items():
                    if start in rates and rates[start] != columns:
                        raise AdapterError("Conflicting dated rate schedules")
                    rates[start] = columns
            if url not in candidates and (inventory or "/main/" in path):
                continue
            text = body.text()
            if not text:
                raise AdapterError("Empty news article")
            if re.search(
                r"\b(?:results of the call|successful applicants|výsledky výzvy)\b",
                text, re.I,
            ) and not application_deadlines(text):
                excluded.update((url, canonical))
                continue
            if not re.search(
                r"\b(?:NSP|national scholarship programme|"
                r"národn\w+ štipendijn\w+ program\w*)\b", text, re.I
            ) or not re.search(
                r"\b(?:call|apply|applications?|výzv\w*|žiadost\w*)\b", text, re.I
            ):
                continue
            try:
                notice = application_notice(text, canonical, direction, previous)
            except (AdapterError, ValueError) as error:
                unreadable[canonical] = path + ": " + safe_error(error)
                continue
            verified.update((url, canonical))
            day = notice.closing.date().isoformat()
            prior = notices.get(day)
            if prior and (
                prior.intake != notice.intake or prior.tracks != notice.tracks
                or prior.closed_tracks != notice.closed_tracks or (
                    prior.closing.tzinfo and notice.closing.tzinfo
                    and prior.closing != notice.closing
                )
            ):
                raise AdapterError("Conflicting application notices")
            if not prior or notice.closing.tzinfo:
                notices[day] = notice
        except ValueError:
            gaps.append("Invalid application date on " + path)
        except AdapterError as error:
            if error.stage not in ("fetch", "parse"):
                raise
            gaps.append(path + ": " + safe_error(error))
    gaps.extend(reason for url, reason in unreadable.items() if url not in verified)
    for url in sorted(candidates - verified - excluded):
        gaps.append("Unverified call: " + urllib.parse.urlsplit(url).path)
    if gaps or not terms or not notices:
        raise AdapterError("Incomplete NSP direction: " + home + " " + "; ".join(gaps))
    print(
        f"{direction}: {len(seen)} pages, {len(notices)} dated notices",
        file=sys.stderr,
    )
    return terms, notices, rates


def read_pages(previous):
    """Check permission before collecting either programme inventory."""
    legal, complete = page(PAGES["legal"])
    if not complete:
        raise AdapterError("Incomplete SAIA terms")
    verify_legal(legal)
    pages, notices, gaps = {}, {}, []
    for key, home, path in (
        ("incoming", "home", "/news"),
        ("outgoing", "slovak-home", "/aktuality"),
    ):
        try:
            terms, notices[key], rates = read_direction(
                PAGES[home], key, path, previous
            )
            pages[key] = terms
            if key == "outgoing":
                pages["rates"] = rates
        except AdapterError as error:
            if error.stage not in ("fetch", "parse"):
                raise
            gaps.append(safe_error(error))
    if gaps:
        raise AdapterError("; ".join(gaps))
    return pages, paired_rounds(notices["incoming"], notices["outgoing"])


TRACKS = (
    ("incoming", "student", "elapp_stud", "university student"),
    ("incoming", "phd", "elapp_phdstud", "PhD mobility"),
    ("incoming", "academic-artist", "elapp_research", "teacher/researcher/artist"),
    ("outgoing", "student", "opuch_stud", "student"),
    ("outgoing", "phd", "opuch_dokt", "PhD"),
    ("outgoing", "postdoc", "opuch_vysk", "postdoctoral"),
)


def outgoing_funding(body):
    """Use only dated destination schedules with explicit euro evidence."""
    schedules = {}
    for table in nodes(body, "table"):
        rows = [
            [cell.text() for cell in row.children
             if isinstance(cell, Node) and cell.tag in ("td", "th")]
            for row in nodes(table, "tr")
        ]
        rows = [row for row in rows if any(row)]
        if not rows or len(rows[0]) != 4 or not re.search(
            r"\b(?:country|destination|krajina|štát)\b", rows[0][0], re.I
        ):
            continue
        captions = nodes(table, "caption")
        if len(captions) != 1:
            continue
        caption = captions[0].text()
        if not re.search(r"monthly|mesačn\w+", caption, re.I):
            continue
        effective = re.search(
            r"(?:effective from|platn\w+ od)\s+(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})",
            caption, re.I,
        )
        if not effective or re.search(r"\b(?:until|through|do)\b", caption, re.I):
            continue
        day, month, year = map(int, effective.groups())
        try:
            start = datetime(year, month, day).date().isoformat()
            columns = funding_columns(rows, caption)
        except (ValueError, AdapterError):
            continue
        if start in schedules and schedules[start] != columns:
            raise AdapterError("Conflicting dated rate schedules")
        schedules[start] = columns
    return schedules


def funding_columns(rows, caption):
    headings = {}
    countries = {}
    if not rows or len(rows[0]) != 4:
        raise AdapterError("Missing rate headings")
    for column, heading in enumerate(rows[0][1:], 1):
        if re.search(r"postdok|postdoc", heading, re.I):
            headings["postdoc"] = column
        elif re.search(r"doktorand|ph\.?d", heading, re.I):
            headings["phd"] = column
        elif re.search(r"študent|student", heading, re.I):
            headings["student"] = column
    currency = re.compile(r"€|\bEUR\b", re.I)
    for label in (caption, *rows[0]):
        codes = set(re.findall(r"\b[A-Z]{3}\b", label)) - {"EUR", "PHD", "NSP"}
        if codes or re.search(
            r"\b(?:usd|gbp|chf|czk|pln|huf|jpy|cad|aud|cny|dollars?|pounds?)\b"
            r"|[$£¥]", label, re.I
        ):
            raise AdapterError("Ambiguous destination currency")
    for row in rows[1:]:
        if len(row) != 4 or not all(row):
            raise AdapterError("Incomplete destination rate row")
        key = row[0].casefold()
        if not all(
            monthly_amount(value) and currency.search(
                " ".join((caption, rows[0][column], value))
            )
            for column, value in enumerate(row[1:], 1)
        ):
            raise AdapterError("Invalid destination rate")
        if key in countries and countries[key] != row:
            raise AdapterError("Conflicting destination rates")
        countries[key] = row
    if not countries or set(headings) != {"student", "phd", "postdoc"}:
        raise AdapterError("Unresolved applicant rate columns")
    return {
        track: [
            f"{row[0]} · {rows[0][column]} · {row[column]}"
            + ("" if currency.search(row[column]) else " EUR")
            for row in countries.values()
        ]
        for track, column in headings.items()
    }


def monthly_amount(value):
    """Recognize a numeric cell with an optional currency symbol or suffix."""
    return bool(re.fullmatch(
        r"(?:€\s*)?\d(?:[\d ]*\d)?(?:[.,]\d+)?\s*(?:EUR|€)?", value, re.I
    ))


def track_section(root, anchor):
    """Read the actual applicant section up to the next track boundary."""
    markers = {item[2] for item in TRACKS}
    parts = []
    active = False
    for node in content(root).walk():
        name = node.attrs.get("id") or node.attrs.get("name")
        if name in markers:
            if active:
                break
            active = name == anchor
        if active and node.tag in ("p", "li", "tr", "h2", "h3", "h4"):
            parts.append(node.text())
    if not parts:
        raise AdapterError("Missing applicant section: " + anchor)
    return " ".join(dict.fromkeys(parts))


def parse_inventory(pages, rounds):
    """Keep the source, direction, track and local application day identity."""
    rates = pages["rates"]
    records = []
    for direction, track, anchor, title in TRACKS:
        url, root = pages[direction]
        section = track_section(root, anchor)
        for day, closing, incoming, outgoing in rounds:
            notice = incoming if direction == "incoming" else outgoing
            if track not in notice.tracks:
                continue
            evidence = [
                "Application notice: " + notice.url,
                "Study period: " + str(notice.intake),
                "Source attribution: " + ATTRIBUTION + "; retrieval time is "
                "last_checked_at (UTC), also retained in source metadata.",
            ]
            if track in notice.closed_tracks:
                evidence.append("Applications closed")
            if direction == "outgoing":
                effective = max((d for d in rates if d <= day), default=None)
                if effective:
                    evidence.append("Rates effective from " + effective)
                    evidence.extend(rates[effective][track])
            record = make_record(
                f"NSP {direction} {title} scholarship – {day}",
                url + "#" + anchor,
                ["scholarships"],
                host_countries=["SK"] if direction == "incoming" else [],
                method="programme-conditions",
                evidence=evidence,
            )
            record["id"] = track_id(direction, track, day)
            # Keep factual track information separate from the dated notice.
            record["summary"] = (
                section[:290].rsplit(" ", 1)[0] if len(section) > 290 else section
            )
            if closing.tzinfo:
                record["deadline"] = closing.isoformat().replace("+00:00", "Z")
                expired = datetime.now(timezone.utc) >= closing
            else:
                record["deadline"] = day
                today = datetime.now(ZoneInfo("Europe/Bratislava")).date()
                expired = today > closing.date()
            record["status"] = (
                "expired" if expired or track in notice.closed_tracks else "open"
            )
            records.append(record)
    validate_records(records)
    return records


def track_id(direction, track, day):
    return hashlib.sha256(
        f"{SOURCE_ID}|{direction}|{track}|{day}".encode()
    ).hexdigest()[:24]


def reconcile_inventory(records, previous, checked_at):
    """Protect missing active calls and retain identity for verified extensions."""
    def identity(row):
        evidence = row["classification"]["evidence"]
        notice = next(
            (v for v in evidence if v.startswith("Application notice: ")), None
        )
        intake = next((v for v in evidence if v.startswith("Study period: ")), None)
        if notice and intake:
            return notice, intake, urllib.parse.urlsplit(row["url"]).fragment
        return None

    existing = {}
    for row in previous:
        key = identity(row)
        if key:
            if key in existing and existing[key]["id"] != row["id"]:
                raise AdapterError("Ambiguous published NSP notice identity")
            existing[key] = row
    for row in records:
        prior = existing.get(identity(row))
        if prior:
            row["id"] = prior["id"]
            if (
                "Applications closed" in row["classification"]["evidence"]
                and prior.get("deadline")
            ):
                row["deadline"] = prior["deadline"]
    current = {row["id"] for row in records}
    if len(current) != len(records):
        raise AdapterError("Conflicting NSP renewal identity")
    for row in previous:
        if row["id"] in current or row["status"] == "expired":
            continue
        expired, _ = data_source._expiry(
            row, datetime.fromisoformat(checked_at), ZoneInfo("Europe/Bratislava")
        )
        if not expired:
            raise AdapterError("Previously active NSP call missing from scan")
    return records


def collect(previous):
    """Collect all genuine current two-direction NSP scholarship tracks."""
    for key in ("home", "slovak-home"):
        check_hold(PAGES[key])
    prepare_collection()
    return parse_inventory(*read_pages(previous))


CATEGORIES = (
    "scholarships",
    "internships",
    "volunteering",
    "fellowships",
    "training",
    "competitions",
    "grants",
    "jobs",
    "other",
)
_USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"


class AdapterError(Exception):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


class PublisherBlocked(AdapterError):
    """An explicit refusal, challenge or applicable prohibition."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, url):
        return None


_OPENER = urllib.request.build_opener(NoRedirect)
_ROBOTS = {}
_RUN_STARTED = time.monotonic()
_STATE_TRUSTED = False
_COLLECTION_LOCK = None


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def safe_error(error):
    text = str(error)
    text = re.sub(
        r'https?://[^\s<>"\']+',
        lambda match: urllib.parse.urlunsplit(
            (
                urllib.parse.urlsplit(match[0]).scheme,
                urllib.parse.urlsplit(match[0]).hostname or "",
                urllib.parse.urlsplit(match[0]).path,
                "",
                "",
            )
        ),
        text,
    )
    text = re.sub(r"(?i)\b(?:bearer|basic)\s+\S+", "[redacted]", text)
    text = re.sub(
        r"(?i)\b(token|password|secret|api[_-]?key|authorization)\s*[:=]\s*\S+",
        r"\1=[redacted]",
        text,
    )
    return " ".join(text.split())[:500]


def numeric(value):
    try:
        return (
            type(value) in (int, float) and math.isfinite(value) and value >= 0
        )
    except OverflowError:
        return False


def validate_budget(budget):
    allowed = {
        "starts",
        "interval",
        "until",
        "blocked",
        "observed_at",
        "rate_limit_until",
        "rate_limit_count",
        "page_gap",
        "inventory_at",
        "quota_interval",
        "quota_until",
    }
    if (
        not isinstance(budget, dict)
        or not {"starts", "interval", "until"} <= budget.keys()
        or budget.keys() - allowed
        or not isinstance(budget["starts"], list)
        or len(budget["starts"]) > 1000
        or any(not numeric(t) or t > time.time() + 1 for t in budget["starts"])
        or budget["starts"] != sorted(set(budget["starts"]))
        or not numeric(budget["interval"])
        or budget["interval"] < 6
        or not numeric(budget["until"])
        or type(budget.get("blocked", False)) is not bool
        or not numeric(budget.get("observed_at", 0))
        or budget.get("observed_at", 0) > time.time() + 1
    ):
        raise AdapterError("Invalid shared publisher budget", "access")
    for key in (
        "rate_limit_until", "rate_limit_count", "page_gap", "inventory_at",
        "quota_interval", "quota_until",
    ):
        if key in budget and not numeric(budget[key]):
            raise AdapterError("Invalid publisher rate-limit history", "access")
    if "rate_limit_count" in budget and (
        type(budget["rate_limit_count"]) is not int
        or budget["rate_limit_count"] > 512
    ):
        raise AdapterError("Invalid publisher rate-limit count", "access")
    return budget


def lifecycle_remaining():
    remaining = 25 * 60 - (time.monotonic() - _RUN_STARTED)
    if remaining <= 0:
        raise AdapterError("Publisher lifecycle budget exhausted", "access")
    return remaining


def merge_budget(local, incoming):
    merged = {**local, **incoming}
    cutoff = time.time() - 60
    merged["starts"] = sorted({
        stamp for stamp in local["starts"] + incoming["starts"] if stamp > cutoff
    })
    for key in (
        "interval",
        "until",
        "observed_at",
        "page_gap",
        "inventory_at",
        "quota_interval",
        "quota_until",
        "rate_limit_until",
        "rate_limit_count",
    ):
        if key in local or key in incoming:
            merged[key] = max(local.get(key, 0), incoming.get(key, 0))
    merged["blocked"] = local.get("blocked", False) or incoming.get(
        "blocked", False
    )
    return validate_budget(merged)


def publisher_host(url):
    host = (
        (urllib.parse.urlsplit(url).hostname or "").lower().removeprefix("www.")
    )
    return host in (
        "scholarships.sk",
        "stipendia.sk",
        "saia.sk",
    ) or host.endswith(".saia.sk")


# Process-local acknowledgements survive close/reopen; uncertainty is terminal.
_BUDGET_ACKS = {}
_BUDGET_PARENTS = {}
_BUDGET_FATAL = False
_BUDGET_OUTPUT = None
_COLLECTION_GUARD = None


def budget_failure():
    global _BUDGET_FATAL, _STATE_TRUSTED, _BUDGET_OUTPUT
    _BUDGET_FATAL, _STATE_TRUSTED = True, False
    if _BUDGET_OUTPUT is not None:
        path, identity, descriptor = _BUDGET_OUTPUT
        # Invalidate retained authority before fallible pathname cleanup.
        try:
            if (budget_identity(os.fstat(descriptor))[:-1] == identity[:-1]
                    and os.fstat(descriptor).st_nlink in (0, identity[-1])
                    and fcntl.fcntl(descriptor, fcntl.F_GETFL)
                        & os.O_ACCMODE == os.O_WRONLY):
                os.ftruncate(descriptor, 0)
                os.fsync(descriptor)
        except BaseException:
            pass
        try:
            info = os.lstat(path)
            if budget_identity(info) == identity:
                os.unlink(path)
                current = budget_identity(os.fstat(descriptor))
                if current[:-1] == identity[:-1] and current[-1] == 0:
                    _BUDGET_OUTPUT = (path, current, descriptor)
        except BaseException:
            pass


def budget_available():
    if _BUDGET_FATAL:
        raise AdapterError("Publisher journal authority is uncertain", "access")


def budget_primary():
    error = sys.exc_info()[1]
    # The NSP command exports from a finally after sys.exit(main()).
    if isinstance(error, SystemExit) and error.code in (None, 0):
        return None
    return error


def budget_identity(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_uid,
            info.st_gid, info.st_nlink)


def budget_snapshot(file):
    guard = file._budget_guard
    parent = os.fstat(guard["parent"])
    named_parent = os.lstat(guard["directory"])
    before = os.fstat(file.fileno())
    named = os.stat(guard["leaf"], dir_fd=guard["parent"],
                    follow_symlinks=False)
    if (fcntl.fcntl(file.fileno(), fcntl.F_GETFL) & os.O_ACCMODE != os.O_RDWR
            or budget_identity(parent) != guard["parent_identity"]
            or budget_identity(named_parent) != guard["parent_identity"]
            or budget_identity(before) != guard["identity"]
            or budget_identity(named) != guard["identity"]):
        raise AdapterError("Publisher journal identity changed", "access")
    raw = os.pread(file.fileno(), 16385, 0)
    after = os.fstat(file.fileno())
    generation = lambda value: (budget_identity(value), value.st_size,
                                 value.st_mtime_ns, value.st_ctime_ns)
    if len(raw) > 16384 or generation(before) != generation(after):
        raise AdapterError("Publisher journal changed during read", "access")
    if len(raw) != after.st_size:
        raise AdapterError("Incomplete publisher journal read", "access")
    return generation(after) + (hashlib.sha256(raw).hexdigest(),), raw


def acknowledge_budget(file):
    try:
        budget_available()
        generation, raw = budget_snapshot(file)
        path = file._budget_guard["path"]
        if path in _BUDGET_ACKS and _BUDGET_ACKS[path] != generation:
            raise AdapterError("Publisher journal generation changed", "access")
        file._budget_guard["generation"] = generation
        _BUDGET_ACKS[path] = generation
        return raw.decode("utf-8")
    except BaseException:
        budget_failure()
        raise


def verify_budgets(files):
    try:
        budget_available()
        for file in files:
            generation, _ = budget_snapshot(file)
            if generation != file._budget_guard["generation"]:
                raise AdapterError(
                    "Publisher journal generation changed", "access"
                )
    except BaseException:
        budget_failure()
        raise



def verify_collection_lock():
    if _COLLECTION_GUARD is not None:
        verify_budgets([_COLLECTION_GUARD])


def write_budget_output(path, text):
    global _BUDGET_OUTPUT
    budget_available()
    descriptor = None
    identity = None
    primary = None
    raw = text.encode("utf-8")
    try:
        descriptor = os.open(
            path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600
        )
        info = os.fstat(descriptor)
        identity = budget_identity(info)
        if (fcntl.fcntl(descriptor, fcntl.F_GETFL) & os.O_ACCMODE != os.O_WRONLY
                or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.getuid() or info.st_mode & 0o077
                or budget_identity(os.lstat(path)) != identity):
            raise AdapterError("Unsafe family artifact inode", "access")
        close_budget_output((path, identity, descriptor))
        os.ftruncate(descriptor, 0)
        offset = 0
        while offset < len(raw):
            count = os.write(descriptor, raw[offset:])
            if not 0 < count <= len(raw) - offset:
                raise AdapterError("Incomplete family artifact write", "access")
            offset += count
        os.fsync(descriptor)
        if budget_identity(os.lstat(path)) != identity:
            raise AdapterError("Family artifact inode changed", "access")
    except BaseException as error:
        primary = error
        budget_failure()
        raise
    finally:
        try:
            if descriptor is not None:
                if (identity is None
                        or budget_identity(os.fstat(descriptor)) != identity
                        or fcntl.fcntl(descriptor, fcntl.F_GETFL)
                            & os.O_ACCMODE != os.O_WRONLY):
                    raise AdapterError(
                        "Family artifact descriptor changed", "access"
                    )
                if _BUDGET_OUTPUT is None or _BUDGET_OUTPUT[2] != descriptor:
                    os.close(descriptor)
        except BaseException:
            budget_failure()
            if primary is None:
                raise


def close_budget_output(replacement=None):
    global _BUDGET_OUTPUT
    if _BUDGET_OUTPUT is None:
        _BUDGET_OUTPUT = replacement
        return
    primary = budget_primary()
    path, identity, descriptor = _BUDGET_OUTPUT
    try:
        if (budget_identity(os.fstat(descriptor))[:-1] != identity[:-1]
                or os.fstat(descriptor).st_nlink not in (0, identity[-1])
                or fcntl.fcntl(descriptor, fcntl.F_GETFL)
                    & os.O_ACCMODE != os.O_WRONLY):
            raise AdapterError("Family artifact descriptor changed", "access")
        os.close(descriptor)
    except BaseException:
        budget_failure()
        if primary is None:
            raise
    finally:
        _BUDGET_OUTPUT = replacement


def prepare_budget_directory(directory):
    budget_available()
    try:
        if directory in _BUDGET_PARENTS:
            if (budget_identity(os.lstat(directory))
                    != _BUDGET_PARENTS[directory]):
                raise AdapterError("Publisher journal parent changed", "access")
        else:
            os.makedirs(directory, mode=0o700, exist_ok=True)
        info = os.lstat(directory)
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077):
            raise AdapterError("Unsafe publisher journal parent", "access")
    except BaseException:
        budget_failure()
        raise


def open_budget_file(directory, leaf):
    budget_available()
    parent = descriptor = None
    file = None
    parent_info = info = None
    try:
        parent = os.open(
            directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        )
        parent_info = os.fstat(parent)
        if (not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != os.getuid()
                or parent_info.st_mode & 0o077):
            raise AdapterError("Unsafe publisher journal parent", "access")
        identity = budget_identity(parent_info)
        if (directory in _BUDGET_PARENTS
                and _BUDGET_PARENTS[directory] != identity):
            raise AdapterError("Publisher journal parent changed", "access")
        _BUDGET_PARENTS[directory] = identity
        path = os.path.join(directory, leaf)
        descriptor = os.open(leaf, os.O_RDWR | os.O_NOFOLLOW
                             | (0 if path in _BUDGET_ACKS else os.O_CREAT),
                             0o600, dir_fd=parent)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_nlink != 1
                or fcntl.fcntl(descriptor, fcntl.F_GETFL)
                    & os.O_ACCMODE != os.O_RDWR):
            raise AdapterError("Unsafe publisher journal inode", "access")
        file = os.fdopen(descriptor, "r+", encoding="utf-8", closefd=False)
        file._budget_guard = {"parent": parent, "directory": directory,
                              "parent_identity": budget_identity(parent_info),
                              "leaf": leaf, "path": path,
                              "identity": budget_identity(info)}
        return file
    except BaseException:
        budget_failure()
        if file is not None:
            try:
                file.close()
            except BaseException:
                pass
        for owned, acquired in ((descriptor, info), (parent, parent_info)):
            if owned is not None and acquired is not None:
                try:
                    if (budget_identity(os.fstat(owned))
                            == budget_identity(acquired)
                            and fcntl.fcntl(owned, fcntl.F_GETFL) & os.O_ACCMODE
                            == (os.O_RDWR if owned == descriptor
                                else os.O_RDONLY)):
                        os.close(owned)
                except OSError:
                    pass
        raise


def close_budget_files(files):
    primary = budget_primary()
    failure = None
    try:
        if files and all("generation" in f._budget_guard for f in files):
            verify_budgets(files)
    except BaseException as error:
        failure = error
    for file in reversed(files):
        guard = file._budget_guard
        descriptor = file.fileno()
        try:
            if (budget_identity(os.fstat(descriptor)) != guard["identity"]
                    or fcntl.fcntl(descriptor, fcntl.F_GETFL)
                        & os.O_ACCMODE != os.O_RDWR):
                raise AdapterError(
                    "Publisher journal descriptor changed", "access"
                )
            try:
                file.close()
            finally:
                os.close(descriptor)
        except BaseException as error:
            budget_failure()
            failure = failure or error
        try:
            if (budget_identity(os.fstat(guard["parent"]))
                    != guard["parent_identity"]):
                raise AdapterError(
                    "Publisher journal parent descriptor changed", "access"
                )
            os.close(guard["parent"])
        except BaseException as error:
            budget_failure()
            failure = failure or error
    if failure is not None and primary is None:
        raise failure


def write_budgets(files, state):
    try:
        validate_budget(state)
        raw = json.dumps(state, separators=(",", ":"), allow_nan=False).encode()
        if len(raw) > 16384:
            raise AdapterError("Oversized publisher journal commit", "access")
        # The real SAIA family has two members: check both before either write.
        verify_budgets(files)
        for file in files:
            verify_budgets(files)
            descriptor = file.fileno()
            os.ftruncate(descriptor, 0)
            os.fsync(descriptor)
            os.lseek(descriptor, 0, os.SEEK_SET)
            offset = 0
            while offset < len(raw):
                count = os.write(descriptor, raw[offset:])
                if not 0 < count <= len(raw) - offset:
                    raise AdapterError(
                        "Incomplete publisher journal write", "access"
                    )
                offset += count
            os.ftruncate(descriptor, len(raw))
            os.fsync(descriptor)
            generation, actual = budget_snapshot(file)
            if actual != raw:
                raise AdapterError(
                    "Publisher journal readback changed", "access"
                )
            file._budget_guard["generation"] = generation
            _BUDGET_ACKS[file._budget_guard["path"]] = generation
        verify_budgets(files)
    except BaseException:
        budget_failure()
        raise


@contextlib.contextmanager
def publisher_response(response, publisher=True):
    primary = None
    try:
        yield response
    except BaseException as error:
        primary = error
        raise
    finally:
        try:
            response.close()
        except BaseException:
            if publisher:
                budget_failure()
            if primary is None:
                raise


def open_budget(url):
    """Lock both legacy SAIA inodes in the sibling adapter's sorted order."""
    budget_available()
    directory = os.path.join(
        tempfile.gettempdir(), "saia-publisher-pacing-" + str(os.getuid())
    )
    prepare_budget_directory(directory)
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    keys = ("saia.sk", "scholarships.sk") if publisher_host(url) else (host,)
    files = []
    budget = {
        "starts": [],
        "interval": 6,
        "until": 0,
        "blocked": False,
        "observed_at": time.time(),
    }
    try:
        for key in sorted(hashlib.sha256(k.encode()).hexdigest() for k in keys):
            file = open_budget_file(directory, key)
            files.append(file)
            fd = file.fileno()
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    lifecycle_remaining()
                    time.sleep(0.25)
            raw = acknowledge_budget(file)
            if len(raw) > 16384:
                raise AdapterError("Oversized publisher pacing state", "access")
            try:
                prior = validate_budget(json.loads(raw)) if raw else budget
            except (ValueError, TypeError):
                raise AdapterError(
                    "Invalid publisher pacing JSON", "access"
                ) from None
            # Legacy deadlines already include the old completion interval.
            if (
                publisher_host(url)
                and prior["interval"] < MIN_PUBLISHER_INTERVAL
            ):
                if prior["until"]:
                    prior["until"] += MIN_PUBLISHER_INTERVAL - prior["interval"]
                prior["interval"] = MIN_PUBLISHER_INTERVAL
            budget = merge_budget(budget, prior)
        return files, validate_budget(budget)
    except BaseException:
        budget_failure()
        close_budget_files(files)
        raise


def save_budget(files, budget):
    write_budgets(files, budget)


def close_budget(files):
    close_budget_files(files)


def pace(url, interval=6, inventory=False):
    files, budget = open_budget(url)
    try:
        if budget["blocked"]:
            raise PublisherBlocked(
                "Retained publisher refusal requires review", "access"
            )
        source = publisher_host(url)
        if source and (
            budget.get("rate_limit_count", 0) >= 512
            or budget["interval"] > sys.float_info.max / 2
            or budget.get("page_gap", 30) > sys.float_info.max / 2
        ):
            raise AdapterError(
                "Rate-limit numeric range requires review", "access", 429
            )
        if source and budget.get("rate_limit_until", 0) > time.time():
            raise AdapterError(
                "Retained publisher rate-limit pause", "access", 429
            )
        budget["interval"] = max(
            budget["interval"],
            interval,
            MIN_PUBLISHER_INTERVAL if source else 6.1,
        )
        if source:
            budget["page_gap"] = max(budget.get("page_gap", 30), 30)
            if inventory and budget.get("inventory_at"):
                budget["until"] = max(
                    budget["until"], budget["inventory_at"] + budget["page_gap"]
                )
            if budget.get("quota_until", 0) <= time.time():
                budget.pop("quota_interval", None)
                budget.pop("quota_until", None)
        allowance = 5 if source else 10
        while True:
            now = time.time()
            budget["starts"] = [t for t in budget["starts"] if now - t < 60]
            ready = max(
                budget["until"],
                (
                    budget["starts"][-1] + max(
                        budget["interval"], budget.get("quota_interval", 0)
                    )
                    if budget["starts"]
                    else now
                ),
                (
                    budget["starts"][-allowance] + 60
                    if len(budget["starts"]) >= allowance
                    else now
                ),
            )
            if ready <= now:
                budget["starts"].append(now)
                budget["observed_at"] = now
                save_budget(files, budget)
                return files, budget
            if ready - now >= lifecycle_remaining():
                raise AdapterError(
                    "Publisher embargo exceeds run budget", "access"
                )
            save_budget(files, budget)
            time.sleep(min(ready - now, 30))
    except Exception:
        close_budget(files)
        raise


def retain_refusal():
    files, budget = open_budget(SOURCE_URL)
    try:
        budget["blocked"] = True
        budget["observed_at"] = time.time()
        save_budget(files, budget)
    finally:
        close_budget(files)


def visible_access_challenge(body):
    """Identify explicit rendered refusals without treating footer scripts as gates."""
    message = re.compile(
        r"^(?:(?:please|kindly)\s+)?(?:verify(?: that)? you are human|"
        r"access denied|forbidden|just a moment|request rejected|attention required)"
        r"(?:\s+(?:to continue|before continuing))?"
        r"(?:[.!:,]\s+.*)?[.!:,\s\d-]*$",
        re.I,
    )
    root = PublisherHTML(body.decode("utf-8", "replace")).root
    refused = False

    def visible(node):
        nonlocal refused
        style = node.attrs.get("style") or ""
        location = (
            (node.attrs.get("id") or "") + " " + (node.attrs.get("class") or "")
        )
        if (
            node.tag
            in {"script", "style", "noscript", "footer", "form", "nav", "aside"}
            or "hidden" in node.attrs
            or (node.attrs.get("aria-hidden") or "").lower() == "true"
            or re.search(
                r"(?:display\s*:\s*none|visibility\s*:\s*hidden)", style, re.I
            )
            or re.search(r"(?:^|[\s_-])footer(?:$|[\s_-])", location, re.I)
        ):
            return ""
        text = " ".join(
            visible(child) if isinstance(child, Node) else child
            for child in node.children
        )
        text = " ".join(text.split())
        if message.fullmatch(text):
            refused = True
        return text

    visible(root)
    return refused


def request_bytes(
    url,
    *,
    interval=6,
    inventory=False,
    method="GET",
    headers=None,
    payload=None,
    byte_limit=5_000_000,
):
    check_hold(url)
    state, budget = pace(url, interval, inventory)
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    request_headers = {"User-Agent": _USER_AGENT, **(headers or {})}
    if parsed.path == "/robots.txt" and (
        host in ("scholarships.sk", "stipendia.sk", "saia.sk")
        or host.endswith(".saia.sk")
    ):
        request_headers["Accept"] = "text/plain, */*;q=0.1"
    try:
        request = urllib.request.Request(
            url,
            data=payload,
            method=method,
            headers=request_headers,
        )
        if request.get_header("User-agent") != _USER_AGENT:
            raise AdapterError("Crawler identity changed", "access")
        verify_budgets(state)
        verify_collection_lock()
        try:
            response = _OPENER.open(
                request, timeout=min(30, lifecycle_remaining())
            )
        except urllib.error.HTTPError as error:
            response = error
        with publisher_response(response):
            retry = response.headers.get("Retry-After")
            retry_seconds = None
            if retry:
                try:
                    if re.fullmatch(r"\d+(?:\.\d+)?", retry):
                        seconds = float(retry)
                    else:
                        instant = parsedate_to_datetime(retry)
                        if instant.tzinfo is None:
                            raise ValueError("Retry-After requires a timezone")
                        seconds = instant.timestamp() - time.time()
                    deadline = time.time() + seconds
                    if (
                        not math.isfinite(seconds)
                        or seconds <= 0
                        or not math.isfinite(deadline)
                    ):
                        raise ValueError("Unusable Retry-After")
                    datetime.fromtimestamp(deadline, timezone.utc)
                    retry_seconds = seconds
                    budget["until"] = max(budget["until"], deadline)
                    save_budget(state, budget)
                except (ValueError, TypeError, OverflowError, OSError):
                    pass
            publisher = publisher_host(url)
            if publisher and response.status != 429:
                limiter = RateLimit()
                limiter.observe(response.status, response.headers)
                budget["until"] = max(budget["until"], limiter.retry_at)
                if limiter.quota_interval:
                    budget["quota_interval"] = max(
                        budget.get("quota_interval", 0), limiter.quota_interval
                    )
                    budget["quota_until"] = max(
                        budget.get("quota_until", 0), limiter.quota_until
                    )
            challenge = (
                response.headers.get("cf-mitigated", "").lower() == "challenge"
            )
            refused = response.status in (401, 403, 451)
            if publisher and (refused or challenge):
                budget["blocked"] = True
                save_budget(state, budget)
            if publisher and response.status == 429:
                count = budget.get("rate_limit_count", 0) + 1
                multiplier = 2**count
                budget["rate_limit_count"] = count
                budget["interval"] = max(
                    budget["interval"] * 2, MIN_PUBLISHER_INTERVAL * multiplier
                )
                budget["page_gap"] = max(
                    budget.get("page_gap", 30) * 2, 30 * multiplier
                )
                pause = max(
                    retry_seconds or 0, 1800 * multiplier / 2
                )
                budget["rate_limit_until"] = max(
                    budget.get("rate_limit_until", 0), time.time() + pause
                )
                budget["until"] = max(
                    budget["until"], budget["rate_limit_until"]
                )
                save_budget(state, budget)
                raise AdapterError(
                    "Publisher rate limited collection", "access", 429
                )
            if publisher and challenge:
                raise PublisherBlocked(
                    "Publisher returned an access challenge", "access"
                )
            if publisher and refused:
                raise PublisherBlocked(
                    f"Publisher returned HTTP {response.status} "
                    f"for {parsed.path}",
                    "access",
                    response.status,
                )
            body = response.read(byte_limit + 1)
            if len(body) > byte_limit:
                raise AdapterError("Response exceeds 5 MB", "fetch")
            if publisher and visible_access_challenge(body):
                budget["blocked"] = True
                save_budget(state, budget)
                raise PublisherBlocked(
                    "Publisher returned an access challenge", "access"
                )
            return response.status, response.headers, body
    finally:
        primary = budget_primary()
        # Close the response before starting the quiet period under the lock.
        completed_at = time.time()
        if inventory:
            budget["inventory_at"] = completed_at
        budget["until"] = max(
            budget["until"], completed_at + max(
                budget["interval"], budget.get("quota_interval", 0)
            )
        )
        try:
            save_budget(state, budget)
        except BaseException:
            if primary is None:
                raise
        finally:
            close_budget(state)


def fetch_source(url, min_interval=6, *, robots=False, inventory=False):
    original = urllib.parse.urlsplit(url)
    if robots and original.path != "/robots.txt":
        raise AdapterError("Robots retrieval requires robots.txt", "access")

    def checked(value):
        parsed = urllib.parse.urlsplit(value)
        host = (parsed.hostname or "").lower().removeprefix("www.")
        if (
            parsed.scheme != "https"
            or parsed.username
            or parsed.password
            or host != (original.hostname or "").lower().removeprefix("www.")
            or parsed.port != original.port
        ):
            raise AdapterError(
                "Source redirect leaves the reviewed HTTPS host", "fetch"
            )
        if host == "localhost" or host.endswith(".localhost"):
            raise AdapterError("Public HTTPS source required", "fetch")
        try:
            if not ipaddress.ip_address(host).is_global:
                raise AdapterError("Public HTTPS source required", "fetch")
        except ValueError:
            pass

    for attempt in range(2):
        current = url
        try:
            for hop in range(4):
                checked(current)
                status, headers, body = request_bytes(
                    current, interval=min_interval, inventory=inventory
                )
                if status in (301, 302, 303, 307, 308):
                    if hop == 3 or not headers.get("Location"):
                        raise AdapterError(
                            "Invalid or excessive source redirects", "fetch"
                        )
                    current = urllib.parse.urljoin(
                        current, headers["Location"]
                    )
                    checked(current)
                    if robots and (
                        urllib.parse.urlsplit(current).path != "/robots.txt"
                    ):
                        raise AdapterError(
                            "Robots redirect leaves the policy route", "access"
                        )
                    if not robots:
                        min_interval = max(min_interval, check_robots(current))
                    continue
                if 500 <= status < 600 and not attempt:
                    break
                if robots and status in (404, 410):
                    return ""
                if status != 200:
                    raise AdapterError(
                        f"Publisher returned HTTP {status} for "
                        + urllib.parse.urlunsplit(
                            (
                                urllib.parse.urlsplit(current).scheme,
                                urllib.parse.urlsplit(current).hostname or "",
                                urllib.parse.urlsplit(current).path,
                                "",
                                "",
                            )
                        ),
                        "fetch",
                        status,
                    )
                try:
                    return body.decode(headers.get_content_charset() or "utf-8")
                except (UnicodeError, LookupError) as error:
                    raise AdapterError(
                        "Unreadable publisher response", "fetch"
                    ) from error
        except TRANSPORT_ERRORS as error:
            budget_available()
            if attempt:
                raise AdapterError(
                    "Publisher connection failed: " + safe_error(error),
                    "fetch",
                ) from error
    raise AdapterError("Publisher could not be read", "fetch")


def check_robots(url):
    parsed = urllib.parse.urlsplit(url)
    origin = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
    if origin not in _ROBOTS:
        try:
            _ROBOTS[origin] = fetch_source(origin + "/robots.txt", robots=True)
        except AdapterError as error:
            # An unresolved policy cannot be treated as a missing listing.
            if error.stage != "fetch":
                raise
            raise AdapterError(
                f"Cannot verify robots.txt for {origin}: {safe_error(error)}",
                "access",
                error.status,
            ) from error
    text = _ROBOTS[origin]
    return robots_delay(text, url)


def robots_delay(text, url):
    parsed = urllib.parse.urlsplit(url)
    groups, group = [], {"agents": [], "rules": [], "delay": 0}
    for line in text.splitlines():
        key, separator, value = line.split("#", 1)[0].strip().partition(":")
        if not separator:
            continue
        key, value = key.lower().strip(), value.strip()
        if key == "user-agent":
            if group["rules"] or group["delay"]:
                groups.append(group)
                group = {"agents": [], "rules": [], "delay": 0}
            group["agents"].append(value.lower())
        elif key in ("allow", "disallow"):
            group["rules"].append((key, value))
        elif key == "request-rate":
            rate = re.fullmatch(r"([1-9]\d*)/([1-9]\d*)([smhd]?)", value)
            if not rate:
                raise AdapterError("Unsupported robots request rate", "access")
            unit = {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[rate[3]]
            group["delay"] = max(
                group["delay"], int(rate[2]) * unit / int(rate[1])
            )
        elif key == "crawl-delay":
            try:
                group["delay"] = max(group["delay"], float(value))
                if not 0 <= group["delay"] <= 60:
                    raise ValueError()
            except ValueError:
                raise AdapterError("Unsupported robots crawl delay", "access")
    groups.append(group)
    directives = [
        line.split("#", 1)[0].strip().lower()
        for line in text.splitlines()
        if line.split("#", 1)[0].strip()
    ]
    if (
        directives
        and not any(g["agents"] for g in groups)
        and not all(line.startswith("sitemap:") for line in directives)
    ):
        raise AdapterError("Robots policy is unavailable or invalid", "access")
    agent = _USER_AGENT.split("/", 1)[0].lower()
    specific = [g for g in groups if agent in g["agents"]]
    legacy = [g for g in groups if "youthopp" in g["agents"]]
    policies = [policy for policy in (specific, legacy) if policy]
    if not policies:
        policies = [[g for g in groups if "*" in g["agents"]]]
    path = parsed.path + ("?" + parsed.query if parsed.query else "")
    for selected in policies:
        matches = []
        for g in selected:
            for directive, pattern in g["rules"]:
                if not pattern:
                    continue
                expression = (
                    "^"
                    + ".*".join(
                        re.escape(part)
                        for part in pattern.removesuffix("$").split("*")
                    )
                    + ("$" if pattern.endswith("$") else "")
                )
                if re.search(expression, path):
                    matches.append(
                        (
                            len(pattern.replace("*", "").removesuffix("$")),
                            directive == "allow",
                        )
                    )
        if matches and not max(matches)[1]:
            retain_refusal()
            raise PublisherBlocked(
                "Robots policy disallows this source endpoint", "access"
            )
    return max(
        [MIN_PUBLISHER_INTERVAL]
        + [g["delay"] for policy in policies for g in policy]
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
        "language": LANGUAGE,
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


def validate_records(records, published=False):
    """Validate all real records against the source and consumer contracts."""
    if not isinstance(records, list) or (not records and not published):
        raise AdapterError(
            "Empty or invalid opportunity collection", "validate"
        )
    ids = set()
    for record in records:
        if (
            not isinstance(record, dict)
            or record.get("source") != SOURCE_ID
            or record.get("source_url") != SOURCE_URL
        ):
            raise AdapterError("Record source identity mismatch", "validate")
        for field in (
            "id",
            "title",
            "url",
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
        ):
            if (
                not isinstance(record.get(field), str)
                or not record[field].strip()
            ):
                raise AdapterError("Missing record field: " + field, "validate")
        if record["id"] in ids:
            raise AdapterError("Duplicate opportunity identifier", "validate")
        ids.add(record["id"])
        url = urllib.parse.urlsplit(record["url"])
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.password
        ):
            raise AdapterError("Unsafe opportunity URL", "validate")
        for field in (
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
            "published_at",
            "deadline",
        ):
            value = record.get(field)
            if field not in record:
                raise AdapterError("Missing record field: " + field, "validate")
            if value is not None:
                try:
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                        if field != "deadline":
                            raise ValueError()
                        datetime.strptime(value, "%Y-%m-%d")
                    elif (
                        datetime.fromisoformat(
                            value.replace("Z", "+00:00")
                        ).tzinfo
                        is None
                    ):
                        raise ValueError()
                except (ValueError, TypeError, AttributeError):
                    raise AdapterError(
                        "Invalid record timestamp: " + field, "validate"
                    )
        for field in ("tags", "host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or any(
                not isinstance(value, str) for value in values
            ):
                raise AdapterError("Invalid record list: " + field, "validate")
            if field != "tags" and any(
                not re.fullmatch("[A-Z]{2}", value) for value in values
            ):
                raise AdapterError("Invalid country code", "validate")
        categories = record.get("categories")
        if (
            not isinstance(categories, list)
            or not categories
            or any(value not in CATEGORIES for value in categories)
            or len(set(categories)) != len(categories)
            or record.get("category") != categories[0]
        ):
            raise AdapterError("Invalid opportunity categories", "validate")
        if record.get("kind") not in (
            "opportunity",
            "programme-overview",
            "institutional-grant",
            "unknown",
        ) or record.get("status") not in ("open", "expired", "unknown"):
            raise AdapterError("Invalid opportunity kind or status", "validate")
        summary = record.get("summary")
        if not isinstance(summary, str) or re.search("<[^>]+>", summary):
            raise AdapterError("Invalid plain summary", "validate")
        length = len(summary.encode("utf-16-le")) // 2
        if length > 600:
            raise AdapterError("Invalid plain summary", "validate")
        for field in ("location", "language", "publisher_country"):
            if (
                field not in record
                or record[field] is not None
                and not isinstance(record[field], str)
            ):
                raise AdapterError("Invalid record field: " + field, "validate")
        classification = record.get("classification")
        if (
            not isinstance(classification, dict)
            or not isinstance(classification.get("method"), str)
            or classification.get("status") not in ("classified", "unknown")
            or not isinstance(classification.get("evidence"), list)
            or any(
                not isinstance(value, str)
                for value in classification["evidence"]
            )
        ):
            raise AdapterError("Invalid classification evidence", "validate")


def workflow_api(path):
    """Read only this workflow's authenticated Actions metadata."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise AdapterError("Workflow state credentials missing", "access")
    try:
        status, _, body = request_bytes(
            "https://api.github.com/repos/YouthOpps/data-pipeline" + path,
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/vnd.github+json",
            },
        )
        if status != 200:
            raise ValueError("Workflow API unavailable")
        return json.loads(body)
    except Exception:
        raise AdapterError(
            "Workflow pacing state unavailable", "access"
        ) from None


def current_run_identity():
    """Bind infrastructure state to the authorized main publisher attempt."""
    if (
        os.environ.get("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
    ):
        raise AdapterError("Unexpected workflow repository", "access")
    values = [
        os.environ.get(key, "")
        for key in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
    ]
    if any(not re.fullmatch(r"[1-9]\d*", value) for value in values):
        raise AdapterError("Invalid workflow run identity", "access")
    return tuple(map(int, values))


def github_pages(path, key):
    """Read available metadata without requiring an old run inventory."""
    page_number = 1
    while True:
        separator = "&" if "?" in path else "?"
        result = workflow_api(f"{path}{separator}per_page=100&page={page_number}")
        batch = result[key]
        yield from batch
        if len(batch) < 100:
            return
        page_number += 1


def backup_runs(source):
    """Order eligible runs by activity, including reruns of older builds."""
    repository = int(os.environ["GITHUB_REPOSITORY_ID"])
    path = f".github/workflows/fetch-{source}.yml"
    runs = f"/actions/workflows/fetch-{source}.yml/runs?branch=main"
    candidates = []
    for run in github_pages(runs, "workflow_runs"):
        if (run.get("path") != path or run.get("head_branch") != "main"
                or run.get("event") not in ("push", "workflow_dispatch", "schedule")
                or (run.get("repository") or {}).get("id") != repository
                or (run.get("head_repository") or {}).get("id") != repository):
            continue
        completed = run["run_attempt"] - (run["status"] != "completed")
        if completed:
            updated = datetime.fromisoformat(run["updated_at"]).timestamp()
            candidates.append((updated, run["id"], completed, run["head_sha"]))
    return sorted(candidates, reverse=True)


def family_backup(source, checkpoint=0):
    """Read the latest verified state and uploads since an NSP checkpoint."""
    combined = None
    coverage = 0
    repository = int(os.environ["GITHUB_REPOSITORY_ID"])
    for updated, run_id, completed, head in backup_runs(source):
        if updated < checkpoint:
            break
        artifacts = github_pages(f"/actions/runs/{run_id}/artifacts", "artifacts")
        for artifact in artifacts:
            name, _, suffix = artifact["name"].rpartition("-")
            owner = artifact.get("workflow_run") or {}
            if (name != "saia-pacing-state" or not suffix.isdecimal()
                    or artifact["expired"] or owner.get("head_branch") != "main"
                    or owner.get("repository_id") != repository
                    or owner.get("head_repository_id") != repository
                    or owner.get("head_sha") != head
                    or owner.get("id") != run_id or not 1 <= int(suffix) <= completed):
                continue
            uploaded = datetime.fromisoformat(artifact["created_at"]).timestamp()
            if uploaded < checkpoint:
                continue
            identity = (run_id, int(suffix), head, source)
            backup = download_publisher_artifact(identity, artifact)
            if backup is not None:
                state, through = backup
                coverage = max(coverage, through)
                combined = merge_budget(combined, state) if combined else state
        if combined and not checkpoint:
            break
    return combined, coverage


def download_publisher_artifact(identity, artifact):
    """Download one bounded ZIP with no cross-origin authorization."""
    run_id, attempt, head, source = identity
    try:
        status, headers, _ = request_bytes(
            "https://api.github.com/repos/YouthOpps/data-pipeline/"
            "actions/artifacts/" + str(artifact["id"]) + "/zip",
            headers={
                "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                "Accept": "application/vnd.github+json",
            },
        )
        if status in (404, 410):
            return None
        if status != 302:
            raise ValueError("Artifact redirect missing")
        destination = headers.get("Location", "")
        parsed = urllib.parse.urlsplit(destination)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.port
            or parsed.username
            or parsed.password
            or not parsed.hostname.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com")
            )
        ):
            raise ValueError("Unsafe artifact location")
        status, _, body = request_bytes(destination)
        if status in (404, 410):
            return None
        if status != 200 or len(body) > 32768:
            raise ValueError("Invalid artifact response")
        digest = artifact.get("digest")
        if digest != "sha256:" + hashlib.sha256(body).hexdigest():
            raise ValueError("Artifact digest mismatch")
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            entries = archive.infolist()
            if (
                len(entries) != 1
                or entries[0].filename != "pacing-state.json"
                or entries[0].file_size > 16384
                or entries[0].flag_bits & 1
                or entries[0].external_attr >> 16 & 0o170000 == 0o120000
            ):
                raise ValueError("Invalid artifact members")
            envelope = json.loads(archive.read(entries[0]))
        if (
            not isinstance(envelope, dict)
            or type(envelope.get("schema")) is not int
            or type(envelope.get("run_id")) is not int
            or type(envelope.get("run_attempt")) is not int
            or envelope.get("schema") != 1
            or envelope.get("repository") != "YouthOpps/data-pipeline"
            or envelope.get("source") != source
            or envelope.get("run_id") != run_id
            or envelope.get("run_attempt") != attempt
            or envelope.get("head_sha") != head
        ):
            raise ValueError("Artifact attempt ownership mismatch")
        state = validate_budget(envelope["state"])
        checkpoint = (
            envelope.get("family_checkpoint", 0) if source == SOURCE_ID else 0
        )
        uploaded = datetime.fromisoformat(artifact["created_at"]).timestamp()
        if not numeric(checkpoint) or checkpoint > min(time.time(), uploaded):
            raise ValueError("Invalid publisher checkpoint")
        return state, checkpoint
    except Exception:
        raise AdapterError(
            "Exact publisher state artifact unavailable", "access"
        ) from None


def catalogue_budget(timing):
    """Translate published shared pacing without importing sibling code."""
    now = time.time()
    gap = max(MIN_PUBLISHER_INTERVAL, timing.get("physical_gap", 0))
    page_gap = max(
        30, timing.get("inventory_gap", 0), timing.get("slovak_gap", 0)
    )
    budget = {
        "starts": [], "interval": gap, "until": timing.get("retry_at", 0),
        "page_gap": page_gap, "inventory_at": timing.get("inventory_at", 0),
        "rate_limit_count": timing.get("strikes", 0),
    }
    if timing.get("quota_until", 0) > now:
        budget["quota_until"] = timing["quota_until"]
        budget["quota_interval"] = timing.get("quota_interval") or 0
    return validate_budget(budget)


def restore_family_state(snapshot):
    """Merge local timing, published timing and available verified backups."""
    global _STATE_TRUSTED
    current_run_identity()
    sibling = "sk-study-in-slovakia"
    try:
        sibling_snapshot = dict(snapshot, files={"metadata.json": True})
        other = data_source.read(sibling, sibling_snapshot, "metadata.json", {})
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        other = {}
    incoming = catalogue_budget(other.get("timing", {}))
    if snapshot["files"]:
        own = data_source.read(SOURCE_ID, snapshot, "metadata.json", {})
        incoming = merge_budget(incoming, catalogue_budget(own.get("timing", {})))
    own_state, checkpoint = family_backup(SOURCE_ID)
    if own_state:
        incoming = merge_budget(incoming, own_state)
    sibling_state, _ = family_backup(sibling, checkpoint)
    if sibling_state:
        incoming = merge_budget(incoming, sibling_state)
    files, local = open_budget(SOURCE_URL)
    try:
        combined = merge_budget(local, incoming)
        combined["until"] = max(combined["until"], time.time() + 60)
        save_budget(files, combined)
    finally:
        close_budget_files(files)
    _STATE_TRUSTED = True


def export_family_state():
    try:
        budget_available()
        if not _STATE_TRUSTED:
            return
        verify_collection_lock()
        run_id, attempt = current_run_identity()
        files, budget = open_budget(SOURCE_URL)
        try:
            save_budget(files, budget)
        finally:
            close_budget(files)
        head = os.environ.get("GITHUB_SHA", "")
        path, root = os.environ.get(
            "SAIA_PACING_ARTIFACT_PATH", ""
        ), os.environ.get("RUNNER_TEMP", "")
        if (
            not re.fullmatch(r"[0-9a-f]{40}", head)
            or not root
            or not os.path.isabs(root)
            or os.path.dirname(os.path.abspath(path)) != os.path.realpath(root)
        ):
            raise AdapterError(
                "Invalid family artifact destination/binding", "access"
            )
        envelope = {
            "schema": 1,
            "repository": "YouthOpps/data-pipeline",
            "source": SOURCE_ID,
            "run_id": run_id,
            "run_attempt": attempt,
            "head_sha": head,
            "state": budget,
            "family_checkpoint": time.time(),
        }
        write_budget_output(path, json.dumps(envelope))

    except BaseException:
        budget_failure()
        raise


def finish_family_state():
    global _COLLECTION_LOCK, _COLLECTION_GUARD
    primary = budget_primary()
    try:
        export_family_state()
    except BaseException:
        if primary is None:
            raise
    finally:
        if _COLLECTION_GUARD is not None:
            try:
                close_budget_files([_COLLECTION_GUARD])
            finally:
                _COLLECTION_LOCK = _COLLECTION_GUARD = None
                close_budget_output()
        else:
            close_budget_output()


def prepare_collection():
    global _COLLECTION_LOCK, _COLLECTION_GUARD
    budget_available()
    if _COLLECTION_LOCK is None:
        files, budget = open_budget(SOURCE_URL)
        try:
            save_budget(files, budget)
            directory = os.path.join(
                tempfile.gettempdir(),
                "saia-publisher-pacing-" + str(os.getuid()),
            )
        finally:
            close_budget(files)
        lock = open_budget_file(directory, "collection.lock")
        fd = lock.fileno()
        acknowledge_budget(lock)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException:
            close_budget_files([lock])
            raise
        _COLLECTION_LOCK, _COLLECTION_GUARD = fd, lock


def metadata(attempt, previous, records, error=None, checked_at=None):
    result = {
        "display_name": "SAIA",
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "status": "fail" if error else "success",
        "state": "success",
        "last_attempt_at": attempt,
        "last_success_at": (
            previous.get("last_success_at") if error else attempt
        ),
        "last_checked_at": (
            previous.get("last_checked_at")
            if error
            else checked_at
            or max(
                (record["last_checked_at"] for record in records),
                default=attempt,
            )
        ),
        "record_count": len(records),
        "message": (
            "Collection failed; last-good data preserved"
            if error
            else (
                f"Validated refresh retains {len(records)} NSP records"
            )
        ),
        "error": safe_error(error) if error else None,
    }
    if ATTRIBUTION:
        result["attribution"] = ATTRIBUTION
    if error:
        result["state"] = (
            "blocked" if isinstance(error, PublisherBlocked) else "failed"
        )
        result["failure_stage"] = getattr(error, "stage", "parse")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--publish",
        action="store_true",
        help=(
            "Write only this source to YouthOpps/data-source "
            "using DATA_SOURCE_TOKEN"
        ),
    )
    args = parser.parse_args()
    snapshot = data_source.snapshot(SOURCE_ID) if args.publish else None
    if args.publish and os.environ.get("GITHUB_ACTIONS") == "true":
        prepare_collection()
        restore_family_state(snapshot)
    old, previous = [], {}
    if snapshot and snapshot["files"]:
        old = data_source.read(SOURCE_ID, snapshot, "data.json", [])
        previous = data_source.read(SOURCE_ID, snapshot, "metadata.json", {})
        validate_records(old, published=True)
        if previous.get("source") != SOURCE_ID:
            raise AdapterError(
                "Remote metadata source mismatch; no files changed", "publish"
            )
    attempt, failure = utc_now(), None
    try:
        records = collect(old)
        checked_at = utc_now()
        validate_records(records)
        prior = {record["id"]: record for record in old}
        records = reconcile_inventory(records, old, checked_at)
        records = [
            record for record in records
            if record["status"] != "expired" or record["id"] in prior
        ]
        temporal = {
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
        }
        for record in records:
            before = prior.get(record["id"], {})
            same = {
                key: value
                for key, value in before.items()
                if key not in temporal
            } == {
                key: value
                for key, value in record.items()
                if key not in temporal
            }
            record.update(
                created_at=before.get("created_at", attempt),
                first_seen_at=before.get("first_seen_at", attempt),
                updated_at=(
                    before.get("updated_at", attempt) if same else attempt
                ),
                last_seen_at=attempt,
                last_checked_at=checked_at,
            )
        validate_records(records, published=True)
        records.sort(key=lambda record: record["id"])
        records.sort(
            key=lambda record: record["published_at"] or "", reverse=True
        )
    except Exception as error:
        failure, records = error, old
    outcome = metadata(
        attempt,
        previous,
        records,
        failure,
        checked_at=None if failure else checked_at,
    )
    if args.publish and not failure:
        try:
            data_source.commit(
                SOURCE_ID,
                snapshot,
                {"data.json": records, "metadata.json": outcome},
                date_zone=ZoneInfo("Europe/Bratislava"),
            )
        except Exception as error:
            failure = AdapterError(
                "Publication failed: " + safe_error(error), "publish"
            )
            outcome = metadata(attempt, previous, old, failure)
    if args.publish and failure:
        if snapshot["files"]:
            try:
                data_source.commit(
                    SOURCE_ID, snapshot, {"metadata.json": outcome}
                )
            except Exception:
                outcome["message"] = (
                    "Publication failed; durable failure status could not be "
                    "recorded. Remote data was not force-overwritten."
                )
        else:
            outcome["message"] = (
                "First refresh failed; no confirmed source publication"
            )
    print(json.dumps(outcome, ensure_ascii=False))
    return 1 if failure else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        print(
            json.dumps(
                {
                    "source": SOURCE_ID,
                    "status": "fail",
                    "state": (
                        "blocked" if isinstance(error, PublisherBlocked)
                        else "failed"
                    ),
                    "last_attempt_at": utc_now(),
                    "message": (
                        "Run could not complete; " "durable status unavailable"
                    ),
                    "error": safe_error(error),
                    "failure_stage": getattr(error, "stage", "publish"),
                },
                ensure_ascii=False,
            )
        )
        sys.exit(1)
    finally:
        finish_family_state()
