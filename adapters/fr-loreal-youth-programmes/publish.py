"""Format standing programmes and publish a complete source snapshot."""

from hashlib import sha256
from html.parser import HTMLParser
import json
import os
import re
from urllib.parse import urljoin

from common import data_source, timing
from common.robots import Blocked
from .get_data import Careers, SITE

SOURCE = 'fr-loreal-youth-programmes'
NAME = 'L’Oréal youth programme overviews'
TAGS = {
    'internships': ['internship', 'apprenticeship', 'programme overview'],
    'jobs': ['graduate programme', 'management trainee', 'programme overview'],
}


class Overview(HTMLParser):
    """Read visible programme content separately from featured vacancies."""

    def __init__(self):
        super().__init__()
        self.canonical = None
        self.directives = []
        self.main = False
        self.complete = False
        self.hidden = []
        self.heading = False
        self.title = []
        self.text = []
        self.rows = []
        self.row = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'link' and 'canonical' in attrs.get('rel', '').split():
            self.canonical = attrs.get('href')
        if tag == 'meta' and attrs.get('name', '').lower() in (
                'robots', 'youthoppsbot', 'youthopps'):
            self.directives.append(attrs.get('content', ''))
        if tag == 'main':
            self.main = True
        if not self.main:
            return
        if tag in ('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                   'link', 'meta', 'param', 'source', 'track', 'wbr'):
            return
        if (self.hidden or tag in ('script', 'style', 'template', 'nav',
                                   'aside', 'footer')
                or 'hidden' in attrs or attrs.get('aria-hidden') == 'true'
                or 'job-list' in attrs.get('class', '').split()
                or re.search(r'display\s*:\s*none|visibility\s*:\s*hidden',
                             attrs.get('style', ''), re.I)):
            self.hidden.append(tag)
            return
        if tag == 'h1':
            self.heading = True
        if tag == 'tr':
            self.row = []

    def handle_endtag(self, tag):
        if tag == 'main':
            self.main = False
            self.complete = True
        if self.hidden and tag == self.hidden[-1]:
            self.hidden.pop()
        if tag == 'h1':
            self.heading = False
        if tag == 'tr' and self.row is not None:
            self.rows.append(' '.join(self.row))
            self.row = None

    def handle_data(self, value):
        if self.main and not self.hidden:
            self.text.append(value)
            if self.heading:
                self.title.append(value)
            if self.row is not None:
                self.row.append(value)


def check_indexing(page, headers):
    for value in page.directives + headers.get_all('X-Robots-Tag', []):
        applies = True
        for part in value.lower().split(','):
            agent, sep, rule = part.partition(':')
            if sep and agent.strip() in ('max-snippet', 'max-image-preview',
                                         'max-video-preview',
                                         'unavailable_after'):
                continue
            if sep:
                applies = agent.strip() in ('*', 'youthoppsbot', 'youthopps')
            else:
                rule = part
            if applies and rule.strip() in ('none', 'noindex'):
                raise Blocked('Programme page declines indexing')


def duration(rows, track):
    for row in rows:
        if re.match(track, row.strip(), re.I):
            match = re.search(r'(\d+\s*(?:[-–—]|to)\s*\d+)\s*months?',
                              row, re.I)
            if match:
                return re.sub(r'\s*(?:[-–—]|to)\s*', '–', match[1], flags=re.I)
    raise ValueError(f'Missing {track} duration')


def paid_internships(text):
    """Require an affirmative pay statement, including the salary FAQ."""
    if re.search(r'\bunpaid\b|\bwithout (?:pay|a salary)\b|'
                 r'\b(?:not|never|no|cannot|don.t|doesn.t|aren.t|isn.t)\b'
                 r'[^.!?]{0,40}\b(?:paid|pay|salary|compensation)\b', text):
        return False
    return bool(re.search(
        r'\binternships? (?:are|is) paid(?:[.!]|$)|'
        r'\binternships? (?:come|comes) with (?:a )?(?:competitive )?salary\b|'
        r'\bwe offer paid internships?(?:[.!]|$)', text))


def summary(page, category):
    text = ' '.join(' '.join(page.text).split()).lower()
    title = ' '.join(page.title).lower()
    if category == 'jobs':
        seedz = re.search(r'\bseedz\b', title) or re.search(
            r'\bseedz (?:management trainee|graduate) progr(?:am|amme)\b',
            text.partition('rotations')[0])
        if not seedz:
            raise ValueError('Missing SeedZ programme identity')
    subject = (r'seedz(?: management trainee)?' if category == 'jobs'
               else r'internships? and apprenticeships?')
    if re.search(r'\b' + subject + r' (?:programmes? )?(?:has ended|'
                 r'was withdrawn|is no longer offered|has been discontinued)',
                 text):
        return None
    if re.search(r'application deadline|apply by \d|applications (?:are '
                 r'closed|close on|open until)', text):
        raise ValueError('Programme application window requires review')
    if category == 'internships':
        internship = duration(page.rows, 'internship')
        apprenticeship = duration(page.rows, 'apprentice')
        pay = 'are paid and ' if paid_internships(text) else ''
        return (
            'Official internship and apprenticeship programme overview. '
            f'Internships {pay}typically last {internship} months. '
            f'Apprenticeships typically last {apprenticeship} months. '
            'Formats and application requirements vary by country and '
            'individual role.')
    countries = re.search(r'(?:more than|over) (\d+) countries', text)
    rotations = re.search(r'(?:at least|a minimum of) (\d+|\w+) '
                          r'(?:strategic )?rotations', text)
    if not (countries and rotations and re.search(r'\bgraduates?\b', text)
            and 'permanent' in text and re.search(r'full[- ]time', text)
            and re.search(r'(?:same|one|single) market', text)):
        raise ValueError('Incomplete graduate programme details')
    return (
        'Official SeedZ graduate programme overview. Participants join as '
        'permanent full-time employees and complete at least '
        f'{rotations[1]} rotations, mainly within one market. The programme '
        f'operates in more than {countries[1]} countries. Openings and '
        'eligibility depend on the individual role.')


def format_records(pages, previous, stamp):
    """Match canonical URLs first, then a unique moved programme."""
    records = []
    prior = {row['url']: row for row in previous}
    for row in previous:
        if row['url'] in pages:
            continue
        replacements = [url for url, (track, _) in pages.items()
                        if track == row['category'] and url not in prior]
        if len(replacements) != 1:
            raise ValueError('Unresolved prior programme coverage')
        prior[replacements[0]] = row
    source_url = next(url for url, (category, _) in pages.items()
                      if category == 'internships')
    for url, (category, (html, headers)) in pages.items():
        page = Overview()
        page.feed(html)
        page.close()
        check_indexing(page, headers)
        title = ' '.join(' '.join(page.title).split())
        if not (page.complete and title and page.canonical
                and urljoin(url, page.canonical) == url):
            raise ValueError('Incomplete or ambiguous programme identity')
        description = summary(page, category)
        if description is None:
            print(f'Withdrawn programme {url}')
            continue
        old = prior.get(url)
        record = {
            'id': old['id'] if old else (
                SOURCE + '-' + sha256(url.encode()).hexdigest()[:24]),
            'title': title, 'url': url, 'source': SOURCE,
            'source_url': source_url, 'published_at': None,
            'summary': description, 'tags': TAGS[category],
            'location': None, 'deadline': None, 'language': 'en',
            'category': category, 'categories': [category],
            'kind': 'programme', 'host_countries': [],
            'eligible_countries': [], 'publisher_country': 'FR',
            'status': 'unknown',
            'classification': {'method': 'official-programme-overview',
                               'status': 'unknown', 'evidence': [url]},
        }
        old = old or {}
        changed = any(old.get(key) != value for key, value in record.items())
        record.update(created_at=old.get('created_at', stamp),
                      first_seen_at=old.get('first_seen_at', stamp),
                      updated_at=stamp if changed else old['updated_at'],
                      last_seen_at=stamp, last_checked_at=stamp)
        records.append(record)
    return records


def format_files(result):
    """Keep the last successful data on incomplete runs."""
    previous = result['previous']
    state = result['state']
    client = Careers()
    timing.apply(client.limiter, previous.get('timing', {}), result['timing'])
    metadata = dict(previous, state=state, last_attempt_at=result['attempt'],
                    timing=timing.snapshot(client.limiter))
    files = {'metadata.json': metadata}
    if state == 'success':
        records = result['records']
        files['data.json'] = records
        metadata.update(
            display_name=NAME, source=SOURCE, website_url=SITE,
            source_url=next((r['source_url'] for r in records), SITE),
            language='en', publisher_country='FR', publisher_type='company',
            attribution=NAME, status='success', record_count=len(records),
            last_checked_at=result['checked'],
            last_success_at=result['attempt'],
            message=f'Collected {len(records)} official programme overviews',
            failure_stage=None, error=None)
    elif previous.get('last_success_at'):
        metadata.update(status='fail', failure_stage=result['stage'],
                        error=result['reason'],
                        message=f"{state} at {result['stage']}")
    else:
        return {}
    return files


def publish(directory):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Publication requires GitHub Actions')
    result = json.loads((directory / 'result.json').read_text(encoding='utf-8'))
    files = format_files(result)
    if 'data.json' in files:
        revision = data_source.commit(
            SOURCE, result['baseline'], files, date_zone=data_source.LATEST_DAY)
        count = files['metadata.json']['record_count']
        print(f'Committed {count} programme overviews at {revision}')
    elif files:
        revision = data_source.commit(SOURCE, result['baseline'], files)
        print(f"Committed {result['state']} at {revision}")
