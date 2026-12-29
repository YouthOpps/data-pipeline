"""Public INSAIT and EXPLORER discovery and collection."""

from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError
from urllib.request import Request
import zlib

from common import http_access, timing
from common.rate_limit import _retry_delay
from common.robots import Blocked, Robots

SOURCE_ID = "bg-insait"
SOURCE_URL = "https://insait.ai/join-insait/"
EXPLORER = "https://explorer.insait.ai/"
WEBSITE_URL = "https://insait.ai/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "BG"
PUBLISHER_TYPE = "university"
ATTRIBUTION = "INSAIT at Sofia University and its EXPLORER programme"


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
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
            or class_name in n.attrs.get("class", "").split()
        )
    ]


class AdapterError(RuntimeError):
    """The source did not supply a complete usable inventory."""


class Client(http_access.Client):
    def _request(self, url, inventory):
        if self.rules is not None:
            self.legacy.check(url)
        if re.search(r"/(?:wp-login|login|sign-in|captcha)", url, re.I):
            raise Blocked("Login or verification required")
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        limit = self.limiter
        for attempt in range(2):
            now = time.time()
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            limit.collect_until = time.monotonic() + 21600 - (
                now - limit.started + 300
            )
            limit.wait(inventory)
            print("GET", url, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    if attempt or isinstance(
                        getattr(error, "reason", error), ssl.SSLError
                    ):
                        raise
                    continue
                with response:
                    status, headers = response.status, response.headers
                    until = limit.quota_until
                    limit.observe(status, headers)
                    limit.quota_until = max(until, limit.quota_until)
                    if status == 429 and _retry_delay(
                        headers.get("Retry-After")
                    ) is None:
                        delay = 1800 * 2 ** min(limit.strikes - 1, 28)
                        limit.retry_at = max(
                            limit.retry_at,
                            min(253402300799, time.time() + delay),
                        )
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {url}")
                    if status in (401, 403, 451):
                        return status, headers, b""
                    try:
                        data = response.read()
                        if data.startswith(b"\x1f\x8b"):
                            data = gzip.decompress(data)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if status == 429:
                            # Preserve the cooldown even with an unreadable body.
                            data = b""
                        elif attempt or status in (404, 410) or isinstance(
                            error, ssl.SSLError
                        ):
                            raise
                        else:
                            continue
                if re.search(
                    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                    rb"request blocked|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"just a moment|attention required|human verification)",
                    data, re.I,
                ) or (status in (429, 503) and re.search(
                    rb"captcha|human verification|"
                    rb"verify (?:that )?you are human|"
                    rb"checking your browser|browser verification|"
                    rb"access denied",
                    data, re.I,
                )):
                    raise Blocked(f"Publisher challenge at {url}")
                if status == 429:
                    limit.physical_gap = max(
                        limit.physical_gap, min(60, limit.physical_gap * 2)
                    )
                    limit.inventory_gap = max(
                        limit.inventory_gap, min(120, limit.inventory_gap * 2)
                    )
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, data
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(
                    limit.retry_at, now + limit.physical_gap,
                    now + limit.robots_delay, now + (limit.quota_interval or 0),
                )
                if inventory:
                    limit.inventory_at = now


class Publisher:
    def __init__(self, *sources):
        self.path = ""
        self.access_failures = []
        self.clients = {
            host: Client("https://" + host)
            for host in ("insait.ai", "explorer.insait.ai")
        }
        self.limit = self.clients["insait.ai"].limiter
        self.limit.started = time.time()
        self.limit.physical_gap = 12.2
        self.limit.inventory_gap = 30
        self.limit.inventory_at = 0
        timing.apply(self.limit, *sources)
        for client in self.clients.values():
            client.limiter = self.limit

    def access(self):
        for client in self.clients.values():
            self.path = client.website + "/robots.txt"
            previous = self.limit.robots_delay
            try:
                response = client.check_access()
                client.check_robots(response)
            except (Blocked, ssl.SSLError):
                raise
            except (RuntimeError, OSError, HTTPException, EOFError, zlib.error,
                    ValueError, LookupError) as error:
                if isinstance(error, RuntimeError) and not re.match(
                    r"HTTP (?!429 )\d{3} at |Publisher redirect limit exceeded",
                    str(error),
                ):
                    raise
                reason = getattr(error, "reason", error)
                if isinstance(reason, ssl.SSLError):
                    raise
                failure = f"{self.path}: {type(reason).__name__}"
                if isinstance(error, RuntimeError):
                    failure += f" {error}"
                print(failure)
                self.access_failures.append(failure)
                continue
            legacy = Robots(response[0], "YouthOpp")
            client.legacy = legacy
            self.limit.robots_delay = max(
                previous, legacy.delay, client.rules.delay
            )
            self.limit.physical_gap = max(
                self.limit.physical_gap, self.limit.robots_delay
            )
            self.limit.retry_at = max(
                self.limit.retry_at, time.time() + self.limit.physical_gap
            )
            print(client.host, "robots checked")

    def get(self, url, inventory=False):
        self.path = url
        client = self.clients[urllib.parse.urlsplit(url).netloc]
        return client.get(url, inventory)


