"""Read the public Coimbra admissions calendar with one publisher budget."""

from datetime import datetime
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request

from common import http_access
from common.rate_limit import _retry_delay
from common.robots import Blocked

ENTRY = 'https://brasil.uc.pt/'
SOURCE = 'pt-coimbra-brazil-admissions'


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []
        self.robots = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r'\s+', '', (attrs.get('style') or '').lower())
        hidden = (tag in ('script', 'style', 'template', 'nav', 'aside',
                          'footer') or 'hidden' in attrs
                  or (attrs.get('aria-hidden') or '').lower() == 'true'
                  or 'display:none' in style or 'visibility:hidden' in style)
        if tag == 'meta' and any(frame[0] == 'head' for frame in self.stack):
            name = (attrs.get('name') or '').casefold()
            if name in ('robots', 'youthoppsbot'):
                self.robots.append(attrs.get('content') or '')
        if tag not in ('br', 'img', 'hr', 'meta', 'link', 'input', 'source',
                       'area', 'base', 'col', 'embed', 'param', 'track',
                       'wbr'):
            self.stack.append((tag, hidden or any(
                x[1] for x in self.stack)))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, value):
        if not any(x[1] for x in self.stack):
            self.text.append(value)


AUTOMATION_TERM = (
    r"(?:automated\s+(?:access|collection|extraction)|scraping|"
    r"web crawler(?:s)?|(?:acesso|recolha|extração)\s+automatizad[oa]|"
    r"raspagem automatizada)"
)
EXPLICIT_AUTOMATION_RESTRICTION = re.compile(
    rf"\b{AUTOMATION_TERM} (?:is|are) (?:strictly )?"
    r"(?:prohibited|forbidden|not allowed)\b"
    rf"|\b(?:do not|must not|may not) (?:use )?{AUTOMATION_TERM}\b"
    rf"|\b(?:é proibid[oa]|não é permitid[oa]) (?:o |a )?{AUTOMATION_TERM}\b"
    rf"|\b{AUTOMATION_TERM} (?:é proibid[oa]|não é permitid[oa])\b",
    re.I,
)


def index_directive(value):
    fields = value.casefold().strip().split()
    return bool(fields and ":" not in fields[0]
                and {"noindex", "none"}.intersection(fields))


def indexing_opt_out(headers, meta):
    if any(index_directive(part) for field in meta
           for part in field.split(',')):
        return True
    valued_directives = {'max-snippet', 'max-image-preview',
                         'max-video-preview', 'unavailable_after'}
    for field in headers.get_all("X-Robots-Tag", []):
        target = "youthoppsbot"
        for directive in field.casefold().split(","):
            match = re.fullmatch(
                r'\s*([a-z*][a-z0-9_*.-]*)\s*:(.*)', directive)
            if match:
                token, value = match.groups()
                if token in valued_directives:
                    continue
                target, directive = token, value
            if target in ("*", "youthoppsbot") and index_directive(directive):
                return True
    return False


def check_content(status, headers, body, policy):
    """Check actual denials before treating a server response as transient."""
    if headers.get('cf-mitigated', '').lower() == 'challenge':
        raise Blocked('Publisher verification challenge')
    text = body.decode(headers.get_content_charset() or 'utf-8', 'replace')
    page = Visible()
    if '<' in text:
        page.feed(text)
        page.close()
        text = ' '.join(page.text)
    elif policy:
        text = re.sub(r'(?m)^\s*#.*$', '', text)
    text = ' '.join(text.casefold().split())
    if re.search(
        r'verify (?:that )?you are human|complete the captcha|'
        r'checking your browser|enable javascript and cookies to continue|'
        r'access denied|permission denied|request denied|request blocked|'
        r'just a moment\.\.\.|acesso negado|verifique que é humano', text
    ):
        raise Blocked('Publisher denial or verification challenge')
    if not policy and status == 200 and (
        indexing_opt_out(headers, page.robots)
        or EXPLICIT_AUTOMATION_RESTRICTION.search(text)
    ):
        raise Blocked('Publisher indexing or automation restriction')


