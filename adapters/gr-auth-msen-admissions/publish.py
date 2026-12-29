"""Map the public admissions page to the existing opportunity contract."""

from datetime import datetime
from html.parser import HTMLParser
import re
from zoneinfo import ZoneInfo

from common.robots import Blocked
from get_data import SOURCE_URL, WEBSITE


class AcademicHTML(HTMLParser):
    """Extract visible body text without scripts, form fields or navigation."""

    hidden_tags = {'head', 'script', 'style', 'template', 'nav', 'form'}
    void_tags = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                 'link', 'meta', 'param', 'source', 'track', 'wbr'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in self.void_tags:
            return
        attrs = dict(attrs)
        inherited = bool(self.stack and self.stack[-1][1])
        hidden = (
            inherited or tag in self.hidden_tags or 'hidden' in attrs
            or (attrs.get('aria-hidden') or '').casefold() == 'true'
        )
        self.stack.append((tag, hidden))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if not self.stack or not self.stack[-1][1]:
            self.parts.append(data)


def visible(body):
    parser = AcademicHTML()
    parser.feed(body)
    parser.close()
    return ' '.join(' '.join(parser.parts).split())


_CLOSED = (
    r'(?:closed|full|at capacity|fully subscribed|no places left|'
    r'no (?:remaining |available )?places|all places (?:are )?filled|'
    r'no longer (?:accepted|being accepted|open)|'
    r'not (?:accepted|being accepted)|'
    r'not accepting applications|no longer accepting applications)'
)
_INTAKE = re.compile(
    r'\bSeptember (\d{4}) entry\s*·\s*(\d+) places?\s*·\s*'
    rf'(?:Applications (?:are )?)?(open|{_CLOSED})\b',
    re.I,
)
_YEAR = re.compile(r'\bSeptember (\d{4})(?: (?:entry|intake))?\b', re.I)
_NOTICE = re.compile(
    rf'\b(?:applications (?:for (?:the )?(?:September )?\d{{4}} '
    rf'(?:(?:entry|intake|cohort) )?)?'
    rf'(?:are |have )?(?:now )?{_CLOSED}|'
    rf'(?:intake|entry|cohort|admissions) (?:is |are )?(?:now )?{_CLOSED}|'
    r'no (?:more |further )?applications (?:are |will be )?accepted|'
    r'applications (?:will |are )?not (?:be |being )?accepted|'
    r'no longer accepting applications|'
    r'all (?:available )?places (?:are |have been )?filled|no places left|'
    r'no (?:remaining |available )?places|fully subscribed)\b'
    r'(?:\s+for\s+(?:the )?(?:September )?(\d{4}))?',
    re.I,
)
_DEADLINE = re.compile(
    r'(\d{1,2} [A-Za-z]+ \d{4})\s+(?:final )?application deadline\b'
    r'|(?:final )?application deadline\s*[:–—-]?\s*'
    r'(\d{1,2} [A-Za-z]+ \d{4})',
    re.I,
)


SOURCE_ID = 'gr-auth-msen-admissions'
CLOSING_ZONE = ZoneInfo('Europe/Athens')
DISPLAY_NAME = 'Aristotle University of Thessaloniki'
ATTRIBUTION = (
    'Source: Aristotle University of Thessaloniki, Materials Science '
    'and Engineering'
)


def record_from_intake(year, places, deadline, stamp):
    return {
        'id': f'{SOURCE_ID}-{year}-09',
        'title': (
            'Materials Science and Engineering Integrated Master · '
            f'September {year} intake'
        ),
        'url': SOURCE_URL,
        'source': SOURCE_ID,
        'source_url': SOURCE_URL,
        'published_at': None,
        'summary': (
            f'{DISPLAY_NAME} advertises {places} places for September {year}. '
            'The programme uses rolling review of applications. Check the '
            'university’s qualifications and English proficiency requirements '
            'before applying.'
        ),
        'tags': [
            'materials-science', 'university-admissions',
            'international-students',
        ],
        'category': 'other',
        'categories': ['other'],
        'kind': 'opportunity',
        'location': 'Thessaloniki, Greece',
        'language': 'en',
        'host_countries': ['GR'],
        'eligible_countries': [],
        'publisher_country': 'GR',
        'attribution': ATTRIBUTION,
        'deadline': deadline,
        'status': 'open',
        'created_at': stamp,
        'updated_at': stamp,
        'first_seen_at': stamp,
        'last_seen_at': stamp,
        'last_checked_at': stamp,
        'classification': {'method': 'editorial-review', 'status': 'unknown',
                           'evidence': [SOURCE_URL]},
    }


