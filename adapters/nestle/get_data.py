"""Collect the public Nestlé university jobs category."""

from datetime import datetime, timezone
import gzip
from http.client import HTTPException
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError
import urllib.parse
from urllib.request import Request
import zlib

from common import timing
from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked


SOURCE_ID = "nestle"
SOURCE_URL = (
    "https://jobdetails.nestle.com/go/InternshipsUniversity-Jobs/3034301/")
WEBSITE_URL = "https://www.nestle.com/jobs/students-graduates"
HOST = "jobdetails.nestle.com"
ATTRIBUTION = "Nestle official Internships/University Jobs catalogue"


class AdapterError(ValueError):
    pass


class Publisher(Client):
    """Keep the shared client checks and inspect bodies before retrying."""

    def __init__(self, *sources):
        super().__init__(SOURCE_URL)
        limiter = self.limiter
        limiter.collect_until = time.monotonic() + 6 * 3600 - 300
        limiter.physical_gap = 12.2
        limiter.inventory_gap = 30
        limiter.inventory_at = 0
        timing.apply(limiter, *sources)
        limiter.robots_delay = limiter.physical_gap

    def check_robots(self, response):
        super().check_robots(response)
        self.limiter.robots_delay = max(
            self.limiter.robots_delay, self.limiter.physical_gap)
        self.limiter.physical_gap = self.limiter.robots_delay

    def _request(self, url, inventory):
        limiter = self.limiter
        publisher_url(url, robots=self.rules is None)
        request = Request(url, headers={"User-Agent": USER_AGENT})
        path = urllib.parse.urlsplit(url).path
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap)
            limiter.wait(inventory)
            refusal = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} connection {type(reason).__name__}"
                        ) from error
                    continue
                status, headers = response.status, response.headers
                if status in (401, 403, 451):
                    refusal = f"HTTP {status} at {path}"
                elif headers.get("cf-mitigated", "").lower() == "challenge":
                    refusal = f"Publisher challenge at {path}"
                with response:
                    observe_timing(limiter, status, headers)
                    if status == 429:
                        limiter.physical_gap = max(
                            limiter.physical_gap,
                            min(60, limiter.physical_gap * 2))
                        limiter.inventory_gap = max(
                            limiter.inventory_gap,
                            min(120, limiter.inventory_gap * 2))
                        limiter.robots_delay = max(
                            limiter.robots_delay, limiter.physical_gap)
                    if refusal:
                        raise Blocked(refusal)
                    try:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b"):
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if not attempt and status == 200:
                            print(f"{path} response {type(error).__name__}, "
                                  "paced retry")
                            continue
                        raise RuntimeError(
                            f"{path} response {type(error).__name__}"
                        ) from error
                    if re.search(
                        rb"verify (?:that )?you are human|"
                        rb"checking your browser|"
                        rb"human verification|browser verification|"
                        rb"<(?:title|h1)[^>]*>\s*(?:access denied|request "
                        rb"blocked|just a moment|sign in|log in)", body, re.I
                    ) or (status in (429, 503) and re.search(
                        rb"captcha|verify your browser|prove you are human|"
                        rb"access denied|request blocked", body, re.I
                    )):
                        refusal = f"Publisher challenge or login at {path}"
                        raise Blocked(refusal)
                if status == 429 and attempt:
                    raise RuntimeError(f"HTTP 429 at {path}, cooldown")
                if attempt or status not in (429, 500, 502, 503, 504):
                    return status, headers, body
                print(f"HTTP {status} {path}, paced retry")
            except Exception as error:
                if refusal and not isinstance(error, Blocked):
                    raise Blocked(refusal) from error
                raise
            finally:
                limiter.complete(inventory)
                now = time.time()
                if inventory:
                    limiter.inventory_at = now
                gap = max(limiter.physical_gap, limiter.quota_interval or 0)
                limiter.retry_at = max(limiter.retry_at, now + gap)
                print(datetime.now(timezone.utc).isoformat(), path)


def observe_timing(limiter, status, headers):
    """Retain the longest active window and strongest interval separately."""
    now = time.time()
    previous = limiter.quota_until
    limiter.observe(status, headers)
    if limiter.quota_interval:
        resets = [previous, limiter.quota_until]
        for prefix in ("RateLimit-", "X-RateLimit-"):
            value = _integer(headers.get(prefix + "Reset"))
            if value:
                resets.append(value if value >= 1_000_000_000 else now + value)
        policy = headers.get("RateLimit-Policy") or headers.get(
            "RateLimit-Limit", "")
        for seconds in re.findall(r";\s*w\s*=\s*(\d{1,9})", policy):
            resets.append(now + int(seconds))
        limiter.quota_until = max(resets)
    if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
        delay = 1800 * 2 ** min(limiter.strikes - 1, 28)
        limiter.retry_at = max(limiter.retry_at, now + delay)
    limiter.retry_at = min(limiter.retry_at, 253402300798)


