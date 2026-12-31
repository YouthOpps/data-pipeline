"""Collect the official GM featured vacancies and their structured details."""

import collections
import dataclasses
import datetime
import gzip
import html.parser
import http.client
import json
import re
import ssl
import time
import zlib
import urllib.error
import urllib.parse
import urllib.request

from common import http_access, rate_limit
from common import robots

ORIGIN = 'https://search-careers.gm.com'
NATIVE_ID = re.compile(r'jr-[0-9]+', re.I)
YOUTH_TEAM = 'Students & Recent Graduates'


class RequestError(RuntimeError):
    """Publisher failure with a path and a sanitized reason."""


class GMClient(http_access.Client):
    """Keep the GM floors even when a shorter publisher window applies."""

    def __init__(self, window):
        super().__init__(ORIGIN)
        self.window = window
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def _request(self, url, inventory):
        limiter = self.limiter
        path = urllib.parse.urlsplit(url).path
        hub = urllib.parse.urlsplit(FEATURED_URL).path
        if path not in ('/robots.txt', hub) and not JOB_PATH.fullmatch(path):
            raise RequestError('Unexpected careers redirect path')
        request = urllib.request.Request(
            url, headers={'User-Agent': http_access.USER_AGENT})
        timeout = 30
        previous = ''
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at, limiter.inventory_at +
                    limiter.inventory_gap)
            try:
                limiter.wait(inventory, timeout=timeout)
                self.window.check(timeout)
            except rate_limit.CollectionStopped as error:
                raise rate_limit.CollectionStopped(
                    f'{path}: {previous}{error}'
                ) from error
            print(f'GET {path} attempt {attempt + 1}', flush=True)
            status = None
            try:
                try:
                    response = self.opener.open(request, timeout=timeout)
                except urllib.error.HTTPError as error:
                    response = error
                except (OSError, http.client.HTTPException) as error:
                    reason = getattr(error, 'reason', error)
                    limiter.physical_gap += 1
                    if inventory:
                        limiter.inventory_gap += 1
                    previous = f'connection {type(reason).__name__}; '
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RequestError(
                            f'{path}: connection {type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    retry = rate_limit._retry_delay(
                        headers.get('Retry-After'))
                    limiter.observe(status, headers)
                    if status == 429:
                        if retry is None and limiter.strikes > 7:
                            delay = 1800 * 2 ** (limiter.strikes - 1)
                            limiter.retry_at = max(
                                limiter.retry_at, time.time() + delay)
                        limiter.physical_gap = max(
                            limiter.physical_gap,
                            min(300, limiter.physical_gap * 2))
                        limiter.inventory_gap = max(
                            limiter.inventory_gap,
                            min(600, limiter.inventory_gap * 2))
                    if status in (401, 403, 451):
                        raise robots.Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated') == 'challenge':
                        raise robots.Blocked(f'Publisher challenge at {path}')
                    # A socket timeout applies per read, even on a slow stream.
                    chunks = bytearray()
                    while True:
                        self.window.check(timeout)
                        chunk = response.read1(65536)
                        if not chunk:
                            break
                        chunks.extend(chunk)
                    self.window.check()
                    body = bytes(chunks)
                    if getattr(response, 'length', None):
                        raise RequestError(f'{path}: incomplete HTTP body')
                    if body.startswith(b'\x1f\x8b'):
                        body = gzip.decompress(body)
            except rate_limit.CollectionStopped as error:
                raise rate_limit.CollectionStopped(
                    f'{path}: {error}') from error
            except (OSError, http.client.HTTPException, EOFError,
                    zlib.error) as error:
                phase = f'HTTP {status} response' if status else 'connection'
                raise RequestError(
                    f'{path}: {phase} {type(error).__name__}'
                ) from error
            finally:
                limiter.complete(inventory)
                now = time.time()
                if inventory:
                    limiter.inventory_at = now
                limiter.retry_at = max(
                    limiter.retry_at, now + limiter.physical_gap,
                    now + limiter.robots_delay,
                    now + (limiter.quota_interval or 0))
                print(f'Completed {path} at {now}', flush=True)
            refusal = (
                rb'\b(access denied|verify (?:that )?you are human|'
                rb'checking your browser|enable cookies to continue|'
                rb'request blocked|unusual traffic)\b|just a moment\.\.\.')
            missing_policy = path == '/robots.txt' and status in (404, 410)
            if missing_policy:
                # Ignore incidental text on ordinary missing-policy pages.
                refusal = (rb'<(title|h1)\b[^>]*>\s*(?:' + refusal +
                           rb')\s*</\1>')
            if re.search(refusal, body, re.I):
                raise robots.Blocked(f'Publisher refusal at {path}')
            if missing_policy:
                return status, headers, body
            if status == 429 or 500 <= status < 600:
                print(f'HTTP {status} {path}, retry_at={limiter.retry_at}')
                reason = 'HTTP 429 quota' if status == 429 else f'HTTP {status}'
                if not attempt:
                    previous = reason + '; '
                    continue
                raise RequestError(f'{path}: {reason}')
            if status in (301, 302, 303, 307, 308) and headers.get('Location'):
                redirect = urllib.parse.urljoin(url, headers['Location'])
                target = urllib.parse.urlsplit(redirect)
                if target.scheme != 'https' or target.netloc != self.host:
                    raise RequestError(f'{path}: HTTP {status} outside origin')
            if status >= 400:
                raise RequestError(f'{path}: HTTP {status}')
            return status, headers, body


