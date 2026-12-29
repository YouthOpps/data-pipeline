"""Collect the Hungarian-American Fulbright Commission's award catalogues."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
from time import monotonic, time
from urllib.error import HTTPError
import urllib.parse
from urllib.parse import urlsplit
from urllib.request import Request
import zlib
from zoneinfo import ZoneInfo

from common import timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked

SOURCE_URL = "https://fulbright.hu/"
_SHORT_URL = SOURCE_URL + "special-short-term-grants/"
US = SOURCE_URL + "fulbright-awards/for-us-citizens/"


class Access(Client):
    """Retry only clean transient responses or failed connections."""

    def __init__(self, *sources):
        super().__init__(SOURCE_URL)
        budget = self.limiter
        budget.physical_gap = 12.2
        budget.inventory_gap = 30
        budget.inventory_at = 0
        timing.apply(budget, *sources)
        self.job_end = monotonic() + 6 * 3600 - 300
        self.pages = {}
        self.stage = "HTTP access"
        self.path = "/robots.txt"

    def _observe(self, status, headers):
        budget = self.limiter
        interval, until = budget.quota_interval, budget.quota_until
        budget.observe(status, headers)
        if budget.quota_interval:
            budget.quota_interval = max(interval or 0, budget.quota_interval)
            resets = [until, budget.quota_until]
            for prefix in ("RateLimit-", "X-RateLimit-"):
                value = _integer(headers.get(prefix + "Reset"))
                if value:
                    resets.append(value if value >= 1_000_000_000
                                  else time() + value)
            policy = headers.get("RateLimit-Policy") or headers.get(
                "RateLimit-Limit", "")
            for seconds in re.findall(r";\s*w\s*=\s*(\d{1,9})", policy):
                resets.append(time() + int(seconds))
            budget.quota_until = max(resets)
        if status == 429:
            factor = 2 ** min(budget.strikes, 3)
            budget.physical_gap = max(budget.physical_gap, 12.2 * factor)
            budget.inventory_gap = max(budget.inventory_gap,
                                       min(180, 30 * factor))
            if _retry_delay(headers.get("Retry-After")) is None:
                delay = 1800 * 2 ** min(budget.strikes - 1, 28)
                retry = min(253402300798, time() + delay)
                budget.retry_at = max(budget.retry_at, retry)

    def _request(self, url, inventory):
        budget = self.limiter
        self.path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            budget.collect_until = self.job_end
            if inventory:
                budget.retry_at = max(budget.retry_at, budget.inventory_at)
            budget.wait(inventory)
            refusal = None
            phase = "connection"
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    if attempt:
                        reason = getattr(error, "reason", error)
                        raise RuntimeError(type(reason).__name__) from error
                    continue
                status, headers = response.status, response.headers
                if status in (401, 403, 451):
                    refusal = f"HTTP {status}"
                elif headers.get("cf-mitigated", "").lower() == "challenge":
                    refusal = f"HTTP {status} publisher challenge"
                phase = "response headers"
                with response:
                    self._observe(status, headers)
                    if refusal:
                        raise Blocked(refusal)
                    phase = "response body"
                    data = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        data = gzip.decompress(data)
                    if re.search(
                            rb"verify (that )?you are human|"
                            rb"checking your browser|"
                            rb"<(?:title|h1)\b[^>]*>\s*(access denied|"
                            rb"just a moment|request blocked)", data, re.I
                    ) or (status in (429, 503) and re.search(
                            rb"\bcaptcha\b|human verification|"
                            rb"browser verification|confirm you are human",
                            data, re.I)):
                        refusal = f"HTTP {status} publisher challenge"
                        raise Blocked(refusal)
                    phase = "response close"
                print(status, self.path, flush=True)
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, data
            except Exception as error:
                if refusal and not isinstance(error, Blocked):
                    raise Blocked(refusal) from error
                if isinstance(error, (OSError, HTTPException, EOFError,
                                      zlib.error)):
                    raise RuntimeError(
                        f"{phase}: {type(error).__name__}") from error
                raise
            finally:
                budget.complete(inventory)
                now = time()
                if inventory:
                    budget.inventory_at = now + budget.inventory_gap
                budget.retry_at = max(
                    budget.retry_at, now + budget.physical_gap,
                    now + budget.robots_delay,
                    now + (budget.quota_interval or 0),
                    budget.inventory_at if inventory
                    else 0)
                print("Completed", now, "next", budget.retry_at)

    def page(self, url):
        if url not in self.pages:
            self.pages[url] = self.get(url, inventory=True)
        return self.pages[url][0]


def get_data(client, previous=()):
    response = client.check_access()
    client.stage = "robots"
    client.check_robots(response)
    client.stage = "collection"
    return extract(client, {row["id"]: row for row in previous})


SOURCE_ID = "hu-fulbright-hungary"


WEBSITE_URL = SOURCE_URL


LANGUAGE = "hu"


PUBLISHER_COUNTRY = "HU"


PUBLISHER_TYPE = "foundation"


ATTRIBUTION = "Hungarian-American Fulbright Commission"


_MONTHS = dict(
    zip(
        (
            "január",
            "február",
            "március",
            "április",
            "május",
            "június",
            "július",
            "augusztus",
            "szeptember",
            "október",
            "november",
            "december",
        ),
        range(1, 13),
    )
)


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
        raise AdapterError("Expected one " + description)
    return values[0]


def deadline_details(text):
    """Keep calendar precision unless the publisher supplies a UTC offset."""
    match = re.search(
        r"(?:határidő[^:]*:)\s*(\d{4})\.\s*([a-záéíóöőúüű]+)\s+(\d{1,2})\.?",
        text,
        re.I,
    )
    if not match or match[2].lower() not in _MONTHS:
        raise AdapterError("Unsupported published deadline")
    value = datetime(int(match[1]), _MONTHS[match[2].lower()], int(match[3]))
    clock = re.match(
        r"\s+(?P<clock>(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?)"
        r"(?:\s*(?P<zone>Z|UTC|GMT|[+-](?:[01]\d|2[0-3]):[0-5]\d))?"
        r"(?=\s|$|[.,;])",
        text[match.end() :],
    )
    if not clock:
        return value.date().isoformat(), None
    if not clock["zone"]:
        return (
            value.date().isoformat(),
            "Published deadline time: "
            + clock["clock"]
            + "; time zone not stated.",
        )
    zone = clock["zone"]
    offset = (
        0
        if zone in {"Z", "UTC", "GMT"}
        else (
            (1 if zone[0] == "+" else -1)
            * (int(zone[1:3]) * 60 + int(zone[4:6]))
        )
    )
    parts = [int(part) for part in clock["clock"].split(":")]
    value = value.replace(
        hour=parts[0],
        minute=parts[1],
        second=parts[2] if len(parts) == 3 else 0,
        tzinfo=timezone(timedelta(minutes=offset)),
    )
    precision = "seconds" if len(parts) == 3 else "minutes"
    return (
        value.astimezone(timezone.utc)
        .isoformat(timespec=precision)
        .replace("+00:00", "Z"),
        None,
    )


def deadline(text):
    return deadline_details(text)[0]


def deadline_status(value, now=None):
    """Use the Hungarian closing day, or a publisher's exact aware instant."""
    now = now or datetime.now(timezone.utc)
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        closing = datetime.fromisoformat(value).date()
        today = now.astimezone(ZoneInfo("Europe/Budapest")).date()
        return (
            "expired"
            if closing < today
            else ("unknown" if closing == today else "open")
        )
    closing = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if closing.utcoffset() is None:
        raise AdapterError("Deadline has no verified UTC offset")
    return "expired" if closing < now else "open"


