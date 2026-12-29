"""Read the public international MSc calendar with one publisher budget."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request
import zlib

from common import http_access, rate_limit, timing
from common.robots import Blocked

WEBSITE = 'https://www.students.pw.edu.pl/'
CALENDAR = WEBSITE + 'index.php/How-to-Apply/Admission-to-M.Sc'


class PublisherDeferred(RuntimeError):
    """The publisher budget prevents further requests in this run."""


class CalendarClient(http_access.Client):
    """Read error bodies before deciding whether a retry is safe."""

    def __init__(self, *history):
        super().__init__(WEBSITE)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        timing.apply(self.limiter, *history)
        self.limiter.collect_until = float('inf')
        self.job_end = time.monotonic() + 6 * 3600

    def _request(self, url, inventory):
        path = urlsplit(url).path
        request = Request(url, headers={'User-Agent': http_access.USER_AGENT})
        limit = self.limiter
        for attempt in range(2):
            now = time.time()
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap)
            if limit.retry_at - now + 90 > self.job_end - time.monotonic():
                raise PublisherDeferred(f'{path} deferred until {limit.retry_at}')
            limit.wait(inventory)
            print(f'GET {path} (attempt {attempt + 1})', flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path} failed with {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if (status == 429 and limit.strikes > 7
                            and rate_limit._retry_delay(
                                headers.get('Retry-After')) is None):
                        limit.retry_at = max(
                            limit.retry_at,
                            time.time() + 1800 * 2 ** (limit.strikes - 1))
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated', '').lower() == 'challenge':
                        raise Blocked(f'Publisher challenge at {path}')
                    if status == 429:
                        limit.physical_gap = max(
                            limit.physical_gap, min(300, limit.physical_gap * 2))
                        limit.inventory_gap = max(
                            limit.inventory_gap, min(300, limit.inventory_gap * 2))
                    try:
                        body = response.read()
                        if (body.startswith(b'\x1f\x8b')
                                or headers.get('Content-Encoding') == 'gzip'):
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if status == 429:
                            raise PublisherDeferred(
                                f'HTTP 429 at {path}, unreadable response'
                            ) from error
                        raise
                if re.search(
                            rb'cf-chl-|(?:verify|confirm) (?:that )?'
                            rb'you are human'
                            rb'|<title[^>]*>\s*(?:access denied|just a moment'
                            rb'|request blocked|checking your browser)'
                            rb'|<h1[^>]*>\s*(?:access denied|request blocked)'
                            rb'|<input[^>]*type=["\x27]password',
                            body, re.I):
                    raise Blocked(f'Publisher challenge at {path}')
                if attempt and status == 429:
                    raise PublisherDeferred(f'HTTP 429 at {path}, cooldown')
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print(f'HTTP {status} {path}, retrying after pacing')
            finally:
                limit.complete(inventory)
                ended = time.time()
                if inventory:
                    limit.inventory_at = ended
                gap = max(limit.physical_gap, limit.robots_delay,
                          limit.quota_interval or 0)
                limit.retry_at = max(limit.retry_at, ended + gap)
                if inventory:
                    limit.retry_at = max(
                        limit.retry_at, ended + limit.inventory_gap)
                print(f'Completed {path} at {ended}, next {limit.retry_at}')


HIDDEN = frozenset({"script", "style", "nav", "footer", "template", "noscript"})
VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                  "link", "meta", "param", "source", "track", "wbr"})
SEPARATORS = frozenset({"h1", "h2", "h3", "p", "li", "br", "div", "td", "tr"})


class AdmissionError(ValueError):
    """The publisher page does not establish the intended intake."""


class AdmissionText(HTMLParser):
    """Capture visible text and link targets without following them."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.fragments = []
        self.links = []
        self.failures = []
        self.heading = []
        self.in_heading = False
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == 'h1':
            self.in_heading = True
            self.fragments.clear()
            self.links.clear()
        style = re.sub(r"\s+", "", attributes.get("style") or "").casefold()
        hidden = (
            tag in HIDDEN or "hidden" in attributes
            or (attributes.get("aria-hidden") or "").casefold() == "true"
            or "display:none" in style or "visibility:hidden" in style
            or bool(self.stack and self.stack[-1][1])
        )
        if not hidden and tag in SEPARATORS:
            self.fragments.append(" ")
        if not hidden and tag == "a" and attributes.get("href"):
            if 'next' in (attributes.get('rel') or '').lower().split():
                self.failures.append('Unresolved calendar pagination')
            href = attributes["href"].strip()
            parts = None
            try:
                url = urljoin(CALENDAR, href)
                parts = urlsplit(url)
                if parts.port == 0:
                    raise ValueError('Invalid port')
            except ValueError:
                path = (parts.path if parts else
                        href.partition('?')[0].partition('#')[0])
                if is_programme(path):
                    self.failures.append('Malformed programme link')
            else:
                self.links.append(url)
        if tag not in VOID:
            self.stack.append((tag, hidden))

    def handle_endtag(self, tag):
        if tag == 'h1':
            self.in_heading = False
        for index in range(len(self.stack) - 1, -1, -1):
            name, hidden = self.stack[index]
            if name == tag:
                del self.stack[index:]
                if not hidden and tag in SEPARATORS:
                    self.fragments.append(" ")
                return

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if not self.stack or not self.stack[-1][1]:
            self.fragments.append(data)
            if self.in_heading:
                self.heading.append(data)


def read_calendar(document, failures):
    parser = AdmissionText(document)
    heading = ' '.join(''.join(parser.heading).split())
    text = ' '.join(''.join(parser.fragments).split())
    if not re.search(r'\bM\.?Sc\b|master', heading, re.I):
        parser.failures.append('Missing MSc calendar heading')
    if not any(urlsplit(url).hostname == 'irk.pw.edu.pl'
               for url in parser.links):
        parser.failures.append('Missing IRK application route')
    failures.extend(parser.failures)
    if heading:
        text = text.partition(heading)[2]
    return heading, text, parser.links


def is_programme(path):
    return re.search(r'Admission-to-M\.Sc/.*(?:studies|intake|round)',
                     path, re.I)


def programmes(links):
    """Follow advertised programme admissions, excluding procedural notices."""
    urls = {}
    for url in links:
        if is_programme(urlsplit(url).path):
            urls.setdefault(urldefrag(url).url, url)
    return list(urls.values())


def get_data(client):
    """Collect the general calendar and every linked programme schedule."""
    document, _ = client.get(CALENDAR, inventory=True)
    failures = []
    pages = {CALENDAR: read_calendar(document, failures)}
    pending = programmes(pages[CALENDAR][2])
    if (not pending and 'special application procedures'
            in pages[CALENDAR][1].lower()):
        failures.append('Missing special programme calendars')
    for url in pending:
        try:
            document, _ = client.get(url, inventory=True)
            pages[url] = read_calendar(document, failures)
            for linked in programmes(pages[url][2]):
                if linked not in pending:
                    pending.append(linked)
        except (Blocked, PublisherDeferred):
            raise
        except (OSError, ValueError, RuntimeError, HTTPException,
                LookupError, EOFError, zlib.error) as error:
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__)
            failures.append(f'{urlsplit(url).path}: {reason}')
    if failures:
        raise AdmissionError('Incomplete calendars: ' + ', '.join(failures))
    return pages