FEATURED_URL = 'https://search-careers.gm.com/en/early-careers/'

FEATURED_ATTRIBUTION = 'General Motors official featured early-career vacancies'

VOID = {
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
    'param', 'source', 'track', 'wbr'
}


class InventoryError(ValueError):
    pass


@dataclasses.dataclass
class Card:
    invalid: bool = False
    identifier: str = ''
    href: str = ''
    team: list[str] = dataclasses.field(default_factory=list)
    title: list[str] = dataclasses.field(default_factory=list)
    team_markers: int = 0


class VisibleMarkup(html.parser.HTMLParser):
    """Skip hidden subtrees before reading visible publisher facts."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack = []
        self.parts = []

    def hidden(self):
        return bool(self.stack and self.stack[-1][1])

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        style = re.sub(r"\s+", "", values.get("style") or "").lower()
        hidden = (
            self.hidden() or tag in {'template', 'noscript'}
            or 'hidden' in values or 'inert' in values
            or (values.get('aria-hidden') or '').lower() == 'true'
            or re.search(
                r'(?:^|;)(?:display:none|visibility:hidden|'
                r'visibility:collapse)(?:!important)?(?:;|$)', style))
        if not hidden:
            self.parts.append(self.get_starttag_text())
        if tag not in VOID:
            self.stack.append((tag, bool(hidden)))

    def handle_startendtag(self, tag, attrs):
        depth = len(self.stack)
        self.handle_starttag(tag, attrs)
        del self.stack[depth:]

    def handle_endtag(self, tag):
        hidden = self.hidden()
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break
        if not hidden:
            self.parts.append("</" + tag + ">")

    def handle_data(self, value):
        if not self.hidden():
            self.parts.append(value)

    def handle_entityref(self, name):
        self.handle_data("&" + name + ";")

    def handle_charref(self, name):
        self.handle_data("&#" + name + ";")


def visible_markup(body):
    parser = VisibleMarkup()
    parser.feed(body)
    parser.close()
    return "".join(parser.parts)


class InventoryParser(html.parser.HTMLParser):
    """Bind a visible team and canonical link to the card's own native ID."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.cards = []
        self.errors = []
        self.current = None
        self.grid = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        role = None
        if self.has('results') and tag == 'div' and 'card-job' in classes:
            if self.current:
                self.errors.append('Nested job card')
                while self.tags[-1][1] != 'card':
                    self.tags.pop()
                self.tags.pop()
            self.current = Card()
            role = 'card'
        elif self.current:
            if 'js-job' in classes:
                identifier = (attrs.get('data-id') or '').upper()
                if (not NATIVE_ID.fullmatch(identifier) or
                        self.current.identifier not in ('', identifier)):
                    self.current.invalid = True
                self.current.identifier = identifier
            elif tag == 'li' and 'list-inline-item' in classes:
                role = 'metadata'
            elif tag == 'use' and (attrs.get('xlink:href') or attrs.get(
                    'href') or '').endswith('#briefcase'):
                self.current.team_markers += 1
                if self.current.team_markers != 1:
                    self.current.invalid = True
                for frame in reversed(self.tags):
                    if frame[1] == 'metadata':
                        frame[1] = 'team'
                        break
            elif tag == 'a' and 'stretched-link' in classes:
                if self.current.href:
                    self.current.invalid = True
                self.current.href = attrs.get('href') or ''
                role = 'title'
        if tag not in VOID:
            self.tags.append([tag, role])

    def has(self, role):
        return any(frame[1] == role for frame in self.tags)

    def handle_endtag(self, tag):
        # The site uses HTML void elements and SVG. Unmatched closing tags
        # outside the search inventory do not define the result structure.
        for index in range(len(self.tags) - 1, -1, -1):
            if self.tags[index][0] == tag:
                removed = self.tags[index:]
                del self.tags[index:]
                if any(frame[1] == 'card' for frame in removed):
                    self.cards.append(self.current)
                    self.current = None
                return

    def handle_data(self, value):
        if self.current and self.has('team'):
            self.current.team.append(value)
        if self.current and self.has('title'):
            self.current.title.append(value)


