"""Read the university's Academy notices."""

from datetime import date, datetime, timedelta, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
from time import monotonic, time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked

WEBSITE = "https://www.unina.it/"
ENTRY = WEBSITE + "it/servizi-e-opportunita/opportunita-e-iniziative/apple-developer-academy"


MONTHS = ('gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno',
          'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre')
CUTOFF = re.compile(
    r'(?:giorno )?(\d{1,2}) ([a-z]+) (\d{4}) alle (\d{1,2}):(\d{2}) per la ([IV]+) coorte', re.I)
APPLICATIONS = re.compile(
    r'(?:termine|scadenza)(?: per la)? (?:presentazione (?:delle )?)?'
    r'(?:domande|candidature)\s*:?\s*', re.I)
REOPENED = re.compile(r'\briapertura (?:dei termini|delle candidature|delle domande)\b', re.I)
APPROVAL = re.compile(
    r'(?:Approvazione atti|approvazione della graduatoria)\s*-?\s*([IV]+) coorte'
    r'(?:[^()]*\((?:pubbl\. (?:il )?)(\d{2}/\d{2}/\d{4})\))?', re.I)


class AcademyRateLimit(RateLimit):
    def wait(self, inventory):
        # Windows fromtimestamp cannot format every valid UTC deadline.
        if self.retry_at - time() > self.collect_until - monotonic():
            epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
            until = epoch + timedelta(seconds=self.retry_at)
            raise RuntimeError(f'Publisher requests deferred until {until.isoformat()}')
        super().wait(inventory)


