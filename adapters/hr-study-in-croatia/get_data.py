"""Read the portal's programme articles and its complete native news archive."""

from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from common.robots import Blocked

SOURCE = "hr-study-in-croatia"
WEBSITE = "https://www.studyincroatia.hr/"
EXCHANGE = "/study-in-croatia/exchange-programmes/"
FUNDING = "/study-in-croatia/tuition-fees-and-scholarships/"
LEARNING = "/live-and-work-in-croatia/learning-croatian/"
ARCHIVE = "/news/"
ENTRIES = (EXCHANGE, FUNDING, LEARNING, ARCHIVE)
POLICIES = (
    "/about-us/cookie-statement/",
    "/about-us/content-disclaimer/",
    "/about-us/privacy-policy-statement/",
)
NEWS_ROUTE = re.compile(r"/news/[^/]+/")
PAGE_NUMBER = re.compile(r"page=(\d+)")
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
HIDDEN = frozenset(("script", "style", "template", "noscript"))
HEADINGS = frozenset(("h2", "h3", "h4", "h5", "h6"))
PROGRAMME_NAMES = {
    # These aliases preserve identity only after the name is present in the current article.
    EXCHANGE: (
        (r"\bErasmus\s*\+", "Erasmus-incoming-standing", "ERASMUS+", ["HR"]),
        (r"\bCEEPUS\b", "CEEPUS-incoming-standing", "CEEPUS", ["HR"]),
        (r"\bbilateral scholarships\b", "bilateral-incoming-standing",
         "BILATERAL SCHOLARSHIPS", ["HR"]),
    ),
    FUNDING: (
        (r"\bscholarships to university students who are Croatians living abroad\b",
         "diaspora-scholarships-2025-26",
         "SCHOLARSHIPS TO UNIVERSITY STUDENTS WHO ARE CROATIANS LIVING ABROAD", []),
    ),
    LEARNING: (
        (r"\be[ -]?learning course of the Croatian language\b",
         "croatian-beginner-elearning-standing", "e-learning course of the Croatian language", []),
        (r"\bSchool of Croatian Language,? Culture and Civili[sz]ation\b",
         "rijeka-croatian-school-standing", "School of Croatian Language, Culture and Civilisation",
         ["HR"]),
    ),
}
LEGACY_NEWS = {
    "scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2023-2024":
        "bilateral-2023-24",
    "scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2024-2025":
        "bilateral-2024-25",
    "cooperation-programme-between-croatia-and-north-macedonia": "cooperation-hr-mk-2024-28",
    ("applications-for-the-international-graduate-biomedical-mathematics-"
     "study-programme-in-english-now-open"): "biomedmath-2026-27-second-round",
    "entrance-exam-applications-for-the-dental-study-programme-in-english-now-open":
        "dental-2026-27-exam-windows",
    "university-of-zagreb-school-of-medicine-opens-applications-for-medical-studies-in-english":
        "medicine-2026-27-online-exam",
}
CATEGORIES = (
    ("scholarships", r"\b(?:scholarships?|stipends?|tuition waivers?)\b"),
    ("fellowships", r"\bfellowships?\b"),
    ("grants", r"\b(?:grants?|funding)\b"),
    ("internships", r"\b(?:internships?|traineeships?|work placements?)\b"),
    ("volunteering", r"\bvolunteer(?:ing|s?| opportunities)\b"),
    ("jobs", r"\b(?:job openings?|vacanc(?:y|ies)|recruitment|positions? available)\b"),
    ("training", r"\b(?:courses?|summer schools?|winter schools?|workshops?|training|"
                 r"admissions?|entrance exam(?:ination)?s?|student (?:exchange|mobility)|"
                 r"(?:study|exchange|educational|degree) program(?:me)?s?)\b"),
)
CALL = re.compile(
    r"\b(?:call for (?:applications?|participants?|proposals?)|"
    r"(?:now )?(?:accepting|invites?) applications?|"
    r"(?:submission|registration|enrolment|admission|application) (?:period|deadline)s?|"
    r"opens? applications?|"
    r"applications? (?:are |is )?(?:now )?(?:open|close|closed|due|available|accepted)|"
    r"(?:apply|submit|enrol|enroll|register) (?:online|now|by|before|until|here)|"
    r"scholarships? (?:are )?(?:available|offered)|"
    r"(?:applicants?|candidates?) (?:must|should|can|may) (?:submit|apply|register))\b", re.I
)
CLOSED = re.compile(
    r"\b(?:applications?|(?:this|the) (?:call|competition|application period)|"
    r"registration(?: for this [\w -]+)?|enrolment|enrollment)\s+"
    r"(?:(?:is|are|has|have|was|were)\s+)?(?:now\s+)?"
    r"(?:closed|cancelled|canceled|withdrawn|ended|expired|no longer open|"
    r"no longer accepted)\b(?!\s+(?:on|at|from|for maintenance))", re.I
)
REOPENED = re.compile(
    r"\b(?:reopen(?:ed|s)|(?:deadline|application period) (?:has been )?extended)\b", re.I
)
COOPERATION = re.compile(r"\bcooperation program(?:me)?\b", re.I)
POLICY_LINK = re.compile(
    r"^(?:terms(?: of (?:use|service)| and conditions)?|content disclaimer|"
    r"(?:web(?:site)? |portal )?(?:access|copyright|data re[- ]?use) policy|"
    r"privacy policy statement|cookie statement)$", re.I
)
AUTOMATION = (
    r"(?:automated (?:means|access|collection|extraction|requests?|scraping|crawling)|"
    r"(?:web |data )?scraping|(?:web )?crawling|data harvesting|"
    r"web crawlers?|scrapers?|robots? or spiders?)"
)
RESTRICTION = re.compile(
    rf"(?:\b{AUTOMATION}\s+(?:(?:is|are)\s+)?(?:not permitted|not allowed|prohibited|forbidden|"
    rf"requires? (?:prior |written )?(?:consent|permission))\b|"
    rf"\b(?:prohibit(?:s|ed)?|forbid(?:s|den)?|do not allow|does not allow)\s+(?:the use of )?"
    rf"{AUTOMATION}\b|\b(?:must not|may not|shall not|do not)\s+"
    rf"(?:use\s+(?:any |an? |the )?{AUTOMATION}|(?:scrape|crawl)\s+(?:this|the|our)\s+"
    rf"(?:site|website|portal))\b)", re.I
)