def text(parts):
    return ' '.join(' '.join(parts).split())


class FeaturedParser(InventoryParser):
    """Read the publisher's whole visible latest early-career job section."""

    def __init__(self):
        super().__init__()
        self.next_links = set()
        self.pagination = False
        self.last_page = False
        self.empty = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = (values.get('class') or '').split()
        if tag == 'section' and 'js-jobs-block' in classes:
            if self.grid or 'section-jobs' not in classes:
                self.errors.append('Ambiguous featured-jobs section')
            self.grid = True
            self.tags.append([tag, 'results'])
            return
        if self.has('results'):
            if tag == 'a' and 'next' in (values.get('rel') or '').split():
                self.next_links.add(values.get('href') or '')
            if values.get('aria-disabled') == 'true' and (
                    'next' in classes or values.get('aria-label') == 'Next'):
                self.last_page = True
            if tag == 'nav' and values.get('aria-label') == 'Pagination':
                self.pagination = True
            if tag in ('p', 'div') and 'no-results' in classes:
                self.tags.append([tag, 'empty'])
                return
        super().handle_starttag(tag, attrs)

    def handle_data(self, value):
        if self.has('empty'):
            self.empty.append(value)
        super().handle_data(value)


def parse_featured_hub(body, cards, errors, conflicts):
    """Keep valid siblings and pagination even when a card is unreadable."""
    parser = FeaturedParser()
    parser.feed(visible_markup(body))
    parser.close()
    errors.extend(parser.errors)
    if (not parser.grid or parser.current or parser.has('results') or
            (not parser.cards and not text(parser.empty))):
        errors.append('Incomplete official featured early-career section')
    for card in parser.cards:
        title, team = text(card.title), text(card.team)
        try:
            link = urllib.parse.urlsplit(card.href)
        except ValueError:
            conflicts.add(card.identifier)
            errors.append('Malformed featured requisition link')
            continue
        path = JOB_PATH.fullmatch(link.path)
        if (card.invalid or card.team_markers != 1 or not path or
                link.query or link.fragment or
                link.scheme not in ('', 'https') or
                link.netloc not in ('', 'search-careers.gm.com') or
                card.identifier != path[1].upper() or
                not title or not team):
            conflicts.add(card.identifier)
            if path:
                conflicts.add(path[1].upper())
            errors.append('Invalid featured requisition identity')
            continue
        row = {
            'title': title,
            'team': team,
            'url': ORIGIN + link.path,
        }
        if cards.setdefault(card.identifier, row) != row:
            conflicts.add(card.identifier)
            errors.append(f'Conflicting featured requisition {card.identifier}')
    if len(parser.next_links) > 1 or '' in parser.next_links:
        errors.append('Ambiguous featured pagination')
    if parser.pagination and not parser.next_links and not parser.last_page:
        errors.append('Unverified end of featured pagination')
    return len(parser.cards), parser.next_links


class DetailError(ValueError):
    pass


JOB_PATH = re.compile(r'/en/jobs/(jr-[0-9]+)/[^\W_]+(?:-[^\W_]+)*/',
                      re.IGNORECASE)

def normalized(parts):
    return ' '.join(''.join(parts).split())