def public_url(value):
    """Accept public pages on the two publisher origins, including new calls."""
    try:
        parsed = urllib.parse.urlsplit(value)
        decoded = urllib.parse.unquote(parsed.path)
        if (
            parsed.scheme != "https"
            or parsed.netloc not in {"insait.ai", "explorer.insait.ai"}
            or parsed.username
            or parsed.password
            or parsed.port
            or parsed.query
            or re.search(r"[\x00-\x20\x7f\\]", value)
            or any(part in {".", ".."} for part in decoded.split("/"))
            or re.search(
                r"/(?:wp-admin|wp-login\.php|wp-json|xmlrpc\.php|"
                r"cdn-cgi|my-account|login|apply-for-post-roc)(?:/|$)",
                decoded,
                re.I,
            )
        ):
            raise ValueError()
    except ValueError:
        raise AdapterError("Invalid public publisher route") from None
    return urllib.parse.urlunsplit(parsed._replace(fragment=""))


def opportunity_route(url):
    """Select programme and call routes, excluding people and result stories."""
    parsed = urllib.parse.urlsplit(url)
    path = urllib.parse.unquote(parsed.path).lower()
    if parsed.hostname == "explorer.insait.ai" and path == "/":
        return True
    path = re.sub(r"^/bg/", "/", path)
    if re.search(
        r"current-faculty|phd-post-docs|graduate-research-fellows|"
        r"surfers|research-fellows-\d|program-class|/category/|"
        r"selected|accepted|full-swing|record-interest|joins-insait|"
        r"applicants-for|positions-bulgaria|/apply-for-",
        path,
    ):
        return False
    return bool(
        re.search(
            r"^/(?:surf|phd|faculty|post-doc-at-insait|mit)/$|"
            r"scholarship|internship|fellowship|research-program|"
            r"(?:open|launch|call|recruit).*(?:application|program|position)|"
            r"(?:non-academic|staff)-positions?|"
            r"(?:кандидатств|прием|стипенди|стажант|набира)"
            r".*(?:програм|20\d{2})|"
            r"(?:нова|нови).*(?:програм|стипенди)|"
            r"(?:програм|стипенди).*(?:кандидатств|прием)",
            path,
        )
    )


def archive_row(row):
    """Validate fields used by selection before accepting a WordPress row."""
    if not isinstance(row, dict) or type(row.get("id")) is not int:
        raise AdapterError("Invalid archive ID")
    for field in ("title", "content"):
        value = row.get(field)
        if not isinstance(value, dict) or not isinstance(
            value.get("rendered"), str
        ):
            raise AdapterError(f"Invalid {field} for ID {row['id']}")
    if row.get("date_gmt") and not isinstance(row["date_gmt"], str):
        raise AdapterError(f"Invalid date for ID {row['id']}")
    if not isinstance(row.get("link"), str) or not row["link"]:
        raise AdapterError(f"Invalid link for ID {row['id']}")
    try:
        urllib.parse.urlsplit(row["link"])
    except ValueError:
        raise AdapterError(f"Invalid link for ID {row['id']}") from None