class Node:
    """Visible text and native links inside a publisher content boundary."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node) and child.tag not in HIDDEN:
                yield from child.walk()

    def text(self):
        if self.tag in HIDDEN:
            return ""
        parts = (child.text() if isinstance(child, Node) else child for child in self.children)
        return " ".join(" ".join(parts).split())


class Document(HTMLParser):
    """Parse only the semantic elements and attributes used by the portal."""

    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def _class(node, name):
    return name in (node.attrs.get("class") or "").split()


def _one(nodes, label):
    values = list(nodes)
    if len(values) != 1:
        raise ValueError(f"Expected one {label}, found {len(values)}")
    return values[0]


def _publisher_url(value, base=WEBSITE):
    candidate = urlsplit(urljoin(base, value or ""))
    if candidate.scheme != "https" or candidate.netloc != urlsplit(WEBSITE).netloc:
        return None
    return candidate._replace(fragment="").geturl()


def _document(html, label, *, content=True):
    if content and not re.search(r"</body\s*>.*?</html\s*>", html, re.I | re.S):
        raise ValueError(f"Incomplete publisher HTML at {label}")
    root = Document(html).root
    titles = [node.text() for node in root.walk() if node.tag in ("title", "h1")]
    if any(re.match(r"^(?:attention required|access denied|request blocked|"
                    r"checking your browser|verify (?:that )?you are human|"
                    r"just a moment(?:\.{3}|…)?$)", title, re.I) for title in titles):
        raise Blocked(f"Publisher challenge at {label}")
    if RESTRICTION.search(root.text()):
        raise Blocked(f"Publisher prohibits automated collection at {label}")
    return root


def _policy(client, url, observations):
    path = urlsplit(url).path
    try:
        html, _ = client.get(url)
    except Blocked as error:
        if not str(error).startswith("robots.txt disallows "):
            raise
        observations.append(f"{path}: robots disallows the policy route")
        return
    except RuntimeError as error:
        if not re.fullmatch(r"HTTP (?:404|410) at /[^\s]*", str(error)):
            raise
        observations.append(f"{path}: no public policy page ({str(error).split()[1]})")
        return
    root = _document(html, path, content=False)
    main = next((node for node in root.walk() if node.tag == "main"), root)
    headings = [node.text() for node in main.walk() if node.tag in HEADINGS | {"h1"}]
    if any(re.search(r"page (?:not found|does not exist)|404", title, re.I) for title in headings):
        observations.append(f"{path}: publisher returned a not-found page")
    elif headings and main.text():
        observations.append(f"{path}: public policy read")
    else:
        observations.append(f"{path}: public response read without a policy heading")


def _policies(client, root, visited, observations):
    for footer in (node for node in root.walk() if node.tag == "footer"):
        for link in footer.walk():
            if link.tag != "a" or not POLICY_LINK.fullmatch(link.text()):
                continue
            url = _publisher_url(link.attrs.get("href"))
            if not url:
                note = "Footer links to a policy outside the portal origin"
                if note not in observations:
                    observations.append(note)
            elif url not in visited:
                visited.add(url)
                _policy(client, url, observations)


def _page_index(url):
    parts = urlsplit(url)
    if parts.path.rstrip("/") != ARCHIVE.rstrip("/"):
        raise ValueError("News pagination points outside the archive")
    if not parts.query:
        return 0
    match = PAGE_NUMBER.fullmatch(parts.query)
    if not match:
        raise ValueError("News pagination lacks a native page number")
    return int(match[1])


def _news_page(root, url):
    listing = _one(
        (node for node in root.walk()
         if node.attrs.get("id") == "main" and _class(node, "NewsSadrzajCnt")),
        "news archive inventory",
    )
    pager = _one((node for node in listing.walk() if _class(node, "paginacijaCnt")),
                 "news archive navigation")
    navigation = [node for node in pager.walk() if node.tag == "a"]
    numbered = {}
    active = []
    for link in navigation:
        if not link.text().isdigit():
            continue
        target = _publisher_url(link.attrs.get("href"), url)
        if not target:
            raise ValueError("News pagination points outside the portal")
        page = _page_index(target)
        if page in numbered or int(link.text()) != page + 1:
            raise ValueError("News pagination number and link disagree")
        numbered[page] = target
        if _class(link, "active"):
            active.append(page)
    current = _page_index(url)
    if active != [current]:
        raise ValueError(f"News archive did not return requested page {current + 1}")
    following = numbered.get(current + 1)
    if navigation and not navigation[-1].text().isdigit():
        href = navigation[-1].attrs.get("href")
        if href and href != "#":
            target = _publisher_url(href, url)
            if not target or _page_index(target) != current + 1:
                raise ValueError("News archive next link repeats or skips a page")
            following = target
        elif following:
            raise ValueError("News archive next and numbered links conflict")
    if not following and any(page > current for page in numbered):
        raise ValueError("News archive skips a numbered page")

    cards = {}
    for link in (node for node in listing.walk() if node.tag == "a" and node not in navigation):
        target = _publisher_url(link.attrs.get("href"), url)
        title_nodes = [node for node in link.walk() if _class(node, "NewsLinkNaslov")]
        if not title_nodes and (not target or not NEWS_ROUTE.fullmatch(urlsplit(target).path)):
            continue
        if not target or not NEWS_ROUTE.fullmatch(urlsplit(target).path):
            raise ValueError("News card lacks a same-origin article URL")
        target = urlsplit(target)._replace(query="").geturl()
        title = _one(title_nodes, "news card title").text()
        date_node = _one((node for node in link.walk() if _class(node, "NewsLinkDatum")),
                         "news card publication date")
        synopsis = _one((node for node in link.walk() if _class(node, "NewsLinkTekst")),
                        "news card synopsis").text()
        if not title or not date_node.text():
            raise ValueError("News card lacks its title or publication date")
        try:
            published = datetime.strptime(date_node.text(), "%d %B %Y").date().isoformat()
        except ValueError:
            raise ValueError(
                f"Unreadable publication date on news archive page {current + 1}"
            ) from None
        if target in cards and cards[target] != (title, synopsis, published):
            raise ValueError("Conflicting news cards share one article URL")
        cards[target] = (title, synopsis, published)
    if not cards and (following or not re.search(
            r"\b(?:no news|no (?:news )?items found|there are no (?:articles|news))\b",
            listing.text(), re.I)):
        raise ValueError("News archive page has no readable cards or explicit empty state")
    return cards, following


def _categories(text):
    return [category for category, pattern in CATEGORIES if re.search(pattern, text, re.I)]


def _programme_rows(main, path):
    category = "training" if path == LEARNING else "scholarships"
    url = urljoin(WEBSITE, path)
    cms = [node for node in main.walk() if _class(node, "CmsTekst")]
    scope = cms[0] if len(cms) == 1 else main
    lines = list(scope.walk())
    text = scope.text()
    rows = []
    aliases = PROGRAMME_NAMES[path]

    for pattern, identity, title, hosts in aliases:
        match = re.search(pattern, text, re.I)
        if match:
            start = match.end()
            next_titles = [found.start() for other, _, _, _ in aliases
                           if (found := re.search(other, text[start:], re.I))]
            section = text[start:start + min(next_titles, default=len(text) - start)]
            # The diaspora title can recur. An explicit new edition has a new identity.
            if identity == "diaspora-scholarships-2025-26":
                edition = re.search(
                    r"\bacademic year\s+(20\d\d)\s*[/–-]\s*(?:20)?(\d\d)", section, re.I
                )
                if edition:
                    identity = f"diaspora-scholarships-{edition[1]}-{edition[2]}"
            rows.append(_row(url, title, [category], "programme-overview", section,
                             identity=identity, hosts=hosts))

    headings = [(index, node.text()) for index, node in enumerate(lines)
                if node.tag in HEADINGS | {"strong", "b"} and node.text()]
    for position, (index, title) in enumerate(headings):
        if len(title) > 160 or any(re.search(pattern, title, re.I) for pattern, _, _, _ in aliases):
            continue
        categories = _categories(title)
        if not categories or re.fullmatch(
                r"(?:tuition fees(?: and scholarships)?|scholarships|funding|learning Croatian|"
                r"exchange programmes|(?:online |Croatian language )?courses|"
                r"study programmes|training|admissions?)[: ]*", title, re.I):
            continue
        end = headings[position + 1][0] if position + 1 < len(headings) else len(lines)
        context = " ".join(node.text() for node in lines[index + 1:end] if node.tag in (
            "p", "ul", "ol", "li", "div", "a"
        ))
        if len(context) >= 20:
            rows.append(_row(url, title, categories, "programme-overview", context, hosts=["HR"]))
    return rows


def _row(url, title, categories, kind, body, published=None, identity=None, hosts=None):
    if kind == "programme-overview":
        name = re.sub(r"[^\w]+", "-", title.casefold()).strip("-")
        key = f"{url}|{identity or name}"
    else:
        key = f"{url}|{identity}" if identity else url
    return {
        "key": key, "title": title, "url": url, "categories": categories, "kind": kind,
        "body": body, "published_at": published, "hosts": hosts or [],
    }


def _article(root, url, card):
    content = _one(
        (node for node in root.walk()
         if node.attrs.get("id") == "main" and _class(node, "NewsOsobnaSadrzaj")),
        "news article",
    )
    heading = _one((node for node in content.walk() if node.tag == "h2"), "news article title")
    body = _one((node for node in content.walk() if _class(node, "CmsTekst")), "news article body")
    title, material = heading.text(), body.text()
    if not title or not material:
        raise ValueError("News article lacks readable title or body")
    published = card[2]
    categories = _categories(title)
    legacy = LEGACY_NEWS.get(urlsplit(url).path.strip("/").split("/")[-1])
    education = re.search(r"\b(?:study|education|academi\w+|tuition)\b", material, re.I)
    if COOPERATION.search(title) and education:
        hosts = ["HR", "MK"] if legacy == "cooperation-hr-mk-2024-28" else ["HR"]
        return _row(url, title, categories or ["scholarships"], "programme-overview",
                    material, published, legacy, hosts)
    if not CALL.search(f"{title} {material}") and not (categories and CLOSED.search(material)):
        return None
    categories = categories or _categories(material)
    if not categories and re.search(r"\b(?:study|admission|enrol|enroll|entrance exam)\w*\b",
                                    f"{title} {material}", re.I):
        categories = ["training"]
    if not categories:
        return None
    hosts = ["HR"] if legacy or re.search(r"\b(?:in Croatia|University of Zagreb|"
                                          r"University of Rijeka|University of Split)\b",
                                          f"{title} {material}", re.I) else []
    return _row(url, title, categories, "opportunity", material, published, legacy, hosts)


def get_data(client, stats, observations):
    """Follow archive pagination and classify each complete native article."""
    visited_policies = {urljoin(WEBSITE, path) for path in POLICIES}
    for path in POLICIES:
        _policy(client, urljoin(WEBSITE, path), observations)

    rows = []
    linked = {}
    for path in ENTRIES[:-1]:
        url = urljoin(WEBSITE, path)
        html, _ = client.get(url, inventory=True)
        root = _document(html, path)
        _policies(client, root, visited_policies, observations)
        main = _one((node for node in root.walk() if node.tag == "main"), "programme article")
        if not main.text():
            raise ValueError(f"Programme article has no readable content at {path}")
        programmes = _programme_rows(main, path)
        explicit_empty = re.search(
            r"\b(?:no|currently no) (?:programmes|scholarships|courses)\b", main.text(), re.I
        )
        if not programmes and not explicit_empty:
            raise ValueError(f"Programme article has no readable programme entries at {path}")
        rows.extend(programmes)
        stats["programme_pages"] += 1
        for node in main.walk():
            if node.tag != "a":
                continue
            target = _publisher_url(node.attrs.get("href"), url)
            if target and NEWS_ROUTE.fullmatch(urlsplit(target).path):
                target = urlsplit(target)._replace(query="").geturl()
                linked[target] = (node.text(), "", None)

    archive = {}
    visited = set()
    url = urljoin(WEBSITE, ARCHIVE)
    while url:
        page = _page_index(url)
        if page in visited:
            raise ValueError(f"News archive repeated page {page + 1}")
        visited.add(page)
        html, _ = client.get(url, inventory=True)
        root = _document(html, f"news archive page {page + 1}")
        _policies(client, root, visited_policies, observations)
        cards, url = _news_page(root, url)
        if archive.keys() & cards.keys():
            raise ValueError(f"News archive repeats an article on page {page + 1}")
        archive.update(cards)
        stats["archive_pages"] += 1
        stats["archive_cards"] += len(cards)

    for target, card in (linked | archive).items():
        html, _ = client.get(target)
        root = _document(html, urlsplit(target).path)
        _policies(client, root, visited_policies, observations)
        row = _article(root, target, card)
        stats["articles"] += 1
        if row:
            rows.append(row)
        else:
            stats["editorial"] += 1

    return rows
