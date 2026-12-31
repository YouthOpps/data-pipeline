"""Collect public FMFI opportunities from the faculty's own navigation."""

import datetime
import gzip
import html.parser
import http.client
import io
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree
import zlib
import zoneinfo

from common import http_access
from common import rate_limit
from common import robots

SITE = "https://zona.fmph.uniba.sk/"
MAP = SITE + "mapa-stranky/"


class Budget(rate_limit.RateLimit):
    def __init__(self):
        super().__init__()
        self.physical_gap = 24.4
        self.inventory_gap = 60
        self.inventory_at = 0

    def wait(self, inventory):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            resume = self.inventory_at + self.inventory_gap
            self.retry_at = max(self.retry_at, resume)
        self.explicit_delay = False
        super().wait(inventory, timeout=90)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.finished = now
        gap = max(self.robots_delay, self.physical_gap)
        if self.quota_until > now:
            gap = max(gap, self.quota_interval or 0)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now

    def observe(self, status, headers):
        reset = self.quota_until
        super().observe(status, headers)
        self.quota_until = max(reset, self.quota_until)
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


def youth_url(url):
    """Exclude employee navigation and known grant aliases before transport."""
    parts = urllib.parse.urlsplit(url)
    route = urllib.parse.unquote(parts.path + "?" + parts.query).casefold()
    if "%" in route:
        route = urllib.parse.unquote(route)
    return (
        parts.scheme == "https"
        and parts.netloc == urllib.parse.urlsplit(SITE).netloc
        and not re.search(
            r"pre-zamestnancov|grantove-vyzvy|(?:^|[/=])(?:vega|kega)-2026\b",
            route
        )
    )


class CoverageGap(RuntimeError):
    """The scan finished with unresolved inventory or detail gaps."""


class TLSFailure(RuntimeError):
    """The publisher certificate could not be verified."""


class MissingPage(RuntimeError):
    """A content gap that permits continued collection on this origin."""


