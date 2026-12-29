"""Collect SAIA's public scholarship catalogues under one publisher budget."""

from datetime import datetime, timezone
from http.client import HTTPException
from http.cookiejar import CookieJar
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlencode, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked, Robots
from common.timing import apply

EN_LIST_URL = "https://grants.saia.sk/Pages/ProgramZoznam.aspx?Type=ALL"
SK_LIST_URL = "https://granty.saia.sk/Pages/ProgramZoznam.aspx?Lang=sk"
HOSTS = {
    "grants.saia.sk", "granty.saia.sk",
}


class GoneDetail(RuntimeError):
    """The listed programme URL explicitly returned HTTP 410."""


class PublisherDeferred(Exception):
    """The shared wait exceeds the remaining collection window."""


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class Catalogue(Client):
    """Keep ASP.NET navigation cookies and robots policies per origin."""

    def __init__(self, *timings):
        super().__init__(EN_LIST_URL)
        self.opener.add_handler(HTTPCookieProcessor(CookieJar()))
        self.policies = {}
        self.blocked = {}
        self.epoch_starts = []
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        apply(self.limiter, *timings)
        # The scheduled Slovak scan was refused at the 30-second cadence.
        self.slovak_gap = 45
        for timing in timings:
            gap = timing.get("slovak_gap")
            if type(gap) in (int, float) and 45 < gap < 253402300799:
                self.slovak_gap = max(self.slovak_gap, gap)
        self.limiter.collect_until = time.monotonic() + 6 * 3600 - 300

    def request(self, url, inventory, data=None, referer=None):
        headers = {"User-Agent": USER_AGENT}
        if referer:
            headers["Referer"] = referer
        request = Request(url, data=data, headers=headers)
        limit = self.limiter
        parts = urlsplit(url)
        path = parts.netloc + parts.path
        for attempt in range(2):
            if inventory:
                gap = limit.inventory_gap
                if parts.netloc == urlsplit(SK_LIST_URL).netloc:
                    gap = max(gap, self.slovak_gap)
                page_at = limit.inventory_at + gap
                limit.retry_at = max(limit.retry_at, page_at)
            try:
                limit.wait(inventory)
            except RuntimeError as error:
                if self.blocked:
                    raise Blocked("; ".join(self.blocked.values())) from error
                raise PublisherDeferred(str(error)) from error
            self.epoch_starts.append(time.time())
            self.epoch_starts = self.epoch_starts[-5:]
            denied = challenge = False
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
                status = response.status
                headers = response.headers
                denied = status in (401, 403, 451)
                challenge = headers.get("cf-mitigated") == "challenge"
                with response:
                    reset = limit.quota_until
                    interval = limit.quota_interval
                    limit.observe(status, headers)
                    resets = [reset, limit.quota_until]
                    for prefix in ("RateLimit-", "X-RateLimit-"):
                        value = _integer(headers.get(prefix + "Reset"))
                        if value and limit.quota_interval:
                            resets.append(
                                value if value >= 1_000_000_000
                                else time.time() + value
                            )
                    policy = headers.get("RateLimit-Policy") or headers.get(
                        "RateLimit-Limit", ""
                    )
                    for seconds in re.findall(r";\s*w\s*=\s*(\d{1,9})", policy):
                        if limit.quota_interval:
                            resets.append(time.time() + int(seconds))
                    limit.quota_until = max(resets)
                    if interval:
                        limit.quota_interval = max(
                            interval, limit.quota_interval or 0
                        )
                    if status == 429:
                        limit.physical_gap = max(
                            limit.physical_gap,
                            min(30, 12.2 * 2 ** min(limit.strikes, 2))
                        )
                        limit.inventory_gap = max(
                            limit.inventory_gap,
                            min(90, 30 * 2 ** min(limit.strikes, 2))
                        )
                        if _retry_delay(headers.get("Retry-After")) is None:
                            delay = 1800 * 2 ** min(limit.strikes - 1, 28)
                            retry = min(253402300798, time.time() + delay)
                            limit.retry_at = max(limit.retry_at, retry)
                    if denied or challenge:
                        print("HTTP", status, "challenge", challenge,
                              "retry", headers.get("Retry-After"))
                        raise Blocked(f"HTTP {status} at {path}")
                    try:
                        body = response.read()
                    except (OSError, HTTPException):
                        if attempt:
                            raise
                        continue
                    if re.search(
                        rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                        rb"request blocked|verify (?:that )?you are human|"
                        rb"checking your browser|just a moment\.\.\.)",
                        body, re.I,
                    ):
                        challenge = True
                        raise Blocked(f"Publisher challenge at {path}")
            except Exception as error:
                if (denied or challenge) and not isinstance(error, Blocked):
                    raise Blocked(f"HTTP {status} at {path}") from error
                raise
            finally:
                limit.complete(inventory)
                now = time.time()
                if inventory:
                    limit.inventory_at = now
                gap = max(limit.physical_gap, limit.robots_delay,
                          limit.quota_interval or 0)
                limit.retry_at = max(limit.retry_at, now + gap)
                print(utc_now(), path, "next", limit.retry_at)
            print("HTTP", status, "challenge", challenge,
                  "retry", headers.get("Retry-After"),
                  "quota", limit.quota_interval, limit.quota_until)
            if not attempt and (status == 429 or 500 <= status < 600):
                continue
            return status, headers, body

    def fetch(self, url, inventory=False, data=None, referer=None,
              policy=False):
        for hop in range(6):
            parts = urlsplit(url)
            if parts.scheme != "https" or parts.netloc not in HOSTS:
                raise Blocked("Outside permitted SAIA origins")
            if parts.netloc in self.blocked:
                raise Blocked(self.blocked[parts.netloc])
            if policy and (
                parts.path != "/robots.txt" or parts.query or parts.fragment
            ):
                raise Blocked("Unexpected robots redirect")
            if not policy:
                if parts.netloc not in self.policies:
                    self.check_access(parts.netloc)
                self.policies[parts.netloc].check(url)
            status, headers, body = self.request(
                url, inventory, data, referer
            )
            if policy and status in (204, 404, 410):
                return b"", headers
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                target = urljoin(url, headers["Location"])
                if urlsplit(target).netloc != parts.netloc:
                    raise Blocked("Unexpected cross-origin redirect")
                if status in (301, 302, 303):
                    data = None
                url = target
                continue
            if status == 410 and not inventory and not policy and hop == 0:
                raise GoneDetail(parts.path)
            if status != 200:
                raise RuntimeError(f"HTTP {status} at {parts.path}")
            return body, headers
        raise RuntimeError("Too many redirects")

    def check_access(self, host):
        body, _ = self.fetch(f"https://{host}/robots.txt", policy=True)
        rules = Robots(body.decode("utf-8-sig"))
        self.policies[host] = rules
        limit = self.limiter
        limit.robots_delay = max(limit.robots_delay, rules.delay)
        limit.physical_gap = max(limit.physical_gap, rules.delay)
        limit.retry_at = max(limit.retry_at, time.time() + rules.delay)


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
            or class_name in (n.attrs.get("class") or "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise ValueError("Expected one " + description)
    return values[0]


EN_FIELDS = (
    "Home country", "Host country", "Field of study/research",
    "Type of support",
    "Support category", "Target group (when applying for the scholarship)",
    "Duration", "Finance source", "Quota", "Offered support", "Deadline",
    "Submission of applications", "Application form and supporting documents",
    "Other relevant information", "Programme administrator",
    "Selection procedure", "Attachments",
)
SK_FIELDS = (
    "Domovská krajina", "Krajina pobytu", "Študijný/vedný odbor", "Typ podpory",
    "Kategória podpory", "Cieľová skupina (v čase realizácie)", "Trvanie",
    "Zdroj financovania", "Kvóta", "Poskytovaná podpora",
    "Uzávierka pre podávanie žiadostí",
    "Podávanie žiadosti", "Formulár žiadosti a podkladové materiály",
    "Ďalšie dôležité informácie", "Administrátor programu",
    "Priebeh výberu", "Prílohy",
)
ALIASES = {"567": "587", "576": "581", "577": "582", "578": "583",
           "579": "585", "661": "780", "762": "808", "675": "807",
           "663": "686", "664": "665", "672": "674", "792": "106"}
VISEGRAD_MENUS = {"842": ("702", "703", "704", "821"),
                  "843": ("223", "779", "443", "822", "823", "824"),
                  "844": ("827", "176", "826", "481", "825")}


def html_root(body, headers=None):
    charset = headers.get_content_charset() if headers is not None else None
    return PublisherHTML(body.decode(charset or "utf-8", "strict")).root


def detail_facts(body, lang, headers=None):
    root = html_root(body, headers)
    table = one([
        n for n in root.walk()
        if n.attrs.get("id") == "ctl00_CphContent_programDetail"
    ], "programme detail table")
    title = one(nodes(root, "title"), "programme title").text()
    fields = {}
    for row in nodes(table, "tr"):
        cells = [c for c in row.children
                 if isinstance(c, Node) and c.tag == "td"]
        if len(cells) != 2:
            continue
        prefix = "ctl00_CphContent_label_ProgramDetail_"
        labels = [n for n in cells[0].walk() if n.tag == "span"
                  and n.attrs.get("id", "").startswith(prefix)]
        # Nested contacts are not programme dimensions; use only actual labels.
        if not labels:
            continue
        label = labels[0].text()
        if label in fields:
            raise ValueError("Repeated programme dimension")
        fields[label] = cells[1].text()
    if not fields:
        raise ValueError("Missing programme fields")
    return title, fields, root


def listing_page(body, url, headers=None):
    root = html_root(body, headers)
    table = one([n for n in root.walk() if n.tag == "table"
                 and n.attrs.get("id") == "ctl00_CphContent_gvProgramy"],
                "programme listing")
    entries, pager = [], []
    incomplete = False
    for link in nodes(table, "a"):
        href = link.attrs.get("href") or ""
        match = re.fullmatch(r"ProgramDetail\.aspx\?Program=([0-9]+)", href)
        if match:
            title = link.text()
            if not title:
                incomplete = True
            entries.append({"id": match[1], "title": title,
                            "url": urljoin(url, href)})
        elif "ProgramDetail" in href or "Program=" in href or not href:
            incomplete = True
        elif "Page$" in href:
            match = re.fullmatch(
                r"javascript:__doPostBack\('([^']+)','Page\$([0-9]+)'\)", href
            )
            if not match:
                incomplete = True
                continue
            try:
                pager.append((match[1], int(match[2])))
            except ValueError:
                incomplete = True
    # GridView renders the current page as a span beside the postback links.
    current = []
    for row in nodes(table, "tr"):
        cells = [cell for cell in row.children
                 if isinstance(cell, Node) and cell.tag == "td"]
        if not any("Page$" in (link.attrs.get("href") or "")
                   for cell in cells for link in nodes(cell, "a")):
            continue
        current.extend(span.text() for cell in cells for span in cell.children
                       if isinstance(span, Node) and span.tag == "span"
                       and span.text().isdecimal())
    return root, entries, pager, current, incomplete or not entries


def public_form(root, url):
    form = one([n for n in root.walk() if n.tag == "form"
                and n.attrs.get("id") == "aspnetForm"], "public listing form")
    action = urljoin(url, form.attrs.get("action") or "")
    parsed, origin = urlsplit(action), urlsplit(url)
    if (parsed.scheme != origin.scheme or parsed.netloc != origin.netloc
            or parsed.path != "/Pages/ProgramZoznam.aspx"):
        raise ValueError("Public listing form action changed")
    fields = []
    for node in form.walk():
        name = node.attrs.get("name")
        if not name or "disabled" in node.attrs:
            continue
        if node.tag == "input":
            kind = (node.attrs.get("type") or "text").lower()
            if kind in ("button", "submit", "image", "reset", "file"):
                continue
            if kind in ("checkbox", "radio") and "checked" not in node.attrs:
                continue
            fields.append((name, node.attrs.get("value", "")))
        elif node.tag == "select":
            options = nodes(node, "option")
            selected = [x for x in options if "selected" in x.attrs]
            selected = selected or options[:1]
            fields.extend((name, x.attrs.get("value", x.text()))
                          for x in selected)
        elif node.tag == "textarea":
            fields.append((name, node.text()))
    names = [key for key, _ in fields]
    if "__VIEWSTATE" not in names or "__EVENTVALIDATION" not in names:
        raise ValueError("Public navigation integrity fields missing")
    return form, action, fields


def navigate(client, root, url, replacements):
    _, action, fields = public_form(root, url)
    fields = [(key, value) for key, value in fields
              if key not in replacements]
    fields.extend(replacements.items())
    body, headers = client.fetch(
        action, True, urlencode(fields).encode(), url
    )
    return listing_page(body, action, headers)


def inventory(client, url, entries, errors, initial=None):
    body, headers = initial or client.fetch(url, True)
    root, batch, pager, current, incomplete = listing_page(body, url, headers)
    page = 1
    host = urlsplit(url).netloc
    while True:
        print(host, page, len(batch))
        if incomplete:
            errors.append(f"{host} page {page}: incomplete listing")
        for entry in batch:
            pid = entry["id"]
            previous = entries.setdefault(pid, entry)
            if previous != entry:
                errors.append(f"{host} page {page}: conflicting programme {pid}")
        if page == 1 and url == EN_LIST_URL and not any(
            item.attrs.get("href") == SK_LIST_URL for item in nodes(root, "a")
        ):
            errors.append("Missing linked Slovak catalogue")
        if (page > 1 or pager) and current != [str(page)]:
            errors.append(f"{host} page {page}: unverified pager position")
            return
        targets = {key for key, number in pager if number == page + 1}
        if not targets:
            if any(number >= page for _, number in pager):
                raise ValueError("Unverified terminal page")
            return
        page += 1
        root, batch, pager, current, incomplete = navigate(client, root, url, {
            "__EVENTTARGET": one(sorted(targets), "next page"),
            "__EVENTARGUMENT": f"Page${page}",
        })


def details(client, entries, pages, withdrawn, errors):
    for pid, entry in list(entries.items()):
        try:
            body, headers = client.fetch(entry["url"])
            pages.setdefault(pid, (body, headers, utc_now()))
        except GoneDetail:
            print(pid, "HTTP 410 Gone")
            withdrawn.add(entry["url"])
            del entries[pid]
        except Blocked:
            raise
        except (OSError, RuntimeError, HTTPException, ValueError) as error:
            host = urlsplit(entry["url"]).netloc
            errors.append(f"{host} programme {pid}: {type(error).__name__}")


def get_data(client, pages, initial=None, *, withdrawn):
    english, slovak = {}, {}
    errors = []
    catalogues = (
        (EN_LIST_URL, english, initial),
        (SK_LIST_URL, slovak, None),
    )
    for url, inventory_entries, first in catalogues:
        host = urlsplit(url).netloc
        try:
            inventory(client, url, inventory_entries, errors, first)
        except Blocked as error:
            client.blocked[host] = str(error)
        except (OSError, RuntimeError, HTTPException, ValueError) as error:
            errors.append(f"{host} listing: {type(error).__name__}")
    overlap = english.keys() & slovak.keys()
    if overlap:
        errors.append(f"Overlapping catalogue identifiers: {sorted(overlap)}")
    for url, entries, _ in catalogues:
        host = urlsplit(url).netloc
        if host in client.blocked:
            continue
        try:
            details(client, entries, pages, withdrawn, errors)
        except Blocked as error:
            client.blocked[host] = str(error)
    for error in errors:
        print(error)
    if client.blocked:
        raise Blocked("; ".join(client.blocked.values()))
    if errors:
        raise RuntimeError("Incomplete SAIA collection")
    return english | slovak
