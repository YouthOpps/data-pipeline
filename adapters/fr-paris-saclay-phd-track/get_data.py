"""Read the official PhD Track announcement with one publisher budget."""

import gzip
from datetime import date, time as clock
from html.parser import HTMLParser
from http.client import HTTPException
import os
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from common import http_access, timing
from common.rate_limit import RateLimit, _retry_delay
from common.robots import Blocked

SITE = 'https://www.universite-paris-saclay.fr/'
ENTRY = SITE + 'phd-track-programme-daccompagnement-vers-le-doctorat'


class SaclayLimit(RateLimit):
    """Keep the publisher floors even when a header supplies a shorter wait."""

    def __init__(self):
        super().__init__()
        # Reserve time for the handoff within the six-hour Actions window.
        self.collect_until = (time.monotonic() + 5.5 * 3600
                              if os.getenv('GITHUB_ACTIONS') else float('inf'))
        self.physical_gap = 12.2
        self.inventory_gap = 30
        self.inventory_at = 0

    def wait(self, inventory):
        if inventory:
            self.retry_at = max(
                self.retry_at, self.inventory_at + self.inventory_gap)
        super().wait(inventory)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        self.physical_gap = max(self.physical_gap, self.robots_delay)
        gap = self.physical_gap
        if self.quota_until > now:
            gap = max(gap, self.quota_interval)
        if transport_error:
            self.strikes += 1
            gap = max(gap, 30 * 2 ** min(self.strikes - 1, 10))
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now
        print('Completed', now, 'next request', self.retry_at)


class Client(http_access.Client):
    """Check error bodies and retry only transient open or status failures."""

    def __init__(self, *sources):
        super().__init__(SITE)
        self.limiter = SaclayLimit()
        timing.apply(self.limiter, *sources)

    def _request(self, url, inventory):
        request = Request(url, headers={'User-Agent': http_access.USER_AGENT})
        path = urlsplit(url).path
        for attempt in range(2):
            self.limiter.wait(inventory)
            print('GET', path, 'attempt', attempt + 1)
            transport = False
            try:
                try:
                    response = self.opener.open(request, timeout=25)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    transport = True
                    reason = getattr(error, 'reason', error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path} open failed: {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    print('HTTP', status, path)
                    self.limiter.observe(status, headers)
                    retry = _retry_delay(headers.get('Retry-After'))
                    if status == 429 and retry is None:
                        delay = 1800 * 2 ** (self.limiter.strikes - 1)
                        self.limiter.retry_at = max(
                            self.limiter.retry_at, time.time() + delay)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated') == 'challenge':
                        raise Blocked(f'Publisher challenge at {path}')
                    body = response.read()
                    print('Read', len(body), 'bytes')
                    if headers.get('Content-Encoding') == 'gzip':
                        body = gzip.decompress(body)
                print('Closed', path)
                if re.search(
                        rb'(?i)cf-chl-|complete the captcha|'
                        rb'verify (?:that )?you are human|'
                        rb'checking your browser|access denied|'
                        rb'just a moment\.\.\.|request blocked|'
                        rb'permission denied|request denied|'
                        rb'v\xc3\xa9rifiez que vous [^<]{0,20}humain', body):
                    raise Blocked(f'Publisher challenge at {path}')
                transient = status in (500, 502, 503, 504)
                transport = transient
                if attempt or not (transient or status == 429):
                    return status, headers, body
            except (OSError, HTTPException) as error:
                transport = True
                raise RuntimeError(
                    f'{path} read or close failed: {type(error).__name__}'
                ) from error
            finally:
                self.limiter.complete(inventory, transport)


def get_data(client):
    """Check access, apply the current robots rules and read the full page."""
    policy = client.check_access()
    client.check_robots(policy)
    page, _ = client.get(ENTRY, inventory=True)
    return extract_announcement(page)


MONTHS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
          'août', 'septembre', 'octobre', 'novembre', 'décembre')
PERIOD = re.compile(
    r'(\d{1,2})\s+(\w+)(?:\s+(\d{4}))?\s+au\s+'
    r'(\d{1,2})\s+(\w+)\s+(\d{4})', re.I)
CUTOFF = re.compile(
    r'(\d{1,2})/(\d{1,2})/(\d{4})\s*[,à]?\s*'
    r'(\d{1,2})\s*h\s*(\d{2})?', re.I)
CYCLE = re.compile(r'\b20\d\d\s*[-–/]\s*(20\d\d)\b')