def deadline_summary(summary, note):
    if not note:
        return summary
    return summary[: 600 - len(note) - 1].rstrip() + " " + note


@contextmanager
def collect_page(client, failures, url):
    """Record local gaps while letting access refusals stop collection."""
    client.path = urlsplit(url).path
    try:
        yield
    except Blocked:
        raise
    except (ValueError, KeyError, RuntimeError, OSError, HTTPException,
            TypeError, IndexError) as error:
        cause = type(error).__name__
        if isinstance(error, (AdapterError, RuntimeError)):
            cause = str(error)
        failures.append(f"{client.path} {cause}")
        print(failures[-1])


def deferred(client, failures):
    return failures and client.limiter.retry_at > time() + 1800


def dated_calls(root, client, prior, failures):
    cards = [
        node
        for node in nodes(root, "div", "box")
        if nodes(node, "p", "deadline") and nodes(node, "h3")
    ]
    if not cards:
        raise AdapterError("Missing award cards")
    records = []
    seen = set()
    for card in cards:
        with collect_page(client, failures, SOURCE_URL):
            title = one(nodes(card, "h3"), "award title").text()
            summary = one(nodes(card, "p", "text"), "award description").text()
            date = deadline(
                one(nodes(card, "p", "deadline"), "award deadline").text()
            )
            url = urllib.parse.urljoin(
                SOURCE_URL,
                one(nodes(card, "a", "btn"), "award link").attrs.get("href", ""),
            )
            if url in seen:
                continue
            seen.add(url)
            if not url.startswith(SOURCE_URL) or not re.search(
                r"20\d{2}[-–]20\d{2}", summary
            ):
                raise AdapterError(
                    "Award lacks official URL or dated cycle"
                )
            cycle = re.search(r"20\d{2}[-–]20\d{2}", summary)[0]
            key = hashlib.sha256(
                f"{SOURCE_ID}|{url}|{cycle}".encode()
            ).hexdigest()[:24]
            if deadline_status(date) == "expired":
                print("Expired", title, date)
                if key in prior:
                    # The expired card can omit the detail page's exact time.
                    previous = prior[key].get("deadline")
                    if previous and len(date) == 10 and len(previous) > 10:
                        instant = datetime.fromisoformat(
                            previous.replace("Z", "+00:00")
                        )
                        if instant.utcoffset() is not None:
                            local = instant.astimezone(ZoneInfo("Europe/Budapest"))
                            if local.date().isoformat() == date:
                                date = previous
                    records.append(dict(prior[key], deadline=date, status="expired"))
                continue
            root = PublisherHTML(client.page(url)).root
            detail = one(nodes(root, "div", "entry-content"), "award detail")
            date, clock_note = deadline_details(detail.text())
            if deadline_status(date) == "expired":
                if key in prior:
                    records.append(dict(prior[key], deadline=date, status="expired"))
                continue
            record = make_record(
                title,
                url,
                ["scholarships"],
                host_countries=["US"],
                method="publisher-call-html",
                evidence=[SOURCE_URL, url],
            )
            record["id"] = key
            record.update(
                summary=deadline_summary(summary[:600], clock_note),
                deadline=date,
                status=deadline_status(date),
                eligible_countries=(
                    ["HU"]
                    if re.search(r"magyar állampolgárság", detail.text(), re.I)
                    else []
                ),
            )
            records.append(record)
            records.extend(joint_calls(detail, record, cycle, client, failures))
        if deferred(client, failures):
            break
    return records