class CalendarClient(http_access.Client):
    """Keep the source floors even when the server also supplies rate hints."""

    def __init__(self):
        super().__init__(ENTRY)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        # Reserve time for the Actions timing upload and publication.
        self.limiter.collect_until = time.monotonic() + 6 * 3600 - 120

    def _throttled(self, headers):
        limit = self.limiter
        for key in ('physical_gap', 'inventory_gap'):
            gap = getattr(limit, key)
            setattr(limit, key, max(gap, min(2 * gap, 3600)))
        retry = _retry_delay(headers.get('Retry-After'))
        if limit.strikes > 7 and retry is None:
            delay = 1800 * 2 ** (limit.strikes - 1)
            limit.retry_at = max(limit.retry_at, time.time() + delay)

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={'User-Agent': http_access.USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.wait(inventory)
            print(f'GET {path} (attempt {attempt + 1})', flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=25)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f'{path} failed with {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status == 429:
                        self._throttled(headers)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    body = response.read(8 * 1024 * 1024 + 1)
                    if len(body) > 8 * 1024 * 1024 or response.length:
                        raise ValueError('Oversized or incomplete HTTP body')
                    if body.startswith(b'\x1f\x8b'):
                        body = gzip.decompress(body)
                    check_content(status, headers, body, not inventory)
                    if status in (301, 302, 303, 307, 308):
                        target = urlsplit(headers.get('Location', '')).path
                        if re.search(r'/(?:login|signin|auth)(?:/|$)', target):
                            raise Blocked('Publisher login required')
                if not attempt and (status == 429 or 500 <= status < 600):
                    continue
                return status, headers, body
            finally:
                limit.complete(inventory)
                now = time.time()
                gap = max(limit.physical_gap, limit.robots_delay,
                          limit.quota_interval or 0)
                limit.retry_at = max(limit.retry_at, now + gap)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap


def get_data(client):
    """Check access and robots before collecting the complete calendar."""
    policy = client.check_access()
    client.check_robots(policy)
    limit = client.limiter
    limit.physical_gap = max(limit.physical_gap, client.rules.delay)
    limit.retry_at = max(limit.retry_at, time.time() + client.rules.delay)
    document, _ = client.get(ENTRY, inventory=True)
    return extract_facts(document)


HIDDEN = frozenset({"script", "style", "nav", "footer", "template", "noscript"})
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
        'meta', 'param', 'source', 'track', 'wbr'}


class AdmissionError(ValueError):
    """The official undergraduate calendar is missing or inconsistent."""


