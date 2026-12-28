"""Read the French ENS Paris international selection calendars."""

from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from unicodedata import normalize
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request
from zoneinfo import ZoneInfo

from common import http_access, rate_limit, timing
from common.robots import Blocked

URL = ('https://www.ens.psl.eu/une-formation-d-exception/admission-concours/'
       'international/concours-selection-internationale')
SOURCE = 'fr-ens-paris-international-selection'


class Client(http_access.Client):
    """Keep ENS spacing even when explicit quota headers replace defaults."""

    def __init__(self, *states):
        super().__init__(URL)
        limit = self.limiter
        limit.physical_gap = 60
        limit.inventory_gap = 30
        limit.inventory_at = 0
        # Reserve time for the request and timing upload before Actions ends.
        limit.collect_until = time.monotonic() + 6 * 3600 - 120
        timing.apply(limit, *states)
        limit.retry_at = max(
            limit.retry_at, limit.inventory_at + limit.inventory_gap
        )

    def check_robots(self, response):
        super().check_robots(response)
        limit = self.limiter
        limit.physical_gap = max(limit.physical_gap, limit.robots_delay)
        limit.retry_at = max(limit.retry_at, time.time() + limit.robots_delay)

    def _request(self, url, inventory):
        request = Request(url, headers={'User-Agent': http_access.USER_AGENT})
        limit = self.limiter
        path = urlsplit(url).path
        for attempt in range(2):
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
                            f'{path}: {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    retry = headers.get('Retry-After')
                    if status == 429 and rate_limit._retry_delay(retry) is None:
                        delay = 1800 * 2 ** limit.strikes
                        limit.retry_at = max(
                            limit.retry_at, time.time() + delay
                        )
                    limit.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    body = response.read()
                    if headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
            finally:
                limit.complete(inventory)
                finished = time.time()
                gap = limit.physical_gap
                if inventory:
                    limit.inventory_at = finished
                    gap = max(gap, limit.inventory_gap)
                limit.retry_at = max(limit.retry_at, finished + gap)
                stamp = datetime.fromtimestamp(finished, timezone.utc)
                print('Finished', stamp, timing.snapshot(limit), flush=True)
            if headers.get('cf-mitigated', '').lower() == 'challenge':
                raise Blocked(f'HTTP {status} challenge at {path}')
            if status == 429 or 500 <= status < 600:
                if re.search(
                    rb'challenge-platform|verify (?:that )?you are human|'
                    rb'checking your browser|access denied|request blocked|'
                    rb'just a moment\.\.\.|captcha|acc..s refus..|'
                    rb'forbidden|unauthorized|permission denied', body, re.I
                ):
                    raise Blocked(f'HTTP {status} challenge at {path}')
                if not attempt:
                    print(f'HTTP {status} {path}, retry after cooldown')
                    continue
            return status, headers, body


def get_data(client):
    """Read the entire selection page after evaluating the current rules."""
    client.check_robots(client.check_access())
    return calendars(*client.get(URL, inventory=True))


TRACKS = {'lettres': 'arts-humanities', 'sciences': 'sciences'}
MONTHS = dict(zip(
    'janvier février mars avril mai juin juillet août septembre octobre '
    'novembre décembre'.split(), range(1, 13)
))
DATE = re.compile(
    r'\b(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})\s*\(\s*'
    r'(\d{1,2})\s*(?:heures?|h)\s*(\d{2})?\s*,?\s*'
    r'(?:heure\s*|h\.?\s*)?de Paris\s*\)', re.I
)
TRACK = re.compile(r'sélection internationale\s+(lettres|sciences)\b', re.I)
NO_INDEX = re.compile(r'\b(?:noindex|none)\b', re.I)


class AdmissionPage(HTMLParser):
    """Read the main summaries and labelled track accordions in page order."""

    def __init__(self):
        super().__init__()
        self.main = False
        self.blocks = []
        self.current = None
        self.table = False
        self.hidden = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if (tag == 'meta' and (attrs.get('name') or '').lower()
                in ('robots', 'youthoppsbot')
                and NO_INDEX.search(attrs.get('content') or '')):
            raise Blocked('ENS declined indexing')
        if tag == 'main':
            self.main = True
        if not self.main:
            return
        if self.hidden:
            return
        if tag in ('script', 'style', 'template', 'nav', 'footer', 'aside'):
            self.hidden = tag
            return
        if tag == 'a' and 'next' in (attrs.get('rel') or '').split():
            raise ValueError('Additional ENS calendar page requires review')
        if tag == 'table':
            self.table = True
        if tag == 'div' and 'field--name-field-titre' in (
                attrs.get('class') or ''):
            tag = 'label'
        if tag == 'tr' or (not self.table and tag in (
                'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'p', 'label')):
            self.current = []
            self.blocks.append((tag, self.current))
        elif self.current is not None and tag in ('br', 'td', 'th'):
            self.current.append(' ')

    def handle_data(self, data):
        if self.main and not self.hidden and self.current is not None:
            self.current.append(data)

    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden:
                self.hidden = None
            return
        if tag == 'main':
            self.main = False
        elif tag == 'table':
            self.table = False
        elif self.blocks and (tag == self.blocks[-1][0] or
                              tag == 'div' and self.blocks[-1][0] == 'label'):
            self.current = None


def period(value):
    """Require two explicit Paris instants in chronological order."""
    paris = ZoneInfo('Europe/Paris')
    dates = [
        datetime(int(year), MONTHS[month.lower()], int(day), int(hour),
                 int(minute or 0), tzinfo=paris)
        for day, month, year, hour, minute in DATE.findall(value)
    ]
    if len(dates) != 2 or dates[0] >= dates[1]:
        raise ValueError('Unclear ENS application period')
    return tuple(dates)


def calendars(page, headers):
    """Match each summary to its own detailed calendar by track and year."""
    if any(NO_INDEX.search(value)
           for value in headers.get_all('X-Robots-Tag', [])):
        raise Blocked('ENS declined indexing')
    if headers.get_content_type() not in ('text/html', 'application/xhtml+xml'):
        raise ValueError('Expected the French ENS selection page')
    parser = AdmissionPage()
    parser.feed(page)
    parser.close()
    summaries = {}
    details = {}
    track = year = None
    listed = set()
    closed = set()
    for tag, parts in parser.blocks:
        value = normalize('NFC', ' '.join(''.join(parts).split()))
        if tag.startswith('h') or tag == 'label':
            match = TRACK.search(value)
            if match:
                track = TRACKS[match[1].lower()]
                edition = re.search(r'\b\d{4}\b', value)
                year = edition[0] if edition else None
                if year and tag.startswith('h'):
                    listed.add((track, year))
            elif tag == 'label' and re.search(r'calendrier', value, re.I):
                edition = re.search(r'\b\d{4}\b', value)
                year = edition[0] if edition else None
            elif tag.startswith('h'):
                track = year = None
            continue
        if tag == 'tr' and re.search(r'candidatur', value, re.I):
            target = details
        elif re.match(r'Candidatures?\s*:', value, re.I):
            target = summaries
        else:
            continue
        key = track, year
        if not track or not year or key in target:
            raise ValueError('Unidentified or repeated ENS application round')
        target[key] = period(value)
        if re.search(r'\b(closes|fermées|clôturées|terminées)\b', value, re.I):
            closed.add(key)
    if ({key[0] for key in summaries} != set(TRACKS.values())
            or summaries.keys() != listed or summaries != details):
        raise ValueError('Incomplete or conflicting French ENS calendars')
    return {key: None if key in closed else dates
            for key, dates in summaries.items()}
