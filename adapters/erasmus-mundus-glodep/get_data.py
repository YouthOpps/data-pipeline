"""Collect the GLODEP admissions calendar with one publisher budget."""

from dataclasses import dataclass
from datetime import date
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.robots import Blocked

SOURCE = 'erasmus-mundus-glodep'
URL = 'https://glodep.eu/admission/criteria-and-requirements/'


class AdmissionsClient(Client):
    """Read error bodies before retrying and keep delays across runs."""

    def __init__(self):
        super().__init__(URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        limiter = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={'User-Agent': USER_AGENT})
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap,
                )
            limiter.wait(inventory)
            print(f'GET {path} (attempt {attempt + 1})', flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    self._backoff()
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path} connection failed: {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limiter.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    body = response.read()
                    size = headers.get('Content-Length')
                    if size is not None and len(body) != int(size):
                        raise RuntimeError(f'Incomplete response at {path}')
                    if body.startswith(b'\x1f\x8b'):
                        body = gzip.decompress(body)
                if headers.get('cf-mitigated', '').lower() == 'challenge':
                    raise Blocked(f'Publisher challenge at {path}')
                visible = re.sub(
                    rb'<!--.*?-->|<(script|style)\b.*?</\1>', b' ', body,
                    flags=re.I | re.S,
                )
                if path == '/robots.txt':
                    visible = re.sub(rb'(?m)^\s*#.*', b'', visible)
                visible = re.sub(rb'<[^>]+>', b' ', visible)
                visible = b' '.join(visible.split())
                challenge = re.search(
                    rb'\b(?:verify (?:that )?you are human|complete the '
                    rb'captcha|checking your browser|enable javascript and '
                    rb'cookies to continue)\b', visible, re.I
                )
                denial = re.match(
                    rb'(?:access denied|request blocked|permission denied)\b',
                    visible, re.I,
                )
                if challenge or denial:
                    raise Blocked(f'Publisher denial at {path}')
                if status != 429 and not 500 <= status < 600:
                    if inventory and status == 200:
                        limiter.strikes = 0
                    return status, headers, body
                if status != 429:
                    self._backoff()
                if attempt:
                    raise RuntimeError(f'HTTP {status} at {path}')
            except (OSError, HTTPException) as error:
                # A failed body or close leaves the transaction unresolved.
                self._backoff()
                raise RuntimeError(
                    f'{path} response failed: {type(error).__name__}'
                ) from error
            finally:
                limiter.complete(inventory)
                now = time.time()
                gap = max(limiter.physical_gap, limiter.robots_delay)
                if limiter.quota_until > now:
                    gap = max(gap, limiter.quota_interval)
                limiter.retry_at = max(limiter.retry_at, now + gap)
                if inventory:
                    limiter.inventory_at = now
                    limiter.retry_at = max(
                        limiter.retry_at, now + limiter.inventory_gap
                    )
                print(f'Completed {path} at {now}; next {limiter.retry_at}')

    def _backoff(self):
        limiter = self.limiter
        limiter.retry_at = max(
            limiter.retry_at, time.time() + 30 * 2 ** min(limiter.strikes, 10)
        )
        limiter.strikes += 1


MONTHS = ('January', 'February', 'March', 'April', 'May', 'June',
          'July', 'August', 'September', 'October', 'November', 'December')
DATE_TEXT = r'(\d{1,2})(?:st|nd|rd|th)? (' + '|'.join(MONTHS) + r') (20\d{2})'
ROUND = re.compile(r'(1st|2nd) call for applications\s*[–—-]\s*' + DATE_TEXT
                   + r'\s*[–—-]\s*' + DATE_TEXT, re.IGNORECASE)
CYCLE = re.compile(
    r'Call for applications(?: for intake)? (20\d{2})\s*[/–-]\s*(20\d{2})',
    re.I,
)
VOID = frozenset(('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                  'link', 'meta', 'param', 'source', 'track', 'wbr'))
HIDDEN = frozenset(('aside', 'footer', 'nav', 'noscript', 'script',
                    'style', 'template'))
BLOCKS = frozenset(('h1', 'h2', 'h3', 'h4', 'li', 'p'))


class SourceFormatError(ValueError):
    """The official call or its eligibility cannot be verified."""


@dataclass(frozen=True)
class Call:
    intake_start: int
    intake_end: int
    opens: date
    deadline: date
    self_paid_opens: date
    self_paid_deadline: date
    closed: bool


class AdmissionsPage(HTMLParser):
    """Collect visible admissions text and indexing directives."""

    def __init__(self):
        super().__init__()
        self.frames = []
        self.articles = 0
        self.blocks = []
        self.canonicals = []
        self.next_page = False
        self.robots = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        rel = (attrs.get('rel') or '').lower().split()
        if 'next' in rel:
            self.next_page = True
        if tag == 'link' and 'canonical' in rel:
            self.canonicals.append(attrs.get('href'))
        if tag == 'meta' and (attrs.get('name') or '').lower() in {
            'robots', 'youthoppsbot', 'youthopps'
        }:
            directives = (attrs.get('content') or '').lower()
            self.robots.extend(re.split(r'[\s,]+', directives))
        if tag in VOID:
            return
        inherited = self.frames[-1][1] if self.frames else False
        muted = (inherited or tag in HIDDEN or 'hidden' in attrs
                 or (attrs.get('aria-hidden') or '').lower() == 'true'
                 or 'uk-hidden' in (attrs.get('class') or '').split()
                 or re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',
                              (attrs.get('style') or ''), re.IGNORECASE))
        if tag == 'main' and not muted:
            self.articles += 1
        within_main = not muted and any(
            kind == 'main' for kind, _, _ in self.frames
        )
        parts = [] if within_main and tag in BLOCKS else None
        self.frames.append((tag, muted, parts))

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        self.handle_endtag(tag)

    def handle_data(self, data):
        if self.frames and not self.frames[-1][1]:
            for _, _, parts in self.frames:
                if parts is not None:
                    parts.append(data)

    def handle_endtag(self, tag):
        for position in range(len(self.frames) - 1, -1, -1):
            if self.frames[position][0] == tag:
                for kind, _, parts in self.frames[position:]:
                    if parts is not None:
                        text = ' '.join(''.join(parts).split())
                        if text:
                            self.blocks.append((kind, text))
                del self.frames[position:]
                return


def published_date(fragment):
    day, month, year = fragment
    return date(int(year), MONTHS.index(month.capitalize()) + 1, int(day))


def _check_indexing(headers, parser):
    directives = set(parser.robots)
    for header in headers.get_all('X-Robots-Tag', []):
        applies = True
        for item in header.lower().split(','):
            name, colon, value = item.partition(':')
            if colon and name.strip() in {
                'max-snippet', 'max-video-preview', 'max-image-preview',
                'unavailable_after',
            }:
                continue
            if colon:
                applies = name.strip() in ('*', 'youthoppsbot', 'youthopps')
                item = value
            if applies:
                directives.update(item.split())
    if directives & {'noindex', 'none'}:
        raise Blocked('GLODEP admissions page declines indexing')


def _rounds(rows):
    rounds = {}
    for index, row in enumerate(rows):
        match = ROUND.fullmatch(row)
        if not match:
            if re.search(
                r'\d+(?:st|nd|rd|th) call for applications', row, re.I
            ):
                raise SourceFormatError('Unreadable application round')
            continue
        kind, *parts = match.groups()
        kind = kind.lower()
        opening = published_date(parts[:3])
        closing = published_date(parts[3:])
        if opening > closing or kind in rounds:
            raise SourceFormatError('Ambiguous application dates')
        rounds[kind] = (index, opening, closing)
    if set(rounds) != {'1st', '2nd'}:
        raise SourceFormatError('Incomplete admissions calendar')
    return rounds


def _scholarship_eligible(text):
    """Require a funding offer for applicants in this round."""
    denial = re.search(
        r"\b(?:cannot|can['’]t|ineligible|not eligible|"
        r"(?:can|may|must|do|does|are|is|will|should|could) not "
        r"(?:apply|compete|qualify|receive|seek|offer|provide|award|"
        r"accept|consider|be eligible)|"
        r"not allowed|not permitted|not entitled)\b"
        r"[^.!?;]*\b(?:scholarships?|funding)\b",
        text,
    )
    excluded = re.search(
        r'\b(?:only (?:for )?self[- ](?:paid|funded|financed)|'
        r'self[- ](?:paid|funded|financed)(?: students| applicants)? only|'
        r'no (?:\w+ )?(?:scholarships?|funding)|'
        r'(?:scholarships?|funding) (?:is |are |will be )?'
        r'(?:unavailable|not (?:available|offered|provided)|excluded))\b',
        text,
    )
    if denial or excluded:
        return False
    return bool(re.search(
        r'\b(?:applicants seeking|apply for|compete for|eligible for) '
        r'(?:an? |the )?(?:emjm |glodep )?scholarships?\b|'
        r'\bscholarships? (?:are|will be) (?:offered|available|awarded)\b',
        text,
    ))


def parse_calendar(document, headers):
    """Reconcile the eligibility and calendar sections for each intake."""
    parser = AdmissionsPage()
    parser.feed(document)
    parser.close()
    _check_indexing(headers, parser)
    if (parser.articles != 1 or parser.frames or parser.next_page
            or parser.canonicals != [URL]):
        raise SourceFormatError('Incomplete GLODEP admissions page')
    rows = [text for _, text in parser.blocks]
    sections = []
    for index, row in enumerate(rows):
        match = CYCLE.fullmatch(row)
        if match:
            sections.append((index, tuple(map(int, match.groups()))))
        elif re.match(r'call for applications\b', row, re.I):
            raise SourceFormatError('Unreadable intake')
    if not sections or any(
        ROUND.fullmatch(row) for row in rows[:sections[0][0]]
    ):
        raise SourceFormatError('Missing intake for application dates')
    calls = {}
    verified = set()
    for offset, (start, intake) in enumerate(sections):
        end = sections[offset + 1][0] if offset + 1 < len(sections) else None
        section = rows[start + 1:end]
        rounds = _rounds(section)
        first, opens, deadline = rounds['1st']
        second, paid_opens, paid_deadline = rounds['2nd']
        if first >= second or deadline >= paid_opens:
            raise SourceFormatError('Overlapping or reversed admissions rounds')
        funded = ' '.join(section[first + 1:second]).lower()
        paid = ' '.join(section[second + 1:]).lower()
        if not re.search(r'self[- ](?:paid|funded|financed)', paid):
            raise SourceFormatError('Self-paid round unclear')
        if re.search(r'\bseeking (?:an? )?(?:emjm|glodep) scholarship', paid):
            raise SourceFormatError('Second round may include funding')
        closed = bool(re.search(
            r'\b(?:applications|first round|scholarship round|call) '
            r'(?:are |is |has been )?(?:closed|cancelled)\b', funded
        ))
        call = Call(*intake, opens, deadline, paid_opens, paid_deadline, closed)
        if intake in calls:
            previous = calls[intake]
            if (previous.opens != opens or previous.deadline != deadline
                    or previous.self_paid_opens != paid_opens
                    or previous.self_paid_deadline != paid_deadline):
                raise SourceFormatError('Conflicting calendar dates')
            if previous.closed:
                call = previous
            verified.add(intake)
        elif not closed and not _scholarship_eligible(funded):
            raise SourceFormatError('Funded round unclear')
        calls[intake] = call
    if verified != calls.keys():
        raise SourceFormatError('Missing intake or calendar confirmation')
    details = ' '.join(rows).lower()
    if not all(re.search(pattern, details) for pattern in (
        r'\b60 ects\b', r'\beconomics\b', r'\bc1\b', r'\bonline interview\b',
        r'\b(?:worldwide|around the world|all countries)\b',
        r'\b(?:potential|unguaranteed|not guaranteed)\b',
    )):
        raise SourceFormatError('Scholarship conditions need review')
    return list(calls.values())


def get_data(client):
    """Read the official calendar after access and robots checks."""
    return parse_calendar(*client.get(URL, inventory=True))
