"""Collect Fulbright Austria programmes and teaching positions."""

from datetime import datetime, timedelta, timezone
import hashlib
from http.client import HTTPException
from html.parser import HTMLParser
import re
import urllib.parse

from common import data_source
from common.robots import Blocked

SOURCE_ID = "at-fulbright-austria"
SOURCE_URL = (
    "https://www.fulbright.at/programs/in-austria/students/"
    "full-time-study-research-grants"
)
WEBSITE_URL = "https://www.fulbright.at/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "AT"
PUBLISHER_TYPE = "non-profit"
ATTRIBUTION = "Fulbright Austria — Austrian-American Educational Commission"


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
            class_name is None
            or class_name in (n.attrs.get("class") or "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


def page(client, url, *, inventory=False):
    document, _ = client.get(url, inventory)
    if not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", document, re.I
    ):
        raise AdapterError("Incomplete publisher document", "parse")
    root = PublisherHTML(document).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|checking your browser",
        title,
    ):
        raise Blocked("Publisher access challenge")
    return root


def main_content(root):
    return one(nodes(root, "main"), "complete public programme content")


_MONTHS = {
    name.lower(): index
    for index, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        1,
    )
}
_MONTH_PATTERN = "(?:" + "|".join(_MONTHS) + ")"


def own_url(value, base, gaps, *, following=False):
    """Normalize public publisher links without admitting external portals."""
    if not value and not following:
        return None
    try:
        parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, value or ""))
    except ValueError:
        parsed = None
    if parsed and not following and (
        parsed.hostname != "www.fulbright.at"
        or parsed.scheme not in ("http", "https")
    ):
        return None
    if (
        not value
        or parsed is None
        or parsed.scheme != "https"
        or parsed.netloc.lower() != "www.fulbright.at"
        or (parsed.query and not following)
        or re.search(r"\s|%(?![\da-fA-F]{2})", parsed.path)
    ):
        path = parsed.path if parsed else value
        if (
            following
            or re.search(
                r"(?:^|/)(?:grant-details|awards)/|/programs/[^/]+-award",
                path,
            )
            or DIRECTORY.search(path)
        ):
            directory = urllib.parse.urlsplit(base).path
            gaps.append("Invalid inventory link in " + directory)
        return None
    path = parsed.path if following else parsed.path.rstrip("/")
    return urllib.parse.urlunsplit(
        ("https", "www.fulbright.at", path, parsed.query, "")
    )


def sections(content):
    """Keep programme paragraphs under their live headings, excluding people."""
    result = {}
    heading = "Introduction"
    for node in content.walk():
        if node.tag in ("h1", "h2", "h3", "h4"):
            heading = node.text()
            if re.search(
                r"recipients|contact person|related content", heading, re.I
            ):
                break
        elif node.tag in ("p", "li") and node.text():
            text = node.text()
            if "@" not in text and "Contact now" not in text:
                result.setdefault(heading, []).append(text)
    return {
        key: " ".join(dict.fromkeys(values)) for key, values in result.items()
    }


def calendar_dates(text):
    """Read explicit English dates; do not invent a year or a closing hour."""
    expression = (
        rf"\b(\d{{1,2}})\s+({_MONTH_PATTERN})\s+(20\d{{2}})\b"
        rf"|\b({_MONTH_PATTERN})\s+(\d{{1,2}}),?\s+(20\d{{2}})\b"
    )
    dates = []
    for match in re.finditer(expression, text, re.I):
        day, month, year = match.group(1, 2, 3)
        if day is None:
            month, day, year = match.group(4, 5, 6)
        try:
            dates.append(
                datetime(int(year), _MONTHS[month.lower()], int(day))
                .date()
                .isoformat()
            )
        except ValueError as error:
            raise AdapterError(
                "Invalid published application date", "parse"
            ) from error
    return dates


