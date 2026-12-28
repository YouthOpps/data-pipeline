"""Collect the single annual ETH fellowship application page."""

from dataclasses import dataclass
from datetime import date, datetime, time as clock_time, timedelta
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request
from zoneinfo import ZoneInfo

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked

ENTRY = ('https://inf.ethz.ch/studies/summer-research-fellowship/'
         'how-to-apply.html')

VOID_TAGS = frozenset({'area', 'base', 'br', 'col', 'embed', 'hr', 'img',
                       'input',
                       'link', 'meta', 'param', 'source', 'track', 'wbr'})
HIDDEN_TAGS = frozenset({'nav', 'footer', 'script', 'style', 'template',
                         'noscript'})
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June',
          'July', 'August', 'September', 'October', 'November', 'December')
DAY = r'(\d{1,2})(?:st|nd|rd|th)? (' + '|'.join(MONTHS) + r')'
DATE_RANGE = DAY + r'(?: (20\d{2}))?\s*[–—-]\s*' + DAY + r' (20\d{2})'
WINDOW = re.compile(
    DATE_RANGE + r'(?: at |,\s*)(\d{2}):(\d{2}) '
    r'\(?(Central European (?:Summer )?Time|CES?T)\)?\.?', re.I
)
STIPEND = re.compile(r'\bstipend of CHF ([\d, ’]+)', re.I)
CLOSED = re.compile(r'\b(?:closed|ended|over)\b', re.I)
ZURICH = ZoneInfo('Europe/Zurich')


class SourceFormatError(ValueError):
    """Official content no longer gives a single consistent intake."""


@dataclass(frozen=True)
class Fellowship:
    opening: date | None
    deadline: datetime | None
    start: date
    end: date
    stipend_chf: int
    closed: bool
    undated_closure: bool = False


