"""Collect Ford's public intern search and verify every job detail."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request
import zlib

from common import http_access
from common import rate_limit
from common import robots

SOURCE_URL = 'https://www.careers.ford.com/en/search-jobs?k=intern'
WEBSITE_URL = 'https://www.careers.ford.com/en/students-graduates'
HOST = 'www.careers.ford.com'


class Deferred(RuntimeError):
    """The publisher wait must carry over to another run."""


class FordClient(http_access.Client):
    """Keep Ford's minimum gaps even when the server supplies a quota."""

    def __init__(self):
        """Start with the established gaps before applying saved timing."""
        super().__init__(WEBSITE_URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        """Inspect throttling bodies and retry only cleanly closed responses.

        The shared client skips 429 bodies and retries failed body reads.
        """
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={'User-Agent': http_access.USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.wait(inventory, timeout=90)
            print(f'GET {path} attempt {attempt + 1}', flush=True)
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    self.backoff()
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path}: {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status >= 400:
                        print(f'HTTP {status} {path}')
                    if status in (401, 403, 451):
                        raise robots.Blocked(f'HTTP {status} refusal at {path}')
                    if headers.get('cf-mitigated', '').lower() == 'challenge':
                        raise robots.Blocked(f'Publisher challenge at {path}')
                    if status == 429:
                        self.learn_gap()
                    elif 500 <= status < 600:
                        self.backoff()
                    body = response.read()
                    truncated = (getattr(response, 'length', 0) or 0) > 0
                    encoding = headers.get('Content-Encoding', '').lower()
                    if body.startswith(b'\x1f\x8b') or encoding == 'gzip':
                        body = gzip.decompress(body)
                if visible_refusal(body.decode('utf-8', 'replace')):
                    raise robots.Blocked(f'Publisher challenge at {path}')
                if truncated:
                    raise HTTPException('Truncated Ford response')
                if status != 429 and not 500 <= status < 600:
                    return status, headers, body
                if attempt and status == 429:
                    raise Deferred(f'HTTP 429 at {path}')
                if attempt:
                    raise RuntimeError(f'HTTP {status} at {path}')
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                if status == 429:
                    raise Deferred(f'HTTP 429 at {path}') from error
                raise RuntimeError(f'Unreadable response at {path}') from error
            finally:
                limit.complete(inventory)
                now = time.time()
                gap = max(limit.physical_gap, limit.robots_delay,
                          limit.quota_interval or 0)
                limit.retry_at = max(limit.retry_at, now + gap)
                if inventory:
                    limit.inventory_at = max(
                        limit.inventory_at, now + limit.inventory_gap)
                print('Completed', now, 'next', limit.retry_at)

    def backoff(self):
        self.limiter.strikes += 1
        self.learn_gap()

    def learn_gap(self):
        """Increase only new floors, without shortening an existing wait."""
        limit = self.limiter
        learned = min(60, 12.2 * 2 ** min(limit.strikes, 3))
        limit.physical_gap = max(limit.physical_gap, learned)
        limit.inventory_gap = max(limit.inventory_gap, limit.physical_gap)


def visible_refusal(text):
    """Recognize visible denial or verification prompts outside scripts."""
    root = Document(text).root
    for node in root.nodes(lambda n: n.tag in {'footer', 'nav', 'aside'}):
        node.children.clear()
    return bool(re.search(
        r'\b(?:verify (?:that )?you are human|checking your browser|'
        r'enable cookies to continue|unusual traffic|access denied|'
        r'request blocked|sign in to continue)\b|just a moment\.\.\.',
        root.text(), re.I))


class AdapterError(ValueError):
    """The published data cannot establish a complete current snapshot."""


class Node:
    """A small HTML tree for Ford result cards and structured details."""

    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, attrs or {}, []

    def nodes(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Node):
                result.extend(child.nodes(predicate))
        return result

    def text(self):
        """Return normalized visible text, omitting scripts and hidden nodes."""
        style = (self.attrs.get("style") or "").replace(" ", "")
        if (self.tag in {"script", "style", "template", "noscript"}
                or self.attrs.get("aria-hidden") == "true"
                or "display:none" in style):
            return ""
        parts = (c.text() if isinstance(c, Node) else c for c in self.children)
        return " ".join(" ".join(parts).split())


class Document(HTMLParser):
    """Read Ford's HTML fragments and job pages using the standard library."""

    VOID = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"
    }

    def __init__(self, text):
        """Build the tree from one publisher document or fragment."""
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


def inventory_url(page):
    """Use the public search parameters advertised by Ford's frontend."""
    query = urllib.parse.urlencode({
        "CurrentPage": page,
        "RecordsPerPage": 15,
        "Keywords": "intern",
        "SearchResultsModuleName": "Section 6 - Search Results List",
        "SearchFiltersModuleName": "Section 6 - Search Filters",
    })
    return "https://" + HOST + "/en/search-jobs/results?" + query


def canonical_job(url):
    """Return the TalentBrew ID and canonical URL on Ford's careers site."""
    if not isinstance(url, str):
        raise AdapterError("Invalid Ford job URL")
    parsed = urllib.parse.urlsplit(url)
    match = re.fullmatch(r"/en/job/[^/]+/[^/]+/48560/([1-9][0-9]*)",
                         urllib.parse.unquote(parsed.path))
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or parsed.query or
            parsed.fragment or not match):
        raise AdapterError("Outside official Ford job identity")
    return match.group(1), urllib.parse.urlunsplit(
        ("https", HOST, parsed.path, "", ""))