def closing_time(value):
    """Compare date-only deadlines at the end of the last civil day."""
    closing = datetime.fromisoformat(value)
    if closing.tzinfo is None:
        closing = closing.replace(tzinfo=data_source.LATEST_DAY)
        return closing + timedelta(days=1)
    return closing


def deadline_with_time(day, text):
    """Use a stated closing instant only when the zone is explicit."""
    clock = re.search(
        r"(?:(\d{1,2}):(\d{2})\s*(?:\(noon\))?|\b(noon))"
        r"\s*(CET|CEST|UTC|GMT)\b",
        re.split(r"20\d{2}", text)[-1],
        re.I,
    )
    if not clock:
        return day
    offset = {"CET": 1, "CEST": 2, "UTC": 0, "GMT": 0}[clock[4].upper()]
    closing = datetime.fromisoformat(day).replace(
        hour=12 if clock[3] else int(clock[1]),
        minute=0 if clock[3] else int(clock[2]),
        tzinfo=timezone(timedelta(hours=offset)),
    )
    return closing.isoformat().replace("+00:00", "Z")


def application_window(text, *, evidence=None):
    match = re.search(r"Application Period\s*:?(.*?)Grant Length", text, re.I)
    if not match:
        return None, None, "unknown"
    period = match[1].strip()
    now = datetime.now(timezone.utc)
    closed = re.compile(
        r"no applications (?:are |will be )?accepted|"
        r"applications (?:are )?(?:closed|not accepted)|"
        r"not (?:offered|available)|currently inactive", re.I
    )
    windows = []
    undated = False
    next_round = False
    rolling = False
    has_closure = False
    # A sentence break alone does not establish a separate application round.
    for part in re.split(
        r";|(?=\b(?:Period|Round) \d+:)", period, flags=re.I
    ):
        if not part.strip():
            continue
        if closed.search(part):
            has_closure = True
            if re.search(r"reopen|rolling|extended|next round", part, re.I):
                undated = True
            continue
        dates = calendar_dates(part)
        if not dates:
            if re.fullmatch(
                r"(?:rolling (?:admissions?|applications?)|"
                r"applications (?:are )?(?:open|accepted) on a rolling basis)"
                r"[. ]*", part, re.I
            ):
                rolling = True
            elif re.search(
                r"\b(?:(?:period|round|cycle) \d+|next (?:period|round|cycle)|"
                r"reopen\w*|"
                r"to be announced|TBA|TBD)\b", part, re.I
            ):
                undated = True
                if windows and re.search(
                    r"\b(?:(?:period|round|cycle) \d+|"
                    r"next (?:period|round|cycle))\b", part, re.I
                ):
                    next_round = True
            continue
        end = dates[-1]
        start = dates[0] if len(dates) > 1 else None
        if start is None:
            opening = re.search(
                rf"\b(\d{{1,2}})\s+({_MONTH_PATTERN})\s*[–—-]", part, re.I
            )
            if opening:
                start = (
                    datetime(
                        int(end[:4]),
                        _MONTHS[opening[2].lower()],
                        int(opening[1]),
                    )
                    .date()
                    .isoformat()
                )
                if start > end:
                    start = (
                        datetime(
                            int(end[:4]) - 1,
                            _MONTHS[opening[2].lower()],
                            int(opening[1]),
                        )
                        .date()
                        .isoformat()
                    )
        end = deadline_with_time(end, part)
        windows.append((start, end))
    if not windows:
        if rolling:
            return period, None, "open"
        if undated or not has_closure:
            return period, None, "unknown"
        dates = calendar_dates(period)
        end = deadline_with_time(dates[-1], period) if dates else None
        return period, end, "closed"

    active = []
    upcoming = []
    for start, end in windows:
        closing = closing_time(end)
        if closing <= now:
            continue
        today = now.astimezone(closing.tzinfo).date().isoformat()
        if start and start <= today:
            active.append(end)
        else:
            upcoming.append(end)
    if active:
        return period, min(active, key=closing_time), "open"
    if rolling:
        return period, None, "open"
    if upcoming:
        return period, min(upcoming, key=closing_time), "unknown"
    last_end = max((end for _, end in windows), key=closing_time)
    if undated:
        if next_round and evidence is not None:
            evidence["_previous_round_end"] = last_end
        return period, None, "unknown"
    return period, last_end, "expired"