class Faculty(http_access.Client):
    """Keep the shared origin and robots checks, including on redirects."""

    def __init__(self, window, budget):
        super().__init__(SITE)
        self.window = window
        self.limiter = budget
        self.pages = {}
        self.documents = {}

    def _request(self, url, inventory):
        self.window.check()
        if not youth_url(url):
            raise robots.Blocked("Destination outside FMFI youth scope")
        limit = self.limiter
        path = urllib.parse.urlsplit(url).path
        request = urllib.request.Request(
            url, headers={"User-Agent": http_access.USER_AGENT}
        )
        for attempt in range(2):
            limit.wait(inventory)
            print("GET", path, attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except urllib.error.HTTPError as error:
                    response = error
                with response:
                    status = response.status
                    headers = response.headers
                    limit.observe(status, headers)
                    if headers.get("cf-mitigated") == "challenge":
                        raise robots.Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        print("Refusal", status, path,
                              "retry_after", bool(headers.get("Retry-After")))
                        raise robots.Blocked(f"HTTP {status} at {path}")
                    body = response.read()
                    if body and headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
            except (http.client.InvalidURL, UnicodeEncodeError) as error:
                raise MissingPage(f"Invalid request path at {path}") from error
            except (OSError, http.client.HTTPException, EOFError,
                    zlib.error) as error:
                reason = getattr(error, "reason", error)
                if isinstance(reason, ssl.SSLCertVerificationError):
                    raise TLSFailure(
                        f"{path}: TLS verification failed"
                    ) from error
                if attempt:
                    message = f"{path}: {type(reason).__name__}"
                    raise MissingPage(message) from error
                continue
            finally:
                limit.complete(inventory)
                print("Completed", limit.finished, "next", limit.retry_at)
            if re.search(
                rb"(?i)(?:<title[^>]*>\s*(?:access denied|just a moment|"
                rb"verify .*human|request blocked|checking your browser)|"
                rb"cf-challenge|/cdn-cgi/challenge-platform/)", body
            ):
                raise robots.Blocked(f"Publisher challenge at {path}")
            if status == 200 and body.startswith(b"%PDF-"):
                self.documents[url] = body
                body = b""
            if self.rules is not None and status in (400, 404, 410, 414):
                raise MissingPage(f"HTTP {status} at {path}")
            if attempt and 500 <= status < 600:
                raise MissingPage(f"HTTP {status} at {path}")
            if attempt or not (status == 429 or 500 <= status < 600):
                return status, headers, body
            print("Retry", status, path)

    def page(self, url, inventory=True):
        self.window.check()
        if not youth_url(url):
            raise robots.Blocked("Destination outside FMFI youth scope")
        self.rules.check(url)
        if url not in self.pages:
            try:
                self.pages[url] = self.get(url, inventory)[0]
            except (robots.Blocked, rate_limit.CollectionStopped, TLSFailure):
                raise
            except RuntimeError as error:
                if not str(error).startswith("HTTP "):
                    raise
                raise MissingPage(str(error)) from error
        return self.pages[url]


def start(client):
    response = client.check_access()
    client.check_robots(response)
    return client.page(MAP)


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


class PublisherHTML(html.parser.HTMLParser):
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



def article(html):
    content = nodes(PublisherHTML(html).root, "article")
    if len(content) != 1 or not content[0].text():
        raise ValueError("Unreadable faculty page")
    return content[0]


def programmes(hubs, records=None):
    """Standing benefits and mobility supported by the faculty pages."""
    if records is None:
        records = {}
    for path, html in hubs.items():
        page = article(html)
        text = page.text()
        url = urllib.parse.urljoin(SITE, path)

        def add(key, title, summary, category="scholarships", local=True):
            records[key] = dict(
                title=title, summary=summary, category=category, url=url,
                host_countries=["SK"] if local else [], deadline=None,
                kind="programme-overview",
            )

        if path.endswith("/skolne-a-poplatky/"):
            title = "Zníženie, resp. odpustenie školného"
            if title not in text or "Žiadosť o zníženie" not in text:
                raise ValueError("Missing fee relief conditions")
            if path.startswith("/studenti-a-studium/"):
                add("tuition-reduction", title,
                    "Students exceeding the standard study duration can "
                    "apply for a tuition reduction or waiver through the "
                    "study or doctoral office. The faculty lists grounds "
                    "for its recommendation when the charge exceeds 70% "
                    "of annual tuition.", "grants")
        elif path.endswith("/erasmus-staz-smt/"):
            if "Mobility" not in text or "motivačný list" not in text:
                raise ValueError("Missing traineeship conditions")
            add("smt", nodes(page, "h1")[0].text(),
                "Students at all levels can apply for an Erasmus+ EU "
                "placement after choosing a host. Apply through Mobility "
                "Online with a motivation letter. The faculty describes "
                "year-round applications and selection in the preceding "
                "summer semester.", "internships", False)
        elif path.endswith("/erasmus-studium-sms/"):
            deadline = labelled_deadline(text, "prihláška bude otvorená")
            if deadline:
                key = f"sms-{deadline[:4]}"
                add(key, nodes(page, "h1")[0].text(),
                    "FMFI Erasmus+ study mobility at a partner university.",
                    local=False)
                records[key]["deadline"] = deadline
    return records


STUDENTS = "/studenti-a-studium/"
DOCTORAL = "/doktorandi-a-doktorandske-studium/"
NOTICES = "/aktuality/novinky/oznamy-pre-studentov/"
CONFERENCE = "/studentska-vedecka-konferencia/"
OPPORTUNITIES = "prilezitosti-a-podujatia/"


def usable_href(href):
    if not href or href.startswith("#"):
        return False
    try:
        target = urllib.parse.urlsplit(urllib.parse.urljoin(SITE, href))
    except ValueError:
        return False
    return target.scheme in ("http", "https") and bool(target.netloc)


def links(page):
    for anchor in nodes(page, "a"):
        href = (anchor.attrs.get("href") or "").strip()
        if usable_href(href):
            yield anchor.text(), href


def navigation_paths(page, gaps, prefixes, required=()):
    """Only valid faculty links establish coverage of a navigation path."""
    paths = set()
    malformed = set()
    for anchor in nodes(page, "a"):
        href = (anchor.attrs.get("href") or "").strip()
        if usable_href(href):
            url = urllib.parse.urljoin(SITE, href)
            if not youth_url(url):
                continue
            path = urllib.parse.urlsplit(url).path
            destinations = paths
        else:
            # A broken authority can still identify a missing path.
            raw = href.partition("?")[0].partition("#")[0]
            path = re.sub(r"^(?:https?:)?//[^/]*", "", raw, flags=re.I)
            destinations = malformed
        if path in required or path.startswith(prefixes):
            destinations.add(path)
    gaps.extend(f"Malformed navigation link {path}"
                for path in sorted(malformed - paths))
    return paths


def routes(sitemap, gaps):
    """Select published student and doctoral navigation."""
    required = {
        STUDENTS, DOCTORAL, NOTICES, CONFERENCE,
        STUDENTS + OPPORTUNITIES, DOCTORAL + OPPORTUNITIES,
        STUDENTS + "stipendia/", STUDENTS + "skolne-a-poplatky/",
        DOCTORAL + "skolne-a-poplatky/",
        DOCTORAL + "legislativa-a-tlaciva/",
    }
    prefixes = (
        STUDENTS + "mobility/", DOCTORAL + "referat-",
        STUDENTS + "legislativa-",
        "/sluzby-a-administrativa/fakultne-predpisy/",
    )
    hubs = navigation_paths(article(sitemap), gaps, prefixes, required)
    if required - hubs:
        gaps.append("Incomplete faculty site map")
    if not any(path.startswith(STUDENTS + "mobility/") for path in hubs):
        gaps.append("Missing mobility navigation")
    hubs.add(STUDENTS + "studijne-oddelenie/")
    return sorted(hubs)


def feed_items(html, client):
    root = PublisherHTML(html).root
    for link in nodes(root, "link"):
        if link.attrs.get("type") == "application/rss+xml":
            href = link.attrs.get("href")
            if not href:
                raise ValueError("Missing RSS link")
            url = urllib.parse.urljoin(SITE, href)
            channel = xml.etree.ElementTree.fromstring(client.page(url))
            items = channel.findall("./channel/item")
            print("RSS items", len(items))
            return [(item.findtext("title"), item.findtext("link"),
                     item.findtext("description", "")) for item in items]
    return []


def inventory(page, pager, entries):
    """Check each advertised range, counting cards before alias removal."""
    pagers = nodes(page, class_name="news-list-browse")
    if pagers:
        # The study office has a separate, unpaginated notice above the list.
        sections = [n for n in page.walk() if pagers[pager] in nodes(n)]
        page = sections[-2]
    cards = nodes(page, class_name="news-header-list-container")
    if not cards:
        cards = nodes(page, class_name="news-list-item")
    for card in cards:
        # Select the notice before validation so a share link cannot replace it.
        anchors = nodes(card, "a")
        if not anchors:
            continue
        anchor = next((a for a in anchors if a.text()), anchors[0])
        href = (anchor.attrs.get("href") or "").strip()
        if not usable_href(href):
            continue
        title = anchor.text()
        excerpt = card.text()
        if title or excerpt:
            entries.append((title or excerpt, href, excerpt))
    if len(entries) != len(cards):
        raise ValueError("Missing notice link or title")
    if not pagers:
        if not cards and "žiadne správy" not in page.text().casefold():
            raise ValueError("No readable notice inventory")
        return 1, len(entries), None
    match = re.search(r"od (\d+) do (\d+) z (\d+)", pagers[pager].text())
    if not match:
        raise ValueError("Unrecognised notice range")
    first, last, total = map(int, match.groups())
    if first < 1 or last > total or len(cards) != last - first + 1:
        raise ValueError("Incomplete notice page")
    following = next((href for title, href in links(pagers[pager])
                      if "ďalšie" in title.casefold()), None)
    if (last < total) != bool(following):
        raise ValueError("Missing or unexpected continuation")
    return first, total, following


def active_pager(page, path):
    pagers = nodes(page, class_name="news-list-browse")
    if path != NOTICES:
        return 0
    active = []
    for index, pager in enumerate(pagers):
        section = next((n for n in nodes(page, class_name="csc-default")
                        if pager in nodes(n)), None)
        if section is None:
            raise ValueError("Unrecognised student notice section")
        if "neaktuálne oznamy" not in section.text().casefold():
            active.append(index)
    if len(active) != 1:
        raise ValueError("Ambiguous student notice navigation")
    return active[0]


def card_ids(entries):
    """Compare article aliases by slug and other cards by destination."""
    identities = []
    for title, href, excerpt in entries:
        url = urllib.parse.urldefrag(urllib.parse.urljoin(SITE, href)).url
        route = urllib.parse.urlsplit(url).path.rstrip("/")
        if "/article/" in route:
            identities.append((urllib.parse.urlsplit(url).netloc,
                               route.rsplit("/article/", 1)[-1]))
        else:
            identities.append((url, title, excerpt))
    return identities


def archive(client, path, gaps):
    """Follow advertised pages around gaps and validate the final ranges."""
    root = urllib.parse.urljoin(SITE, path)
    previous = None
    partial = []
    for scan in range(2):
        first_alias = None
        pending = [root]
        seen = set()
        missing = []
        retried = set()
        ranges = {}
        next_pages = {}
        while pending or missing:
            if not pending:
                pending, missing = missing, []
                retried.update(pending)
            while pending:
                url = pending.pop(0)
                seen.add(url)
                batch = []
                try:
                    page = article(client.page(url))
                    index = active_pager(page, path)
                    pagers = nodes(page, class_name="news-list-browse")
                    if pagers:
                        for title, href in links(pagers[index]):
                            link = urllib.parse.urljoin(url, href)
                            target = urllib.parse.urldefrag(link).url
                            if not youth_url(target):
                                continue
                            route = urllib.parse.urlsplit(target).path
                            if route == path + "browse/0/":
                                first_alias = target
                            if target in seen or target in pending:
                                continue
                            if "ďalšie" in title.casefold():
                                pending.insert(0, target)
                            elif re.fullmatch(
                                path + r"browse/[1-9]\d*/", route
                            ):
                                pending.append(target)
                    first, total, following = inventory(page, index, batch)
                except (MissingPage, ValueError, LookupError) as error:
                    print("Notice gap", urllib.parse.urlsplit(url).path,
                          type(error).__name__)
                    partial.extend(batch)
                    if url in retried:
                        gaps.append(urllib.parse.urlsplit(url).path)
                    else:
                        missing.append(url)
                        client.pages.pop(url, None)
                    continue
                print(path, first, len(batch), total)
                ranges[url] = (first, total, batch)
                if following:
                    link = urllib.parse.urljoin(url, following)
                    next_pages[url] = urllib.parse.urldefrag(link).url
        entries = []
        totals = []
        identities = []
        locations = {}
        overlap = 0
        cursor = root
        visited = set()
        while cursor in ranges and cursor not in visited:
            first, total, batch = ranges[cursor]
            if first != len(entries) + 1:
                print("Notice range gap", path, len(entries) + 1, first)
                break
            visited.add(cursor)
            totals.append(total)
            page_range = (first, first + len(batch) - 1)
            for identity in card_ids(batch):
                prior = locations.setdefault(identity, page_range)
                if prior != page_range:
                    print("Overlapping notice", path, prior, page_range)
                    overlap += 1
                identities.append(identity)
            entries.extend(batch)
            cursor = next_pages.get(cursor)
        complete = (bool(totals) and cursor is None and visited == ranges.keys()
                    and len(entries) == totals[-1])
        print("Archive", path, "pages", len(visited), "cards", len(entries),
              "totals", sorted(set(totals)), "overlap", overlap)
        if complete and not overlap:
            if len(set(totals)) == 1:
                return entries
            # A stale first-page count needs a stable, complete continuation.
            if len(set(totals[1:])) == 1 and previous == identities:
                confirmed = not first_alias and totals[0] < totals[-1]
                if first_alias:
                    batch = []
                    try:
                        alias = article(client.page(first_alias))
                        first, count, following = inventory(
                            alias, active_pager(alias, path), batch
                        )
                    except (MissingPage, ValueError, LookupError) as error:
                        print("First page alias unavailable", path, error)
                        entries.extend(batch)
                    else:
                        target = urllib.parse.urldefrag(
                            urllib.parse.urljoin(first_alias, following or "")
                        ).url
                        print("First page alias", path, "total", count)
                        confirmed = (
                            first == 1 and count == totals[-1]
                            and card_ids(batch) == card_ids(ranges[root][2])
                            and target == next_pages[root]
                        )
                        if not confirmed:
                            print("First page alias disagrees", path)
                            entries.extend(batch)
                if confirmed:
                    print("Stable archive with differing root count", path)
                    return entries
                print("Unresolved root count or first-page conflict", path)
            elif scan:
                print("Changed identities or inconsistent continuation", path)
            previous = identities
        partial.extend(entry for url, (_, _, batch) in ranges.items()
                       if url not in visited for entry in batch)
        if len(ranges) != len(seen) or scan:
            gaps.append(path)
            return entries + partial
        # A failed refresh must still check details known from the first scan.
        partial.extend(entries)
        print("Changed notice ranges, refreshing", path)
        for url in seen:
            client.pages.pop(url, None)


def code_link(hubs):
    """The doctoral regulations link directly to the faculty code."""
    urls = {
        urllib.parse.urljoin(SITE, href)
        for path, html in hubs.items() if "legislativa" in path
        for title, href in links(article(html))
        if "štipendijný poriadok" in title.casefold()
        and href.lower().endswith(".pdf")
    }
    if len(urls) != 1:
        raise ValueError("Missing or ambiguous faculty scholarship code")
    return urls.pop()


TOPICS = {
    "scholarships": r"štipend|stipend|scholarship|erasmus|mobilit|"
                    r"študijné pobyt",
    "internships": r"stáž|internship|traineeship",
    "jobs": r"brigád|lektor|pracovn[áé] ponuk|job offer|hľadáme|ponuka práce",
    "training": r"workshop|školenie|\bkurz|letná škola|science talks|"
                r"seminár|denné tábory|exkurzie do firiem|nový predmet|"
                r"študenti pomáhajú študentom|dotazník pre študentov",
    "competitions": r"súťaž|študentská vedecká konferencia|začína.*pohár",
    "grants": r"grant|výzva|výzvy|call for applications|financovanie",
}
APPLICATION = re.compile(
    r"prihlás|prihláš|podávani|podanie|žiadosť|žiadost[ií]|"
    r"registráci|uchádzač|application|deadline|uzávierk", re.I
)
MONTHS = (
    "január", "február", "marec", "apríl", "máj", "jún", "júl",
    "august", "september", "október", "november", "december",
)
MONTH_FORMS = (
    "januára", "februára", "marca", "apríla", "mája", "júna", "júla",
    "augusta", "septembra", "októbra", "novembra", "decembra",
)
MONTH_NUMBERS = {
    word: index for names in (MONTHS, MONTH_FORMS)
    for index, word in enumerate(names, 1)
}
DEADLINE = re.compile(
    r"(?:do|deadline|uzávierka|najneskôr|termín)\s*:?\s*"
    r"(\d{1,2})\s*\.\s*(?:(\d{1,2})\s*\.|"
    r"(" + "|".join(MONTH_NUMBERS) + r"))\s*(\d{4})"
    r"(?:\s*(?:,|o|do|v čase)?\s*(\d{1,2})[:.](\d{2})"
    r"(?:\s*hod\.?)?)?", re.I
)


def labelled_deadline(text, label):
    pattern = re.escape(label) + r"\s*:?\s*" + DEADLINE.pattern
    match = re.search(pattern, text, re.I)
    return application_deadline(match) if match else None


def application_deadline(match):
    day, number, word, year, hour, minute = match.groups()
    month = int(number) if number else MONTH_NUMBERS[word.lower()]
    closing = datetime.date(int(year), month, int(day))
    if hour is None:
        return closing.isoformat()
    clock = datetime.time(int(hour), int(minute))
    zone = zoneinfo.ZoneInfo("Europe/Bratislava")
    return datetime.datetime.combine(closing, clock, zone).isoformat()


def category(title):
    for name, pattern in TOPICS.items():
        if re.search(pattern, title, re.I):
            return name
    return None


def notice_url(href):
    url = urllib.parse.urldefrag(urllib.parse.urljoin(SITE, href)).url
    parts = urllib.parse.urlsplit(url)
    if parts.netloc != urllib.parse.urlsplit(SITE).netloc:
        return None
    # RSS advertises the same public article paths with HTTP URLs.
    url = parts._replace(scheme="https").geturl()
    return url if youth_url(url) else None


def notice_summary(name, text):
    """Describe the offer using its programme category and audience."""
    offers = {
        "grants": "funding call", "scholarships": "scholarship or mobility",
        "training": "training programme", "jobs": "job opportunity",
        "internships": "internship", "competitions": "competition",
    }
    audience = []
    for term, group in (("študent", "students"),
                        ("doktorand", "doctoral students"),
                        ("absolvent", "graduates")):
        if term in text.casefold():
            audience.append(group)
    if audience:
        return f"FMFI notice on {offers[name]} for {' and '.join(audience)}."
    return f"FMFI notice on {offers[name]}."


def notice(title, url, page):
    """Use only the faculty's own call text and explicit application dates."""
    text = page.text()
    name = category(title) or category(text)
    if re.search(r"pre deti zamestnancov", text, re.I):
        return None
    course = "Inovácie a podnikanie v prírodných a technických vedách"
    if (course in text and "celofakultný výberový predmet" in text
            and "zapísať" in text):
        return urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1], dict(
            title=course, url=url, category="training", deadline=None,
            summary="FMFI announced an elective in innovation and "
                    "entrepreneurship for students across Comenius "
                    "University. It explores practical uses for scientific "
                    "ideas and technical solutions. Current enrollment "
                    "dates are unconfirmed.",
            kind="programme-overview", host_countries=["SK"],
        )
    if "výberový predmet" in text and "zapísať" in text:
        name = "training"
    closed = bool(re.search(
        r"prihlasovanie (?:je )?ukončené|výzva (?:je )?uzavretá", text, re.I
    ))
    if closed and re.search(
        r"opäť otvoren|znovu otvoren|predĺžen[áýé]|obnoven[áýé]", text, re.I
    ):
        raise ValueError("Conflicting closure and reopening")
    if not name or RESULT.search(title):
        return None
    if (not closed and name != "jobs" and not APPLICATION.search(text)
            and "zapísať" not in text):
        return None
    dates = set()
    for paragraph in page.walk():
        if paragraph.tag not in ("p", "li", "td"):
            continue
        line = paragraph.text()
        if APPLICATION.search(line) or re.search(
            r"výzva .*otvorená do|zapísať", line, re.I
        ):
            for match in DEADLINE.finditer(line):
                dates.add(application_deadline(match))
    if len(dates) > 1:
        raise ValueError("Ambiguous application windows")
    deadline = next(iter(dates)) if len(dates) == 1 else None
    if not closed and name != "jobs" and not deadline and not re.search(
        r"prihlás|prihláš|podávani|podanie|application|registráci|zapísať",
        text, re.I
    ):
        return None
    key = urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1]
    if key == "lektori-it-a-stem-vzdelavania":
        key = "stem-job"
        name = "jobs"
    elif key == "narodny-stipendijny-program-vyzva-3":
        key = "nsp-october-2026"
    elif key.startswith("vyzva-na-podavanie-ziadosti-o-jednorazove-"):
        if "2026/2027" in text or "2026/27" in text:
            key = "extraordinary-2026"
    elif key.startswith("eset-science-talks-serge-haroche"):
        key = "science-talk"
    return key, dict(
        title=title, url=url, category=name, deadline=deadline, closed=closed,
        summary=notice_summary(name, text), source_url=url,
        host_countries=[], kind="opportunity",
    )