def read_intakes(text):
    """Apply explicit closure to its cohort, including stale open labels."""
    intakes = {}
    for year, places, status in _INTAKE.findall(text):
        capacity = int(places)
        if year in intakes and intakes[year][0] != capacity:
            raise ValueError('Conflicting intake capacity')
        opened = status.lower() == 'open' and capacity > 0
        if year in intakes:
            opened = opened and intakes[year][1]
        intakes[year] = (capacity, opened)

    years = set(re.findall(r'\bSeptember (\d{4}) entry\b', text, re.I))
    if not intakes or years - intakes.keys():
        raise ValueError('Incomplete September intake inventory')
    for notice in _NOTICE.finditer(text):
        prefix = text[:notice.start()]
        if re.search(
            r'\b(?:until|if|when|once|unless|before)\s+'
            r'(?:(?:the|a|an|this|that|our|your|its)\s+)?$', prefix, re.I
        ):
            continue
        year = notice.group(1)
        if not year:
            named = re.search(r'\b\d{4}\b', notice.group())
            if named:
                year = named.group()
            else:
                context = _YEAR.findall(prefix)
                year = context[-1] if context else None
        if not year and len(intakes) == 1:
            year = next(iter(intakes))
        if year not in intakes:
            raise ValueError('Unresolved cohort for closure notice')
        intakes[year] = (intakes[year][0], False)
    return intakes


def format_records(page, previous, checked):
    """Format current intakes and confirmed expiries for known cohorts."""
    if not re.search(r'</body\s*>\s*(?:</html\s*>)?\s*$', page, re.I):
        raise ValueError('Incomplete admissions page')
    text = visible(page)
    if re.search(
        r'\b(?:no (?:scraping|automated access)|'
        r'(?:scraping|automated (?:access|collection)) (?:is )?'
        r'(?:prohibited|forbidden|not allowed))\b', text, re.I,
    ):
        raise Blocked('Admissions page prohibits automated collection')
    intakes = read_intakes(text)
    has_open = any(opened for _, opened in intakes.values())

    dates = {
        datetime.strptime(before or after, '%d %B %Y').date()
        for before, after in _DEADLINE.findall(text)
    }
    if len(dates) > 1 or (dates and len(intakes) > 1):
        raise ValueError('Ambiguous application deadline')
    deadline = next(iter(dates), None)
    if has_open and not deadline and re.search(
        r'\bapplication deadline\b', text, re.I
    ):
        raise ValueError('Unresolved application deadline')
    if has_open and not re.search(r'\brolling\b', text, re.I):
        raise ValueError('Unconfirmed rolling review')

    prior = {row['id']: row for row in previous}
    elapsed = deadline is not None and deadline < checked.astimezone(
        CLOSING_ZONE
    ).date()
    stamp = checked.isoformat(timespec='milliseconds')
    records = []
    for year, (places, opened) in sorted(intakes.items()):
        old = prior.get(f'{SOURCE_ID}-{year}-09')
        if not opened or elapsed:
            if not old:
                continue
            # Only a confirmed closure can reuse a removed deadline.
            closing = deadline.isoformat() if deadline else old.get('deadline')
            if not closing:
                continue
            row = dict(old, status='expired', deadline=closing,
                       last_seen_at=stamp, last_checked_at=stamp,
                       updated_at=stamp)
        else:
            row = record_from_intake(
                year, places, deadline.isoformat() if deadline else None, stamp
            )
        if old:
            row['created_at'] = old['created_at']
            row['first_seen_at'] = old['first_seen_at']
            if all(old.get(key) == value for key, value in row.items()
                   if key not in ('updated_at', 'last_seen_at',
                                  'last_checked_at')):
                row['updated_at'] = old['updated_at']
        records.append(row)
    print(f'Pages 1, intakes {len(intakes)}, excluded '
          f'{len(intakes) - len(records)}, submitted {len(records)}')
    return records


def metadata(previous, state, attempt, checked, message, count, waits):
    """Keep the success time and record count on a failed refresh."""
    success = state == 'success'
    return {
        'source': SOURCE_ID,
        'display_name': DISPLAY_NAME,
        'source_url': SOURCE_URL,
        'website_url': WEBSITE,
        'language': 'en',
        'publisher_type': 'university',
        'publisher_country': 'GR',
        'attribution': ATTRIBUTION,
        'state': state,
        'status': 'success' if success else 'fail',
        'record_count': count,
        'last_attempt_at': attempt,
        'last_success_at': (
            checked if success else previous.get('last_success_at')
        ),
        'last_checked_at': (
            checked if success else previous.get('last_checked_at')
        ),
        'message': message,
        'failure_stage': None if success else message.split(':')[0],
        'error': None if success else message,
        'timing': waits,
    }