def publisher_url(url, robots=False):
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or
            parsed.fragment or robots and
        (parsed.path != "/robots.txt" or parsed.query) or not robots and not (
            parsed.path.startswith(urllib.parse.urlsplit(SOURCE_URL).path) or
            re.fullmatch(r"/job/[^/]+/[1-9][0-9]*/", parsed.path))):
        raise AdapterError("Outside reviewed Nestle public routes")
    return url


class Node:

    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, attrs or {}, []

    def nodes(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Node):
                result.extend(child.nodes(predicate))
        return result

    def text(self):
        if self.tag in {
                "script", "style", "template", "noscript"
        } or self.attrs.get(
                "aria-hidden") == "true" or "display:none" in (
                    self.attrs.get("style") or "").replace(" ", ""):
            return ""
        return " ".join(" ".join(c.text() if isinstance(c, Node) else c
                                 for c in self.children).split())


class Document(HTMLParser):
    VOID = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"
    }

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack[-1].tag == tag and tag not in self.VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def has_class(node, name):
    return name in (node.attrs.get("class") or "").split()


def canonical_job(url):
    parsed = urllib.parse.urlsplit(urllib.parse.urljoin(SOURCE_URL, url))
    clean = urllib.parse.urlunsplit(
        (parsed.scheme, parsed.netloc, parsed.path, "", ""))
    publisher_url(clean)
    match = re.fullmatch(r"/job/[^/]+/([1-9][0-9]*)/", parsed.path)
    if match is None:
        raise AdapterError("Invalid Nestle posting identity")
    return match[1], clean


def parse_card(row):
    anchors = row.nodes(
        lambda n: n.tag == "a" and has_class(n, "jobTitle-link"))
    choices = {
        (canonical_job(n.attrs.get("href") or ""), n.text()) for n in anchors
    }
    if len(choices) != 1:
        raise AdapterError("Conflicting job identity")
    ((identifier, canonical), title), = choices
    if not title:
        raise AdapterError("Empty Nestle catalogue job")
    location = row.nodes(
        lambda n: n.tag == "td" and has_class(n, "colLocation"))
    dates = row.nodes(lambda n: n.tag == "td" and has_class(n, "colDate"))
    if len(location) != 1 or len(dates) != 1:
        raise AdapterError("Nestle catalogue factual columns missing")
    return {
        "id": identifier,
        "url": canonical,
        "title": title,
        "location": location[0].text(),
        "date": dates[0].text()
    }


def parse_catalog(text, url, failures):
    root = Document(text).root
    labels = root.nodes(lambda n: has_class(n, "pagination-label-row"))
    rows = root.nodes(lambda n: n.tag == "tr" and has_class(n, "data-row"))
    if not rows and not labels and re.search(
        r"\b(?:0 (?:jobs|results)|no (?:jobs|results) found)\b",
        root.text(), re.I
    ):
        return dict(first=1, last=0, total=0, page=1, pages=1,
                    links={}, records={})
    if not labels:
        raise AdapterError("Nestle catalogue count label missing")
    label = " ".join(n.text() for n in labels)
    match = re.search(
        r"Results\s+([0-9,]+)\s*[–-]\s*([0-9,]+)\s+of\s+([0-9,]+)"
        r"\s+Page\s+(\d+)\s+of\s+(\d+)",
        label)
    if match is None:
        raise AdapterError("Nestle catalogue pagination changed")
    first, last, total, page, pages = (
        int(v.replace(",", "")) for v in match.groups())
    if not 1 <= first <= last <= total or not 1 <= page <= pages:
        raise AdapterError("Invalid or fallback Nestle catalogue range")
    records = {}
    for index, row in enumerate(rows, first):
        try:
            card = parse_card(row)
        except ValueError as error:
            failures.append(f"Page {page} row {index} {error}")
            continue
        identifier = card["id"]
        if records.setdefault(identifier, card) != card:
            failures.append(f"Conflicting Nestle job {identifier}")
    if not len(records) <= last - first + 1 <= len(rows):
        failures.append(f"Page {page} row count does not match advertised range")
    links = {}
    for anchor in root.nodes(lambda n: n.tag == "a"):
        value = anchor.text()
        href = anchor.attrs.get("href")
        if not href or not value.isdecimal():
            continue
        try:
            number = int(value)
            target = urllib.parse.urljoin(url, href)
            if not urllib.parse.urlsplit(target).path.startswith(
                    urllib.parse.urlsplit(SOURCE_URL).path):
                continue
            publisher_url(target)
        except ValueError:
            continue
        if links.setdefault(number, target) != target:
            failures.append(f"Conflicting Nestle pagination link {number}")
    return {
        "first": first,
        "last": last,
        "total": total,
        "page": page,
        "pages": pages,
        "links": links,
        "records": records
    }


