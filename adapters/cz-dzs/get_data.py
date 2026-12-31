"""Collect the public ESC and NET inventories."""
import gzip
import hashlib
import re
import ssl
import time
import urllib.parse
import zlib
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import Request

from common import http_access, rate_limit, robots

SOURCE_ID = "cz-dzs"
SOURCE_URL = (
    "https://www.dzs.cz/program/evropsky-sbor-solidarity/projekty-granty"
)
WEBSITE_URL = "https://www.dzs.cz/en"
LANGUAGE = "cs"
PUBLISHER_COUNTRY = "CZ"
PUBLISHER_TYPE = "government"
ATTRIBUTION = (
    "Dům zahraniční spolupráce (DZS), Czech National Agency "
    "for International Education and Research; European Commission/EACEA; "
    "SALTO-YOUTH https://www.salto-youth.net/"
    " and the named training organisers"
)


class StopCollection(RuntimeError):
    """Further requests are unsafe or outside the remaining budget."""


class Budget(rate_limit.RateLimit):
    """Keep family floors even when the publisher supplies a quota."""

    def __init__(self):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0

    def wait(self, inventory, timeout=90):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            resume = self.inventory_at + self.inventory_gap
            self.retry_at = max(self.retry_at, resume)
        self.explicit_delay = False
        super().wait(inventory, timeout=timeout)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.physical_gap, self.robots_delay)
        if self.quota_until > now:
            gap = max(gap, self.quota_interval or 0)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now

    def observe(self, status, headers):
        previous_reset = self.quota_until
        super().observe(status, headers)
        self.quota_until = max(previous_reset, self.quota_until)
        if status == 429:
            if rate_limit._retry_delay(headers.get("Retry-After")) is None:
                delay = 1800 * 2 ** min(self.strikes - 1, 28)
                self.retry_at = max(
                    self.retry_at, min(253402300798, time.time() + delay)
                )
            self.physical_gap = max(
                self.physical_gap, min(120, self.physical_gap * 2)
            )
            self.inventory_gap = max(
                self.inventory_gap, min(300, self.inventory_gap * 2)
            )


class Publisher(http_access.Client):
    """Assess the complete response before retrying a transient failure."""

    def __init__(self, website):
        super().__init__(website)
        self.limiter = Budget()

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        path = urllib.parse.urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory, timeout=90)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise robots.Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise robots.Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                reason = getattr(error, "reason", error)
                message = f"{path}: {type(reason).__name__}"
                if attempt and status == 429:
                    raise StopCollection(
                        f"HTTP 429 at {path} — publisher cooldown"
                    ) from error
                if attempt or isinstance(reason, ssl.SSLCertVerificationError):
                    raise AdapterError(message, "fetch") from error
                continue
            finally:
                self.limiter.complete(inventory)
            if re.search(
                rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
                rb"verify (?:that )?you are human|checking your browser|"
                rb"just a moment|attention required|human verification)|"
                rb"\bid=['\x22]challenge-form['\x22]", body, re.I
            ):
                raise robots.Blocked(f"Publisher challenge at {path}")
            if not attempt and (status == 429 or 500 <= status < 600):
                print(f"HTTP {status} {path}, waiting before retry")
                continue
            if status == 429:
                raise StopCollection(f"HTTP 429 at {path} — publisher cooldown")
            return status, headers, body


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = {name: value or "" for name, value in attrs}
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


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


class AdapterError(RuntimeError):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def document_root(text, complete=True):
    if complete and not re.search(
            r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$",
            text, re.I):
        raise AdapterError("Incomplete public HTML", "parse")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(r"just a moment|access denied|attention required|"
                r"checking your browser|verify you are human", title):
        raise robots.Blocked("Publisher access challenge")
    return root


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


def links(root, base, gaps):
    """Resolve each anchor once, recording gaps without losing siblings."""
    for node in nodes(root, "a"):
        href = node.attrs.get("href")
        if not href:
            continue
        try:
            target = urllib.parse.urljoin(base, href)
            urllib.parse.urlsplit(target)
        except ValueError:
            path = urllib.parse.urlsplit(base).path
            gaps.append(f"Malformed destination on {path}")
            continue
        yield node, target