RESULT = re.compile(
    r"výsledky|laureát|úspech|odovzdala ocenen|víťaz|vyhral|vyhrali|"
    r"uspe[ls]|úspešn|nominovaní študenti|zvíťazil|získal|bodoval", re.I
)


def local_today():
    zone = zoneinfo.ZoneInfo("Europe/Bratislava")
    return datetime.datetime.now(zone).date()


def notice_date(title, excerpt):
    """Use only the calendar date printed immediately after the card title."""
    match = re.match(
        re.escape(title) + r"\s+(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\b",
        excerpt
    )
    if match:
        day, month, year = map(int, match.groups())
        try:
            return datetime.date(year, month, day).isoformat()
        except ValueError:
            return None
    return None


def collect_notices(client, entries, records, gaps):
    candidates = {}
    for title, href, excerpt in entries:
        if not title or not href or not href.strip():
            gaps.append("Missing notice title or destination")
            continue
        try:
            url = notice_url(href)
        except ValueError:
            gaps.append("Malformed notice destination")
            continue
        edition = re.search(
            r"STUD_konkurzy_(\d{4})(\d{4})\.docx$",
            urllib.parse.unquote(href), re.I
        )
        if edition and int(edition[2]) < local_today().year:
            print("Historical mobility edition", title)
            continue
        if not url or RESULT.search(title) or not (
            category(title) or APPLICATION.search(title)
            or re.search(r"uzávierk|výzva|podávanie žiadostí|hľadáme",
                         excerpt, re.I)
        ):
            continue
        slug = urllib.parse.urlsplit(url).path.rsplit("/article/", 1)[-1]
        candidates.setdefault(slug, {}).setdefault(url, (title, excerpt))
    conflicts = set()
    for attempt in range(2):
        for slug, aliases in list(candidates.items()):
            client.window.check()
            for url, (title, excerpt) in aliases.items():
                try:
                    html = client.page(url, inventory=False)
                    if url.lower().endswith(".pdf"):
                        page = pdf_notice(client.documents.get(url))
                        if add_visit(records, url, page.text(),
                                     notice_date(title, excerpt)):
                            break
                    else:
                        page = article(html)
                    result = notice(title, url, page)
                except (robots.Blocked, rate_limit.CollectionStopped,
                        TLSFailure):
                    raise
                except Exception as error:
                    print("Notice gap", urllib.parse.urlsplit(url).path,
                          type(error).__name__)
                    client.pages.pop(url, None)
                    client.documents.pop(url, None)
                    continue
                if result:
                    key, record = result
                    record["published_at"] = notice_date(title, excerpt)
                    if key in records and records[key] != record:
                        gaps.append(f"Conflicting opportunity {key}")
                        conflicts.add(key)
                        del records[key]
                    elif key not in conflicts:
                        records[key] = record
                break
            else:
                continue
            del candidates[slug]
    for urls in candidates.values():
        gaps.append(urllib.parse.urlsplit(next(iter(urls))).path)