def record_failure(client, failures, label, error):
    limiter = client.limiter
    if isinstance(error, Blocked) or limiter.retry_at > time.time() + max(
            limiter.physical_gap, limiter.quota_interval or 0):
        raise error
    failures.append(f"{label} {error}")


def collect_catalog(client, failures):
    text, _ = client.get(SOURCE_URL, inventory=True)
    first = parse_catalog(text, SOURCE_URL, failures)
    if first["first"] != 1 or first["page"] != 1:
        failures.append("Nestle catalogue did not begin at page one")
    records = dict(first["records"])
    links = dict(first["links"])
    pending = {number for number in links if 1 < number <= first["pages"]}
    ranges = {1: (first["first"], first["last"])}
    while pending:
        page = min(pending)
        pending.remove(page)
        try:
            text, _ = client.get(links[page], inventory=True)
            current = parse_catalog(text, links[page], failures)
        except (ValueError, RuntimeError, OSError, HTTPException) as error:
            record_failure(client, failures, f"Page {page}", error)
            continue
        if (current["page"] != page or
                current["pages"] != first["pages"] or
                current["total"] != first["total"]):
            failures.append(f"Page {page} Nestle inventory range mismatch")
        ranges[page] = current["first"], current["last"]
        for identifier, card in current["records"].items():
            if records.setdefault(identifier, card) != card:
                failures.append(f"Conflicting Nestle job {identifier}")
        for number, target in current["links"].items():
            if 1 < number <= first["pages"] and number not in links:
                links[number] = target
                pending.add(number)
    expected_first = 1
    for page in sorted(ranges):
        start, end = ranges[page]
        if start != expected_first:
            failures.append(f"Page {page} Nestle inventory range mismatch")
        expected_first = end + 1
    if (len(ranges) != first["pages"] or len(records) != first["total"] or
            expected_first != first["total"] + 1):
        failures.append("Nestle catalogue coverage is incomplete")
    print(f"Inventory {first['pages']} pages, {len(records)} postings")
    return records


def get_data(client):
    failures = []
    cards = collect_catalog(client, failures)
    records = []
    for card in cards.values():
        try:
            text, _ = client.get(card["url"])
            record = parse_detail(text, card)
            if record["status"] == "closed":
                print(f"Closed {card['id']}")
            records.append(record)
        except (ValueError, RuntimeError, OSError, HTTPException) as error:
            record_failure(client, failures, card["id"], error)
    if not failures and collect_catalog(client, failures) != cards:
        failures.append("Nestle inventory changed during collection")
    if failures:
        raise AdapterError("; ".join(failures))
    return records


def postal_location(shell, card):
    """Read the nested PostalAddress."""
    addresses = shell.nodes(
        lambda node: node.attrs.get("itemprop") == "address" and
        "schema.org/PostalAddress" in node.attrs.get("itemtype", ""))
    if len(addresses) != 1:
        raise AdapterError("Nestle structured postal address is ambiguous")
    fields = {}
    names = {
        "streetAddress", "addressLocality", "addressRegion", "addressCountry",
        "postalCode"
    }
    for node in addresses[0].nodes(lambda n: n.attrs.get("itemprop") in names):
        name = node.attrs["itemprop"]
        if name == "addressCountry" and "schema.org/Country" in node.attrs.get(
                "itemtype", ""):
            values = node.nodes(lambda n: n.attrs.get("itemprop") == "name")
            if len(values) != 1:
                raise AdapterError("Nestle structured country is ambiguous")
            value = values[0].attrs.get("content", values[0].text())
        else:
            value = node.attrs.get("content", node.text())
        value = " ".join(value.split())
        if name in fields and fields[name] != value:
            raise AdapterError("Conflicting Nestle address components")
        fields[name] = value
    if fields.get("addressLocality") or fields.get("addressCountry"):
        if not fields.get("addressLocality") or not fields.get(
                "addressCountry"):
            raise AdapterError("Incomplete Nestle locality/country facts")
        location = ", ".join(fields[name]
                             for name in ("addressLocality", "addressRegion",
                                          "addressCountry", "postalCode")
                             if fields.get(name))
    else:
        location = fields.get("streetAddress")
    if not location or location != card["location"]:
        raise AdapterError("Nestle detail location conflicts with catalogue")
    countries = [
        component.strip()
        for component in location.split(",")
        if re.fullmatch(r"[A-Z]{2}", component.strip())
    ]
    country = fields.get("addressCountry") or (countries[-1]
                                               if countries else None)
    if country and not re.fullmatch(r"[A-Z]{2}", country):
        country = None
    return location, country