def training_link(url):
    parsed = urllib.parse.urlsplit(url)
    return (parsed.hostname == "www.salto-youth.net"
            and parsed.path.startswith(
        "/tools/european-training-calendar/training/"))


def public_url(url):
    return urllib.parse.urldefrag(url)[0]


def get_data(client, window, records, gaps):
    """Follow programme links and every advertised training detail."""
    programme = "https://www.dzs.cz/program/evropsky-sbor-solidarity"
    seeds = [
        SOURCE_URL,
        programme,
        programme + "/vyjezdy-pobyty",
        "https://www.dzs.cz/networking-activities",
    ]

    def read_html(url, inventory=False):
        nonlocal provider
        window.check()
        origin = urllib.parse.urlsplit(url).netloc
        try:
            current = client
            if origin != client.host:
                if provider is None:
                    provider = Publisher("https://www.salto-youth.net")
                    provider.limiter = client.limiter
                    delay = client.limiter.robots_delay
                    provider.check_robots(provider.check_access())
                    client.limiter.robots_delay = max(
                        delay, provider.rules.delay
                    )
                if provider.rules is None:
                    return None
                current = provider
            root = document_root(current.get(url, inventory)[0])
            if inventory or current is client:
                description = "inventory body" if inventory else "event main"
                one(nodes(root, "main"), description)
            return root
        except (robots.Blocked, StopCollection, rate_limit.CollectionStopped):
            raise
        except Exception as error:
            path = urllib.parse.urlsplit(url).path
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__
            )
            gaps.append(f"{path}: {reason}")
            print(f"Unresolved page: {gaps[-1]}")
            return None

    provider = None
    hubs = set()
    calls = set()
    events = {}
    linked = set()
    resolved = set()
    event_count = training_count = 0
    pending = list(seeds)
    pagination = set()
    visited = set()
    own_urls = {}
    delegated_urls = {}
    while pending:
        url = pending.pop(0)
        if url in visited:
            continue
        visited.add(url)
        root = read_html(url, True)
        if root is None:
            continue
        hubs.add(url)
        if url == SOURCE_URL or "/vyzva" in url:
            try:
                grant_records(url, root, records, calls, gaps, window)
            except rate_limit.CollectionStopped:
                raise
            except Exception as error:
                path = urllib.parse.urlsplit(url).path
                gaps.append(f"Grant {path}: {type(error).__name__}")
        offers = set()
        next_links = set()
        for anchor, target in links(root, url, gaps):
            window.check()
            parsed = urllib.parse.urlsplit(target)
            if training_link(target):
                offers.add(anchor)
                delegated_urls[public_url(target)] = url
            elif "/udalost/" in target:
                offers.add(anchor)
            if parsed.hostname != "www.dzs.cz":
                continue
            if parsed.path.startswith("/udalost/") and not parsed.query:
                own_urls[public_url(target)] = url
            if ("next" in anchor.attrs.get("rel", "").split()
                    and parsed.path == urllib.parse.urlsplit(url).path):
                next_url = public_url(target)
                if next_url in next_links:
                    continue
                next_links.add(next_url)
                if next_url in pagination or next_url in hubs:
                    gaps.append("Repeated inventory cursor: "
                                + urllib.parse.urlsplit(url).path)
                    continue
                pagination.add(next_url)
                if next_url not in pending:
                    pending.append(next_url)
            if (
                parsed.path.startswith("/vyzva")
                and not parsed.query
                or parsed.path == "/networking-activities"
            ):
                clean = public_url(target)
                if clean not in hubs and clean not in pending:
                    pending.append(clean)
        path = urllib.parse.urlsplit(url).path
        print(f"Inventory {path}: {len(offers)} offers")
        if path == "/networking-activities":
            for item in nodes(root, "li", "accordion"):
                if not offers.intersection(nodes(item, "a")):
                    gaps.append("Unresolved NET offer: " + path)
    if not any(records.values()):
        gaps.append("No grant timelines discovered")
    for url, owner in sorted(own_urls.items()):
        root = read_html(url)
        if root is None:
            continue
        event_count += 1
        main = one(nodes(root, "main"), "event main")
        for _, target in links(main, url, gaps):
            window.check()
            if training_link(target):
                clean = public_url(target)
                delegated_urls[clean] = url
                linked.add(url)
        window.check()
        try:
            record = event_record(url, root, owner)
        except Exception as error:
            reason = (str(error) if isinstance(error, AdapterError)
                      else type(error).__name__)
            gaps.append(f"Event {url}: {reason}")
            continue
        resolved.add(url)
        if record:
            events[url] = record
            if url not in linked or record["status"] == "closed":
                add_record(records, record, gaps)

    for url, owner in sorted(delegated_urls.items()):
        parent = events.get(owner)
        closed = parent is not None and parent["status"] == "closed"
        root = read_html(url)
        if root is None:
            if parent and not closed:
                records[parent["id"]] = None
            continue
        training_count += 1
        window.check()
        try:
            record = delegated_record(url, root, owner)
            if parent:
                record = enrich(parent, record, url)
                if closed:
                    # The DZS closure was already verified before this request.
                    continue
            elif owner in linked and owner not in resolved:
                continue
            add_record(records, record, gaps)
        except Exception as error:
            path = urllib.parse.urlsplit(url).path
            reason = (str(error) if isinstance(error, AdapterError)
                      else type(error).__name__)
            gaps.append(f"Training {path}: {reason}")
            if parent and not closed:
                records[parent["id"]] = None
    print(
        f"Discovery: {len(hubs)} programme/call pages; "
        f"{event_count} DZS event details; "
        f"{training_count} delegated details"
    )