class AcademicHTML(HTMLParser):
    """Read visible programme blocks, table rows and submission links."""

    blocks = {'h1', 'h2', 'h3', 'p', 'li', 'td', 'th', 'a'}
    hidden = {'script', 'style', 'template', 'nav', 'footer', 'aside', 'svg'}
    void = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
            'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__()
        self.stack = []
        self.sections = []
        self.rows = []
        self.cells = []
        self.canonical = None
        self.main = False
        self.complete = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').split():
            self.canonical = attrs.get('href')
        if tag == 'main':
            self.main = True
        if not self.main or tag in self.void:
            return
        if tag == 'tr':
            self.cells = []
        hidden = (tag in self.hidden or 'hidden' in attrs
                  or attrs.get('aria-hidden') == 'true'
                  or (bool(self.stack) and self.stack[-1][1])
                  or re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',
                               attrs.get('style') or '', re.I))
        self.stack.append((tag, hidden, [], attrs.get('href')))

    def handle_data(self, data):
        if self.stack and not self.stack[-1][1]:
            for tag, _, parts, _ in self.stack:
                if tag in self.blocks:
                    parts.append(data)

    def handle_endtag(self, tag):
        if tag == 'main':
            self.complete = self.main
            self.main = False
        for index in reversed(range(len(self.stack))):
            if self.stack[index][0] == tag:
                break
        else:
            return
        _, hidden, parts, href = self.stack[index]
        del self.stack[index:]
        if hidden:
            return
        text = ' '.join(''.join(parts).split())
        if tag in self.blocks and text:
            self.sections.append((tag, text, href))
        if tag in ('td', 'th'):
            self.cells.append(text)
        if tag == 'tr':
            self.rows.append(self.cells)


def one(values, field):
    values = set(values)
    if len(values) != 1:
        raise ValueError(f'Missing or ambiguous PhD Track {field}')
    return values.pop()


def closing_date(match):
    day, month, year = match.groups()[-3:]
    return date(int(year), MONTHS.index(month.lower()) + 1, int(day))


def application_dates(period):
    match = PERIOD.search(period)
    if not match:
        raise ValueError('Unreadable application dates')
    start, first, year = match.groups()[:3]
    first = MONTHS.index(first.lower()) + 1
    closing = closing_date(match)
    opening = date(int(year or closing.year - (first > closing.month)), first,
                   int(start))
    if opening > closing:
        raise ValueError('Reversed application window')
    return opening, closing


def submission_enabled(sections, closing):
    """Only accept a submission link under this call's dated heading."""
    in_call = False
    for tag, text, href in sections:
        if tag in ('h1', 'h2'):
            cutoff = CUTOFF.search(text)
            in_call = bool(cutoff and re.search(r'candidatur', text, re.I)
                           and tuple(map(int, cutoff.groups()[:3])) ==
                           (closing.day, closing.month, closing.year))
        if not (in_call and tag == 'a' and href):
            continue
        if not re.fullmatch(r'candidater|déposer (?:un|mon|votre) '
                            r'dossier de candidature', text, re.I):
            continue
        target = urlsplit(urljoin(ENTRY, href))
        path = target.path.rstrip('/')
        if (target.scheme == 'https' and target.hostname
                and not target.username and not target.password
                and path and path != urlsplit(ENTRY).path):
            if target.hostname == urlsplit(SITE).hostname and not re.search(
                    r'candidat|dossier|application|inscription|formulaire',
                    path, re.I):
                continue
            return True
    return False


def stated_years(text):
    label = CYCLE.sub(r'\1', text)
    return set(map(int, re.findall(r'\b20\d\d\b', label)))


def notice_years(sections):
    """Associate each notice with its own label or enclosing heading."""
    scope = set()
    notices = set()
    in_call = False
    parent_scope = False, set()
    reopened = set()
    for tag, text, _ in sections:
        if tag == 'a':
            continue
        years = stated_years(text)
        if tag in ('h1', 'h2', 'h3'):
            in_call, scope = parent_scope if tag == 'h3' else (False, set())
            if re.search(r'\barchives?\b', text, re.I):
                in_call, scope = False, set()
            elif re.search(r'phd track|candidatur|dépôt des dossiers|'
                           r'calendrier', text, re.I):
                in_call, scope = True, years or scope
            if tag != 'h3':
                parent_scope = in_call, scope
        for pattern, target in (
                (r'\bréouverture des candidatures|candidatures?\s+'
                 r'(?:20\d\d\s+)?réouvertes?\b', reopened),
                (r'\b(?:candidatures?\s+(?:20\d\d\s+)?'
                 r'(?:closes?|fermées?|terminées?)|'
                 r'appel à candidatures clos)\b', notices)):
            if re.search(pattern, text, re.I) and (years or scope or in_call):
                target.add(one(years or scope or {None}, 'notice year'))
    if notices and reopened and (notices & reopened or
                                 None in notices or None in reopened):
        raise ValueError('Conflicting closure and reopening notices')
    return notices, reopened