def excerpt(value, limit, *, narrative=False):
    """Keep whole sentences or a complete benefit before the next item."""
    value = value.strip()
    if (len(value.encode("utf-16-le")) <= 2 * limit
            and not value.endswith("...")
            and (not narrative or value.endswith((".", "!", "?")))):
        return value
    parts = re.split(
        r"(?<!approx\.)(?<!\bSt\.)(?<!\bDr\.)(?<!\bProf\.)"
        r"(?<=[.!?])\s+(?=[A-Z])|"
        r"\s+(?=Travel and relocation|Costs of |J-1 visa for |"
        r"[$€]\d[\d,]* (?:monthly|gross|\(gross\)))", value
    )
    selected = []
    for part in parts:
        if narrative and not part.endswith((".", "!", "?")):
            break
        if part.endswith("...") or part.count("(") != part.count(")"):
            break
        if len(
            " ".join(selected + [part]).encode("utf-16-le")
        ) > 2 * limit:
            if narrative and not selected:
                continue
            break
        selected.append(part)
    return " ".join(selected)


def programme_record(url, root):
    content = main_content(root)
    title = one(nodes(content, "h1"), "award title").text()
    if not title:
        raise AdapterError("Empty award title", "parse")
    blocks = sections(content)
    text = content.text().split("Recipients of", 1)[0]
    slug = url.rsplit("/", 1)[-1]
    track = {
        "fulbright-austria-expert-award": "expert",
        "fulbright-prize-in-american-studies": "american-studies-prize",
    }.get(slug, slug)
    institutional = bool(
        re.search(r"Austrian institutions(?: of [\w ,]+)? apply", text, re.I)
    )
    category = "grants" if institutional else "scholarships"
    if "us-teaching-assistant-program" == slug:
        category = "jobs"
    elif "/awards/" in url or re.fullmatch(
        r"/programs/[^/]+-award", urllib.parse.urlsplit(url).path
    ):
        category = "competitions"
    hosts = []
    if "schuman" not in slug and "/grant-details/" in url:
        hosts = [
            (
                "US"
                if "/in-the-usa/" in url or "foreign-langauge" in slug
                else "AT"
            )
        ]
    record = make_record(
        title,
        url,
        [category],
        kind="institutional-grant" if institutional else "opportunity",
        host_countries=hosts,
        method="publisher-html",
        evidence=[ATTRIBUTION, url],
    )
    record["id"] = hashlib.sha256(f"{SOURCE_ID}|{track}".encode()).hexdigest()[
        :24
    ]
    period, record["deadline"], record["status"] = application_window(
        text, evidence=record
    )
    eligibility = " ".join(
        value
        for key, value in blocks.items()
        if re.search(r"eligib|qualification|requirements to apply", key, re.I)
    )
    if not institutional:
        answers = re.sub(r"[^.!?]*\?", "", eligibility)
        for country, name in (("US", r"U\.?S\.?"), ("AT", "Austrian")):
            pattern = (
                rf"(?:must have|requires?) {name} citizenship|"
                rf"(?<!non-){name} citizenship (?:is )?"
                rf"(?:required|mandatory|one of the requirements)"
            )
            if re.search(pattern, answers, re.I):
                record["eligible_countries"].append(country)
    if not period and record["status"] == "unknown":
        deadlines = []
        timeline = re.search(
            rf"(\d{{1,2}} (?:{_MONTH_PATTERN}) 20\d{{2}})\s*:"
            r"\s*(?:submission|nomination|application) deadline", text, re.I
        )
        if timeline:
            deadlines = calendar_dates(timeline[1])
        for value in (() if timeline else blocks.values()):
            for sentence in re.split(r"(?<=[.!?])\s+", value):
                if re.search(r"deadline|apply by|submit.*by", sentence, re.I):
                    deadlines.extend(
                        deadline_with_time(day, sentence)
                        for day in calendar_dates(sentence)
                    )
        if len(set(deadlines)) == 1:
            record["deadline"] = deadlines[0]
            if closing_time(deadlines[0]) <= datetime.now(timezone.utc):
                record["status"] = "expired"
    pieces = []
    if period:
        pieces.append("Application period: " + period + ".")
    for label, pattern in (
        ("Funding", r"amount.*benefits|^benefits$"),
        ("Eligibility", r"qualification|eligib"),
        (
            "Programme",
            r"grant summary|quick facts|candidate profile|award details",
        ),
    ):
        values = [
            value
            for key, value in blocks.items()
            if re.search(pattern, key, re.I)
        ]
        for value in values:
            if label == "Eligibility" and "?" in value:
                value = re.sub(r"[^.!?]*\?", "", value)
                value = re.sub(
                    r"(?<!\S)(?:Yes|No)\.(?=\s|$)", "", value, flags=re.I
                )
                value = " ".join(value.split())
            value = excerpt(value, 160, narrative=label != "Funding")
            if value:
                pieces.append(label + ": " + value)
                break
    if not pieces:
        for value in blocks.values():
            if len(value) <= 40:
                continue
            selected = excerpt(value, 500, narrative=True)
            if not selected and len(value.encode("utf-16-le")) <= 1000:
                # A whole paragraph can be factual without a final period.
                selected = excerpt(value, 500)
            if selected:
                pieces.append(selected)
                break
    while len(" ".join(pieces).encode("utf-16-le")) > 1200:
        pieces.pop()
    record["summary"] = " ".join(pieces)
    if not record["summary"]:
        raise AdapterError("No complete public excerpt: " + url, "parse")
    records = [record]
    for heading in blocks:
        if (
            heading
            == "Fulbright Specialist in Music, Performing Arts and Visual Arts"
        ):
            arts = make_record(
                heading,
                url,
                ["grants"],
                kind="institutional-grant",
                host_countries=["AT"],
                method="publisher-html",
                evidence=[ATTRIBUTION, url],
            )
            arts["id"] = hashlib.sha256(
                f"{SOURCE_ID}|specialist-arts".encode()
            ).hexdigest()[:24]
            arts["summary"] = " ".join(
                label + ": " + blocks[label]
                for label in (
                    "Length of grant",
                    "Benefits",
                    "Specialization(s)",
                )
                if label in blocks
            )
            arts["summary"] = excerpt(arts["summary"], 600)
            if not arts["summary"]:
                arts["summary"] = excerpt(blocks[heading], 600)
            records.append(arts)
    return records