class AcademyClient(Client):
    """Keep the publisher floors even when a quota header allows faster access."""

    def __init__(self, website, retry_at=None, strikes=0):
        super().__init__(website, retry_at, strikes)
        self.limiter = AcademyRateLimit(retry_at, strikes)
        # Shared wait logic defers waits that exceed the Actions job window.
        self.limiter.collect_until = monotonic() + 6 * 3600

    def _request(self, url, inventory):
        request = Request(url, headers={'User-Agent': USER_AGENT})
        limiter = self.limiter
        for attempt in range(2):
            if len(limiter.starts) == 5:
                limiter.retry_at = max(limiter.retry_at, time() + limiter.starts[0] + 60 - monotonic())
            limiter.wait(inventory)
            print(f'GET {urlsplit(url).path} (attempt {attempt + 1})')
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                limiter.complete(inventory, transport_error=True)
                self.retain_timing(inventory)
                reason = error.reason if isinstance(error, URLError) else error
                if attempt or isinstance(reason, ssl.SSLError):
                    raise RuntimeError(f'{urlsplit(url).path} connection failed') from error
                continue
            try:
                with response:
                    path = urlsplit(url).path
                    print(f'HTTP {response.status} {path}')
                    self.observe(response.status, response.headers)
                    if response.headers.get('cf-mitigated') == 'challenge':
                        raise Blocked(f'HTTP {response.status} challenge at {path}')
                    if response.status in (401, 403, 429, 451):
                        return response.status, response.headers, b''
                    if re.search(r'/(?:login|sign-in|signin)(?:[/?#]|$)',
                                 response.headers.get('Location', ''), re.I):
                        raise Blocked(f'HTTP {response.status} login at {path}')
                    body = response.read()
                    if body.startswith(b'\x1f\x8b'):
                        body = gzip.decompress(body)
                    if re.search(
                            rb'<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|'
                            rb'verify (?:that )?you are human|checking your browser|'
                            rb'just a moment|login|sign in|accesso)\b', body, re.I):
                        raise Blocked(f'HTTP {response.status} challenge or login at {path}')
                    if response.status in (500, 502, 503, 504) and not attempt:
                        continue
                    return response.status, response.headers, body
            finally:
                limiter.complete(inventory)
                self.retain_timing(inventory)

    def observe(self, status, headers):
        limiter = self.limiter
        # Evaluate the new response separately so a weaker but longer window
        # survives the shared limiter's strongest-window selection.
        previous_until = limiter.quota_until
        previous_gap = limiter.quota_interval
        limiter.quota_interval = None
        limiter.quota_until = 0
        limiter.observe(status, headers)
        if status == 429 and _retry_delay(headers.get('Retry-After')) is None:
            # Leave one second below the shared timestamp ceiling for rounding.
            now = time()
            latest = 253402300798
            exponent = limiter.strikes - 1
            remaining = int((latest - now) // 1800)
            deadline = latest
            if exponent < remaining.bit_length():
                deadline = min(latest, now + (1800 << exponent))
            limiter.retry_at = max(limiter.retry_at, deadline)
        # A stronger short window must not erase a longer active quota.
        if previous_gap and previous_until > time():
            limiter.quota_interval = max(previous_gap, limiter.quota_interval or 0)
            limiter.quota_until = max(previous_until, limiter.quota_until)

    def retain_timing(self, inventory):
        limiter = self.limiter
        # Bound learned spacing independently of the cooldown deadline.
        floor = (30 if inventory else 12.2) * 2 ** min(limiter.strikes, 6)
        gap = max(floor, limiter.robots_delay)
        now = time()
        if limiter.quota_until > now:
            gap = max(gap, min(limiter.quota_interval, limiter.quota_until - now))
        limiter.retry_at = max(limiter.retry_at, now + gap)


def read_inventory(client):
    client.stage = 'access'
    response = client.check_access()
    client.stage = 'robots'
    client.check_robots(response)
    client.retain_timing(False)
    client.stage = 'collection'
    return client.get(ENTRY, inventory=True)[0]


class CallHTML(HTMLParser):
    """Read visible notice headings and text in the main accordion."""

    void_tags = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                 'link', 'meta', 'param', 'source', 'track', 'wbr'}
    excluded = {'script', 'template', 'style', 'nav', 'footer', 'aside', 'svg', 'form'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.path = []
        self.groups = []
        self.finished = False
        self.item_count = 0
        self.continuation = False

    def handle_starttag(self, tag, attrs):
        parsed = dict(attrs)
        if 'next' in (parsed.get('rel') or '').split():
            self.continuation = True
        if tag in self.void_tags:
            return
        parent = self.path[-1] if self.path else {'hidden': False, 'main': False, 'inventory': False, 'item': None,
                                                'button': False}
        hidden = (parent['hidden'] or tag in self.excluded or 'hidden' in parsed
                  or (parsed.get('aria-hidden') or '').casefold() == 'true'
                  or re.search(r'(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b',
                               parsed.get('style') or '', re.I) is not None)
        main = not hidden and (parent['main'] or tag == 'main' or parsed.get('role') == 'main')
        inventory = not hidden and (parent['inventory'] or (main and 'accordion' in (parsed.get('class') or '').split()))
        item = parent['item']
        classes = (parsed.get('class') or '').split()
        if main and 'accordion-item' in classes:
            self.item_count += 1
        if inventory and item is None and 'accordion-item' in classes:
            item = {'title': [], 'body': []}
            self.groups.append(item)
        self.path.append({'tag': tag, 'hidden': hidden, 'main': main, 'inventory': inventory, 'item': item,
                          'button': parent['button'] or (tag == 'button' and 'accordion-button' in classes)})

    def handle_endtag(self, tag):
        for offset, part in enumerate(reversed(self.path), start=1):
            if part['tag'] == tag:
                if part['main'] and not any(p['main'] for p in self.path[:-offset]):
                    self.finished = True
                del self.path[-offset:]
                return

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.void_tags:
            self.handle_endtag(tag)

    def handle_data(self, data):
        if not self.path or self.path[-1]['hidden']:
            return
        context = self.path[-1]
        if context['item'] is not None:
            context['item']['title' if context['button'] else 'body'].append(data)


def normal(chunks):
    return ' '.join(' '.join(chunks).split())


def application_dates(body):
    """Only consume consecutive dates belonging to an application deadline."""
    for label in APPLICATIONS.finditer(body):
        cursor = label.end()
        while True:
            match = CUTOFF.match(body, cursor)
            if not match:
                raise ValueError('Unreadable Foundation application deadline')
            yield match.groups()
            separator = re.match(r'\s*[|;]\s*', body[match.end():])
            if not separator or not CUTOFF.match(body, match.end() + separator.end()):
                break
            cursor = match.end() + separator.end()


def extract_foundation(document):
    parser = CallHTML()
    parser.feed(document)
    parser.close()
    if (not parser.finished or not parser.groups
            or parser.continuation or len(parser.groups) != parser.item_count):
        raise ValueError('Incomplete Academy inventory')
    calls = {}
    closures = {}
    reopenings = {}
    expected = set()
    found = False
    for item in parser.groups:
        title = normal(item['title'])
        body = normal(item['body'])
        if not title or not body:
            raise ValueError('Unreadable Academy notice')
        if 'foundation program' not in title.casefold():
            if 'foundation program' in body.casefold():
                raise ValueError('Unidentified Foundation heading')
            continue
        found = True
        cycle = re.search(r'\b(20\d{2})/(\d{2,4})\b', title)
        cohorts = set(re.findall(r'\b[IV]+\b', title.replace('Federico II', 'Federico')))
        if not cycle or not cohorts:
            raise ValueError('Unidentified Foundation intake')
        year = int(cycle[1])
        expected.update((year, cohort) for cohort in cohorts)
        if not str(year + 1).endswith(cycle[2]):
            raise ValueError('Invalid academic cycle')
        cycles = re.findall(r'(?:a\.a\.|anno accademico)\s*(20\d{2})/(\d{2,4})\b', body, re.I)
        if any(int(start) != year or not str(year + 1).endswith(end) for start, end in cycles):
            raise ValueError('Conflicting Foundation academic cycles')
        approved = set()
        for name, stamp in APPROVAL.findall(body):
            cohort = name.upper()
            if cohort not in cohorts:
                continue
            approved.add(cohort)
            closed = date(*map(int, reversed(stamp.split('/')))) if stamp else None
            closures.setdefault((year, cohort), set()).add(closed)
        dates = list(application_dates(body))
        dated = {row[-1].upper() for row in dates}
        withdrawn = bool(re.search(r'\b(?:revocato|annullato|ritirato|domande chiuse)\b', body, re.I))
        if withdrawn:
            for cohort in cohorts - dated:
                closures.setdefault((year, cohort), set()).add(None)
            print(f'Closed Foundation notice {year}: {sorted(cohorts)}')
            if not dates:
                continue
        if not dates and approved:
            print(f'Completed approvals {year}: {sorted(approved)}')
            continue
        if not dated <= cohorts:
            raise ValueError(f'Incomplete cohort evidence for {year}')
        if not dates:
            raise ValueError(f'Missing Foundation disposition for {year}')
        publication = re.search(r'Bando\s*\(pubbl\. il (\d{2})/(\d{2})/(\d{4})\)', body)
        published = date(*map(int, reversed(publication.groups()))) if publication else None
        allocations = re.findall(
            r'\b([1-9][0-9]*) studenti alla Federico II Foundation Program\b', body, re.I)
        places = int(allocations[0]) if len(allocations) == 1 else None
        for day, month, end_year, hour, minute, name in dates:
            cohort = name.upper()
            cutoff = date(int(end_year), MONTHS.index(month.lower()) + 1, int(day))
            if (cutoff.year not in (year, year + 1)
                    or not 0 <= int(hour) < 24 or not 0 <= int(minute) < 60
                    or published and published > cutoff):
                raise ValueError('Invalid Foundation cutoff')
            key = year, cohort
            call = dict(year=year, cohort=cohort, deadline=cutoff, published=published,
                        clock=f'{int(hour):02}:{minute}', closed=withdrawn,
                        group_size=len(cohorts), shared_places=places)
            if REOPENED.search(body):
                if not published or key in reopenings and reopenings[key] != call:
                    raise ValueError('Ambiguous Foundation reopening')
                reopenings[key] = call
            else:
                prior = calls.get(key)
                if prior:
                    if dict(prior, closed=withdrawn) != call:
                        raise ValueError('Conflicting Foundation notices')
                    call['closed'] |= prior['closed']
                calls[key] = call
    if not found:
        raise ValueError('Foundation inventory missing')
    for key, reopened in reopenings.items():
        prior = calls.get(key)
        if prior and (not prior['published'] or prior['published'] >= reopened['published']):
            raise ValueError('Unclear Foundation reopening order')
        calls[key] = reopened
    if expected - calls.keys() - closures.keys():
        raise ValueError('Incomplete Foundation cohort evidence')
    for key, call in calls.items():
        closed = closures.get(key, set())
        if key in reopenings and closed:
            if None in closed or call['published'] in closed:
                raise ValueError('Unclear reopening and approval order')
            closed = {stamp for stamp in closed if stamp > call['published']}
        call['closed'] |= bool(closed)
    print(f'One page, {len(parser.groups)} Academy groups, {len(calls)} dated cohorts')
    for year, cohort in closures.keys() - calls.keys():
        calls[year, cohort] = dict(year=year, cohort=cohort, closed=True, deadline=None)
    return list(calls.values())


def get_data(client):
    return extract_foundation(read_inventory(client))