def parse_inventory(text, requested):
    """Check the requested page, result totals and individual job links."""
    try:
        payload = json.loads(text)
    except (ValueError, TypeError) as error:
        raise AdapterError("Invalid Ford search JSON") from error
    if not isinstance(payload, dict):
        raise AdapterError("Invalid Ford search response")
    if (requested == 1 and payload.get("hasJobs") is False
            and payload.get("results") == ""
            and payload.get("hasContent") is False):
        return [], 0, 1, True
    if (payload.get("hasJobs") is not True or
            not isinstance(payload.get("results"), str)):
        raise AdapterError("Ford search no longer exposes nonempty job results")
    root = Document(payload["results"]).root
    sections = list(
        root.nodes(lambda n: n.tag == "section" and n.attrs.get("id") ==
                   "search-results"))
    if len(sections) != 1:
        raise AdapterError("Ford search result section is ambiguous")
    section = sections[0]
    values = {}
    for key in ("current-page", "total-pages", "total-results",
                "records-per-page"):
        value = section.attrs.get("data-" + key) or ""
        if not re.fullmatch(r"[1-9][0-9]*", value):
            raise AdapterError("Ford pagination field is missing or invalid")
        values[key] = int(value)
    total, pages = values["total-results"], values["total-pages"]
    size = values["records-per-page"]
    if (section.attrs.get("data-keywords") != "intern" or
            values["current-page"] != requested or
            pages != (total + size - 1) // size or
            pages < 1 or requested > pages):
        raise AdapterError("Ford pagination semantics changed")
    cards = []
    complete = True
    for node in section.nodes(lambda n: n.tag == "li" and has_class(
            n, "search-results-list__item")):
        links = list(
            node.nodes(lambda n: n.tag == "a" and has_class(
                n, "search-results-list__job-link")))
        if len(links) != 1:
            complete = False
            continue
        link = links[0]
        try:
            native_id, url = canonical_job(urllib.parse.urljoin(
                "https://" + HOST, link.attrs.get("href") or ""))
        except ValueError:
            complete = False
            continue
        title = link.text()
        if link.attrs.get("data-job-id") != native_id or not title:
            complete = False
            continue
        cards.append({"id": native_id, "url": url, "title": title})
    expected = min(size, total - (requested - 1) * size)
    return cards, total, pages, complete and len(cards) >= expected


def catalog(client, window, conflicts, expected=None):
    """Keep valid cards and flag ambiguous identities even on interruption."""
    cards = {}
    identities = {}
    total, pages = 0, 1
    complete = True
    page = 1
    while page <= pages:
        window.check()
        try:
            body, _ = client.get(inventory_url(page), inventory=True)
            window.check()
            batch, count, page_count, valid = parse_inventory(body, page)
        except (robots.Blocked, Deferred, rate_limit.CollectionStopped):
            raise
        except Exception as error:
            print(f'Incomplete page {page}/{pages}: {type(error).__name__}')
            complete = False
        else:
            if page == 1:
                total, pages = count, page_count
            if not valid or (count, page_count) != (total, pages):
                print(f'Incomplete page {page}/{pages}: cards or totals')
                complete = False
            print(f'Page {page}/{pages}: {len(batch)} of {total}')
            for card in batch:
                key = card['id']
                if identities.setdefault(key, card) != card:
                    conflicts.add(key)
                if expected is not None and expected.get(key, card) != card:
                    conflicts.add(key)
                cards[card['url']] = card
        page += 1
    return cards, complete and not conflicts and len(cards) == total


def get_data(client, window, verify, conflicts):
    """Verify each detail immediately, then reconcile the search inventory."""
    cards, complete = catalog(client, window, conflicts)
    missing = 0
    first_gap = None
    for url, card in cards.items():
        window.check()
        key = card['id']
        try:
            detail, _ = client.get(url)
            window.check()
            if key not in conflicts:
                verify(card, detail)
        except (robots.Blocked, Deferred, rate_limit.CollectionStopped):
            raise
        except Exception as error:
            reason = type(error).__name__
            if isinstance(error, AdapterError):
                reason += f' ({error})'
            gap = f'{urlsplit(url).path}: {reason}'
            print(f'Incomplete detail {gap}')
            first_gap = first_gap or gap
            missing += 1
    if not complete or missing:
        reason = f'Inventory complete={complete}, missing details={missing}'
        if first_gap:
            reason += f', first gap {first_gap}'
        raise AdapterError(reason)
    expected = {card['id']: card for card in cards.values()}
    confirmed, complete = catalog(client, window, conflicts, expected)
    window.check()
    if not complete or confirmed != cards:
        raise AdapterError('Ford inventory changed during collection')