class DetailParser(html.parser.HTMLParser):

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.canonical = []
        self.scripts = []
        self.detail_ids = []
        self.titles = []
        self.teams = []
        self.posting_dates = []
        self.meta = []
        self.statements = []
        self.apply = []

    def active(self, role):
        return any(role == frame[1] for frame in self.stack)

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        classes = (attrs.get('class') or '').split()
        role, parts = None, None
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').split():
            self.canonical.append(attrs.get('href'))
        if tag == 'div' and attrs.get('id') == 'js-job-detail':
            self.detail_ids.append((attrs.get('data-id') or '').upper())
            role = 'detail'
        elif tag == 'section' and 'hero-job' in classes:
            role = 'hero'
        elif self.active('hero') and tag == 'h1' and 'hero-heading' in classes:
            role, parts = 'title', []
            self.titles.append(parts)
        elif self.active(
                'hero') and tag == 'p' and 'hero-sub-heading' in classes:
            role, parts = 'team', []
            self.teams.append(parts)
        elif self.active('hero') and tag == 'ul' and 'job-meta' in classes:
            role = 'meta'
        elif self.active('meta') and tag == 'li':
            role, parts = 'meta_item', []
            self.meta.append(parts)
        elif self.active('meta_item') and tag == 'time':
            self.posting_dates.append(attrs.get('datetime'))
        elif self.active(
                'detail') and tag == 'article' and 'cms-content' in classes:
            role = 'article'
        elif self.active('article') and tag in ('p', 'li'):
            role, parts = 'statement', []
            self.statements.append(parts)
        elif self.active('detail') and tag == 'a' and attrs.get(
                'id') == 'js-apply-external':
            role, parts = 'apply', []
            self.apply.append((attrs.get('href'), parts))
        elif tag == 'script' and attrs.get('type') == 'application/ld+json':
            role, parts = 'schema', []
            self.scripts.append(parts)
        if tag == 'br':
            self.handle_data(' ')
        if tag not in VOID:
            self.stack.append((tag, role, parts))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                return

    def handle_data(self, value):
        for tag, role, parts in reversed(self.stack):
            if tag in ('style', 'script') and role != 'schema':
                return
            if parts is not None:
                parts.append(value)
                return


def job_schemas(value):
    if isinstance(value, list):
        for member in value:
            yield from job_schemas(member)
    elif isinstance(value, dict):
        types = value.get('@type', [])
        if types == 'JobPosting' or (isinstance(types, list) and
                                     'JobPosting' in types):
            yield value
        if '@graph' in value:
            yield from job_schemas(value['@graph'])


def gm_timestamp(value):
    if not isinstance(value, str):
        raise DetailError('Missing posting timestamp')
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        datetime.date.fromisoformat(value)
    else:
        parsed = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise DetailError('Ambiguous local timestamp')
    return value


def detail_identity(body, url, identifier):
    """Check the native requisition against its visible and structured data."""
    ref = urllib.parse.urlsplit(url)
    path = JOB_PATH.fullmatch(ref.path)
    if (not NATIVE_ID.fullmatch(identifier) or
            identifier != identifier.upper() or not path or
            path[1].upper() != identifier or ref.scheme != 'https' or
            ref.netloc != 'search-careers.gm.com' or ref.query or ref.fragment):
        raise DetailError('Unexpected source reference')
    page = DetailParser()
    page.feed(visible_markup(body))
    page.close()
    schemas = [
        job for chunk in page.scripts
        for job in job_schemas(json.loads(''.join(chunk)))
    ]
    if (page.canonical != [url] or page.detail_ids != [identifier] or
            len(schemas) != 1 or len(page.titles) != 1 or len(page.teams) > 1):
        raise DetailError('Missing unique visible title or team')
    title = normalized(page.titles[0])
    industry = schemas[0].get('industry')
    if (not isinstance(industry, list) or len(industry) != 1 or
            not isinstance(industry[0], str) or not industry[0].strip()):
        raise DetailError('Missing unique structured publisher team')
    team = normalized(page.teams[0]) if page.teams else industry[0].strip()
    if team != industry[0].strip():
        raise DetailError('Visible and structured publisher team disagree')
    if not title or not team:
        raise DetailError(
            'Visible identity or source team does not match inventory')
    job = schemas[0]
    structured_title = job.get('title')
    if (job.get('identifier') != identifier or
            not isinstance(structured_title, str) or
            normalized((structured_title,)) != title or
            job.get('url') != url or job.get('mainEntityOfPage') != url):
        raise DetailError('Structured posting identity mismatch')
    meta = [normalized(item) for item in page.meta]
    if meta.count('Job Requisition ' + identifier) != 1:
        raise DetailError('Visible requisition mismatch')
    posted = gm_timestamp(job.get('datePosted'))
    if page.posting_dates != [posted[:10]]:
        raise DetailError(
            'Visible posted date disagrees with structured posting')
    return page, job, title, team, posted


