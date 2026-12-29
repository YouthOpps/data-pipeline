"""Read the portal's programme articles and its complete native news archive."""

from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlsplit

from common.http_access import Client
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
PROGRAMME_SUBJECTS = {
    EXCHANGE: r"\b(?:exchange program(?:me)?s?|student exchange)\b",
    FUNDING: r"\b(?:tuition (?:fees? )?(?:and|&) scholarships?|"
             r"scholarships? (?:and|&) tuition(?: fees?)?)\b",
    LEARNING: r"\b(?:learning|learn) Croatian\b|\bCroatian (?:language )?(?:learning|courses?)\b",
}
NEWS_ROUTE = re.compile(r"/news/[^/]+/")
PAGE_NUMBER = re.compile(r"page=(\d+)")
VOID = frozenset("area base br col embed hr img input link meta param source track wbr".split())
HIDDEN = frozenset(("script", "style", "template", "noscript"))
HEADINGS = frozenset(("h2", "h3", "h4", "h5", "h6"))
LABELS = HEADINGS | {"a", "b", "dt", "strong", "th"}
BLOCKS = HEADINGS | {"blockquote", "dd", "dt", "li", "p", "tr"}
CEEPUS_NAME = r"Central European Exchange Program(?:me)? for University Studies"
RIJEKA_SCHOOL = r"School of Croatian Language\s*,?\s+Culture\s*,?\s+and Civili[sz]ation"
RIJEKA_ID = "rijeka-croatian-school-standing"
DIASPORA_NAME = r"scholarships (?:to|for) university students who are Croatians living abroad"
DIASPORA_ID = "diaspora-scholarships-2025-26"
DIASPORA_PROVIDER = "hrvatiizvanrh.gov.hr"
DIASPORA_CALL_PATH = re.compile(
    r"^/vijesti/javni-natjecaj-za-dodjelu-stipendija-studentima-pripadnicima-hrvatskog-naroda-"
    r"izvan-republike-hrvatske-za-akademsku-godinu-(20\d\d)-(20\d\d)-(\d+)/\3/?$"
)
URL_TEXT = re.compile(r"(?:https?://|www\.)[^\s<>]+", re.I)
PROGRAMME_NAMES = {
    # Match native entry labels to previously published identities.
    EXCHANGE: (
        (r"Erasmus\s*\+(?:\s*[-–:]?\s*(?:student )?(?:mobility|exchange|program(?:me)?))?",
         "Erasmus-incoming-standing", ["HR"]),
        (rf"(?:CEEPUS(?:\s*[-–:]\s*{CEEPUS_NAME})?|{CEEPUS_NAME}(?:\s*\(CEEPUS\))?)",
         "CEEPUS-incoming-standing", ["HR"]),
        (r"(?:bilateral scholarships(?:\s+program(?:me)?)?|"
         r"bilateral program(?:me)? of mobility in higher education)",
         "bilateral-incoming-standing", ["HR"]),
    ),
    FUNDING: (
        (DIASPORA_NAME, DIASPORA_ID, []),
    ),
    LEARNING: (
        (r"e[ -]?learning course of the Croatian language",
         "croatian-beginner-elearning-standing", []),
        (RIJEKA_SCHOOL, RIJEKA_ID, ["HR"]),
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
    ("competitions", r"\b(?:competitions?|contests?|challenges?|prizes?)\b"),
    ("training", r"\b(?:courses?|summer schools?|winter schools?|workshops?|training|"
                 r"admissions?|entrance exam(?:ination)?s?|student (?:exchange|mobility)|"
                 r"(?:study|exchange|educational|degree) program(?:me)?s?)\b"),
)
CALL = re.compile(
    r"\b(?:call for (?:applications?|participants?|proposals?|nominations?)|"
    r"(?:now )?(?:accepts?|accepting|invites?|inviting) applications?|"
    r"(?:submission|registration|enrolment|admission|application) (?:period|deadline)s?|"
    r"opens? (?:for )?applications?|"
    r"applications?\s+(?:for\s+[^.!?]{1,140}?\s+)?"
    r"(?:(?:are|is|will be|can be|may be)\s+)?(?:now\s+)?"
    r"(?:open|close|closed|due|available|accepted|invited|submitted)|"
    r"(?:apply|submit|enrol|enroll|register) (?:online|now|by|before|until|here)|"
    r"(?:apply|enrol|enroll|register) for (?:the|this|our|an?)\b|"
    r"scholarships? (?:are )?(?:available|offered)|"
    r"(?:applicants?|candidates?) (?:must|should|can|may|are invited to) "
    r"(?:submit|apply|register))\b",
    re.I,
)
CLOSED = re.compile(
    r"(?<!previous )(?<!earlier )\b(?:applications?|(?:this|the) "
    r"(?:call|competition|application period)|registration|enrolment|enrollment)"
    r"(?: for this (?:call|program(?:me)?|opportunity|cycle|round))?\s+"
    r"(?:(?:is|are|has been|have been|has|have|was|were)\s+)?(?:now\s+)?"
    r"(?:closed|cancelled|canceled|withdrawn|ended|expired|no longer open|"
    r"no longer accepted)\b(?!\s+(?:on|at|from|for|in)\b)", re.I
)
REOPENED = re.compile(
    r"\b(?:(?:applications?|(?:the |this )?call|registration|enrolment|enrollment|"
    r"deadline|application period) (?:has been |have been |are |is )?(?:reopen(?:ed|s)|extended)|"
    r"reopened (?:applications?|registration|enrolment|enrollment))\b", re.I
)
COOPERATION = re.compile(r"\bcooperation program(?:me)?\b", re.I)
SECTION = re.compile(
    r"^(?:tuition fees(?: and scholarships)?|scholarships|funding|learning Croatian|"
    r"exchange programmes|(?:online |Croatian language )?(?:programmes|courses)|study programmes|"
    r"training|admissions?|useful (?:links|resources)|more information|contacts?|eligibility|"
    r"how to apply|application (?:process|details|deadlines?)|overview|general information|"
    r"(?:entry|language|application) requirements|course (?:duration|fees|structure)|"
    r"fees|deadlines?|notes?)[: ]*$", re.I
)
RESOURCE_LINK = re.compile(
    r"^(?:here|more|more (?:info(?:rmation)?|details)|read more|learn more|apply(?: here| now)?|"
    r"click here|website|visit (?:the|their) (?:website|page)|application (?:form|portal)|"
    r"international (?:office|relations)|(?:list of )?(?:the )?universities(?: in Croatia)?|"
    r"(?:download|privacy|contact|faq|regulations|instructions|legislation|fees)"
    r"(?:\b.*)?)[: ]*$", re.I
)
EDUCATION = re.compile(
    r"\b(?:study|studies|education(?:al)?|academi\w+|tuition|admission\w*|"
    r"enrol\w*|enroll\w*|students?|entrance exam|university|degree|program(?:me)?)\b",
    re.I,
)
INLINE_CALL = re.compile(
    r"\b(?:call for (?:applications?|participants?|proposals?)|"
    r"applications? (?:are (?:now )?)?(?:open|close|closed|due|invited)|"
    r"application (?:deadline|closing date|window))\b", re.I
)
CALL_LABEL = re.compile(r"^(?:call for (?:applications?|participants?|proposals?)|"
                        r"applications? for\b[^.!?]{1,100}\b(?:now )?open\b)", re.I)
DATED_APPLICATION = re.compile(
    r"\b(?:applications? for (?:the )?(?:academic |school )?year 20\d\d|"
    r"applications? for (?:the )?20\d\d[–/-]\d{2,4}\s+(?:edition|academic year)|"
    r"20\d\d[–/-]\d{2,4}\s+(?:admission|application)s? (?:call|deadline|window))\b", re.I
)
EDITION = re.compile(r"\b20\d\d\b")
DIRECTORY = re.compile(
    r"^(?:higher education institutions?|universit(?:y|ies)|(?:list of |directory of )"
    r"(?:universities|institutions)|(?:the )?University of [\w .’'-]+)[: ]*$", re.I
)
GENERIC_PROGRAMME_TEXT = re.compile(
    r"^(?:some|several|many|various|individual) (?:Croatian )?"
    r"(?:higher education institutions?|universit(?:y|ies)) (?:offer|provide|organise|organize)\b",
    re.I,
)
RECURRING_EDITORIAL = re.compile(
    r"^(?:(?P<story>international students['’] stories)\s*:|"
    r"(?P<fair>meet Croatian higher ed(?:ucation)? institutions near you)\b)", re.I
)
EVENT_DATE = re.compile(
    r"\b\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s+"
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
    r"(?:\s+20\d\d)?\b", re.I
)
POLICY_LINK = re.compile(
    r"^(?:terms(?: of (?:use|service)| and conditions)?|content disclaimer|"
    r"(?:web(?:site)? |portal )?(?:access|copyright|data re[- ]?use) policy|"
    r"privacy policy statement|cookie statement)$", re.I
)
POLICY_SUBJECTS = (
    ("cookie use", r"\bcookie (?:statement|policy)\b"),
    ("privacy and personal data", r"\bprivacy (?:policy|statement)\b"),
    ("content disclaimer", r"\b(?:content )?disclaimer\b"),
    ("terms of use", r"\bterms (?:of use|of service|and conditions)\b"),
    ("automated access or reuse policy", r"\b(?:access|data re[- ]?use) policy\b"),
    ("copyright policy", r"\bcopyright policy\b"),
)
AUTOMATION = (
    r"(?:automated (?:means|access|collection|extraction|requests?|scraping|crawling)|"
    r"(?:web |data )?scraping|(?:web )?crawling|data harvesting|"
    r"web crawlers?|scrapers?|robots? or spiders?)"
)
RESTRICTION = re.compile(
    rf"(?:\b{AUTOMATION}(?:\s+(?:to|on|within|of)\s+[^.;\n]{{1,100}}?)?"
    rf"\s+(?:(?:is|are)\s+)?(?:not permitted|not allowed|prohibited|forbidden|"
    rf"requires? (?:prior |written )?(?:consent|permission))\b|"
    rf"\b(?:prohibit(?:s|ed)?|forbid(?:s|den)?|do not allow|does not allow)\s+(?:the use of )?"
    rf"{AUTOMATION}\b|"
    rf"\b(?:(?:prior(?: written)?|written) )?(?:permission|consent)\s+(?:is\s+)?"
    rf"required\s+(?:for|before)\s+(?:the use of )?{AUTOMATION}\b|"
    rf"\b(?:must not|may not|shall not|do not)\s+"
    rf"(?:use\s+(?:any |an? |the )?{AUTOMATION}|(?:scrape|crawl)\s+(?:this|the|our)\s+"
    rf"(?:site|website|portal))\b)", re.I
)
PRIVATE_POLICY_SCOPE = re.compile(
    r"\b(?:(?:private|secure|restricted|authenticated|password[- ]protected|applicant[- ]only)"
    r"\s+(?:(?:admissions?|applications?|enrolment|student|account) )?"
    r"(?:portal|system|platform|dashboard|area)|"
    r"(?:admissions?|applications?|enrolment|applicant|login|account) "
    r"(?:portal|system|platform|dashboard|area))\b", re.I
)
PUBLIC_POLICY_SCOPE = re.compile(
    r"\b(?:this (?:public )?(?:website|site|portal)|public (?:website|site|portal)|"
    r"www\.studyincroatia\.hr|automated access to all (?:pages|public content))\b", re.I
)
COLLECTION_POLICY_SCOPE = re.compile(
    r"\b(?:news (?:archive|section|articles?)|exchange programmes|"
    r"tuition (?:fees? )?(?:and|&) scholarships?|learning Croatian)\b|"
    r"/(?:news|study-in-croatia/(?:exchange-programmes|tuition-fees-and-scholarships)|"
    r"live-and-work-in-croatia/learning-croatian)/", re.I
)
OPTIONAL_POLICY_SCOPE = re.compile(
    r"\b(?:to|on|of) (?:this |the )?(?:cookie|privacy|disclaimer|policy) "
    r"(?:page|document|statement)\b", re.I
)
STATED_POLICY_SCOPE = re.compile(
    rf"\b{AUTOMATION}\s+(?:to|on|within)\s+(?P<subject>[^.;\n]{{1,100}})", re.I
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


class PublisherRestriction(Blocked):
    """Public publisher terms explicitly restrict the intended collection."""

    def __init__(self, path, scope):
        self.scope = scope
        super().__init__(f"Publisher prohibits automated collection for {scope} at {path}")


class PortalClient(Client):
    """Expose the actual response route and retry an ordinary server failure once."""

    def __init__(self, website, retry_at, strikes):
        super().__init__(website, retry_at=retry_at, strikes=strikes)
        self.response_url = website

    def _request(self, url, inventory):
        self.response_url = url
        for attempt in range(2):
            response = super()._request(url, inventory)
            status, headers, body = response
            if not 500 <= status < 600:
                return response
            path = urlsplit(url).path
            if headers.get("cf-mitigated", "").strip().casefold() == "challenge":
                raise Blocked(f"Publisher challenge at {path}")
            _document(body.decode("utf-8", errors="replace"), path, content=False)
            if not attempt:
                print(f"Retrying HTTP {status} at {path}", flush=True)
        return response


def _class(node, name):
    return name in (node.attrs.get("class") or "").split()


def _one(nodes, label):
    values = list(nodes)
    if len(values) != 1:
        raise ValueError(f"Expected one {label}, found {len(values)}")
    return values[0]


def _publisher_url(value, base=WEBSITE):
    if not value or re.search(r"[\x00-\x20\x7f]|%(?![0-9a-fA-F]{2})", value):
        return None
    try:
        candidate = urlsplit(urljoin(base, value))
    except ValueError:
        return None
    if candidate.scheme != "https" or candidate.netloc != urlsplit(WEBSITE).netloc:
        return None
    return candidate._replace(fragment="").geturl()


def _route(url, *, keep_query=False):
    parts = urlsplit(url)
    query = parts.query if keep_query else ""
    return parts._replace(path=parts.path.rstrip("/") + "/", query=query, fragment="").geturl()


def _canonicals(root, actual):
    return {
        _publisher_url(node.attrs["href"], actual)
        for node in root.walk() if node.tag == "link" and node.attrs.get("href")
        and "canonical" in (node.attrs.get("rel") or "").lower().split()
    }


def _check_restrictions(root, label, observations):
    for clause in re.split(r"\n+|;\s+|(?<=[.!?])\s+(?=[A-Z])", _article_text(root)):
        if not RESTRICTION.search(clause):
            continue
        subject = re.split(r"\b(?:accessible through|linked from|reached via|accessed through|"
                           r"available from)\b", clause, maxsplit=1, flags=re.I)[0]
        main_clause = re.split(r",\s*(?:including|which includes|such as|for example)\b",
                               subject, maxsplit=1, flags=re.I)[0]
        if RESTRICTION.search(main_clause):
            subject = main_clause
        stated = STATED_POLICY_SCOPE.search(subject)
        if stated:
            subject = stated["subject"]
        private_scope = PRIVATE_POLICY_SCOPE.search(subject)
        optional_scope = OPTIONAL_POLICY_SCOPE.search(clause)
        collection_scope = COLLECTION_POLICY_SCOPE.search(subject)
        public_scope = PUBLIC_POLICY_SCOPE.search(subject)
        if collection_scope and (stated or not private_scope):
            raise PublisherRestriction(label, f"the required collection route {collection_scope[0]}")
        if public_scope and (stated or not private_scope):
            raise PublisherRestriction(label, "the public portal")
        if private_scope:
            note = f"{label}: restriction concerns a separate admissions or account service"
        elif optional_scope:
            note = f"{label}: restriction concerns an optional policy document"
        elif stated:
            raise ValueError(f"Automated access restriction has an unidentified scope at {label}")
        else:
            raise PublisherRestriction(label, "the public portal")
        if observations is not None and note not in observations:
            observations.append(note)


def _document(html, label, *, content=True, observations=None):
    root = Document(html).root
    titles = [node.text() for node in root.walk() if node.tag in ("title", "h1")]
    if any(re.match(r"^(?:attention required|access denied|request blocked|"
                    r"checking your browser|verify (?:that )?you are human|"
                    r"just a moment(?:\.{3}|…)?$)", title, re.I) for title in titles):
        raise Blocked(f"Publisher challenge at {label}")
    _check_restrictions(root, label, observations)
    if content and not re.search(r"</body\s*>.*?</html\s*>", html, re.I | re.S):
        raise ValueError(f"Incomplete publisher HTML at {label}")
    return root


def _policy(client, url, observations):
    path = urlsplit(url).path
    try:
        html, _ = client.get(url)
        root = _document(html, path, content=False, observations=observations)
    except PublisherRestriction as error:
        target = urlsplit(client.response_url).path
        observations.append(f"{path} → {target}: explicit restriction for {error.scope}")
        raise
    except Blocked as error:
        status = re.match(r"HTTP (401|403|451) at ", str(error))
        if status:
            observations.append(f"{path}: optional policy returned HTTP {status[1]}")
        elif str(error).startswith("robots.txt disallows "):
            observations.append(f"{path}: robots disallows the optional policy route")
        else:
            observations.append(f"{path}: optional policy presented an access challenge")
        return
    except RuntimeError as error:
        status = re.fullmatch(r"HTTP (404|410|5\d\d) at /[^\s]*", str(error))
        if not status:
            raise
        observations.append(f"{path}: optional policy returned HTTP {status[1]}")
        return
    except ValueError as error:
        if str(error) != "Unexpected publisher redirect origin":
            raise
        observations.append(f"{path}: optional policy redirected outside the portal origin")
        return
    target = urlsplit(client.response_url).path
    route = path if path == target else f"{path} → {target}"
    main = next((node for node in root.walk() if node.tag == "main"), root)
    headings = [node.text() for node in main.walk() if node.tag in HEADINGS | {"h1"}]
    headings.extend(node.text() for node in root.walk() if node.tag == "title")
    subjects = [subject for subject, pattern in POLICY_SUBJECTS
                if any(re.search(pattern, title, re.I) for title in headings)]
    if any(re.search(r"page (?:not found|does not exist)|404", title, re.I) for title in headings):
        observations.append(f"{route}: publisher returned a not-found page")
    elif subjects and main.text():
        observations.append(f"{route}: {', '.join(subjects)}; no applicable restriction found")
    else:
        observations.append(f"{route}: public response lacks an identifiable policy heading")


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


def _news_card(link, title_nodes):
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
        raise ValueError("Unreadable news card publication date") from None
    return title, synopsis, published


def _news_page(root, url, archive, gaps):
    listing = _one(
        (node for node in root.walk()
         if node.attrs.get("id") == "main" and _class(node, "NewsSadrzajCnt")),
        "news archive inventory",
    )
    pager = _one((node for node in listing.walk() if _class(node, "paginacijaCnt")),
                 "news archive navigation")
    navigation = [node for node in pager.walk() if node.tag == "a"]
    current = _page_index(url)
    numbered = {}
    active = set()
    for link in navigation:
        if not link.text().isdigit():
            continue
        target = _publisher_url(link.attrs.get("href"), url)
        try:
            if not target:
                raise ValueError("News pagination points outside the portal")
            page = _page_index(target)
            if int(link.text()) != page + 1 or numbered.get(page, target) != target:
                raise ValueError("News pagination number and link disagree")
        except ValueError as error:
            gaps.append(f"Archive page {current + 1}: {error}")
            continue
        numbered[page] = target
        if _class(link, "active"):
            active.add(page)
    if active != {current}:
        gaps.append(f"News archive did not confirm requested page {current + 1}")
    following = numbered.get(current + 1)
    if navigation and not navigation[-1].text().isdigit():
        href = navigation[-1].attrs.get("href")
        if href and href != "#":
            target = _publisher_url(href, url)
            try:
                if not target or _page_index(target) != current + 1:
                    raise ValueError("News archive next link repeats or skips a page")
                if following and following != target:
                    raise ValueError("News archive next and numbered links conflict")
            except ValueError as error:
                gaps.append(f"Archive page {current + 1}: {error}")
            else:
                following = target
                numbered[current + 1] = target
        elif following:
            gaps.append(f"News archive next and numbered links conflict on page {current + 1}")
    if not following and any(page > current for page in numbered):
        gaps.append(f"News archive skips a numbered page after page {current + 1}")

    count = 0
    for link in (node for node in listing.walk() if node.tag == "a" and node not in navigation):
        target = _publisher_url(link.attrs.get("href"), url)
        if not target or not NEWS_ROUTE.fullmatch(urlsplit(target).path):
            if any(_class(node, name) for node in link.walk()
                   for name in ("NewsLinkNaslov", "NewsLinkDatum", "NewsLinkTekst")):
                gaps.append(f"Invalid news card URL on archive page {current + 1}")
            continue
        title_nodes = [node for node in link.walk() if _class(node, "NewsLinkNaslov")]
        target = _article_path(target)
        path = urlsplit(target).path
        try:
            card = _news_card(link, title_nodes)
        except ValueError as error:
            gaps.append(f"{path} on archive page {current + 1}: {error}")
            archive.setdefault(target, (link.text(), "", None))
            continue
        count += 1
        prior = archive.get(target)
        if prior and prior[2] and prior != card:
            gaps.append(f"Conflicting news cards at {path} on archive page {current + 1}")
            continue
        archive[target] = card
    if not count and (following or not re.search(
            r"\b(?:no news|no (?:news )?items found|there are no (?:articles|news))\b",
            listing.text(), re.I)):
        gaps.append(f"News archive page {current + 1} has no readable cards or empty state")
    return count, numbered


def _categories(text):
    return [category for category, pattern in CATEGORIES if re.search(pattern, text, re.I)]


def _blocks(root):
    """Keep the editor's headings, labels, and application paragraphs separate."""
    for child in root.children:
        if not isinstance(child, Node) or child.tag in HIDDEN:
            continue
        if child.tag in BLOCKS or child.tag in LABELS:
            if child.text():
                yield child
        else:
            yield from _blocks(child)


def _article_text(root):
    parts = []

    def append(node):
        if node.tag in HIDDEN:
            return
        boundary = node.tag in BLOCKS | {"br", "div"}
        if boundary:
            parts.append("\n")
        for child in node.children:
            if isinstance(child, Node):
                append(child)
            else:
                parts.append(child)
        if boundary:
            parts.append("\n")

    append(root)
    return "\n".join(line for part in " ".join(parts).splitlines()
                     if (line := " ".join(part.split())))


def _label(text):
    return re.sub(r"[^\w]+", " ", text.casefold()).strip()


def _programme_article(root, path, response_url):
    expected = urljoin(WEBSITE, path)
    resolved = _publisher_url(response_url)
    if not resolved:
        raise ValueError(f"Native programme resolved outside the portal at {path}")
    resolved_route = _route(resolved, keep_query=True)
    actual = _route(resolved)
    actual_path = urlsplit(actual).path
    canonical = _canonicals(root, actual)
    main = _one((node for node in root.walk() if node.tag == "main"), "programme article")
    headings = [node.text() for node in main.walk() if node.tag in {"h1", "h2"}]
    titles = [node.text() for node in root.walk() if node.tag == "title"]
    subject = next((match[0] for heading in headings + titles
                    if (match := re.search(PROGRAMME_SUBJECTS[path], heading, re.I))), None)
    canonical_paths = sorted(_diagnostic_path(url) for url in canonical)[:3]
    samples = ", ".join(_label(heading)[:72] for heading in headings[:2] if heading)
    print(f"Programme route requested {path}, resolved {_diagnostic_path(actual)}, "
          f"canonical {', '.join(canonical_paths) or 'absent'}, "
          f"native headings {samples or 'absent'}, subject {subject or 'unresolved'}",
          flush=True)
    if None in canonical or len(canonical) > 1:
        raise ValueError(f"Native programme canonical conflicts at {path}")
    if not subject:
        raise ValueError(f"Native programme subject is unreadable or conflicts at {path}")
    if resolved_route != expected:
        if actual != expected and (
                actual_path in {"/", *ENTRIES} or actual_path.startswith(("/about-us/", ARCHIVE))):
            raise ValueError(f"Programme redirected to a different catalogue section at {path}")
        if any(_route(url, keep_query=True) not in {expected, resolved_route} for url in canonical):
            raise ValueError(f"Redirected programme canonical conflicts at {path}")
    # These programme pages can advertise a different same-origin CMS route in
    # their metadata. Use the actual response and its native programme inventory.
    return main, actual


def _diagnostic_path(url):
    if not url:
        return "outside portal"
    path = urlsplit(url).path or "/"
    return path if re.fullmatch(r"/[A-Za-z0-9._/%-]{0,132}", path) else "unlogged path"


def _entry_labels(block):
    """Use authored labels and course links, including list and table entries."""
    text = block.text()
    if block.tag in HEADINGS | {"dt", "th"}:
        yield text, None
        return
    anchors = [node for node in block.walk() if node.tag == "a" and node.text()]
    for node in anchors:
        label = node.text()
        if not RESOURCE_LINK.fullmatch(label):
            yield label, node.attrs.get("href")
    if anchors and any(anchor.text() == text for anchor in anchors):
        return
    for node in block.walk():
        if node.tag in {"b", "strong"} and text.startswith(node.text()):
            if node.text():
                yield node.text(), None
                return
    if not anchors and (block.tag in ("li", "p") or block.tag in LABELS):
        yield text, None


def _funding_call(title, href, blocks, index, url, standing_title):
    """Require evidence in the programme article before publishing a linked edition."""
    reference = urlsplit(urljoin(url, href or title))
    edition = DIASPORA_CALL_PATH.fullmatch(reference.path)
    if (reference.scheme != "https" or reference.netloc != DIASPORA_PROVIDER
            or not edition or int(edition[2]) != int(edition[1]) + 1):
        return None
    start = max(0, index - 2)
    nearby = [URL_TEXT.sub("", block.text()).strip() for block in blocks[start:index + 2]]
    local = nearby[index - start]
    year = re.compile(rf"\b{edition[1]}\s*[/–-]\s*(?:20)?{edition[2][-2:]}\b")
    current = [line for line in nearby if year.search(line) and CALL.search(line)]
    local_edition = re.search(r"\b20\d\d\s*[/–-]\s*(?:20)?\d\d\b", local)
    other_edition = local_edition and not year.search(local)
    confirmed = bool(standing_title and not other_edition and (current or CALL.search(local)))
    print(f"Diaspora funding link academic year {edition[1]}/{edition[2]}, "
          f"native call text confirmed {confirmed}", flush=True)
    if not confirmed:
        return None

    reference = reference._replace(query="")
    call_title = f"{standing_title} — {edition[1]}/{edition[2]} call for applications"
    identity = f"diaspora-scholarships-call-{edition[1]}-{edition[2]}-{edition[3]}"
    body = "\n".join(current) if current else local
    row = _row(url, call_title, ["scholarships"], "opportunity", body, identity=identity)
    row["url"] = reference.geturl()
    # Match the same link's first production identity without carrying over its URL label.
    raw = _label(title).replace(" ", "-")
    row["alternate_keys"] = [f"{url}|{raw}|{edition[1]}|{reference.geturl()}"]
    return row


def _rijeka_school(main, blocks, rows, url, actual):
    label = re.search(RIJEKA_SCHOOL, main.text(), re.I)
    provider = any(
        urlsplit(urljoin(actual, node.attrs.get("href") or "")).hostname == "rks.ffri.hr"
        for node in main.walk() if node.tag == "a"
    )
    location = any(re.search(RIJEKA_SCHOOL, block.text(), re.I)
                   and re.search(r"\bRijeka\b", block.text(), re.I) for block in blocks)
    print(f"Croatian language school evidence: native name {bool(label)}, "
          f"Rijeka provider link {provider}, Rijeka in the named section {location}, "
          f"native label matched {RIJEKA_ID in rows}", flush=True)
    if RIJEKA_ID in rows or not (label or provider):
        return
    if not label or not (provider or location):
        raise ValueError("Current Rijeka school evidence could not be resolved")
    body = next((block.text() for block in blocks if re.search(RIJEKA_SCHOOL, block.text(), re.I)),
                label[0])
    title = re.sub(r"\s+,", ",", label[0])
    row = _row(url, title, ["training"], "programme-overview", body,
               identity=RIJEKA_ID, hosts=["HR"])
    row["url"] = actual
    rows[RIJEKA_ID] = row


def _programme_rows(main, path, actual):
    url = urljoin(WEBSITE, path)
    cms = [node for node in main.walk() if _class(node, "CmsTekst")]
    scopes = cms or [main]
    blocks = [block for scope in scopes for block in _blocks(scope)]
    if not blocks:
        raise ValueError(f"Programme article has no readable content blocks at {path}")
    rows = {}
    sections = [index for index, block in enumerate(blocks) if block.tag in HEADINGS]
    default = "training" if path == LEARNING else "scholarships"
    diaspora = re.search(DIASPORA_NAME, main.text(), re.I) if path == FUNDING else None

    for index, block in enumerate(blocks):
        section_end = next((position for position in sections if position > index), len(blocks))
        context = "\n".join(node.text() for node in blocks[index:section_end])
        level = int(block.tag[1]) if block.tag in HEADINGS else 7
        governing = next((blocks[position].text() for position in reversed(sections)
                          if position < index and int(blocks[position].tag[1]) < level), "")
        section_categories = _categories(governing)
        if path != FUNDING and SECTION.fullmatch(governing):
            section_categories = section_categories or [default]
        for title, href in _entry_labels(block):
            title = title.strip(" :–—")
            if not title or SECTION.fullmatch(title) or RESOURCE_LINK.fullmatch(title):
                continue
            if URL_TEXT.fullmatch(title):
                if path == FUNDING:
                    name = diaspora[0] if diaspora else ""
                    row = _funding_call(title, href, blocks, index, url, name)
                    if row:
                        _store_programme(rows, row["key"], row, path)
                continue
            if GENERIC_PROGRAMME_TEXT.match(title):
                continue
            stable_label = (block.tag in HEADINGS | {"dt", "li", "th"}
                            or block.text().startswith(title))
            if href and re.search(r"\b(?:offers?|available|learn|take part)\b", block.text(), re.I):
                stable_label = True
            alias = next(((identity, hosts) for pattern, identity, hosts in PROGRAMME_NAMES[path]
                          if stable_label and re.fullmatch(pattern, title, re.I)), None)
            if not alias and any(re.fullmatch(pattern, title, re.I)
                                 for pattern, _, _ in PROGRAMME_NAMES[path]):
                continue
            named = (block.tag in HEADINGS | {"dt", "th"} or block.text() != title
                     or bool(href) or block.tag == "li")
            call_label = CALL_LABEL.match(title)
            if not alias and not named and not call_label:
                continue
            target = _publisher_url(href, url) if href else None
            if target and NEWS_ROUTE.fullmatch(urlsplit(target).path) and not alias:
                continue
            categories = _categories(title)
            if not categories and DIRECTORY.fullmatch(title):
                continue
            section = context if block.tag in HEADINGS else block.text()
            scoped_call = bool(call_label or (named and INLINE_CALL.search(title))
                               or (named and EDITION.search(title)
                                   and (CALL.search(section) or CLOSED.search(section))))
            dated_call = not scoped_call and DATED_APPLICATION.search(section)
            if dated_call and not alias:
                scoped_call = True
            if alias:
                identity, hosts = alias
                categories = [default]
                if identity == DIASPORA_ID:
                    scoped_call, dated_call = False, None
            else:
                identity, hosts = None, []
                local = block.text()
                action = CALL.search(local or title)
                list_label = (block.tag == "li" and section_categories
                              and all(word[0].isupper() for word in title.split()
                                      if len(word) > 3))
                heading_categories = _categories(context) if block.tag in HEADINGS else []
                labelled_section = (block.tag in HEADINGS | {"dt", "th"}
                                    and (section_categories or heading_categories))
                labelled_offer = href and (list_label or labelled_section or scoped_call
                                           or (action and EDUCATION.search(section)))
                if not (categories or scoped_call or labelled_offer or list_label
                        or labelled_section):
                    if action and named and EDUCATION.search(section):
                        raise ValueError(f"Native programme entry has unresolved scope at {path}")
                    continue
                categories = (categories or _categories(local) or heading_categories
                              or section_categories or [default])
                if scoped_call and INLINE_CALL.fullmatch(title) and not (
                        governing or _categories(section) or EDUCATION.search(section)):
                    raise ValueError(f"Native application call lacks a programme subject at {path}")
            kind = "opportunity" if scoped_call else "programme-overview"
            if scoped_call and not identity:
                scope = governing if INLINE_CALL.fullmatch(title) else ""
                identity = _label(f"{scope} {title}").replace(" ", "-")
                if not identity:
                    raise ValueError(f"Native application call lacks a programme label at {path}")
                edition = EDITION.search(title) or DATED_APPLICATION.search(section)
                if edition:
                    identity += "|" + EDITION.search(edition[0])[0]
                if href:
                    reference = urlsplit(urljoin(url, href))
                    if reference.scheme == "https" and reference.netloc and not reference.username:
                        identity += "|" + reference._replace(query="").geturl()
            key = identity or _label(title)
            row = _row(url, title, categories, kind, section, identity=identity, hosts=hosts)
            row["url"] = actual
            _store_programme(rows, key, row, path)
            if alias and dated_call:
                year = EDITION.search(dated_call[0])[0]
                call_key = f"{identity}|{year}"
                row = _row(url, title, categories, "opportunity", section,
                           identity=call_key, hosts=hosts)
                row["url"] = actual
                _store_programme(rows, call_key, row, path)
    if path == LEARNING:
        _rijeka_school(main, blocks, rows, url, actual)
    return list(rows.values())


def _store_programme(rows, key, row, path):
    prior = rows.get(key)
    if not prior:
        rows[key] = row
    elif "opportunity" in (prior["kind"], row["kind"]):
        if row != prior:
            raise ValueError(f"Distinct programme notices share an unresolved identity at {path}")
    elif len(row["body"]) > len(prior["body"]):
        rows[key] = row


def _row(url, title, categories, kind, body, published=None, identity=None, hosts=None):
    return {
        "key": _identity(url, title, kind, identity),
        "title": title, "url": url, "categories": categories, "kind": kind,
        "body": body, "published_at": published, "hosts": hosts or [],
    }


def _identity(url, title, kind, identity):
    if not identity and kind == "programme-overview":
        identity = re.sub(r"[^\w]+", "-", title.casefold()).strip("-")
    return f"{url}|{identity}" if identity else url


def _article_path(url):
    actual = _route(url)
    if not NEWS_ROUTE.fullmatch(urlsplit(actual).path):
        raise ValueError("News article resolved outside the native article routes")
    return actual


def _same_title(left, right):
    left, right = _label(left), _label(right)
    return bool(left and right and (left == right or (
        min(len(left.split()), len(right.split())) >= 5
        and (right.startswith(left + " ") or left.startswith(right + " "))
    )))


def _article_links(links, url):
    leaves = {}
    for link in links:
        target = _publisher_url(link.attrs.get("href"), url)
        label = link.text()
        if target and label and NEWS_ROUTE.fullmatch(urlsplit(target).path):
            leaves[_article_path(target)] = (label, "", None)
    return leaves


def _article(root, url, response_url, card):
    content = _one(
        (node for node in root.walk()
         if node.attrs.get("id") == "main" and _class(node, "NewsOsobnaSadrzaj")),
        "news article",
    )
    heading = _one((node for node in content.walk() if node.tag == "h2"), "news article title")
    body = _one((node for node in content.walk() if _class(node, "CmsTekst")), "news article body")
    title, material = heading.text(), _article_text(body)
    if not title or not material:
        raise ValueError("News article lacks readable title or body")
    card_title, synopsis, published = card
    actual = _article_path(response_url)
    path = urlsplit(url).path
    canonical = _canonicals(root, actual)
    if canonical and (None in canonical or {_article_path(link) for link in canonical} != {actual}):
        raise ValueError(f"Native article canonical conflicts at {path}")
    if (published or url != actual) and not _same_title(card_title, title):
        raise ValueError(f"Native card or programme link differs from its article at {path}")
    links = [node for node in body.walk() if node.tag == "a" and node.attrs.get("href")]
    related = _article_links(links, actual)
    if editorial := RECURRING_EDITORIAL.match(title):
        explicit_call = any(node.tag in HEADINGS and CALL_LABEL.match(node.text())
                            for node in body.walk())
        if explicit_call and not related:
            raise ValueError(f"Editorial article contains an unresolved separate call at {path}")
        series = "student testimonial" if editorial["story"] else "education fair listings"
        dates = list(dict.fromkeys(EVENT_DATE.findall(material)))[:5] if editorial["fair"] else []
        print(f"Editorial {path}, {series}, publication {published or 'unknown'}, "
              f"native date mentions {', '.join(dates) or 'not recorded'}", flush=True)
        return None, related
    categories = _categories(title)
    legacy = LEGACY_NEWS.get(urlsplit(actual).path.strip("/").split("/")[-1])
    previous_legacy = LEGACY_NEWS.get(path.strip("/").split("/")[-1])
    legacy_evidence = legacy or previous_legacy
    if COOPERATION.search(title) and EDUCATION.search(material):
        hosts = ["HR", "MK"] if legacy_evidence == "cooperation-hr-mk-2024-28" else ["HR"]
        row = _row(actual, title, categories or ["scholarships"], "programme-overview",
                   material, published, legacy, hosts)
        return _article_alias(row, url, previous_legacy), related
    application_links = [node.text() for node in links if CALL.search(node.text())
                         or re.search(r"\b(?:application|registration) (?:form|portal)\b",
                                      node.text(), re.I)]
    evidence = f"{title}\n{synopsis}\n{material}"
    candidate = (CALL.search(evidence) or application_links
                 or (categories and CLOSED.search(material)))
    if not categories and re.search(r"\b(?:prolongation of stay|residence permits?|"
                                    r"visa requirements?|immigration rules)\b", title, re.I):
        return None, related
    if not candidate:
        if legacy_evidence:
            raise ValueError(f"Existing call lacks readable application evidence at {path}")
        return None, related
    categories = categories or _categories(material) or _categories(synopsis)
    if not categories and EDUCATION.search(evidence):
        categories = ["training"]
    if not categories:
        raise ValueError(f"Native application notice has unresolved scope at {path}")
    hosts = ["HR"] if legacy_evidence or re.search(
        r"\b(?:in Croatia|University of Zagreb|University of Rijeka|University of Split)\b",
        f"{title} {material}", re.I
    ) else []
    row = _row(actual, title, categories, "opportunity", material, published, legacy, hosts)
    return _article_alias(row, url, previous_legacy), related


def _article_alias(row, requested, legacy):
    if row["url"] != requested:
        row["alternate_keys"] = [_identity(requested, row["title"], row["kind"], legacy)]
    return row


def _merge_article(prior, row):
    if not prior:
        return row
    if (not _same_title(prior["title"], row["title"]) or prior["kind"] != row["kind"]
            or prior["body"] != row["body"] or (
                prior["published_at"] and row["published_at"]
                and prior["published_at"] != row["published_at"]
            )):
        path = urlsplit(row["url"]).path
        raise ValueError(f"Resolved news article has conflicting evidence at {path}")
    row["published_at"] = row["published_at"] or prior["published_at"]
    row["alternate_keys"] = sorted(set(
        prior.get("alternate_keys", []) + row.get("alternate_keys", [])
    ))
    row["hosts"] = sorted(set(prior["hosts"] + row["hosts"]))
    return row


def _read_page(client, url, gaps, *, inventory):
    """Defer local failures while preserving publisher-wide stops."""
    try:
        html, _ = client.get(url, inventory=inventory)
        return html
    except Blocked:
        raise
    except ValueError as error:
        if str(error) != "Unexpected publisher redirect origin":
            raise
        gaps.append(f"{urlsplit(url).path}: {error}")
        return None
    except RuntimeError as error:
        message = str(error)
        if message != "Publisher redirect limit exceeded" and not re.match(
                r"^(?:HTTP (?:404|410|5\d\d) at /|/.* failed with )", message):
            raise
        if not inventory and client.response_url == url and message.startswith("HTTP 410 "):
            print(f"Removed news article: {message}", flush=True)
            return None
        gaps.append(f"{urlsplit(url).path}: {message}" if message.startswith("Publisher") else message)
        print(f"Unresolved collection gap: {message}", flush=True)
        return None


def get_data(client, stats, observations):
    """Follow archive pagination and classify each complete native article."""
    visited_policies = {urljoin(WEBSITE, path) for path in POLICIES}
    for path in POLICIES:
        _policy(client, urljoin(WEBSITE, path), observations)

    rows = []
    linked = {}
    gaps = []
    for path in ENTRIES[:-1]:
        url = urljoin(WEBSITE, path)
        html = _read_page(client, url, gaps, inventory=True)
        if html is None:
            continue
        response_url = client.response_url
        root = _document(html, urlsplit(response_url).path, observations=observations)
        main, actual = _programme_article(root, path, response_url)
        _policies(client, root, visited_policies, observations)
        if not main.text():
            raise ValueError(f"Programme article has no readable content at {path}")
        programmes = _programme_rows(main, path, actual)
        explicit_empty = re.search(
            r"\b(?:no|currently no) (?:programmes|scholarships|courses)\b", main.text(), re.I
        )
        if not programmes and not explicit_empty:
            raise ValueError(f"Programme article has no readable programme entries at {path}")
        print(f"Verified programme inventory at {path}, records {len(programmes)}", flush=True)
        rows.extend(programmes)
        stats["programme_pages"] += 1
        linked.update(_article_links((node for node in main.walk() if node.tag == "a"), actual))

    archive = {}
    visited = set()
    pending = {0: urljoin(WEBSITE, ARCHIVE)}
    while pending:
        page = min(pending)
        url = pending.pop(page)
        visited.add(page)
        html = _read_page(client, url, gaps, inventory=True)
        if html is None:
            continue
        response_url = client.response_url
        root = _document(html, f"news archive page {page + 1}", observations=observations)
        _policies(client, root, visited_policies, observations)
        try:
            if _page_index(response_url) != page:
                raise ValueError("News archive redirected away from requested page")
            count, numbered = _news_page(root, url, archive, gaps)
        except ValueError as error:
            gaps.append(f"Archive page {page + 1}: {error}")
            continue
        for index, target in numbered.items():
            if index not in visited:
                pending[index] = target
        stats["archive_pages"] += 1
        stats["archive_cards"] += count
    if len(visited) != max(visited) + 1:
        gaps.append("News archive skipped a page without an advertised link")

    remaining = linked | archive
    articles = set(remaining)
    resolved = set()
    article_rows = {}
    while remaining:
        target = next(iter(remaining))
        card = remaining.pop(target)
        html = _read_page(client, target, gaps, inventory=False)
        if html is None:
            continue
        response_url = client.response_url
        root = _document(html, urlsplit(response_url).path, observations=observations)
        _policies(client, root, visited_policies, observations)
        try:
            row, related = _article(root, target, response_url, card)
        except ValueError as error:
            gaps.append(f"{urlsplit(target).path}: {error}")
            continue
        resolved.add(_article_path(response_url))
        for link, label in related.items():
            if link not in articles:
                remaining[link] = label
                articles.add(link)
        stats["articles"] += 1
        if row:
            try:
                article_rows[row["url"]] = _merge_article(article_rows.get(row["url"]), row)
            except ValueError as error:
                gaps.append(str(error))

    stats["editorial"] = len(resolved - article_rows.keys())
    if gaps:
        raise ValueError(f"Incomplete collection ({len(gaps)} gaps). {gaps[0]}")
    rows.extend(article_rows.values())
    return rows