def joint_calls(detail, parent, cycle, client, failures):
    """Collect separately described university awards in the current call."""
    records = []
    for link in nodes(detail, "a"):
        with collect_page(client, failures, parent["url"]):
            url = urllib.parse.urljoin(parent["url"], link.attrs.get("href", ""))
            if not url.startswith(
                SOURCE_URL + "fulbright-vendegoktatoi-osztondij-"
            ):
                continue
            root = PublisherHTML(client.page(url)).root
            content = one(
                nodes(root, "div", "entry-content"), "joint award content"
            )
            title = one(
                nodes(root, "h1", "entry-title"), "joint award title"
            ).text()
            routes = [n.attrs.get("href", "") for n in nodes(content, "a")]
            if not any(
                "oktato-kutatoi-palyazati-anyag" in route for route in routes
            ):
                raise AdapterError("Joint award application route changed")
            cycles = re.findall(r"20\d{2}[-–]20\d{2}", content.text())
            if not cycles or cycle not in cycles:
                continue
            paragraphs = [n.text() for n in nodes(content, "p") if n.text()]
            if not paragraphs:
                raise AdapterError("Joint award description missing")
            record = make_record(
                title,
                url,
                ["scholarships"],
                host_countries=["US"],
                method="publisher-call-html",
                evidence=[parent["url"], url],
            )
            record["id"] = hashlib.sha256(
                f"{SOURCE_ID}|{url}|{cycle}".encode()
            ).hexdigest()[:24]
            record.update(
                summary=deadline_summary(
                    paragraphs[0][:600], deadline_details(detail.text())[1]
                ),
                deadline=parent["deadline"],
                status=parent["status"],
                eligible_countries=parent["eligible_countries"],
            )
            records.append(record)
        if deferred(client, failures):
            break
    return records