def read_hubs(client, paths, hubs, gaps, records):
    pending = list(paths)
    for attempt in range(2):
        failed = []
        for path in pending:
            url = urllib.parse.urljoin(SITE, path)
            try:
                html = client.page(url)
                article(html)
            except (MissingPage, ValueError, LookupError) as error:
                print("Faculty gap", path, error)
                client.pages.pop(url, None)
                failed.append(path)
                continue
            hubs[path] = html
            try:
                programmes({path: html}, records)
                if path == CONFERENCE:
                    add_conference(records, article(html))
            except (ValueError, IndexError) as error:
                gaps.append(f"{path}: {error}")
        pending = failed
    gaps.extend(pending)


def get_data(client, records=None):
    if records is None:
        records = {}
    sitemap = start(client) if client.rules is None else client.page(MAP)
    gaps = []
    entries = []
    try:
        entries = feed_items(sitemap, client)
    except (MissingPage, xml.etree.ElementTree.ParseError, ValueError,
            LookupError) as error:
        gaps.append(str(error))
    hubs = {}
    read_hubs(client, routes(sitemap, gaps), hubs, gaps, records)
    scholarship = STUDENTS + "stipendia/"
    if scholarship in hubs:
        paths = navigation_paths(
            article(hubs[scholarship]), gaps, (scholarship,)
        )
        read_hubs(client, sorted(paths - hubs.keys()), hubs, gaps, records)
    for path, html in hubs.items():
        client.window.check()
        page = article(html)
        if path in (STUDENTS, DOCTORAL, NOTICES) or path.endswith(
            OPPORTUNITIES
        ):
            try:
                entries.extend(archive(client, path, gaps))
            except (ValueError, IndexError) as error:
                gaps.append(f"{path}: {error}")
        if path == NOTICES:
            continue
        if path in (STUDENTS, DOCTORAL):
            for section in nodes(page, class_name="csc-default"):
                if not nodes(section, class_name="news-list-browse"):
                    entries.extend((title, href, section.text())
                                   for title, href in links(section) if title)
        else:
            entries.extend((title, href, title) for title, href in links(page)
                           if title and "/article/" in href)
        if path == CONFERENCE:
            for _, href in links(page):
                base = STUDENTS + "studentska-vedecka-konferencia/"
                if href.startswith(base) and (
                    "konferencny-system" not in href
                ):
                    try:
                        url = urllib.parse.urljoin(SITE, href)
                        article(client.page(url, inventory=False))
                    except (MissingPage, ValueError, LookupError) as error:
                        route = urllib.parse.urlsplit(href).path
                        print("Conference gap", route, error)
                        gaps.append(route)
    collect_notices(client, entries, records, gaps)
    try:
        code = code_link(hubs)
        client.page(code, inventory=False)
        add_regulations(records, code, client.documents.get(code))
    except (robots.Blocked, rate_limit.CollectionStopped, TLSFailure):
        raise
    except (MissingPage, ValueError, LookupError) as error:
        gaps.append(str(error))
    except Exception as error:
        gaps.append(f"Scholarship code: {type(error).__name__}")
    if gaps:
        raise CoverageGap("Incomplete FMFI inventory: " + ", ".join(gaps))
    return records