_MONTHS = {}
for _number, _names in enumerate(
    (
        ("ledna", "leden", "january"),
        ("února", "únor", "february"),
        ("března", "březen", "march"),
        ("dubna", "duben", "april"),
        ("května", "květen", "may"),
        ("června", "červen", "june"),
        ("července", "červenec", "july"),
        ("srpna", "srpen", "august"),
        ("září", "september"),
        ("října", "říjen", "october"),
        ("listopadu", "listopad", "november"),
        ("prosince", "prosinec", "december"),
    ),
    1,
):
    _MONTHS.update(dict.fromkeys(_names, _number))
_DATE_PATTERN = (
    r"(?P<day>\d{1,2})\.?\s*(?P<month>"
    + "|".join(sorted(_MONTHS, key=len, reverse=True))
    + r")(?:\s+(?P<year>20\d{2}))?|"
    r"(?P<d>\d{1,2})\.\s*(?P<m>\d{1,2})\.\s*(?P<y>20\d{2})"
)


def published_dates(text, year=None):
    result = []
    for match in re.finditer(_DATE_PATTERN, text, re.I):
        if match["d"]:
            day, month, actual_year = (
                int(match["d"]), int(match["m"]), int(match["y"]))
        else:
            day = int(match["day"])
            month = _MONTHS[match["month"].lower()]
            actual_year = int(match["year"] or year or 0)
        if not actual_year:
            raise AdapterError("Published date has no evidenced year", "parse")
        try:
            result.append(datetime(actual_year, month, day).date().isoformat())
        except ValueError:
            raise AdapterError("Invalid published date", "parse") from None
    return result


# Historical identity aliases only; content always comes from fetched pages.
_EVENT_KEYS = {
    "informacni-webinar-pro-zadatele-o-solidarni-projekty-esc30-0":
        "call-event-2",
    "webinar-tipy-k-zadosti-pro-zajemce-o-solidarni-projekty-esc30-0":
        "call-event-4",
    "informacni-webinar-k-zadosti-o-grant-na-dobrovolnicke-projekty-esc51-0":
        "call-event-8",
    "tosca-volunteering-skoleni-podpora-pro-organizace-v-programu-"
    "evropsky-sbor-solidarity": "tosca",
    "od-napadu-k-projektu-5": "idea",
}
_SALTO_KEYS = {
    "14430": "delegated-1",
    "15280": "delegated-2",
    "15244": "delegated-3",
    "15320": "delegated-4",
    "15317": "delegated-5",
    "15300": "delegated-6",
    "15356": "delegated-7",
}


