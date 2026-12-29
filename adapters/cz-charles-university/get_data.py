"""Read the public Charles University funding pages and notices."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import io
import re
import ssl
import time
from urllib.error import HTTPError
import urllib.parse
from urllib.request import Request
import xml.etree.ElementTree as ET
import zipfile

from common.http_access import Client, USER_AGENT
from common.robots import Blocked
from common.rate_limit import RateLimit, _retry_delay
from common import timing

SOURCE_ID = "cz-charles-university"
SOURCE_URL = "https://cuni.cz/UKEN-927.html"
WEBSITE_URL = "https://cuni.cz/UKEN-1617.html"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "CZ"
PUBLISHER_TYPE = "university"
ATTRIBUTION = "Charles University"
MFF_URL = "https://www.mff.cuni.cz/en/admissions/scholarships"
FSV_URL = (
    "https://fsv.cuni.cz/en/study/"
    "scholarships-funding-and-fees/fsv-uk-scholars-program"
)
MFF_DETAILS = {
    "cs": "cstf-scholarships",
    "math": "prague-mathematics-tuition-fee-scholarships",
    "physics": "prague-physics-tuition-fee-scholarships",
    "linguistics": "computational-linguistics-scholarship",
}
_INVENTORY_URLS = {
    WEBSITE_URL,
    "https://cuni.cz/UKEN-2497.html",
    "https://cuni.cz/UKEN-2528.html",
    "https://cuni.cz/UKEN-2396.html",
    "https://cuni.cz/UKEN-2366.html",
    "https://centrumcarolina.cuni.cz/CAENG-70.html",
    MFF_URL,
}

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
            class_name is None or class_name in (n.attrs.get("class") or "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise ValueError("Expected one " + description)
    return next(iter(values))


def content(root, url):
    """Select reviewed publisher content without navigation or tracking code."""
    host = urllib.parse.urlsplit(url).hostname
    if host == "ujop.cuni.cz":
        return one(nodes(root, "body"), "UJOP document")
    if host == "www.mff.cuni.cz":
        return one(
            [node for node in root.walk() if node.attrs.get("id") == "content"],
            "MFF content",
        )
    if host == "fsv.cuni.cz":
        return one(nodes(root, "div", "main-content"), "FSV content")
    if host == "centrumcarolina.cuni.cz":
        return one(nodes(root, "div", "dright"), "programme content")
    return one(nodes(root, "div", "content"), "CU content")


def is_inventory_url(url):
    """Apply the inventory gap to official MFF occurrence detail routes."""
    if url in _INVENTORY_URLS:
        return True
    return any(
        re.fullmatch(re.escape(f"{MFF_URL}/{slug}-") + r"20\d{2}", url)
        for slug in MFF_DETAILS.values()
    )


class Budget(RateLimit):
    """Retain the publisher's minimum gaps even with explicit quota headers."""

    def __init__(self, *sources):
        super().__init__()
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0
        self.collect_until = float("inf")
        timing.apply(self, *sources)

    def wait(self, inventory):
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
        gap = max(self.physical_gap, self.quota_interval or 0)
        self.retry_at = max(self.retry_at, now + gap)

    def observe(self, status, headers):
        if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
            self.retry_at = max(
                self.retry_at, time.time() + 1800 * 2 ** self.strikes
            )
        super().observe(status, headers)


class Publisher(Client):
    """Use one budget across faculty origins, including robots and redirects."""

    def __init__(self, limiter):
        super().__init__(SOURCE_URL)
        self.limiter = limiter
        self.policies = {}
        self.denied = set()

    def check_origin(self, host):
        self.website = "https://" + host
        self.check_robots(self.check_access())
        self.policies[host] = self.rules
        self.physical_delay()

    def physical_delay(self):
        budget = self.limiter
        budget.physical_gap = max(budget.physical_gap, self.rules.delay)
        budget.robots_delay = budget.physical_gap
        budget.retry_at = max(
            budget.retry_at, time.time() + budget.physical_gap
        )

    def _request(self, url, inventory):
        budget = self.limiter
        path = urllib.parse.urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            budget.wait(inventory)
            print("GET", path, attempt + 1)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    print("HTTP", status, path)
                    budget.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Challenge at {path}")
                    body = response.read()
                    if headers.get("Content-Encoding") == "gzip":
                        body = gzip.decompress(body)
                    if re.search(
                        rb"verify (?:that )?you are human|"
                        rb"checking your browser|"
                        rb"cf-challenge|<title>\s*(?:access denied|"
                        rb"just a moment|"
                        rb"request blocked|login|sign in)|type=[\"']password",
                        body, re.I,
                    ):
                        raise Blocked(f"Access challenge at {path}")
                if not attempt and (status == 429 or 500 <= status < 600):
                    continue
                return status, headers, body
            finally:
                budget.complete(inventory)
                print("Completed", time.time(), path)

    def fetch(self, url, inventory=False, policy=False):
        for _ in range(6):
            parts = urllib.parse.urlsplit(url)
            host = parts.netloc
            if parts.scheme != "https" or not (
                host == "cuni.cz" or host.endswith(".cuni.cz")
            ) or parts.username:
                raise ValueError("Unexpected publisher origin")
            if policy and (
                parts.path != "/robots.txt" or parts.query
                or host != urllib.parse.urlsplit(self.website).netloc
            ):
                raise ValueError("Unexpected robots redirect")
            if host in self.denied:
                raise Blocked(f"Unavailable publisher {host}")
            if not policy:
                if host not in self.policies:
                    try:
                        self.check_origin(host)
                    except Exception:
                        self.denied.add(host)
                        raise
                self.policies[host].check(url)
            try:
                status, headers, body = self._request(url, inventory)
            except Blocked:
                self.denied.add(host)
                raise
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                url = urllib.parse.urljoin(url, headers["Location"])
                continue
            if policy and status in (404, 410, 204):
                return b"", headers
            if status != 200:
                raise RuntimeError(f"HTTP {status} {parts.path}")
            return body, headers
        raise RuntimeError("Too many redirects")

    def _get(self, url, inventory, policy):
        body, headers = self.fetch(url, inventory, policy)
        encoding = headers.get_content_charset() or "utf-8-sig"
        return body.decode(encoding), headers

    def page(self, url):
        document, _ = self._get(url, is_inventory_url(url), False)
        if not re.search(r"</body\s*>", document, re.I):
            raise ValueError("Incomplete HTML")
        root = PublisherHTML(document).root
        for link in nodes(root, "link"):
            if "alternate" in (link.attrs.get("rel") or ""):
                print("Alternate", link.attrs.get("type"))
        section = content(root, url)
        if not section.text():
            raise ValueError("Empty funding page")
        return section