def archive(publisher, origin, kind, failures):
    """Read the entire advertised WordPress collection, including old calls."""
    data = {}
    expected = None
    number = 0
    while number == 0 or (expected and number < expected[0]):
        number += 1
        url = f"{origin}/wp-json/wp/v2/{kind}?per_page=100"
        if number > 1:
            url += f"&page={number}"
        try:
            body, headers = publisher.get(url, True)
            pages = int(headers["X-WP-TotalPages"])
            total = int(headers["X-WP-Total"])
            if expected is None:
                expected = (pages, total)
            rows = json.loads(body)
            if not isinstance(rows, list) or expected != (pages, total):
                raise AdapterError("Changing archive pagination")
            print(origin, kind, number, pages, len(rows))
            for row in rows:
                try:
                    archive_row(row)
                except AdapterError as error:
                    failures.append(f"{origin} {kind} page {number}: {error}")
                    continue
                key = row["id"]
                if key in data and data[key] != row:
                    failures.append(f"{origin} {kind}: conflicting ID {key}")
                    continue
                data[key] = row
            if not rows and total:
                raise AdapterError("Empty archive page")
        except (Blocked, ssl.SSLError):
            raise
        except (RuntimeError, OSError, HTTPException, EOFError, zlib.error,
                ValueError, TypeError, LookupError) as error:
            if isinstance(error, RuntimeError) and str(error).startswith(
                ("HTTP 429 ", "Publisher requests deferred ")
            ):
                raise
            failure = f"{origin} {kind} page {number}: {type(error).__name__}"
            if isinstance(error, RuntimeError):
                failure += f" {error}"
            print(failure)
            failures.append(failure)
    if expected is not None and len(data) != expected[1]:
        failures.append(f"{origin} {kind} incomplete archive")
    return list(data.values())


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
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": url,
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


BG_MONTHS = (
    "януари февруари март април май юни юли август септември "
    "октомври ноември декември"
).split()


def bulgarian_closings(text):
    """Keep yearless dates separate until the same intake is corroborated."""
    dates = set()
    for match in re.finditer(
        r"(?:кра(?:ен|йният) срок(?: за кандидатстване)?|"
        r"срок(?:ът)? за кандидатстване|"
        r"кандидатстването\b[^.!?;]{0,80}?(?:до|приключва на)|"
        r"кандидатствайте\s+до|подаване на документи\s+до|"
        r"приемът\b[^.!?;]{0,60}?до)"
        r"\s*(?:(?:е|до|на)\s+|[:–-]\s*)*(\d{1,2})\s+("
        + "|".join(BG_MONTHS)
        + r")(?:\s+(20\d{2}))?",
        text, re.I,
    ):
        day, month, year = match.groups()
        number = BG_MONTHS.index(month.lower()) + 1
        dates.add((year, number, int(day)))
    return dates


def application_deadlines(main):
    """Read all explicitly dated closings without guessing a year or round."""
    month_names = (
        "january february march april may june july august september "
        "october november december"
    ).split()
    month_pattern = (
        r"Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|"
        r"Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|"
        r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?"
    )
    dates = {
        datetime(int(year), month, day).date().isoformat()
        for year, month, day in bulgarian_closings(main.text()) if year
    }
    heading = ""
    for node in main.walk():
        if node.tag not in {
            "tr", "p", "li", "h1", "h2", "h3", "h4", "h5", "h6"
        }:
            continue
        block = node.text()
        if heading:
            block = heading + " " + block
            heading = ""
        if node.tag.startswith("h") and re.fullmatch(
            r"(?:application (?:deadline|window)|closing date|"
            r"deadline for applications|applications close)\s*:?", block, re.I,
        ):
            heading = block
            continue
        for clause in re.split(r"[.!?;]\s+(?=[A-Z])", block):
            marker = re.search(
                r"application deadlines?|application window closes?|"
                r"applications?\b[^.!?;]{0,60}?\b(?:closes?|until|by)|"
                r"deadline\s+(?:for|to)\s+(?:applications?|apply)|"
                r"apply\s+(?:by|until|before)|closing date",
                clause,
                re.I,
            )
            if marker:
                text = clause[marker.end() :]
            else:
                window = re.search(
                    r"application window|applications?\b[^.!?;]{0,60}?"
                    r"\b(?:open from|open on|open|from)", clause, re.I,
                )
                if not window:
                    continue
                end = re.search(
                    r"\s+(?:to|through|until)\s+|\s*[–—]\s*",
                    clause[window.end():], re.I,
                )
                if not end:
                    continue
                text = clause[window.end() + end.end():]
            dates.update(closing_dates(text, month_pattern, month_names))
    return dates