def short_excerpt(text, limit):
    """Bound excerpts in UTF-16 units without splitting a character."""
    text = " ".join(text.split())
    if len(text.encode("utf-16-le")) // 2 <= limit:
        return text
    clipped = text.encode("utf-16-le")[:max(0, limit - 3) * 2].decode(
        "utf-16-le", "ignore")
    return clipped.rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def factual_blocks(root):
    """Read body paragraphs and leaf lists without navigation or contacts."""
    blocks = []

    def visit(node):
        if not isinstance(node, Node):
            return
        classes = node.attrs.get("class", "")
        if (node.tag in {"nav", "aside", "footer", "script", "style"}
                or re.search(r"breadcrumbs|timeline|steps__|post-navigation|"
                             r"entry-meta|description-date|description-tags",
                             classes)):
            return
        if node.tag in {"h2", "h3", "h4"}:
            blocks.append((node.tag, node.text()))
            return
        if (node.tag in {"p", "li"} and not any(
                nodes(node, tag) for tag in {"ul", "ol"})
                or "elementor-icon-box-content" in classes):
            text = node.text()
            if (len(text) >= 30 and "@" not in text
                    and not re.search(r"newsletter|Contact for questions|"
                                      r"All new training offers", text, re.I)):
                blocks.append(("body", text))
            return
        for child in node.children:
            visit(child)

    visit(root)
    return blocks


def describe(record, blocks, language, timing):
    """Index brief publisher description, audience and funding excerpts."""
    bodies = list(dict.fromkeys(text for tag, text in blocks if tag == "body"))
    selected = bodies[:1]
    patterns = (
        r"ve věku|rezident|žijí|určen|eligible|aged|persons|open to|"
        r"applicants|beneficiar|participants.{0,25}(?:from|who)|ηλικ|δικαι",
        r"\d[\d ,.]*\s*(?:eur|€)|hrazen|bezplat|zdarma|"
        r"participation fee|travel costs|travel expenses|budget|"
        r"accommodation|funding|grants|χρηματοδ",
    )
    for pattern in patterns:
        candidates = [text for text in bodies if text not in selected
                      and re.search(pattern, text, re.I)]
        if candidates:
            selected.append(candidates[0])
    record["summary_language"] = language
    for text in selected:
        record["classification"]["evidence"].append(
            f"Publisher excerpt ({language}): " + short_excerpt(text, 240))
    timing = short_excerpt(timing, 240)
    budget = 600 - len(timing.encode("utf-16-le")) // 2 - 1
    if selected:
        allowance = (budget - 3 * (len(selected) - 1)) // len(selected)
        body = " / ".join(short_excerpt(text, allowance) for text in selected)
    else:
        body = {"en": "Publisher description not stated.",
                "cs": "Popis nabídky není uveden.",
                "el": "Δεν αναφέρεται περιγραφή."}[language]
    record["summary"] = short_excerpt((timing + " " + body).strip(), 600)


def prague_day(now):
    """Prague uses UTC+2 between the last Sundays of March and October."""
    def transition(month):
        end = datetime(now.year, month, 31, 1, tzinfo=timezone.utc)
        return end - timedelta(days=(end.weekday() + 1) % 7)

    summer = transition(3) <= now < transition(10)
    return (now + timedelta(hours=2 if summer else 1)).date().isoformat()


def opportunity(key, title, url, category, deadline, proof,
                kind="opportunity"):
    record = make_record(title, url, [category], kind=kind,
                         method="publisher-html",
                         evidence=[ATTRIBUTION, "Publisher: " + url] + proof)
    record["id"] = hashlib.sha256(
        (SOURCE_ID + "|" + key).encode()).hexdigest()[:24]
    record["deadline"] = deadline
    record["summary"] = (
        "Uzávěrka přihlášek: " + deadline + ". " if deadline else
        "Uzávěrka přihlášek není uvedena. "
    )
    now = datetime.now(timezone.utc)
    if deadline and "T" in deadline:
        record["status"] = ("expired" if now >= datetime.fromisoformat(
            deadline.replace("Z", "+00:00")) else "open")
    elif deadline:
        # Czech civil time follows the EU summer-time transition at 01:00 UTC.
        today = prague_day(now)
        record["status"] = "expired" if today > deadline else "open"
    return record


def grant_scheme(fragment, title):
    schemes = {
        "solidarni-projekty": "solidarity",
        "dobrovolnicke-projekty": "volunteering",
    }
    if fragment == "centralizovane-aktivity":
        if re.search(r"vysokou priorit", title, re.I):
            return "priority-teams"
        if re.search(r"humanitární", title, re.I):
            return "humanitarian"
    return schemes.get(fragment, fragment + "|" + title)