def closed_call(periods, headings, cutoffs, years, deadline):
    """Identify a closed cycle from explicit calendar or heading evidence."""
    deadlines = {deadline} if deadline else set()
    for day, month, year, _, _ in cutoffs:
        deadlines.add(date(int(year), int(month), int(day)))
    if periods and re.fullmatch(r'20\d\d', periods[0]):
        years.add(int(periods[0]))
    for heading in headings:
        for match in re.finditer(
                r'(?i)\b(?:date limite|clôture|fin|jusqu[’\']au|avant)'
                r'(?: des candidatures)?\s*(?:le|au|:)?\s*'
                r'(\d{1,2})/(\d{1,2})/(\d{4})\b', heading):
            day, month, year = map(int, match.groups())
            deadlines.add(date(year, month, day))
    if len(deadlines) > 1:
        raise ValueError('Conflicting closing dates')
    deadline = next(iter(deadlines), None)
    if deadline:
        years.add(deadline.year)
    if not years:
        return None
    return dict(cohort=one(years, 'closed cycle'), deadline=deadline,
                closed=True)


def extract_announcement(document):
    """Reconcile the application row with the submission heading."""
    page = AcademicHTML()
    page.feed(document)
    page.close()
    if (page.canonical != ENTRY or not page.complete
            or not re.search(r'</body>\s*</html>\s*$', document, re.I)):
        raise ValueError('Incomplete or unexpected programme page')
    headings = [text for tag, text, _ in page.sections if tag == 'h2']
    visible = ' '.join(text for tag, text, _ in page.sections if tag != 'a')
    if re.search(r'(?i)interdit[^.]{0,60}(?:collecte|extraction|accès)'
                 r' automatis[ée]|(?:automated access|scraping) prohibited',
                 visible):
        raise Blocked('Programme prohibits automated collection')
    if not any('phd track' in text.lower() for tag, text, _ in page.sections
               if tag == 'h1'):
        raise ValueError('Missing PhD Track title')
    periods = [cells[1] for cells in page.rows if len(cells) >= 2
               and re.search(r'candidatures?|dépôt des dossiers',
                             cells[0], re.I)]
    notices, reopened = notice_years(page.sections)
    if notices and len(periods) > 1:
        raise ValueError('Ambiguous closure across application windows')
    calendar = PERIOD.search(periods[0]) if periods else None
    deadline = closing_date(calendar) if calendar else None
    if reopened and (not deadline or reopened - {None, deadline.year}):
        raise ValueError('Missing matching calendar for reopened call')
    if deadline:
        archived = notices - {None, deadline.year}
        headings = [heading for heading in headings
                    if not stated_years(heading)
                    or stated_years(heading) - archived]
    years = {int(year) for heading in headings
             for year in CYCLE.findall(heading)}
    application_headings = [
        heading for heading in headings
        if re.search(r'candidatur|dépôt des dossiers|date limite', heading,
                     re.I)]
    cutoffs = [match.groups() for heading in headings
               if not re.search(r'(?i)\bouverture\b', heading)
               and (not notices or heading in application_headings)
               for match in CUTOFF.finditer(heading)]
    if notices:
        if not deadline:
            return closed_call(periods, application_headings, cutoffs,
                               years | (notices - {None}), None)
        if deadline.year in notices:
            return closed_call(periods, application_headings, cutoffs,
                               years, deadline)
        if None in notices:
            if len(notices) > 1:
                raise ValueError('Ambiguous closure notice')
            if submission_enabled(page.sections, deadline):
                raise ValueError('Unscoped closure beside submission link')
            return closed_call(periods, application_headings, cutoffs,
                               years, deadline)
    opening, closing = one(map(application_dates, periods), 'calendar')
    if years and years != {closing.year}:
        raise ValueError('Inconsistent programme cycle')
    cutoff = one(cutoffs, 'cutoff')
    day, month, year, hour, minute = cutoff
    if date(int(year), int(month), int(day)) != closing:
        raise ValueError('Conflicting closing dates')
    if re.search(r'(?i)\b(?:utc|gmt|cet|cest|heure de paris)\b', visible):
        raise ValueError('Review publisher timezone before applying cutoff')
    hour = clock(int(hour), int(minute or 0)).strftime('%H:%M')
    places = one(re.findall(r'(?i)\b(\d+)\s+(?:places|candidat\w*'
                            r'(?:·es)?\s+seront sélectionn)', visible),
                 'selection count')
    for evidence in (r'\bM1\b', r'2(?:e|ème) année.{0,30}ingénieur',
                     r'\bM2\b.{0,60}Paris-Saclay.{0,30}3(?:e|ème) année',
                     r'mentor', r'bourse.{0,40}master',
                     r'avis favorable.{0,40}école doctorale',
                     r'contact.{0,80}Graduate School'):
        if not re.search(evidence, visible, re.I):
            raise ValueError('Unconfirmed eligibility or funding terms')
    enabled = submission_enabled(page.sections, closing)
    return dict(cohort=closing.year, places=int(places), opens=opening,
                deadline=closing, documented_hour=hour,
                submission_enabled=enabled)