DIRECTORY = re.compile(
    r"/programs/in-(?:austria|the-usa)/"
    r"(?:students|scholars|teaching-assistants)|/programs/us-eu-[^/]+"
)


def scan_page(client, url, gaps, *, inventory=False):
    """Defer local failures until all known permitted pages have been checked."""
    path = urllib.parse.urlsplit(url).path
    try:
        root = page(client, url, inventory=inventory)
        if inventory:
            return root, main_content(root)
        return programme_record(url, root)
    except Blocked:
        raise
    except TransportError as error:
        reason = str(error)
    except RuntimeError as error:
        status = re.match(r"HTTP (\d{3}) at ", str(error))
        if status and status[1] == "429":
            raise
        if not status and str(error) != "Publisher redirect limit exceeded":
            raise
        reason = f"HTTP {status[1]}" if status else str(error)
    except (AdapterError, HTTPException, OSError, ValueError, RecursionError,
            LookupError) as error:
        reason = (str(error) if isinstance(error, AdapterError)
                  else type(error).__name__)
    gaps.append(f"{path}: {reason}")
    print("Unresolved", gaps[-1])
    return None


def award_facts(record):
    """Compare publisher facts independently of per-read timestamps."""
    facts = record.copy()
    for key in ("created_at", "updated_at", "first_seen_at", "last_seen_at",
                "last_checked_at"):
        del facts[key]
    # The two Schuman directories expose the same programme under both paths.
    if re.fullmatch(
        r"https://www\.fulbright\.at/programs/in-(?:austria|the-usa)/"
        r"scholars/grant-details/fulbright-schuman-program",
        record["url"],
    ):
        del facts["url"]
        facts["classification"] = dict(
            record["classification"], evidence=[ATTRIBUTION]
        )
    return facts