def grant_records(url, root, records, calls, gaps, window):
    """Combine annual rounds before exposing a scheme to publication."""
    annual = {}
    invalid = set()
    for tab in nodes(root, "div"):
        if not tab.attrs.get("id", "").endswith("-tab"):
            continue
        fragment = tab.attrs["id"][:-4]
        if fragment == "quality-label":
            continue
        for timeline in nodes(tab, "div", "timeline"):
            heading = " ".join(n.text() for n in
                               nodes(timeline, "h3", "timeline__heading"))
            if not re.search(r"Termíny (?:výz|pro podávání)", heading):
                continue
            year_match = re.search(r"\b20\d{2}\b", heading)
            for item in nodes(timeline, "li", "timeline__item"):
                window.check()
                if not item.text():
                    continue
                scheme = fragment
                try:
                    title = one(nodes(item, "span", "timeline__item-date"),
                                "grant timeline title").text()
                    if re.search(r"Quality Label|Značka kvality", title, re.I):
                        continue
                    scheme = grant_scheme(fragment, title)
                    deadlines = published_dates(
                        item.text(), year_match[0] if year_match else None)
                    if not deadlines:
                        raise AdapterError("Grant timeline has no dates: "
                                           + url, "parse")
                    years = {date[:4] for date in deadlines}
                    if len(years) != 1:
                        raise AdapterError(
                            "Mixed annual grant timeline", "parse")
                    year = next(iter(years))
                    key = scheme
                    key += "-" + year
                    canonical = SOURCE_URL + "#" + fragment
                    record = opportunity(
                        key, title, canonical, "grants", max(deadlines),
                        ["Call timeline: " + url + "#" + fragment,
                         "Published deadlines: " + ", ".join(deadlines),
                         "Publisher timeline: " + item.text()],
                        kind=("opportunity" if scheme == "solidarity"
                              else "institutional-grant"))
                    blocks = factual_blocks(tab)
                    if fragment == "centralizovane-aktivity":
                        selected, active = [], False
                        for tag, text in blocks:
                            if tag == "h3":
                                active = bool(re.search(
                                    r"vysokou priorit"
                                    if scheme == "priority-teams"
                                    else r"humanitární", text, re.I))
                            if active:
                                selected.append((tag, text))
                        blocks = selected
                    if key in annual:
                        previous = annual[key]
                        deadlines = sorted(set(deadlines + previous[1]))
                        record["deadline"] = max(deadlines)
                        record["classification"]["evidence"] = sorted(set(
                            record["classification"]["evidence"]
                            + previous[0]["classification"]["evidence"]))
                        record["title"] = min(
                            record["title"], previous[0]["title"]
                        )
                    annual[key] = (record, deadlines, blocks)
                except Exception as error:
                    invalid.add(scheme)
                    path = urllib.parse.urlsplit(url).path
                    gaps.append(f"Grant {path}: {type(error).__name__}")
    for key, (record, deadlines, blocks) in annual.items():
        window.check()
        fragment = urllib.parse.urlsplit(record["url"]).fragment
        if fragment in invalid or key.rsplit("-", 1)[0] in invalid:
            continue
        try:
            record["status"] = opportunity(
                key, record["title"], record["url"], "grants",
                max(deadlines), [])["status"]
            timelines = [
                line.removeprefix("Publisher timeline: ")
                for line in record["classification"]["evidence"]
                if line.startswith("Publisher timeline: ")
            ]
            describe(record, blocks, "cs",
                     "Uzávěrky přihlášek: " + ", ".join(sorted(deadlines))
                     + ". " + " / ".join(timelines))
            if url != SOURCE_URL and record["id"] not in calls:
                records[record["id"]] = record
                calls.add(record["id"])
            else:
                add_record(records, record, gaps)
        except Exception as error:
            path = urllib.parse.urlsplit(url).path
            gaps.append(f"Grant {path}: {type(error).__name__}")


