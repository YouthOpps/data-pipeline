"""Collect public FMFI opportunities from the faculty's own navigation."""

from datetime import date
import gzip
from http.client import HTTPException
from io import BytesIO
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.request import Request
from xml.etree import ElementTree

from pypdf import PdfReader

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked

SITE = "https://zona.fmph.uniba.sk/"
MAP = SITE + "mapa-stranky/"


class Budget(RateLimit):
    def __init__(self):
        super().__init__()
        self.physical_gap = 24.4
        self.inventory_gap = 60
        self.inventory_at = 0
        self.collect_until = float("inf")

    def wait(self, inventory):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            resume = self.inventory_at + self.inventory_gap
            self.retry_at = max(self.retry_at, resume)
        self.explicit_delay = False
        super().wait(inventory)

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
            if _retry_delay(headers.get("Retry-After")) is None:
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
    parts = urlsplit(url)
    route = unquote(parts.path + "?" + parts.query).casefold()
    if "%" in route:
        route = unquote(route)
    return (
        parts.scheme == "https" and parts.netloc == urlsplit(SITE).netloc
        and not re.search(
            r"pre-zamestnancov|grantove-vyzvy|(?:^|[/=])(?:vega|kega)-2026\b",
            route
        )
    )


class Faculty(Client):
    """Keep the shared origin and robots checks, including on redirects."""

    def __init__(self):
        super().__init__(SITE)
        self.limiter = Budget()
        self.pages = {}
        self.documents = {}

    def _request(self, url, inventory):
        if not youth_url(url):
            raise Blocked("Destination outside FMFI youth scope")
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            limit.wait(inventory)
            print("GET", path, attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(
                        reason, ssl.SSLCertVerificationError
                    ):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    limit.observe(status, headers)
                    if status in (401, 403, 451):
                        challenge = headers.get("cf-mitigated") == "challenge"
                        print("Refusal", status, path, "challenge", challenge,
                              "retry_after", bool(headers.get("Retry-After")))
                        raise Blocked(f"HTTP {status} at {path}")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
            finally:
                limit.complete(inventory)
                print("Completed", limit.finished, "next", limit.retry_at)
            if headers.get("cf-mitigated") == "challenge" or re.search(
                rb"(?i)(?:<title[^>]*>\s*(?:access denied|just a moment|"
                rb"verify .*human|request blocked|checking your browser)|"
                rb"cf-challenge|/cdn-cgi/challenge-platform/)", body
            ):
                raise Blocked(f"Publisher challenge at {path}")
            if status == 200 and body.startswith(b"%PDF-"):
                self.documents[url] = body
                body = b""
            if attempt or not (status == 429 or 500 <= status < 600):
                return status, headers, body
            print("Retry", status, path)

    def page(self, url, inventory=True):
        if not youth_url(url):
            raise Blocked("Destination outside FMFI youth scope")
        self.rules.check(url)
        if url not in self.pages:
            self.pages[url] = self.get(url, inventory)[0]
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



def article(html):
    content = nodes(PublisherHTML(html).root, "article")
    if len(content) != 1 or not content[0].text():
        raise ValueError("Unreadable faculty page")
    return content[0]


def programmes(hubs):
    """Standing benefits and mobility supported by the faculty pages."""
    records = {}
    for path, html in hubs.items():
        page = article(html)
        text = page.text()
        url = urljoin(SITE, path)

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
            match = re.search(
                r"prihláška bude otvorená do\s+(\d+)\s*\.\s*(\d+)"
                r"\s*\.\s*(\d{4})", text, re.I
            )
            if match:
                day, month, year = map(int, match.groups())
                deadline = date(year, month, day).isoformat()
                key = f"sms-{year}"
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


def links(page):
    for anchor in nodes(page, "a"):
        href = anchor.attrs.get("href")
        if href:
            yield anchor.text(), href


def routes(sitemap):
    """Select published student and doctoral navigation."""
    paths = {urlsplit(href).path for _, href in links(article(sitemap))
             if youth_url(urljoin(SITE, href))}
    required = {
        STUDENTS, DOCTORAL, NOTICES, CONFERENCE,
        STUDENTS + OPPORTUNITIES, DOCTORAL + OPPORTUNITIES,
        STUDENTS + "stipendia/", STUDENTS + "skolne-a-poplatky/",
        DOCTORAL + "skolne-a-poplatky/",
        DOCTORAL + "legislativa-a-tlaciva/",
    }
    if required - paths:
        raise ValueError("Incomplete faculty site map")
    mobility = {x for x in paths if x.startswith(STUDENTS + "mobility/")}
    if not mobility:
        raise ValueError("Missing mobility navigation")
    hubs = required | mobility | {
        x for x in paths if x.startswith((
            DOCTORAL + "referat-", STUDENTS + "legislativa-",
            "/sluzby-a-administrativa/"
            "fakultne-predpisy/"
        ))
    }
    hubs.add(STUDENTS + "studijne-oddelenie/")
    return sorted(hubs)


def feed_items(html, client):
    root = PublisherHTML(html).root
    for link in nodes(root, "link"):
        if link.attrs.get("type") == "application/rss+xml":
            url = urljoin(SITE, link.attrs["href"])
            channel = ElementTree.fromstring(client.page(url))
            items = channel.findall("./channel/item")
            print("RSS items", len(items))
            return [(item.findtext("title"), item.findtext("link"),
                     item.findtext("description", "")) for item in items]
    return []


def inventory(page, expected, pager=0):
    """Check each advertised range, counting cards before alias removal."""
    pagers = nodes(page, class_name="news-list-browse")
    if pagers:
        # The study office has a separate, unpaginated notice above the list.
        sections = [n for n in page.walk() if pagers[pager] in nodes(n)]
        page = sections[-2]
    cards = nodes(page, class_name="news-header-list-container")
    if not cards:
        cards = nodes(page, class_name="news-list-item")
    entries = []
    for card in cards:
        anchors = list(links(card))
        if not anchors:
            raise ValueError("Missing notice link")
        title, href = next(((t, h) for t, h in anchors if t), anchors[0])
        entries.append((title or card.text(), href, card.text()))
    if not pagers:
        if not cards and "žiadne správy" not in page.text().casefold():
            raise ValueError("No readable notice inventory")
        return entries, None, len(entries)
    match = re.search(r"od (\d+) do (\d+) z (\d+)", pagers[pager].text())
    if not match:
        raise ValueError("Unrecognised notice range")
    first, last, total = map(int, match.groups())
    if first != expected or last > total or len(cards) != last - first + 1:
        raise ValueError("Incomplete notice page")
    following = next((href for title, href in links(pagers[pager])
                      if "ďalšie" in title.casefold()), None)
    if (last < total) != bool(following):
        raise ValueError("Missing or unexpected continuation")
    return entries, following, total


def archive(client, path, html):
    seen = {path}
    entries = []
    count = None
    while True:
        batch, following, total = inventory(article(html), len(entries) + 1)
        if count is not None and count != total:
            print("Updated notice total", count, total)
        count = total
        entries.extend(batch)
        print(path, len(batch), len(entries), total)
        if not following:
            if len(entries) != count:
                raise ValueError("Incomplete notice inventory")
            return entries
        if following in seen:
            raise ValueError("Repeated notice page")
        seen.add(following)
        html = client.page(urljoin(SITE, following))


def code_link(hubs):
    """The doctoral regulations link directly to the faculty code."""
    urls = {
        urljoin(SITE, href)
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
    r"(" + "|".join(MONTH_NUMBERS) + r"))\s*(\d{4})", re.I
)


def category(title):
    for name, pattern in TOPICS.items():
        if re.search(pattern, title, re.I):
            return name
    return None


def notice_url(href):
    url = urldefrag(urljoin(SITE, href)).url
    parts = urlsplit(url)
    if parts.netloc != urlsplit(SITE).netloc:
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
        return urlsplit(url).path.rstrip("/").split("/")[-1], dict(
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
    if not name or (name != "jobs" and not APPLICATION.search(text)
                    and "zapísať" not in text):
        return None
    if RESULT.search(title):
        return None
    if re.search(r"prihlasovanie (?:je )?ukončené|výzva (?:je )?uzavretá",
                 text, re.I):
        return None
    dates = set()
    for paragraph in page.walk():
        if paragraph.tag not in ("p", "li", "td"):
            continue
        line = paragraph.text()
        if APPLICATION.search(line) or re.search(
            r"výzva .*otvorená do|zapísať", line, re.I
        ):
            for day, number, word, year in DEADLINE.findall(line):
                month = int(number) if number else MONTH_NUMBERS[word.lower()]
                dates.add(date(int(year), month, int(day)).isoformat())
    if len(dates) > 1:
        raise ValueError("Ambiguous application windows")
    deadline = next(iter(dates), None)
    if not deadline and re.search(
        r"zostávajú už iba dva týždne", text, re.I
    ):
        # A relative window is not an absolute closing date.
        published = re.search(
            r"(\d+)\.\s*(\d+)\.\s*(\d{4})\s+\d+\.\d+\s+hod", text
        )
        if published:
            issued = date(*map(int, reversed(published.groups())))
            if (date.today() - issued).days > 14:
                return None
    if name != "jobs" and not deadline and not re.search(
        r"prihlás|prihláš|podávani|podanie|application|registráci|zapísať",
        text, re.I
    ):
        return None
    key = urlsplit(url).path.rstrip("/").split("/")[-1]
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
        title=title, url=url, category=name, deadline=deadline,
        summary=notice_summary(name, text), source_url=url,
        host_countries=[], kind="opportunity",
    )


RESULT = re.compile(
    r"výsledky|laureát|úspech|odovzdala ocenen|víťaz|vyhral|vyhrali|"
    r"uspe[ls]|úspešn|nominovaní študenti|zvíťazil|získal|bodoval", re.I
)


def notice_date(title, excerpt):
    """Use only the calendar date printed immediately after the card title."""
    match = re.match(
        re.escape(title) + r"\s+(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\b",
        excerpt
    )
    if match:
        day, month, year = map(int, match.groups())
        try:
            return date(year, month, day).isoformat()
        except ValueError:
            return None
    return None


def collect_notices(client, entries, records):
    seen = set()
    for title, href, excerpt in entries:
        if not title or not href:
            raise ValueError("Missing notice title or destination")
        url = notice_url(href)
        edition = re.search(
            r"STUD_konkurzy_(\d{4})(\d{4})\.docx$", unquote(href), re.I
        )
        if edition and int(edition[2]) < date.today().year:
            print("Historical mobility edition", title)
            continue
        if not url or RESULT.search(title) or not (
            category(title) or APPLICATION.search(title)
            or re.search(r"uzávierk|výzva|podávanie žiadostí|hľadáme",
                         excerpt, re.I)
        ):
            continue
        slug = urlsplit(url).path.rsplit("/article/", 1)[-1]
        if slug in seen:
            continue
        seen.add(slug)
        if url.lower().endswith(".pdf"):
            client.page(url, inventory=False)
            page = pdf_notice(client.documents.get(url))
            published_at = notice_date(title, excerpt)
            if add_visit(records, url, page.text(), published_at):
                continue
        else:
            page = article(client.page(url, inventory=False))
        result = notice(title, url, page)
        if result:
            key, record = result
            record["published_at"] = notice_date(title, excerpt)
            if key in records and records[key]["url"] != url:
                raise ValueError("Conflicting opportunity identities")
            records[key] = record


def get_data(client):
    sitemap = start(client) if client.rules is None else client.page(MAP)
    entries = feed_items(sitemap, client)
    hubs = {}
    for path in routes(sitemap):
        html = client.page(urljoin(SITE, path))
        hubs[path] = html
        page = article(html)
        if path in (STUDENTS, DOCTORAL) or path.endswith(
            OPPORTUNITIES
        ):
            entries.extend(archive(client, path, html))
        if path == NOTICES:
            entries.extend(student_notices(client, html))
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
                    article(client.page(urljoin(SITE, href), inventory=False))
    scholarship = article(hubs[STUDENTS + "stipendia/"])
    for _, href in links(scholarship):
        path = urlsplit(href).path
        if path.startswith(STUDENTS + "stipendia/") and path not in hubs:
            hubs[path] = client.page(urljoin(SITE, path))
            entries.extend((title, href, title)
                           for title, href in links(article(hubs[path]))
                           if title and "/article/" in href)
    records = programmes(hubs)
    add_conference(records, article(hubs[CONFERENCE]))
    code = code_link(hubs)
    client.page(code, inventory=False)
    document = client.documents.get(code)
    collect_notices(client, entries, records)
    add_regulations(records, code, document)
    return records


def add_regulations(records, url, document):
    """Match supported programme headings against actual document pages."""
    if not document:
        raise ValueError("Missing scholarship regulations")
    pages = [
        " ".join(page.extract_text().split())
        for page in PdfReader(BytesIO(document)).pages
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
    for key, title, summary in mechanisms:
        heading = re.compile(r"Čl\.\s*\d+\s+" + re.escape(title), re.I)
        indexes = [i for i, page in enumerate(pages, 1)
                   if heading.search(page)]
        if not indexes:
            raise ValueError(f"Unverified scholarship mechanism {key}")
        records[key] = dict(
            title=title, url=f"{url}#page={indexes[-1]}",
            category="scholarships", deadline=None, summary=summary,
            host_countries=["SK"], kind="programme-overview",
        )


def add_conference(records, page):
    """The first required submission closes before the paper deadline."""
    text = page.text()
    first = re.search(
        r"Predregistrácia príspevkov:\s*do\s*(\d+)\.\s*(\d+)\.\s*(\d{4})",
        text, re.I
    )
    paper = re.search(
        r"Odovzdávanie príspevkov:\s*do\s*(\d+)\.\s*(\d+)\.\s*(\d{4})",
        text, re.I
    )
    if not first or not paper:
        raise ValueError("Unverified conference application windows")
    day, month, year = map(int, first.groups())
    closing = date(year, month, day)
    submission = date(*map(int, reversed(paper.groups())))
    if submission < closing:
        raise ValueError("Inconsistent conference dates")
    records[f"svk-{year}"] = dict(
        title=f"Študentská vedecká konferencia FMFI {year}",
        url=urljoin(SITE, CONFERENCE), category="competitions",
        summary="FMFI student research competition for bachelor’s, master’s "
                "and doctoral students in mathematics, physics, informatics "
                f"and teaching. Pre-register by {closing.isoformat()} and "
                f"submit the paper by {submission.isoformat()}.",
        host_countries=["SK"], deadline=closing.isoformat(),
        kind="opportunity",
    )


def student_notices(client, html):
    """Use only the active list, separate from Neaktuálne oznamy."""
    entries = []
    total = None
    seen = {NOTICES}
    while True:
        page = article(html)
        pagers = nodes(page, class_name="news-list-browse")
        following = set()
        for index, pager in enumerate(pagers):
            section = next(n for n in nodes(page, class_name="csc-default")
                           if pager in nodes(n))
            if "neaktuálne oznamy" in section.text().casefold():
                continue
            batch, link, total = inventory(page, len(entries) + 1, index)
            entries.extend(batch)
            if link:
                following.add(link)
        print("Student notices", len(entries), total)
        if not following:
            if len(entries) != total:
                raise ValueError("Incomplete student notice pages")
            return entries
        if len(following) != 1 or following & seen:
            raise ValueError("Ambiguous student notice navigation")
        path = following.pop()
        seen.add(path)
        html = client.page(urljoin(SITE, path))


def pdf_notice(document):
    """Retain page boundaries for the same application checks as HTML."""
    if not document:
        raise ValueError("Missing notice PDF")
    page = Node("article")
    for item in PdfReader(BytesIO(document)).pages:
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