def get_data(publisher):
    urls = {
        "mobility": SOURCE_URL,
        "hub": WEBSITE_URL,
        "point": "https://cuni.cz/UKEN-924.html",
        "havel": "https://cuni.cz/UKEN-2329.html",
        "international": "https://cuni.cz/UKEN-2497.html",
        "foundations": "https://cuni.cz/UKEN-2528.html",
        "barrande": "https://cuni.cz/UKEN-2330.html",
        "jasso": "https://cuni.cz/UKEN-2338.html",
        "mext": "https://cuni.cz/UKEN-2339.html",
        "germany": "https://cuni.cz/UKEN-2396.html",
        "erasmus": "https://cuni.cz/UKEN-2366.html",
        "rates": "https://cuni.cz/UKEN-2583.html",
        "travel": "https://cuni.cz/UKEN-2584.html",
        "supplement": "https://cuni.cz/UKEN-2585.html",
        "global": "https://cuni.cz/UKEN-2361.html",
        "carolina": "https://centrumcarolina.cuni.cz/CAENG-70.html",
        "acute": "https://cuni.cz/UKEN-1398.html",
        "mff": MFF_URL,
        "fsv": FSV_URL,
    }
    pages = {}
    errors = []
    for key, url in urls.items():
        try:
            section = publisher.page(url)
            pages[key] = (url, section)
            print(key, len(section.text()), len(nodes(section, "a")))
        except Exception as error:
            print(key, type(error).__name__, error)
            errors.append(error)
    collect_details(pages, publisher, errors)
    if errors:
        raise next(
            (error for error in errors if isinstance(error, Blocked)),
            errors[0],
        )
    return pages


def collect_details(pages, publisher, errors):
    seen = set()
    for key, url in detail_links(pages, errors):
        if (key, url) in seen:
            continue
        seen.add((key, url))
        try:
            if key in pages:
                raise ValueError(f"Multiple {key} application notices")
            if key == "german-call":
                pages[key] = german_document(publisher, url)
            else:
                pages[key] = (url, publisher.page(url))
            print(key, len(pages[key][1].text()))
        except Exception as error:
            print(key, type(error).__name__, error)
            errors.append(error)


def detail_links(pages, errors):
    for source in ("germany", "hub", "mff"):
        if source not in pages:
            continue
        url, section = pages[source]
        for link in nodes(section, "a"):
            href = link.attrs.get("href") or ""
            if source == "germany" and not (
                href.lower().endswith(".docx")
                and re.search(r"monthly|one.month", link.text(), re.I)
            ):
                continue
            try:
                target = urllib.parse.urljoin(url, href)
                host = urllib.parse.urlsplit(target).hostname
            except ValueError:
                errors.append(ValueError(f"Invalid link on {source}"))
                print(source, "Invalid link")
                continue
            if source == "germany":
                yield "german-call", target
            elif source == "hub" and host == "ujop.cuni.cz":
                yield "ujop", target
            elif source == "mff":
                for role, slug in MFF_DETAILS.items():
                    if target.startswith(f"{MFF_URL}/{slug}-"):
                        yield role, target


def german_document(publisher, target):
    body, _ = publisher.fetch(target)
    try:
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 2_000_000:
                raise ValueError("Oversized Germany notice")
            root = ET.fromstring(archive.read(info))
        namespace = (
            "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        )
        paragraphs = []
        for paragraph in root.iter(namespace + "p"):
            paragraphs.append(
                "".join(
                    item.text or "" for item in paragraph.iter(namespace + "t")
                )
            )
        plain = " ".join(" ".join(paragraphs).split())
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as error:
        raise ValueError(
            "Invalid Germany application notice"
        ) from error
    document = Node()
    document.children = [plain]
    return target, document