def event_record(url, root, owner):
    main = one(nodes(root, "main"), "event main")
    title = one(nodes(main, "h1"), "event title").text()
    if re.search(r"individuální konzultace|on.arrival|mid.term", title, re.I):
        print("Excluded individual or mandatory session:", url)
        return None
    detail = one(nodes(main, "div", "event-detail-content__content"),
                 "event description")
    text = detail.text()
    application = re.search(
        r"registrace|registrační formulář|přihláš|přihlaš|přihlas|apply",
        text, re.I
    )
    programme = re.search(
        r"program|pro koho|určen|účastní|dozví|nauč|získáte|workshop",
        text, re.I
    )
    if not (application and programme):
        if re.search(r"ohlédnutí|fotogalerie|proběhl[ao]?|uskutečnil[ao]?",
                     text, re.I) and not application:
            print("Excluded retrospective:", url)
            return None
        raise AdapterError("Unresolved participation terms: " + url)
    # The event header carries the activity date. Ignore timestamps
    # inside descriptions, related cards and publication metadata.
    headers = nodes(main, "p", "event-detail-content__description-date")
    times = [n for header in headers for n in nodes(header, "time")]
    event_dates = sorted({
        n.attrs["datetime"][:10] for n in times
        if re.match(r"20\d{2}-\d{2}-\d{2}", n.attrs.get("datetime", ""))
    })
    years = {date[:4] for date in event_dates}
    year = next(iter(years)) if len(years) == 1 else None
    deadlines = []
    for clause in re.split(r"(?<!\d)[.!?;]\s+", text):
        match = re.search(
            r"(?:registrac[ei]|registrační formulář|přihlášk[ay]|"
            r"přihlašování|přihlas\w*|deadline)"
            r"[^.!?;]{0,100}?\b(?:do|je|before|by)\s+"
            r"(\d{1,2}\.\s*(?:\d{1,2}\.\s*20\d{2}|"
            r"[^\W\d_]+(?:\s+20\d{2})?))", clause, re.I
        )
        if match and (year or re.search(r"\b20\d{2}\b", match[1])):
            deadlines.extend(published_dates(match[1], year))
    deadline = max(deadlines) if deadlines else None
    key = _EVENT_KEYS.get(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1],
                          url)
    record = opportunity(key, title, url, "training", deadline,
                         ["Discovered at: " + owner])
    if event_dates:
        if event_dates[-1] < prague_day(datetime.now(timezone.utc)):
            record["status"] = "expired"
        record["summary"] += " Termín akce: " + " – ".join(event_dates) + "."
    if (re.search(r"registrace (?:je |byla )?uzavřena|kapacita naplněna",
                  text, re.I)
            and not re.search(r"znovu otevř|opět otevř|znovu spuštěn",
                              text, re.I)):
        record["status"] = "closed"
    if re.search(r"online|Microsoft Teams", text, re.I):
        record["location"] = "Online"
    elif re.search(r"\bv (?:Brně|Praze)\b", text):
        record["host_countries"] = ["CZ"]
        record["location"] = "Brno" if "v Brně" in text else "Praha"
    describe(record, factual_blocks(detail), "cs", record["summary"])
    return record


def training_location(value):
    parts = [part.strip() for part in value.split(",") if part.strip()]
    return ", ".join(dict.fromkeys(parts))