class AdmissionCalendar(HTMLParser):
    """Capture visible headings and table cells within the main landmark."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.events = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        hidden = (
            tag in HIDDEN or "hidden" in attrs
            or (attrs.get("aria-hidden") or "").casefold() == "true"
            or "display:none" in style or "visibility:hidden" in style
            or (bool(self.stack) and self.stack[-1][1])
        )
        events = self.stack[-1][2] if self.stack else None
        row = self.stack[-1][3] if self.stack else None
        fragments = self.stack[-1][4] if self.stack else None
        if not hidden:
            if tag == 'main':
                events = self.events
            if events is not None:
                if tag in {"h1", "h2", "h3", "h4"}:
                    fragments = []
                    events.append((tag, fragments))
                elif tag == "tr":
                    row, fragments = [], None
                    events.append((tag, row))
                elif tag in {"td", "th"} and row is not None:
                    fragments = []
                    row.append(fragments)
                elif tag in {"br", "p"} and fragments is not None:
                    fragments.append(" ")
        if tag not in VOID:
            self.stack.append((tag, hidden, events, row, fragments))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, text):
        if self.stack:
            _, hidden, _, _, fragments = self.stack[-1]
            if not hidden and fragments is not None:
                fragments.append(text)


def canonical_text(fragments):
    return " ".join("".join(fragments).casefold().split())


YEAR = re.compile(r'\b(20\d{2})\s*/\s*(\d{2}|\d{4})\b')
NUMBER = re.compile(r'(\d+)\s*\.?\s*[ªºa]?\s*(?:data|fase|ronda)')
NAMED_ROUND = re.compile(
    r'^(?:ronda|fase|etapa|chamada)\b|\bextraordinári[ao]\b|'
    r'^data (?:suplementar|adicional|especial)\b')
WINDOW = re.compile(
    r'(\d{1,2}[-/]\d{1,2}[-/]\d{4})\s+(?:a|até|–|-)\s+'
    r'(\d{1,2}[-/]\d{1,2}[-/]\d{4})(?:\s+(?:às\s+)?'
    r'(\d{1,2})[:h](\d{2})(?:\s*\(?(?:hora de lisboa|'
    r'hora de portugal continental)\)?)?)?')
CLOSED = re.compile(r'\b(?:encerrad|cancelad|suspens|fechad)[oa]s?\b')


def application(text):
    """Read only the application period, including an explicit local cutoff."""
    match = WINDOW.fullmatch(text)
    if not match:
        raise AdmissionError('Unreadable application period')
    opening, deadline, hour, minute = match.groups()
    start, end = [datetime.strptime(day.replace('/', '-'), '%d-%m-%Y')
                  for day in (opening, deadline)]
    if start > end:
        raise AdmissionError('Reversed application period')
    cutoff = end.replace(hour=int(hour), minute=int(minute)) if hour else None
    return start.date(), end.date(), cutoff


def round_id(heading):
    """Keep established keys and distinguish other rounds by their names."""
    number = NUMBER.fullmatch(heading)
    if number:
        return f'round-{int(number[1])}'
    if heading == 'data extraordinária':
        return 'extraordinary'
    name = unicodedata.normalize('NFKD', heading).encode('ascii', 'ignore')
    slug = re.sub('[^a-z0-9]+', '-', name.decode()).strip('-')
    if not slug:
        raise AdmissionError('Missing application round name')
    return f'round-{slug}'


def extract_facts(document):
    """Associate each undergraduate application with its own year and label."""
    parser = AdmissionCalendar()
    parser.feed(document)
    parser.close()
    year = phase = None
    closed = False
    degree = postgraduate = False
    windows = {}
    years = set()
    for tag, value in parser.events:
        if tag == 'tr':
            text = ' '.join(canonical_text(cell) for cell in value)
            match = re.fullmatch(r'candidaturas?\s*:?\s*(.*)', text)
            if not match:
                continue
            if postgraduate:
                continue
            if not degree:
                raise AdmissionError('Unidentified application scope')
            if not phase:
                raise AdmissionError('Application without a round heading')
            key = year, phase
            period = match[1]
            ended = closed or bool(CLOSED.search(period))
            if ended:
                period = CLOSED.sub('', period).strip(' -–():.,')
            window = None if ended and not period else application(period)
            entry = ended, window
            if key in windows and windows[key] != entry:
                raise AdmissionError('Conflicting application dates')
            windows[key] = entry
            continue

        text = canonical_text(value)
        if degree and phase and (year, phase) not in windows:
            if not closed:
                raise AdmissionError('Round without an application period')
            windows[year, phase] = True, None
        edition = YEAR.search(text)
        if edition and ('candidatura' in text or 'ano letivo' in text
                        or YEAR.fullmatch(text)):
            year = int(edition[1])
            if not str(year + 1).endswith(edition[2]):
                raise AdmissionError('Inconsistent academic year')
            degree = postgraduate = False
            phase = None
        if re.search(r'mestrado|doutorado|pós-graduação', text):
            degree = False
            postgraduate = True
            phase = None
        elif 'graduação' in text and year:
            degree = True
            postgraduate = False
            years.add(year)
            phase = None
        elif degree:
            heading = CLOSED.sub('', text).strip(' -–():.,')
            phase = None
            closed = bool(CLOSED.search(text))
            if NUMBER.fullmatch(heading) or NAMED_ROUND.search(heading):
                phase = round_id(heading)
                if (year, phase) in windows:
                    raise AdmissionError('Ambiguous application round')
    if degree and phase and (year, phase) not in windows:
        if not closed:
            raise AdmissionError('Incomplete final round')
        windows[year, phase] = True, None
    if not years or years != {key[0] for key in windows}:
        raise AdmissionError('Missing undergraduate calendar')
    return windows