def us_locations(job):
    """Use explicit postal countries, never infer them from a city or title."""
    locations = job.get('jobLocation')
    if not isinstance(locations, list) or not locations:
        raise DetailError('Missing structured job locations')
    selected = []
    for location in locations:
        if not isinstance(location, dict) or location.get('@type') != 'Place':
            raise DetailError('Unreviewed job-location representation')
        addresses = location.get('address')
        if not isinstance(addresses, list) or not addresses:
            raise DetailError('Missing postal country evidence')
        for address in addresses:
            if (not isinstance(address, dict) or
                    address.get('@type') != 'PostalAddress' or
                    not isinstance(address.get('addressCountry'), str) or
                    not address['addressCountry'].strip()):
                raise DetailError('Unreviewed postal-country representation')
            if address['addressCountry'] not in ('United States of America',
                                                 'United States', 'US', 'USA'):
                continue
            components = []
            for field in ('addressLocality', 'addressRegion'):
                value = address.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise DetailError('Incomplete US posting location')
                components.append(value.strip())
            label = ', '.join(components)
            if label not in selected:
                selected.append(label)
    return selected


def validate_application_link(apply_url, identifier):
    apply_ref = urllib.parse.urlsplit(apply_url)
    if (apply_ref.scheme != 'https' or
            apply_ref.netloc != 'generalmotors.wd5.myworkdayjobs.com' or
            not re.fullmatch(
                r'/Careers_GM/job/[^/?#]+/[^/?#]+_' + identifier + '/apply',
                apply_ref.path) or apply_ref.query or apply_ref.fragment):
        raise DetailError(
            'Application link does not identify this official requisition')


def inventory(client, cards, conflicts):
    """Keep validated cards as each featured page is read."""
    pending = collections.deque([FEATURED_URL])
    visited = set()
    errors = []
    while pending:
        client.window.check()
        url = pending.popleft()
        if url in visited:
            errors.append('Repeated featured page')
            continue
        visited.add(url)
        try:
            body, _ = client.get(url, inventory=True)
            client.window.check()
            count, links = parse_featured_hub(body, cards, errors, conflicts)
        except (robots.Blocked, rate_limit.CollectionStopped):
            raise
        except RequestError as error:
            errors.append(str(error))
            continue
        except Exception as error:
            path = urllib.parse.urlsplit(url).path
            errors.append(f'{path}: {type(error).__name__}')
            continue
        print(f'Featured page {len(visited)}: {count} cards')
        for href in sorted(links):
            if not href:
                continue
            try:
                target = urllib.parse.urljoin(url, href)
                parts = urllib.parse.urlsplit(target)
            except ValueError:
                errors.append('Malformed featured pagination link')
                continue
            if (parts.scheme != 'https' or parts.netloc != client.host or
                    parts.path != urllib.parse.urlsplit(FEATURED_URL).path or
                    parts.fragment):
                errors.append('Unexpected featured pagination target')
                continue
            pending.append(target)
    if errors:
        raise InventoryError('; '.join(errors))


def get_data(client, accept, discard):
    cards = {}
    conflicts = set()
    errors = []
    try:
        inventory(client, cards, conflicts)
    except InventoryError as error:
        errors.append(str(error))
    complete_inventory = not errors
    for identifier, card in cards.items():
        client.window.check()
        if identifier in conflicts:
            continue
        try:
            body, _ = client.get(card['url'])
            client.window.check()
            detail = detail_identity(body, card['url'], identifier)
            accept(identifier, card, detail)
        except (robots.Blocked, rate_limit.CollectionStopped):
            raise
        except Exception as error:
            reason = type(error).__name__
            if isinstance(error, (RequestError, DetailError)):
                reason = str(error)
            path = urllib.parse.urlsplit(card['url']).path
            message = reason if isinstance(error, RequestError) else (
                f'{path}: {reason}')
            print(message)
            errors.append(message)
    if complete_inventory:
        refreshed = {}
        try:
            inventory(client, refreshed, conflicts)
        except InventoryError as error:
            errors.append(str(error))
        finally:
            for identifier, card in refreshed.items():
                if cards.get(identifier) != card:
                    conflicts.add(identifier)
            for identifier in conflicts:
                discard(identifier)
        if refreshed != cards:
            errors.append('Featured inventory changed during collection')
    if errors:
        raise InventoryError('Incomplete scan: ' + '; '.join(errors))
    client.window.check()