def delegated_record(url, root, owner):
    content = one(nodes(root, "div", "training"), "SALTO training detail")
    title = one(nodes(content, "h1"), "training title").text()
    text = content.text()
    closing = re.search(
        r"(?:application deadline(?:\s*\([^)]*\))?"
        r"(?:\s+(?:was|is))?|Apply before)"
        r"[:\s]+(.{0,100})", text, re.I)
    if not closing:
        raise AdapterError("Missing SALTO application deadline: " + url)
    values = published_dates(closing[1])
    if not values:
        raise AdapterError("Unparseable SALTO application deadline: " + url,
                           "parse")
    deadline = values[0]
    if re.search(r"24\s*h\s*UTC", closing[0], re.I):
        deadline = (datetime.fromisoformat(deadline) +
                    timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
    identifier = re.search(r"\.(\d+)/?$", urllib.parse.urlsplit(url).path)
    if not identifier:
        raise AdapterError("Missing SALTO training identity", "parse")
    key = _SALTO_KEYS.get(identifier[1], "salto-" + identifier[1])
    record = opportunity(key, title, url, "training", deadline,
                         ["DZS discovery: " + owner])
    record["language"] = "en"
    record["summary"] = "Application deadline: " + deadline + "."
    organiser = re.search(r"Organiser:\s*(.+?)\s*Contact for questions:",
                          text, re.I)
    if organiser:
        record["classification"]["evidence"].append(
            "Organiser: " + organiser[1])
    if (re.search(r"Applications are closed", text, re.I)
            and not re.search(r"applications (?:are |have )?reopen", text,
                              re.I)):
        record["status"] = "closed"
    category = one(nodes(content, "div", "tool-item-category-container"),
                   "training dates/location").text()
    if "|" in category:
        location = training_location(category.split("|", 1)[1])
        record["location"] = location
        record["summary"] += " Location: " + location[:100] + "."
        countries = {
            "Greece": "GR", "Slovakia": "SK", "Germany": "DE",
            "Czech Republic": "CZ", "Czechia": "CZ", "Portugal": "PT",
            "Poland": "PL", "Italy": "IT", "France": "FR",
            "Austria": "AT", "Belgium": "BE", "Spain": "ES",
            "Finland": "FI", "Ireland": "IE", "Latvia": "LV",
            "Lithuania": "LT", "Estonia": "EE", "Netherlands": "NL",
            "Romania": "RO", "Slovenia": "SI", "Hungary": "HU",
            "Luxembourg": "LU", "Croatia": "HR", "Serbia": "RS",
            "Bulgaria": "BG", "Cyprus": "CY", "Malta": "MT",
            "Denmark": "DK", "Sweden": "SE", "Norway": "NO",
            "Iceland": "IS", "Türkiye": "TR", "Turkey": "TR",
            "North Macedonia": "MK", "Switzerland": "CH",
            "Slovak Republic": "SK", "Tunisia": "TN",
        }
        if not re.search(r"online|on.line|virtual", category, re.I):
            hosts = {code for country, code in countries.items()
                     if re.search(r"\b" + re.escape(country) + r"\b",
                                  location, re.I)}
            if len(hosts) == 1:
                record["host_countries"] = sorted(hosts)
    blocks = [("body", node.text()) for node in
              nodes(content, "div", "training-summary")]
    audience = re.search(
        r"\b\d+ participants from .+?(?=Working language|Organiser:)",
        text, re.I
    )
    if audience:
        blocks.append(("body", audience[0]))
    blocks.extend(factual_blocks(content))
    record["summary"] += " " + category.split("|")[0].strip() + "."
    describe(record, blocks, "en", record["summary"])
    record["classification"]["evidence"].append(
        "Advertised closing day: " + values[0])
    return record


def grant_terms(record):
    """Compare grant content independently of collection time and call URL."""
    timestamps = {"created_at", "updated_at", "first_seen_at",
                  "last_seen_at", "last_checked_at"}
    terms = {key: value for key, value in record.items()
             if key not in timestamps}
    classification = record["classification"]
    evidence = sorted(line for line in classification["evidence"]
                      if not line.startswith("Call timeline: "))
    terms["classification"] = dict(classification, evidence=evidence)
    return terms


def add_record(records, record, gaps):
    key = record["id"]
    if key not in records:
        records[key] = record
        return
    previous = records[key]
    if previous is None or previous == record:
        return
    if (record["category"] == "grants"
            and grant_terms(previous) == grant_terms(record)):
        evidence = previous["classification"]["evidence"]
        for line in record["classification"]["evidence"]:
            if line not in evidence:
                evidence.append(line)
        return
    records[key] = None
    gaps.append(f"Conflicting DZS identity: {key}")


def enrich(parent, provider, url):
    """Combine the linked course only after the two dates agree."""
    evidence = provider["classification"]["evidence"]
    prefix = "Advertised closing day: "
    advertised = next(line.removeprefix(prefix) for line in evidence
                      if line.startswith(prefix))
    if parent["deadline"] and parent["deadline"] != advertised:
        raise AdapterError("Conflicting DZS/SALTO closing dates")
    record = dict(parent)
    record["deadline"] = provider["deadline"]
    if provider["status"] == "closed" or record["status"] not in (
            "closed", "expired"):
        record["status"] = provider["status"]
    record["location"] = provider["location"]
    record["host_countries"] = provider["host_countries"]
    original = parent["classification"]
    record["classification"] = dict(
        original, evidence=original["evidence"]
        + ["Delegated course details: " + url] + evidence
    )
    return record