def us_student_call(content):
    """Preserve a concrete dated U.S. call without guessing its deadline day."""

    text = content.text()
    windows = list(
        re.finditer(
            r"The\s+AY\s+(20\d{2}-20\d{2})\s+Fulbright\s+U\.S\.\s+"
            r"Student\s+Program\s+application\s+(?:is|will\s+be)\s+open\s+"
            r"between\s+early\s+April,\s*(20\d{2})\s*[–-]\s*"
            r"mid-October,\s*(20\d{2})(?!\d)",
            text,
        )
    )
    if len(windows) != 1:
        raise AdapterError(
            "U.S. student call application window changed or ambiguous",
        )
    match = windows[0]
    cycle_start, cycle_end = map(int, match[1].split("-"))
    if cycle_end != cycle_start + 1 or int(match[3]) < int(match[2]):
        raise AdapterError("Invalid U.S. student call dates")
    now = datetime.now(ZoneInfo("Europe/Budapest"))
    start, end = (int(match[2]), 4), (int(match[3]), 10)
    current = (now.year, now.month)
    if current < start or current > end:
        print("Outside student window", match[0])
        return []
    links = [
        n
        for n in nodes(content, "a")
        if n.text()
        == "Fulbright U.S. Student Program Catalog of Awards for Hungary"
    ]
    url = one(links, "U.S. student award link").attrs.get("href", "")
    record = make_record(
        "Fulbright U.S. Student Program for Hungary (" + match[1] + ")",
        url,
        ["scholarships"],
        host_countries=["HU"],
        method="publisher-call-html",
        evidence=[SOURCE_URL + "fulbright-awards/for-us-citizens/"],
        language="en",
    )
    record["id"] = hashlib.sha256(
        f"{SOURCE_ID}|{url}|{match[1]}".encode()
    ).hexdigest()[:24]
    record.update(
        summary=match[0]
        + ". Awards to United States citizens are for postgraduate study "
        "in Hungary.",
        eligible_countries=["US"],
        status="unknown" if current in (start, end) else "open",
    )
    return [record]


def sections(root):
    """Split at programme headings even when the editor nests paragraphs."""
    block = []
    for node in root.walk():
        if node.tag not in ("p", "h2", "h3", "ul") or not node.text():
            continue
        if node.tag == "p" and nodes(node, "p")[1:]:
            continue
        title = node.text()
        strong = nodes(node, "strong")
        heading = node.tag in ("h2", "h3") or (
            strong and strong[0].text() == title
            and (title.isupper() or nodes(node, "a"))
        )
        if heading:
            if block:
                yield block
            block = []
        if block or heading:
            block.append(node)
        elif re.search(r"határidő|application deadline|rolling basis",
                       title, re.I):
            raise AdapterError("Application details before first heading")
    if block:
        yield block


def short_summary(text):
    """Remove a trailing list introduction when the list is outside the text."""
    text = re.sub(r"\s+([.,;:!?])", r"\1", text.strip())
    return re.sub(
        r"(?<=[.!?])\s+(?:Fogadóintézmény(?:ek)?|"
        r"Az alábbi témakörökben várjuk a pályázatokat):$",
        "", text, flags=re.I)


def short_summary_language(summary):
    """Short-term programme names are English, with bilingual descriptions."""
    if re.search(r"[áéíóöőúüű]", summary, re.I):
        return "hu"
    if re.search(r"\b(?:the|and|for|of|to)\b", summary, re.I):
        return "en"
    return "und"


def rolling_calls(root, prior):
    records = []
    blocks = list(sections(root))
    if not blocks:
        raise AdapterError("Missing short-term awards")
    # An unrecognized heading must not hide another application deadline.
    for block in blocks:
        first = block[0]
        title = first.text()
        text = " ".join(n.text() for n in block)
        if len(re.findall(r"határidő[^:]*:\s*\d|application deadline\s*:",
                          text, re.I)) > 1:
            raise AdapterError("Multiple deadlines in one grant section")
        if re.search(r"\bmegszűnt\b", text, re.I):
            print("Discontinued", title)
            continue
        rolling = bool(re.search(
            r"határidő\s*:\s*folyamatosan\b|"
            r"applications?\s+(?:are\s+)?accepted\s+on\s+a\s+rolling basis",
            text, re.I))
        dated = re.search(
            r"határidő[^:]*:\s*\d|application deadline\s*:", text, re.I)
        if dated:
            rolling = False
        date = None
        clock_note = None
        status = "open"
        if not rolling:
            # Historical calls remain on this page; never silently treat a new
            # unrecognized future deadline as a historical entry.
            try:
                date, clock_note = deadline_details(text)
            except AdapterError:
                match = re.search(
                    r"Application deadline: ([A-Za-z]+ \d{1,2}, \d{4})", text
                )
                if not match:
                    raise
                date = (
                    datetime.strptime(match[1], "%B %d, %Y").date().isoformat()
                )
            status = deadline_status(date)
            if status == "expired":
                print("Expired", title, date)
        links = nodes(first, "a")
        if not links:
            links = [
                link
                for node in block
                for link in nodes(node, "a")
                if link.attrs.get("href", "").startswith("https://")
            ]
        url = (
            links[0].attrs["href"]
            if links
            else (
                _SHORT_URL
                + "#"
                + re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            )
        )
        if status == "expired":
            key = hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24]
            if key in prior:
                records.append(dict(prior[key], deadline=date, status=status))
            continue
        summary = short_summary(block[1].text())
        if not url.startswith("https://") or not summary:
            raise AdapterError("Missing award link or description")
        print(title, date or "rolling")
        institutional = "magyar intézmények" in summary
        record = make_record(
            title,
            url,
            ["grants"],
            kind="institutional-grant" if institutional else "opportunity",
            host_countries=["HU"] if institutional else ["US"],
            method="publisher-call-html",
            evidence=[_SHORT_URL],
            language="en",
            summary_language=short_summary_language(summary),
        )
        record.update(
            summary=deadline_summary(summary[:600], clock_note),
            status=status,
            deadline=date,
            tags=["rolling-applications"] if rolling else [],
        )
        records.append(record)
    return records


