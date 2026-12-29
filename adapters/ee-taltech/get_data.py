"""Collect the TalTech Development Fund's seasonal scholarship calls."""

from datetime import date, datetime, time as clock
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

from common import http_access, timing
from common.rate_limit import RateLimit
from common.robots import Blocked, Robots

DIRECTORY = "https://taltech.ee/arengufond"
SITEMAP = "https://taltech.ee/sitemap-index.xml"


class Budget(RateLimit):
    """Retain TalTech's completion gaps even under explicit quotas."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory):
        self.robots_delay = max(self.physical_gap, self.robots_delay)
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap
            )
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        if inventory:
            self.inventory_at = now
        self.retry_at = max(self.retry_at, now + self.robots_delay)
        if self.quota_until > now:
            self.retry_at = max(self.retry_at, now + self.quota_interval)
        print("Completed", now, "next", self.retry_at, flush=True)

    def increase(self):
        self.physical_gap = max(
            self.physical_gap, min(30, self.physical_gap * 2)
        )
        self.inventory_gap = max(
            self.inventory_gap, min(60, self.inventory_gap * 2)
        )


class Client(http_access.Client):
    """Use shared redirect and robots checks with TalTech's retry policy."""

    def __init__(self, *sources):
        super().__init__(DIRECTORY)
        self.limiter = Budget()
        timing.apply(self.limiter, *sources)
        # The shared wait guard should only defer waits beyond the job window.
        self.limiter.collect_until = time.monotonic() + 6 * 3600
        self.legacy = None

    def check_robots(self, response):
        super().check_robots(response)
        self.legacy = Robots(response[0], "YouthOpp")
        self.limiter.robots_delay = max(
            self.limiter.robots_delay, self.legacy.delay
        )

    def _request(self, url, inventory):
        if self.legacy:
            self.legacy.check(url)
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        budget = self.limiter
        for attempt in range(2):
            budget.wait(inventory)
            print("GET", path, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if isinstance(reason, ssl.SSLError):
                        raise RuntimeError(f"TLS failure at {path}") from error
                    if not isinstance(reason, (HTTPException, OSError)):
                        raise RuntimeError(
                            f"Request failed at {path}"
                        ) from error
                    budget.increase()
                    if attempt:
                        raise RuntimeError(
                            f"Connection failed at {path}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    budget.observe(status, headers)
                    if status == 429:
                        budget.increase()
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Challenge at {path}")
                    try:
                        body = response.read()
                    except (OSError, HTTPException) as error:
                        if isinstance(error, ssl.SSLError):
                            raise RuntimeError(f"TLS failure at {path}") from error
                        budget.increase()
                        if attempt:
                            raise RuntimeError(f"Read failed at {path}") from error
                        continue
            finally:
                budget.complete(inventory)
            if status >= 400 and re.search(
                rb"verify (?:that )?you are human|checking your browser|"
                rb"access denied|request blocked|/cdn-cgi/challenge-platform/"
                rb"|just a moment\.\.\.|human verification|captcha challenge",
                body, re.I,
            ):
                raise Blocked(f"Access refused at {path}")
            if status == 429 and attempt:
                raise RuntimeError(f"HTTP 429 at {path}")
            if attempt or not (status == 429 or 500 <= status < 600):
                return status, headers, body
            if status != 429:
                budget.increase()
            print(f"HTTP {status} at {path}, retrying after delay")


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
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
        raise ValueError("Expected one " + description)
    return values[0]


def normalized(value):
    """Normalize typographic whitespace without changing award conditions."""
    return unicodedata.normalize("NFC", re.sub(r"\s+([,.;:])", r"\1", value))


def statute_links(body):
    """Keep the original primary statute and all other linked PDF evidence."""
    links = []
    for anchor in nodes(body, "a"):
        url = urlsplit(anchor.attrs.get("href") or "")
        if not url.path.lower().endswith(".pdf"):
            continue
        if url.scheme != "https" or url.netloc != "haldus.taltech.ee":
            raise ValueError("Unreviewed award statute URL")
        # A tracked link can include a visitor-specific analytics query.
        links.append(url._replace(query="", fragment="").geturl())
    if not links:
        raise ValueError("Award lacks its original statute link")
    return list(dict.fromkeys(links))


def award_summary(body):
    """Retain the award description instead of application boilerplate."""
    paragraphs = [n.text() for n in nodes(body, "p") if n.text()]
    meaningful = [
        text
        for text in paragraphs
        if "eraldi arvestuses" not in text
        and not text.startswith("Tingimuste kohta")
    ]
    if not meaningful:
        raise ValueError("Award description missing")
    summary = meaningful[0]
    if len(summary) > 600:
        summary = summary[:599].rsplit(" ", 1)[0] + "…"
    return summary


MONTHS = (
    "jaanuar", "veebruar", "märts", "aprill", "mai", "juuni",
    "juuli", "august", "september", "oktoober", "november", "detsember",
)
DAY = r"(\d{1,2})\.\s*(\d{1,2}|" + "|".join(MONTHS) + r")"
TALLINN = ZoneInfo("Europe/Tallinn")


def calendar_day(year, day, month):
    month = int(month) if month.isdigit() else MONTHS.index(month.lower()) + 1
    return date(year, month, int(day))


def closing(day, hour=None, minute=None):
    end = clock(int(hour), int(minute)) if hour else clock.max
    return datetime.combine(day, end, TALLINN)


def individual_deadline(text, year):
    match = re.search(
        r"(?:kandideerimine|kandideerida|tähtaeg|kestab)\s+"
        r"(?:on\s+|kuni\s+)?" + DAY +
        r"(?:\.(\d{4}))?(?:\s+kell\s+(\d{1,2})[:.](\d{2}))?",
        text, re.I,
    )
    if match:
        day, month, explicit_year, hour, minute = match.groups()
        return closing(
            calendar_day(int(explicit_year or year), day, month), hour, minute
        )
    return None


def parse_inventory(page, document):
    """Apply card dates before section dates and the regular competition."""
    main = one(nodes(PublisherHTML(document).root, "main"), "main content")
    headings = nodes(main, "h2", "subtitle")
    cycle = one(
        [n for n in headings if re.search(r"\b20\d{2}\b", n.text())],
        "season",
    ).text()
    year = int(re.search(r"\b20\d{2}\b", cycle)[0])
    intro = one(
        [a for a in nodes(main, "article") if cycle in a.text()],
        "season introduction",
    ).text()
    window = re.search(
        DAY + r"\s*[-–]\s*" + DAY +
        r"\s*[-–]\s*stipendiumitele kandideerimine", intro, re.I,
    )
    start = end = None
    if window:
        start = calendar_day(year, *window.groups()[:2])
        end = closing(calendar_day(year, *window.groups()[2:]))
    closed = bool(re.search(
        r"kandideerimine on (?:läbi|lõppenud)", intro, re.I
    ))
    regular_closed = bool(re.search(r"põhikonkurss .*?lõppenud", intro, re.I))
    records, descriptions = {}, {}
    section, section_end = "", None
    count = faq = 0
    for article in nodes(main, "article"):
        cards = nodes(article, "div", "card")
        labels = nodes(article, "h2", "subtitle")
        if labels:
            section = labels[0].text()
            section_end = None
        if not cards:
            if section != cycle:
                section_end = individual_deadline(article.text(), year)
            continue
        if section == "KKK":
            faq += len(cards)
            continue
        if not section or section == cycle:
            raise ValueError("Unscoped award")
        for card in cards:
            count += 1
            button = one(nodes(card, "button"), "award heading")
            body = one(nodes(card, "div", "collapse"), "award body")
            title = button.text().removeprefix("UUS! ")
            anchor = button.attrs.get("id")
            if not title or not anchor or not body.text():
                raise ValueError("Missing award heading or anchor")
            text = body.text()
            links = statute_links(body)
            statute = links[0]
            key = unicodedata.normalize("NFC", unquote(statute))
            special = "erikonkurss" in (section + " " + title).lower()
            deadline = individual_deadline(title + " " + text, year)
            deadline = deadline or section_end or (None if special else end)
            countries = ["EE"] if re.search(
                r"Eesti (?:Vabariigi )?(?:kodakondsus(?:ega|t)|kodanik)\b",
                text,
            ) else []
            categories = ["scholarships"]
            if "PRAKTIKA" in title:
                categories.append("internships")
            evidence = page + "#" + anchor
            is_closed = closed or (regular_closed and not special)
            is_closed |= bool(re.search(
                r"kandideerimine on (?:läbi|lõppenud)", text, re.I
            ))
            if key in records:
                prior = records[key]
                if prior["closed"] != is_closed or (
                    not is_closed and prior["deadline"] != deadline
                ):
                    raise ValueError("Conflicting repeated statute dates")
                active = not is_closed and (
                    not deadline or deadline >= datetime.now(TALLINN)
                )
                if active and (
                    descriptions[key] != normalized(text)
                    or prior["categories"] != categories
                ):
                    raise ValueError("Conflicting repeated statute")
                if evidence not in prior["evidence"]:
                    prior["evidence"].append(evidence)
                for link in links:
                    if link not in prior["evidence"]:
                        prior["evidence"].append(link)
                if section not in prior["tags"]:
                    prior["tags"].append(section)
                if len(title) > len(prior["title"]):
                    prior["title"] = title
                continue
            descriptions[key] = normalized(text)
            records[key] = {
                "page": page, "url": statute, "title": title,
                "summary": award_summary(body), "tags": [cycle, section],
                "categories": categories, "countries": countries,
                "start": start, "deadline": deadline,
                "closed": is_closed,
                "evidence": [evidence, *links],
            }
    if count + faq != len(nodes(main, "div", "card")):
        raise ValueError("Incomplete seasonal inventory")
    if not records:
        # A published calendar can precede the award accordions.
        has_awards = any(
            "paragraph--accordion" in (article.attrs.get("class") or "").split()
            and not any(n.text() == "KKK" for n in nodes(article, "h2"))
            for article in nodes(main, "article")
        )
        if not window or has_awards:
            raise ValueError("Incomplete seasonal inventory")
    print(page, count, "awards,", faq, "FAQs,", len(records), "statutes")
    return list(records.values())


def sitemap_links(client):
    index = client.get(SITEMAP, inventory=True)[0]
    pages = urljoin(SITEMAP, "sitemap-pages.xml")
    if not any(
        n.text == pages
        for n in ElementTree.fromstring(index).iterfind(
            "{*}sitemap/{*}loc"
        )
    ):
        raise ValueError("Missing page sitemap")
    sitemap = client.get(pages, inventory=True)[0]
    missing = False
    for entry in ElementTree.fromstring(sitemap).iterfind("{*}url"):
        location = (entry.findtext("{*}loc") or "").strip()
        if location:
            yield location
        else:
            missing = True
    if missing:
        raise ValueError("Missing page sitemap location")


def overview_links(client):
    overview = client.get(DIRECTORY, inventory=True)[0]
    main = one(nodes(PublisherHTML(overview).root, "main"), "Fund overview")
    malformed = False
    for anchor in nodes(main, "a"):
        href = anchor.attrs.get("href")
        if not href:
            continue
        try:
            yield urljoin(DIRECTORY, href)
        except ValueError:
            malformed = True
    if malformed:
        raise ValueError("Malformed overview link")


def record_failure(client, failures, label, error):
    remaining = client.limiter.collect_until - time.monotonic()
    if client.limiter.retry_at > time.time() + remaining:
        raise error
    reason = str(error) if isinstance(error, RuntimeError) else type(error).__name__
    failures.append(f"{label}: {reason}")


def get_data(client):
    """Read every listed season, including older undated special calls."""
    awards = []
    failures = []
    links = []
    for label, discover in (
        ("sitemap", sitemap_links), ("overview", overview_links)
    ):
        try:
            # extend retains links yielded before a discovery error.
            links.extend(discover(client))
        except Blocked:
            raise
        except (ElementTree.ParseError, ValueError, RuntimeError) as error:
            record_failure(client, failures, label, error)
    seasons = sorted({
        url.split("#")[0] for url in links
        if url.startswith(DIRECTORY + "/stipendiumid/")
    })
    if not seasons and not failures:
        raise ValueError("Missing seasonal directories")
    for page in seasons:
        try:
            awards.extend(parse_inventory(page, client.get(page, True)[0]))
        except Blocked:
            raise
        except (ValueError, RuntimeError) as error:
            record_failure(client, failures, urlsplit(page).path, error)
    if failures:
        raise RuntimeError("Incomplete inventory: " + ", ".join(failures))
    return awards