def parse_detail(text, card):
    root = Document(text).root
    shells = root.nodes(
        lambda n: "schema.org/JobPosting" in n.attrs.get("itemtype", ""))
    if len(shells) != 1:
        raise AdapterError("Nestle public JobPosting scope missing")
    shell = shells[0]
    canonical = root.nodes(
        lambda n: n.tag == "link" and n.attrs.get("rel") == "canonical")
    if len(canonical) != 1 or canonical_job(canonical[0].attrs.get(
            "href", ""))[0] != card["id"]:
        raise AdapterError("Nestle detail/canonical identity mismatch")
    titles = {
        n.text()
        for n in shell.nodes(lambda n: n.attrs.get("itemprop") == "title")
    }
    if not titles:
        titles = {n.text() for n in shell.nodes(lambda n: n.tag == "h1")}
    if titles != {card["title"]}:
        raise AdapterError("Nestle detail title disagrees with catalogue")
    fields = {}
    for node in shell.nodes(
            lambda n: n.tag == "meta" and "itemprop" in n.attrs):
        key, value = node.attrs["itemprop"], node.attrs.get("content", "")
        if key in fields and fields[key] != value:
            raise AdapterError("Conflicting Nestle structured facts")
        fields[key] = value
    location, country = postal_location(shell, card)
    if not fields.get("hiringOrganization"):
        raise AdapterError("Nestle detail employer missing")
    posted = None
    if fields.get("datePosted"):
        try:
            posted = datetime.strptime(
                fields["datePosted"], "%a %b %d %H:%M:%S UTC %Y").replace(
                    tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
        except ValueError:
            raise AdapterError("Unsupported Nestle posting date") from None
    deadline = None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields.get("validThrough", "")):
        deadline = datetime.strptime(
            fields["validThrough"], "%Y-%m-%d").date().isoformat()
    elif fields.get("validThrough"):
        try:
            try:
                parsed = datetime.fromisoformat(fields["validThrough"].replace(
                    "Z", "+00:00"))
            except ValueError:
                parsed = datetime.strptime(
                    fields["validThrough"],
                    "%a %b %d %H:%M:%S UTC %Y").replace(tzinfo=timezone.utc)
            if parsed.utcoffset() is None:
                raise ValueError()
            deadline = parsed.isoformat().replace("+00:00", "Z")
        except ValueError:
            raise AdapterError(
                "Unsupported Nestle structured closing date") from None
    title = card["title"]
    if re.search(
            r"\b(apprentice|apprenticeship|trainee|graduate program(?:me)?)\b",
            title, re.I):
        category = "training"
    elif re.search(
            r"\b(intern|internships?|stage|stagiair(?:e)?s?|"
            r"praktikum|praktikant|staj)\b",
            title, re.I):
        category = "internships"
    else:
        category = "other"
    closed = re.search(
        r"\b(?:this (?:job|position) is no longer available|"
        r"applications (?:are|have) closed)\b", shell.text(), re.I
    )
    summary = (
        f"Official Nestle university-career opportunity in {location}. "
        "Review the publisher's vacancy for requirements and "
        "application details."
    )
    for paragraph in shell.nodes(lambda node: node.tag == "p"):
        match = re.match(r"Location:\s*(.+?)\s+Company:", paragraph.text())
        if match:
            workplace = match[1].rstrip(".")
            locality = location.split(",")[0].casefold()
            if locality not in workplace.casefold():
                summary = (
                    f"Nestlé lists the placement in {workplace}. "
                    f"The structured posting address is {location}."
                )
            break
    accepting = any(
        node.text().casefold() == "apply now"
        for node in root.nodes(lambda node: node.tag == "button")
    )
    checked = datetime.now(timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")
    record = {
        "id": "nestle-" + card["id"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "title": title,
        "url": canonical_job(canonical[0].attrs["href"])[1],
        "category": category,
        "summary": summary,
        "status": "closed" if closed else "open" if accepting else "unknown",
        "deadline": deadline,
        "published_at": posted,
        "host_countries": [country] if country else [],
        "eligible_countries": [],
        "location": location,
        "employer": fields["hiringOrganization"],
        "publisher_country": "CH",
        "attribution": ATTRIBUTION,
        "created_at": checked,
        "updated_at": checked,
        "first_seen_at": checked,
        "last_seen_at": checked,
        "last_checked_at": checked,
        "source_documents": [SOURCE_URL, card["url"]]
    }
    return record