def get_data(client, window, records):
    window.check()
    sitemap_url = WEBSITE_URL + "sitemap"
    sitemap = page(client, sitemap_url, inventory=True)
    hubs, awards = set(), set()
    gaps = []
    for link in nodes(main_content(sitemap), "a"):
        url = own_url(link.attrs.get("href"), sitemap_url, gaps)
        if not url:
            continue
        path = urllib.parse.urlsplit(url).path
        if DIRECTORY.fullmatch(path):
            hubs.add(url)
        elif path.startswith("/awards/") or re.fullmatch(
            r"/programs/[^/]+-award", path
        ):
            awards.add(url)
    if not hubs:
        gaps.append("No programme directories in publisher sitemap")
    pending = sorted(hubs)
    visited = set()
    while pending:
        window.check()
        url = pending.pop(0)
        visited.add(url)
        directory_path = urllib.parse.urlsplit(url).path
        directory = scan_page(client, url, gaps, inventory=True)
        if directory is None:
            continue
        root, content = directory
        content_links = set(nodes(content, "a"))
        found = set()
        next_pages = set()
        for link in nodes(root, "a"):
            href = link.attrs.get("href")
            if link in content_links and "next" in (
                link.attrs.get("rel") or ""
            ).split():
                following = own_url(href, url, gaps, following=True)
                if not following or following in next_pages:
                    continue
                next_pages.add(following)
                if following in visited or following in pending:
                    gaps.append("Repeated inventory page: " + directory_path)
                else:
                    pending.append(following)
                continue
            target = own_url(href, url, gaps)
            if not target:
                continue
            path = urllib.parse.urlsplit(target).path
            if DIRECTORY.fullmatch(path) and target not in hubs:
                gaps.append("Directory missing from sitemap: " + path)
                hubs.add(target)
                if target not in visited and target not in pending:
                    pending.append(target)
            if re.fullmatch(r"/programs/[^/]+-award", path):
                awards.add(target)
            if link in content_links and "/grant-details/" in path:
                found.add(target)
        if not found:
            gaps.append("No programme links in " + directory_path)
        print("Directory", url, len(found))
        awards.update(found)
    print("Inventory", len(hubs), len(awards))
    if not awards and not gaps:
        raise AdapterError(
            "No awards discovered in programme directories", "parse"
        )
    conflicts = set()
    for url in sorted(awards):
        window.check()
        for record in scan_page(client, url, gaps) or ():
            key = record["id"]
            if key in conflicts:
                continue
            previous = records.get(key)
            if previous and award_facts(previous) != award_facts(record):
                gaps.append(
                    f"Conflicting award identity: {previous['url']} and {url}"
                )
                conflicts.add(key)
                del records[key]
                continue
            records[key] = record
    window.check()
    if gaps:
        raise IncompleteScan(f"Incomplete scan ({len(gaps)} gaps): {gaps[0]}")
    return sorted(records.values(), key=lambda record: record["id"])


class AdapterError(Exception):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


class TransportError(RuntimeError):
    """A local request failed, possibly at a redirect target."""


class IncompleteScan(AdapterError):
    """Report the first unresolved page after scanning other known URLs."""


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