def add_regulations(records, url, document):
    """Match supported programme headings against actual document pages."""
    if not document:
        raise ValueError("Missing scholarship regulations")
    import pypdf

    pages = [
        " ".join(page.extract_text().split())
        for page in pypdf.PdfReader(io.BytesIO(document)).pages
    ]
    mechanisms = (
        ("social", "Priznávanie sociálneho štipendia",
         "Means-tested monthly support for eligible full-time students in "
         "the first two study cycles. Residence or qualifying protection "
         "and study duration conditions apply."),
        ("field", "Priznávanie odborového štipendia",
         "Funding for full-time students in annually designated fields. "
         "Selection depends on the cohort and academic results."),
        ("merit", "Priznávanie prospechového štipendia",
         "Full-time merit award based on grades, ranking and credits. "
         "Usually automatic. The October 15 application exception concerns "
         "first-year master’s students with an external bachelor’s degree."),
        ("achievement", "Priznávanie mimoriadneho štipendia",
         "Discretionary award for exceptional study, research, art or sport "
         "achievements. The faculty can award it without an application."),
        ("pregnancy", "Priznávanie tehotenského štipendia",
         "Support from 27 weeks before expected delivery for students "
         "with permanent Slovak residence who lack entitlement to the "
         "statutory pregnancy benefit. Apply through the rector’s office."),
        ("own-oneoff", "Jednorazové štipendium",
         "One-off faculty funding for exceptional work or representation "
         "by students and eligible recent graduates. The dean decides."),
        ("social-support", "Sociálna podpora",
         "Discretionary one-off or regular faculty support for students "
         "in exceptional circumstances or with qualifying disabilities. "
         "Apply in writing through the study office."),
        ("doctoral", "Poskytovanie doktorandského štipendia",
         "Monthly support for full-time doctoral students within standard "
         "study duration who have no prior doctorate. Payment pauses for "
         "study interruption and ends by the 48th stipend."),
    )
    missing = []
    for key, title, summary in mechanisms:
        heading = re.compile(r"Čl\.\s*\d+\s+" + re.escape(title), re.I)
        indexes = [i for i, page in enumerate(pages, 1)
                   if heading.search(page)]
        if not indexes:
            missing.append(key)
            continue
        records[key] = dict(
            title=title, url=f"{url}#page={indexes[-1]}",
            category="scholarships", deadline=None, summary=summary,
            host_countries=["SK"], kind="programme-overview",
        )

    if missing:
        raise ValueError("Unverified mechanisms " + ", ".join(missing))