def closing_dates(text, month_pattern, month_names):
    """Resolve a dated closing clause, retaining distinct-round ambiguity."""
    matches = list(
        re.finditer(
            rf"\b({month_pattern})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?"
            r",?\s+(20\d{2})\b",
            text,
            re.I,
        )
    )
    matches += list(
        re.finditer(
            rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_pattern})"
            r",?\s+(20\d{2})\b",
            text,
            re.I,
        )
    )
    matches.sort(key=lambda item: item.start())
    if len(matches) == 2 and re.fullmatch(
        r"\s*(?:to|through|until|[–—-])\s*",
        text[matches[0].end() : matches[1].start()],
        re.I,
    ):
        matches = matches[1:]
    dates = set()
    for match in matches:
        first, second, year = match.groups()
        month, day = (second, first) if first.isdigit() else (first, second)
        month_number = next(
            index
            for index, name in enumerate(month_names, 1)
            if name.startswith(month.lower().rstrip(".")[:3])
        )
        try:
            closing = datetime(int(year), month_number, int(day))
        except ValueError:
            raise AdapterError(
                "Invalid application closing date"
            ) from None
        clock = re.match(
            r"\s*,?\s*(?:at\s+)?\(?(\d{1,2}):(\d{2})\s*(EET|EEST|UTC)\b",
            text[match.end() :],
            re.I,
        )
        if clock:
            hour, minute, zone = clock.groups()
            offset = {"EET": 2, "EEST": 3, "UTC": 0}[zone.upper()]
            try:
                closing = closing.replace(
                    hour=int(hour),
                    minute=int(minute),
                    tzinfo=timezone(timedelta(hours=offset)),
                )
            except ValueError:
                raise AdapterError(
                    "Invalid application closing time"
                ) from None
            dates.add(
                closing.astimezone(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z")
            )
        else:
            dates.add(closing.date().isoformat())
    return dates


def programme_summary(main, title):
    """Use a short factual excerpt, excluding navigation and testimonials."""
    blocks = []
    for node in main.walk():
        if node.tag in {"p", "li", "tr", "h2", "h3"}:
            text = node.text()
            opening = re.search(
                r"application window will (?:officially )?open in "
                r"(?:early |late )?(20\d{2})", text, re.I,
            )
            if opening and int(opening[1]) < datetime.now(timezone.utc).year:
                continue
            if (
                len(text) >= 30
                and text != title
                and not text.startswith(("“", "„", '"'))
                and not re.search(
                    r"email protected|cookies|copyright", text, re.I
                )
                and re.search(
                    r"application|eligible|stipend|scholarship|fellowship|"
                    r"candidates|program|research|прием|кандидат|"
                    r"стипенд|програма",
                    text,
                    re.I,
                )
            ):
                blocks.append(text)
    blocks = list(dict.fromkeys(blocks))
    blocks.sort(
        key=lambda text: not bool(
            re.search(
                r"application (?:window|deadline)|"
                r"applications?\b.{0,60}\b(?:from|by).{0,15}\d|"
                r"\beligib|\b(?:stipend|scholarship|fellowship)s?\b.{0,50}\d|"
                r"прием\s+20\d{2}|стипендия.{0,50}\d",
                text,
                re.I,
            )
        )
    )
    text = " ".join(blocks) or main.text().removeprefix(title).strip()
    upcoming = re.search(
        r"прием\s+20\d{2}[/–-](?:20)?\d{2}\s*[–-]?\s*очаквайте скоро[!]?",
        main.text(),
        re.I,
    )
    if upcoming and upcoming[0] not in text:
        text = upcoming[0] + " " + text
    text = text.replace("<", "").replace(">", "")
    text = re.sub(r"\s+([.,!?])", r"\1", text)
    text = re.sub(r"(?<=[a-z])\.(?=[A-Z])", ". ", text)
    sentences = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if not sentence.endswith((".", "!", "?")) or sentence.endswith("..."):
            continue
        if "https://" in sentence or "http://" in sentence:
            continue
        excerpt = " ".join(sentences + [sentence])
        if len(excerpt.encode("utf-16-le")) // 2 > 600:
            break
        sentences.append(sentence)
    return " ".join(sentences) or title


def past_summer_cohort(text):
    """Use attendance dates, never an old application opening alone."""
    attendance = re.search(
        r"\b(?:students|participants|fellows)\s+will "
        r"(?:work|attend|participate|train)\b[^.!?]*?"
        r"\bsummer\s+(?:of\s+)?(20\d{2})\b", text, re.I,
    )
    if not attendance:
        return False
    year = datetime.now(timezone.utc).year
    return int(attendance[1]) < year and not any(
        int(value) >= year for value in re.findall(r"\b20\d{2}\b", text)
    ) and not re.search(
        r"\b(?:rolling admissions?|next cohort|new intake|"
        r"applications? for (?:the )?new cohort (?:are )?(?:now )?open|"
        r"applications? (?:will )?reopen|every summer|each summer)\b",
        text, re.I,
    )


def record_identity(url, title, text):
    """Retain published programme and edition identities."""
    suffixes = {
        "/faculty/": "faculty|tenure-track-and-tenured",
        "/post-doc-at-insait/": "postdoc|rolling",
        "/phd/": "PhD|rolling",
        "/mit/": "MIT-CSAIL|yearless-programme",
        "/deepmind-phd-scholarships/": "DeepMind|ML-AI-PhD",
    }
    path = urllib.parse.urlsplit(url).path
    if url.startswith("https://insait.ai/") and path in suffixes:
        return url + "|" + suffixes[path]
    if path == "/surf/":
        year = re.search(r"\b20\d{2}\b", title)
        return url + "|SURF|" + (year[0] if year else "undated")
    if path == "/summer-ai-research-program-for-students/":
        year = re.search(r"\bsummer\s+(?:of\s+)?(20\d{2})\b", text, re.I)
        return (
            url
            + "|STARS|"
            + (year[1] + "-historical-overview" if year else "undated")
        )
    if url == EXPLORER:
        year = re.search(r"прием\s+(20\d{2})[/–-](?:20)?(\d{2})", text, re.I)
        return (
            url
            + "|EXPLORER|"
            + (
                year[1] + "-" + year[2] + "-upcoming-overview"
                if year
                else "undated"
            )
        )
    if "explorer" in title.lower():
        year = re.search(r"\b20\d{2}\b", title)
        if year:
            return url + "|EXPLORER|" + year[0] + "-call"
    return url


def parse_inventory(programmes):
    records = []
    for url, (title, main, published) in programmes.items():
        text = main.text()
        if re.search(
            r"no (?:open|available) positions|нямаме отворени позиции",
            text, re.I,
        ):
            print("No vacancies", url)
            continue
        closings = application_deadlines(main)
        if not closings and past_summer_cohort(text):
            print("Past summer cohort", url)
            continue
        deadline = next(iter(closings)) if len(closings) == 1 else None
        lower = (
            title + " " + urllib.parse.unquote(urllib.parse.urlsplit(url).path)
        ).lower()
        if re.search(r"postdoc|post-doc|faculty|position|позици", lower):
            category = "jobs"
        elif re.search(r"scholarship|phd|doctoral|explorer|стипенд", lower):
            category = "scholarships"
        elif re.search(r"summer|internship|surf", lower):
            category = "internships"
        elif re.search(r"fellowship|research program", lower):
            category = "fellowships"
        else:
            category = "other"
        hosts = []
        if re.search(r"\bSofia\b|\bBulgaria\b|София|България", text):
            hosts = ["BG"]
        if urllib.parse.urlsplit(url).path == "/mit/" and "MIT CSAIL" in text:
            hosts = ["US"]
        upcoming = not closings and bool(re.search(
            r"(?:прием|кандидатстване)\s+20\d{2}[/–-](?:20)?\d{2}"
            r"\s*[–-]?\s*очаквайте скоро|"
            r"(?:applications?|admissions?|intake)\s+(?:for\s+)?"
            r"20\d{2}\s*(?:[–:-]\s*)?(?:will open|opening|coming) soon",
            text, re.I,
        ))
        record = make_record(
            title,
            url,
            [category],
            kind="programme-overview" if upcoming else "opportunity",
            published_at=published,
            host_countries=hosts,
            method="publisher-api",
            evidence=[ATTRIBUTION, "Current programme content: " + url],
        )
        identity = record_identity(url, title, text)
        record["id"] = hashlib.sha256(
            (SOURCE_ID + "|" + identity).encode()
        ).hexdigest()[:24]
        record["language"] = "bg" if re.search(r"[А-Яа-я]", title) else LANGUAGE
        record["summary"] = programme_summary(main, title)
        if len(closings) > 1:
            record["classification"]["evidence"].append(
                "Multiple published application closings: "
                + ", ".join(sorted(closings))
            )
        record["deadline"] = deadline
        if not deadline and re.search(r"research program", lower):
            record["kind"] = "programme-overview"
        if deadline:
            now = datetime.now(timezone.utc)
            if len(deadline) == 10:
                today = now.astimezone(timezone(timedelta(hours=-12)))
                today = today.date().isoformat()
                record["status"] = (
                    "expired"
                    if today > deadline
                    else "open" if today < deadline else "unknown"
                )
            else:
                closing = datetime.fromisoformat(
                    deadline.replace("Z", "+00:00")
                )
                record["status"] = "expired" if now > closing else "open"
        elif not upcoming and re.search(
            r"rolling admission|application\s+apply here|"
            r"automatically considered for the scholarship", text, re.I
        ):
            record["status"] = "open"
        if re.search(
            r"applications? (?:are |is )?(?:now )?closed|"
            r"application (?:window|period) (?:has )?closed",
            text,
            re.I,
        ):
            record["status"] = "expired"
        records.append(record)
    return records


def rendered(row):
    document = row["content"]["rendered"]
    root = PublisherHTML(document).root
    root.document = document
    return root


def title_of(row):
    return PublisherHTML(row["title"]["rendered"]).root.text()


def explorer_updates(programmes):
    """Match reminders to a dated call only inside its advertised window."""
    calls = {}
    updates = []
    for url, (title, main, published) in programmes.items():
        if "explorer" not in (title + " " + main.text()).lower():
            continue
        dates = application_deadlines(main)
        if len(dates) == 1:
            closing = next(iter(dates))
            # The dated launch supplies the window, not the reminder timestamp.
            start = re.search(
                r"applications? for EXPLORER are open from "
                r"([A-Za-z]+ \d{1,2}, 20\d{2})",
                main.text(), re.I,
            )
            if start:
                opened = datetime.strptime(start[1], "%B %d, %Y").date()
                calls.setdefault(closing, []).append((url, opened.isoformat()))
        elif published:
            for year, month, day in bulgarian_closings(main.text()):
                if not year:
                    updates.append((url, published, month, day))
    for url, published, month, day in updates:
        matches = [
            anchor for closing, entries in calls.items()
            if closing[5:10] == f"{month:02d}-{day:02d}"
            for anchor, start in entries
            if start <= published[:10] <= closing[:10]
        ]
        if len(matches) == 1:
            print("EXPLORER reminder", url, "matches", matches[0])
            del programmes[url]


def same_call(title, text, closings, programme):
    """A link alone does not establish that an invitation is redundant."""
    page_title, main, _ = programme
    page_text = main.text()
    page_dates = application_deadlines(main)
    if bulgarian_closings(text):
        return False
    year = re.search(r"\b20\d{2}\b", title)
    if year and year[0] not in re.findall(r"\b20\d{2}\b", page_title):
        return False
    if closings:
        return closings == page_dates
    if year:
        return bool(
            re.search(r"\bSURF\b", title, re.I)
            and re.search(r"summer undergraduate research fellowship",
                          page_title, re.I)
        )
    if page_dates:
        return False
    return bool(
        re.search(r"rolling admission", page_text, re.I)
        and re.search(
            r"applications? for (?:the )?(?:new )?PhD position\b", text, re.I
        )
        and re.search(r"\bPhD\b", page_title, re.I)
    )


def linked_pages(base, main, failures, *, normalize=False):
    """Resolve programme links and report malformed targets after selection."""
    links = set()
    for node in nodes(main, "a"):
        href = (node.attrs.get("href") or "").strip()
        if not href or href.startswith("#"):
            continue
        try:
            target = urllib.parse.urljoin(base, href)
        except ValueError:
            failures.append(f"Invalid programme link at {base}")
            continue
        links.add(target.rstrip("/") + "/" if normalize else target)
    return links


def add_programme(programmes, url, title, main, published, failures):
    try:
        url = public_url(url)
    except AdapterError as error:
        failures.append(str(error))
        return
    if url in programmes:
        old_title, old_main, old_date = programmes[url]
        if (title, main.document, published) != (
            old_title, old_main.document, old_date
        ):
            failures.append("Conflicting programme URL at " + url)
        return
    programmes[url] = (title, main, published)


def select_programmes(pages, posts):
    """Use programme pages as the authority for linked news and editions."""
    programmes = {}
    failures = []
    page_urls = {row["link"] for row in pages}
    if EXPLORER not in page_urls:
        failures.append("Missing EXPLORER homepage at " + EXPLORER)
    links = set()
    if SOURCE_URL not in page_urls:
        failures.append("Missing Join INSAIT at " + SOURCE_URL)
    else:
        hub = rendered(next(row for row in pages if row["link"] == SOURCE_URL))
        links = linked_pages(SOURCE_URL, hub, failures)
        if not links and not re.search(
            r"no (?:open|available) positions", hub.text(), re.I
        ):
            failures.append("Missing Join INSAIT programme links")
    for row in pages:
        url = row["link"]
        title = title_of(row)
        if url not in links and not opportunity_route(url) and not re.search(
            r"\b(?:internship|scholarship|fellowship|open positions|"
            r"vacancies|recruitment|applications)\b", title, re.I
        ):
            continue
        main = rendered(row)
        if not title or not main.text() or row["content"].get("protected"):
            failures.append("Missing programme fields at " + url)
            continue
        published = None
        if url == EXPLORER and row.get("date_gmt"):
            published = row["date_gmt"] + "Z"
        add_programme(programmes, url, title, main, published, failures)
    if links - programmes.keys():
        failures.append("Unresolved programme navigation")
    cohorts = {
        year for row in pages
        for year in re.findall(
            r"Summer Undergraduate Research Fellows (20\d{2})", title_of(row)
        )
    }
    for row in posts:
        title = title_of(row)
        url = row["link"]
        main = rendered(row)
        text = main.text()
        if not opportunity_route(url) and not re.search(
            r"applications|apply now|call for|прием|кандидатств|EXPLORER",
            title, re.I
        ) and not re.search(
            r"applications?\b[^.!?]{0,40}\bopen|кандидатстването|"
            r"срок за кандидатстване|кандидатствайте|крайният срок",
            text, re.I
        ):
            continue
        if not text or not title or row["content"].get("protected"):
            failures.append("Missing announcement at " + url)
            continue
        try:
            closings = application_deadlines(main)
        except (AdapterError, ValueError):
            failures.append("Invalid announcement closing at " + url)
            continue
        if not closings and not bulgarian_closings(text) and not re.search(
            r"call for applications|apply now|accepting applications|"
            r"applications\b[^.!?]{0,40}\bopen|"
            r"кандидатстването\b[^.!?]{0,40}(?:започ|отвор)|"
            r"прием\b[^.!?]{0,40}(?:открит|започ)|кандидатствайте",
            text, re.I,
        ):
            continue
        targets = linked_pages(url, main, failures, normalize=True)
        if "surf" in title.lower():
            edition = re.search(r"\b20\d{2}\b", title)
            if edition and edition[0] in cohorts:
                print("Selected SURF cohort", edition[0])
                continue
        for target in programmes:
            if target.removeprefix("https://").rstrip("/") in text:
                targets.add(target)
        if any(
            same_call(title, text, closings, programmes[target])
            for target in targets & programmes.keys()
        ):
            print("Programme announcement", url)
            continue
        published = row["date_gmt"] + "Z" if row.get("date_gmt") else None
        add_programme(programmes, url, title, main, published, failures)
    if failures:
        raise AdapterError(failures[0])
    explorer_updates(programmes)
    return programmes


def get_data(publisher):
    pages, posts = [], []
    failures = publisher.access_failures.copy()
    for client in publisher.clients.values():
        if client.rules is None:
            continue
        origin = client.website
        pages.extend(archive(publisher, origin, "pages", failures))
        posts.extend(archive(publisher, origin, "posts", failures))
    if failures:
        publisher.path = ""
        raise AdapterError(f"Incomplete inventory: {failures[0]}")
    return parse_inventory(select_programmes(pages, posts))