class AdapterError(ValueError):
    pass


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
    language=LANGUAGE,
    summary_language=None,
):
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
        "language": language,
        "summary_language": summary_language or language,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }


def catalogue(client, url):
    """Use the advertised page resource and retain the canonical URL."""
    html = PublisherHTML(client.page(url)).root
    if any("next" in n.attrs.get("rel", "").split()
           for n in nodes(html, "link") + nodes(html, "a")):
        raise AdapterError("Unexpected paginated catalogue")
    if url == SOURCE_URL:
        return html
    links = [n.attrs["href"] for n in nodes(html, "link")
             if n.attrs.get("type") == "application/json"]
    if not links:
        return one(nodes(html, "div", "entry-content"), "award catalogue")
    resource = json.loads(client.page(one(links, "page API")))
    if resource["link"] != url:
        raise AdapterError("Unexpected catalogue identity")
    return PublisherHTML(resource["content"]["rendered"]).root


def us_calls(root):
    records = us_student_call(root)
    windows = re.findall(
        r"Academic Year (20\d{2}/20\d{2}) (?:will be|is) open between "
        r"mid-February, (20\d{2}) [–-] mid-September, (20\d{2})",
        root.text(), re.I)
    cycle, start, end = one(windows, "U.S. Scholar application window")
    now = datetime.now(ZoneInfo("Europe/Budapest"))
    if (now.year, now.month) < (int(start), 2) or (
            now.year, now.month) > (int(end), 9):
        print("Outside scholar window", cycle, start, end)
        return records
    links = [n for n in nodes(root, "a")
             if "U.S. Scholar Program Catalog" in n.text()]
    url = one(links, "Scholar catalogue").attrs["href"]
    record = make_record(
        f"Fulbright U.S. Scholar Program for Hungary ({cycle})",
        url, ["scholarships"], host_countries=["HU"],
        method="publisher-call-html", evidence=[US], language="en")
    record["id"] = hashlib.sha256(
        f"{SOURCE_ID}|{url}|{cycle}".encode()).hexdigest()[:24]
    record.update(
        summary=f"Application window from mid-February {start} through "
                f"mid-September {end} for U.S. faculty and professionals.",
        eligible_countries=["US"],
        status="unknown" if now.month in (2, 9) else "open")
    return records + [record]


def extract(client, prior):
    records = {}
    failures = []
    for url in (SOURCE_URL, _SHORT_URL, US):
        with collect_page(client, failures, url):
            root = catalogue(client, url)
            if url == SOURCE_URL:
                calls = dated_calls(root, client, prior, failures)
            elif url == _SHORT_URL:
                calls = rolling_calls(root, prior)
            else:
                calls = us_calls(root)
            for record in calls:
                key = record["id"]
                if key in records and records[key] != record:
                    # A renewal supersedes a historical listing in either order.
                    was_expired = records[key]["status"] == "expired"
                    is_expired = record["status"] == "expired"
                    if was_expired == is_expired:
                        raise AdapterError("Conflicting award identity")
                    if is_expired:
                        continue
                records[key] = record
            print(url, len(calls), "collected")
        if deferred(client, failures):
            break
    if failures:
        raise AdapterError("Incomplete catalogue " + ", ".join(failures))
    return list(records.values())