def add_conference(records, page):
    """The first required submission closes before the paper deadline."""
    text = page.text()
    closing = labelled_deadline(text, "Predregistrácia príspevkov")
    submission = labelled_deadline(text, "Odovzdávanie príspevkov")
    if not closing or not submission:
        raise ValueError("Unverified conference application windows")
    if submission[:10] < closing[:10]:
        raise ValueError("Inconsistent conference dates")
    year = closing[:4]
    # On the same day an explicit time precedes an end-of-day cutoff.
    deadline = closing
    if submission[:10] == closing[:10] and len(submission) > 10:
        if len(closing) == 10 or submission < closing:
            deadline = submission
    records[f"svk-{year}"] = dict(
        title=f"Študentská vedecká konferencia FMFI {year}",
        url=urllib.parse.urljoin(SITE, CONFERENCE), category="competitions",
        summary="FMFI student research competition for bachelor’s, master’s "
                "and doctoral students in mathematics, physics, informatics "
                f"and teaching. Pre-register by {closing} and "
                f"submit the paper by {submission}.",
        host_countries=["SK"], deadline=deadline,
        kind="opportunity",
    )


def pdf_notice(document):
    """Retain page boundaries for the same application checks as HTML."""
    if not document:
        raise ValueError("Missing notice PDF")
    import pypdf

    page = Node("article")
    for item in pypdf.PdfReader(io.BytesIO(document)).pages:
        text = " ".join(item.extract_text().split())
        if text:
            paragraph = Node("p")
            paragraph.children.append(text)
            page.children.append(paragraph)
    if not page.children:
        raise ValueError("Unreadable notice PDF")
    return page


def add_visit(records, url, text, published_at):
    """The incubator advertises visits, with dates set separately."""
    title = "Exkurzie do firiem vo VP UK pre študentov UK"
    if title not in text or "Inkubátor VP UK" not in text:
        return False
    records["vp-uk-company-visits"] = dict(
        title=title, url=url, category="training", deadline=None,
        published_at=published_at,
        summary="The Comenius University Science Park incubator described "
                "student visits to companies and startups to discuss "
                "entrepreneurship. The notice directs students to its "
                "calendar. No current visit dates are confirmed.",
        host_countries=["SK"], kind="programme-overview",
    )
    return True