class ApplicationPage(HTMLParser):
    """Read the publisher's canonical main column and its index directives."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.titles = []
        self.blocks = []
        self.canonical_urls = []
        self.index_directives = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        hidden, main, fragments = (
            self.stack[-1][1:] if self.stack else (False, False, None)
        )
        style = re.sub(r'\s+', '', (attrs.get('style') or '').casefold())
        hidden = (hidden or tag in HIDDEN_TAGS or 'hidden' in attrs
                  or (attrs.get('aria-hidden') or '').casefold() == 'true'
                  or 'display:none' in style or 'visibility:hidden' in style)
        main = main or (tag == 'section' and attrs.get('id') == 'contentMain')
        if (tag == 'meta' and (attrs.get('name') or '').casefold()
                in {'robots', 'youthopps', 'youthoppsbot'}):
            self.index_directives.append(attrs.get('content') or '')
        if (tag == 'link'
                and 'canonical' in (attrs.get('rel') or '').casefold().split()):
            self.canonical_urls.append(attrs.get('href'))
        if main and not hidden:
            if tag == 'h1':
                fragments = []
                self.titles.append(fragments)
            elif tag in {'p', 'li'}:
                fragments = []
                self.blocks.append(fragments)
            elif tag == 'br' and fragments is not None:
                fragments.append(' ')
        if tag not in VOID_TAGS:
            self.stack.append((tag, hidden, main, fragments))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, text):
        if self.stack:
            _, hidden, _, fragments = self.stack[-1]
            if not hidden and fragments is not None:
                fragments.append(text)


def canonical_text(fragments):
    return ' '.join(''.join(fragments).split())


def denies_indexing(directives, *, headers=False):
    """Honor general and current or legacy publisher directives."""
    for value in directives:
        applies = True
        for part in value.casefold().split(','):
            directive = part.strip()
            if headers and ':' in directive:
                name, _, content = directive.partition(':')
                if name.strip() in {'max-snippet', 'max-video-preview',
                                    'max-image-preview',
                                    'unavailable_after'}:
                    continue
                applies = name.strip() in {'*', 'youthopps', 'youthoppsbot'}
                directive = content.strip()
            if applies and directive in {'noindex', 'none'}:
                return True
    return False


def published_range(match):
    open_day, open_month, open_year, close_day, close_month, close_year = (
        match.groups()[:6]
    )
    year = int(close_year)
    start = date(int(open_year or close_year),
                 MONTHS.index(open_month.title()) + 1, int(open_day))
    end = date(year, MONTHS.index(close_month.title()) + 1, int(close_day))
    if start >= end:
        raise SourceFormatError('Official range is not chronological')
    return start, end


def application_dates(window):
    """Validate the complete dated period, including its Zurich time zone."""
    opening, closing = published_range(window)
    hour, minute, zone = window.groups()[-3:]
    clock = clock_time(int(hour), int(minute))
    cutoff = datetime.combine(closing, clock, ZURICH)
    summer = 'summer' in zone.casefold() or zone.upper() == 'CEST'
    offset = timedelta(hours=2 if summer else 1)
    if cutoff.utcoffset() != offset:
        raise SourceFormatError('Timezone conflicts with Zürich clock')
    return opening, cutoff


class PublisherBudget(RateLimit):
    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        # Keep the shared quota calculation within the Actions job window.
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.physical_gap, self.robots_delay)
        if self.quota_until > now:
            gap = max(gap, self.quota_interval)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now + self.inventory_gap
        print('Completed', now, 'next request', self.retry_at, flush=True)

    def observe(self, status, headers):
        super().observe(status, headers)
        for value in headers.get_all('Retry-After', []):
            delay = _retry_delay(value)
            if delay is not None:
                self.retry_at = max(self.retry_at, time.time() + delay)
        if status == 429:
            self.physical_gap = max(self.physical_gap,
                                    min(3600, self.physical_gap * 2))
            self.inventory_gap = max(self.inventory_gap,
                                     min(3600, self.inventory_gap * 2))
            if not any(_retry_delay(value) is not None
                       for value in headers.get_all('Retry-After', [])):
                delay = 1800 * 2 ** (self.strikes - 1)
                self.retry_at = max(self.retry_at, time.time() + delay)


class Publisher(Client):
    """Read error bodies before deciding whether a retry is permitted."""

    def __init__(self):
        super().__init__(ENTRY)
        self.limiter = PublisherBudget()
        self.limiter.collect_until = time.monotonic() + 6 * 3600 - 300

    def _request(self, url, inventory):
        request = Request(url, headers={'User-Agent': USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            print('GET', path, 'attempt', attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    self.limiter.retry_at = max(
                        self.limiter.retry_at, time.time() + 30
                    )
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path} connection failed'
                        ) from error
                    print('Connection failure', path, type(reason).__name__)
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    body = response.read()
                    if headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                if (headers.get('cf-mitigated', '').lower() == 'challenge'
                        or re.search(rb'verify (?:that )?you are human|'
                                     rb'checking your browser|access denied|'
                                     rb'just a moment\.\.\.|request blocked|'
                                     rb'human verification|captcha challenge',
                                     body, re.I)):
                    raise Blocked(f'Publisher challenge at {path}')
                if not (status == 429 or 500 <= status < 600):
                    return status, headers, body
                print('Transient HTTP', status, path, flush=True)
                self.limiter.retry_at = max(
                    self.limiter.retry_at, time.time() + 30
                )
                if attempt:
                    return status, headers, body
            finally:
                self.limiter.complete(inventory)


def get_data(client):
    """Use one robots response for both access and path checks."""
    policy = client.check_access()
    client.check_robots(policy)
    return client.get(ENTRY, inventory=True)


def extract_facts(document, headers):
    """Reconcile the current application labels with the fellowship term."""
    parser = ApplicationPage()
    parser.feed(document)
    parser.close()
    if (denies_indexing(parser.index_directives)
            or denies_indexing(headers.get_all('X-Robots-Tag', []),
                               headers=True)):
        raise Blocked('ETH declines indexing of the application page')
    if not parser.titles or any(url != ENTRY for url in parser.canonical_urls):
        raise SourceFormatError('Unverified application page')

    rows = [canonical_text(block) for block in parser.blocks]
    windows = {}
    undated_closure = False
    notices = []
    terms = set()
    stipends = set()
    for index, row in enumerate(rows):
        label, _, details = row.partition(':')
        if re.search(
                r'\b(?:apply (?:now|by|until|before|from|between)|'
                r'applications? (?:are open|will open|open|reopen|start)|'
                r'next (?:call|round)|application deadline)\b', row, re.I):
            notices.append(row)
        if label.casefold() in ('application window', 'application period'):
            value = details.strip()
            if not value and index + 1 < len(rows):
                value = rows[index + 1]
            closed = bool(CLOSED.search(value))
            match = WINDOW.search(value)
            if len(re.findall(DATE_RANGE, value, re.I)) > 1:
                raise SourceFormatError('Multiple periods in one label')
            if match and match[0].count('(') == match[0].count(')'):
                period = application_dates(match)
                windows[period] = windows.get(period, False) or closed
            elif not re.fullmatch(
                    r'(?:(?:is|are) )?(?:(?:now|currently) )?'
                    r'(?:closed|ended|over)[.!]?', value, re.I):
                raise SourceFormatError('Unresolved application period')
            else:
                undated_closure = True
        if re.search(r'\b(?:programme|fellowship|duration)\b', row, re.I):
            for match in re.finditer(DATE_RANGE, row, re.I):
                terms.add(published_range(match))
        if match := STIPEND.search(row):
            stipends.add(int(re.sub(r'\D', '', match[1])))

    if not terms or not (windows or undated_closure):
        raise SourceFormatError('Missing fellowship term or window')
    # A dated window belongs to the first term after its cutoff. Only a
    # closed earlier window may coexist with the latest intake.
    start, end = max(terms)
    if (start.year != end.year
            or len({term[0].year for term in terms}) != len(terms)):
        raise SourceFormatError('Inconsistent fellowship dates')
    current = {}
    earlier_closed = False
    for period, is_closed in windows.items():
        _, cutoff = period
        if cutoff.date() >= start:
            raise SourceFormatError('Cutoff follows fellowship start')
        if any(cutoff.date() < term[0] < start for term in terms):
            if not is_closed and not undated_closure:
                raise SourceFormatError('Earlier intake may still be open')
            earlier_closed = True
        else:
            current[period] = is_closed

    # A previous dated closure can remain after its term is removed.
    if len(current) > 1:
        latest = max(current, key=lambda period: period[1])
        if all(is_closed and period[1].date() < latest[0]
               for period, is_closed in current.items() if period != latest):
            current = {latest: current[latest]}
            earlier_closed = True
    if len(current) > 1 or (windows and not current):
        raise SourceFormatError('Conflicting or incomplete application dates')
    opening, deadline = next(iter(current), (None, None))
    closed = any(current.values()) or not current
    ambiguous = undated_closure and not earlier_closed and not closed
    text = ' '.join(rows).casefold()
    years = re.findall(r'\b20\d{2}\b', text)
    if (closed or ambiguous) and any(int(y) > start.year for y in years):
        raise SourceFormatError('Newer cohort mentioned during closure')
    for notice in notices:
        if closed:
            raise SourceFormatError('Application notice conflicts with closure')
        if re.fullmatch(r'apply now[.!]?', notice, re.I):
            continue
        dates = re.findall(DAY + r' (20\d{2})', notice, re.I)
        if len(dates) != 1:
            raise SourceFormatError('Unresolved separate application notice')
        day, month, year = dates[0]
        announced = date(int(year), MONTHS.index(month.title()) + 1, int(day))
        expected = deadline.date()
        if re.search(r'\b(?:open|start|from)', notice, re.I):
            expected = opening
        if announced != expected:
            raise SourceFormatError('Conflicting application notice')
    if not closed:
        required = (
            r'bachelor.*?master.*?computer science.*?related field',
            r'graduation.*?year (?:after|following) the fellowship',
            r'two years of study', r'working knowledge of english',
            r'housing and living (?:costs|expenses)',
            r'travel and visa (?:costs|expenses).*?covered',
        )
        if (len(stipends) != 1 or not min(stipends)
                or any(not re.search(item, text) for item in required)):
            raise SourceFormatError('Unverified eligibility or funding')
    return Fellowship(opening, deadline, start, end,
                      next(iter(stipends), 0), closed, ambiguous)
