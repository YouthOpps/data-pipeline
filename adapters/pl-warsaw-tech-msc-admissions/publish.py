"""Map Warsaw MSc schedules to the website opportunity contract."""

from calendar import month_name
from datetime import datetime, time, timezone
import re
from zoneinfo import ZoneInfo

from .get_data import AdmissionError, CALENDAR, WEBSITE

SOURCE = 'pl-warsaw-tech-msc-admissions'
DISPLAY = 'Warsaw University of Technology International Students Office'
WARSAW = ZoneInfo('Europe/Warsaw')
MONTHS = {name.lower() for name in month_name if name}
DAY = r'\d{1,2} [A-Za-z]+ \d{4}'
CLOCK = re.compile(
    r'^\s*(?:at\s+|,?\s*)(\d{1,2}:\d{2})(?:\s*(CET|CEST|UTC))?', re.I)
START = re.compile(
    r'(?:starting date for IRK )?registration\s*:\s*', re.I)
ROUND = re.compile(r'\b(\d+)\s*(?:st|nd|rd|th)?\s+round\b', re.I)
CUTOFF = re.compile(
    r'(?:deadline (?:to create (?:a )?new application|for applications?)'
    r'|(?:application|registration) deadline)\s*:\s*', re.I)
CLOSED = re.compile(
    r'\b(?:applications?|admissions?|registration|round) '
    r'(?:is |are |has |have )?(?:closed|ended|cancelled)\b', re.I)


def day(value):
    return datetime.strptime(value, '%d %B %Y').date()


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def application(window, closed):
    """Distinguish a registration period from subsequent document dates."""
    period = re.match(
        rf'({DAY}|\d{{1,2}})(?:\s*(?:[-–—]|to)\s*({DAY}))?', window, re.I)
    cutoffs = CUTOFF.split(window)[1:]
    if len(cutoffs) > 1:
        raise AdmissionError('Multiple application deadlines in one round')
    end = period.group(2) if period else None
    if cutoffs:
        match = re.match(DAY, cutoffs[0])
        if not match or (end and day(end) != day(match[0])):
            raise AdmissionError('Unclear application deadline')
        end = match[0]
    if period:
        start = period.group(1)
        if start.isdigit():
            if not end:
                raise AdmissionError('Incomplete registration date')
            start += ' ' + end.split(' ', 1)[1]
        opening = day(start)
        label = opening.strftime('%d %B %Y').lstrip('0')
    else:
        month = re.match(r'[A-Za-z]+ \d{4}', window)
        if not month or month[0].split()[0].lower() not in MONTHS:
            if not closed:
                raise AdmissionError('Unclear registration period')
            label = ''
        else:
            label = month[0]
        opening = None
    deadline = day(end) if end else None
    if opening and deadline and deadline < opening:
        raise AdmissionError('Registration dates out of order')
    closing = None
    if deadline:
        suffix = (cutoffs[0][len(end):] if cutoffs
                  else window[period.end():])
        clock = CLOCK.match(suffix)
        if clock:
            zone = timezone.utc if (clock[2] or '').upper() == 'UTC' else WARSAW
            closing = datetime.combine(
                deadline, time.fromisoformat(clock[1].zfill(5)), zone)
            if clock[2] and closing.tzname() != clock[2].upper():
                raise AdmissionError('Ambiguous deadline timezone')
        elif re.match(r'\s*(?:at\b|,?\s*\d{1,2}[:.])', suffix, re.I):
            raise AdmissionError('Unclear application closing time')
    return opening, deadline, closing, label


def schedules(url, heading, text):
    """Group each registration with its own intake and round heading."""
    calendar = re.split(r'\bSTEP\s*1\b', text, maxsplit=1, flags=re.I)[0]
    programme = ''
    if url != CALENDAR:
        programme = re.split(r'\b(?:in|for)\s+', heading, flags=re.I)[-1]
    starts = list(START.finditer(calendar))
    rounds = list(ROUND.finditer(calendar))
    if (not starts or len(rounds) > len(starts)
            or len(re.findall(r'\bintake\b', calendar, re.I)) > len(starts)
            or len(CUTOFF.findall(calendar)) > len(starts)):
        raise AdmissionError('Missing registration period')
    for index, start in enumerate(starts):
        before = calendar[:start.start()]
        after = calendar[start.end():]
        window = START.split(after, maxsplit=1)[0]
        labels = list(ROUND.finditer(before))
        number = labels[-1][1] if labels else ''
        if number:
            window = ROUND.split(window, maxsplit=1)[0]
            notice = before[labels[-1].end():]
        else:
            notice = before[starts[index - 1].end():] if index else before
        classes = re.search(
            rf'beginning of classes\s*:\s*({DAY})', after, re.I)
        if not classes:
            raise AdmissionError('Missing class start for intake')
        class_day = day(classes[1])
        cohort = class_day.strftime('%B %Y')
        intake = re.findall(r'([A-Za-z]+)\s+intake\b', before, re.I)
        if (intake and intake[-1].lower() in MONTHS
                and intake[-1].lower() != class_day.strftime('%B').lower()):
            raise AdmissionError('Intake and class dates disagree')
        closed = bool(CLOSED.search(notice + ' ' + window))
        opening, deadline, closing, label = application(window, closed)
        if deadline and deadline >= class_day:
            raise AdmissionError('Application closes after classes start')
        name = f'{cohort} MSc'
        if programme:
            name += f' in {programme}'
        if number:
            name += f' round {number}'
        else:
            name += ' intake'
        key = cohort.lower().replace(' ', '-')
        if programme:
            key += '-' + re.sub(r'[^a-z0-9]+', '-', programme.lower())
        if number:
            key += '-round-' + number
        when = 'from' if opening else 'in'
        summary = (
            f'Warsaw University of Technology lists registration for '
            f'{name} {when} {label}.'
        )
        if closed:
            summary = f'Warsaw University of Technology lists {name} as closed.'
        elif 'to be updated' in window.lower():
            summary += ' Registration dates are provisional.'
        if re.search(r'only for candidates who do not need', notice, re.I):
            summary += ' This round is limited to applicants who do not need'
            summary += ' a student visa for Poland.'
        if 'degree in architecture' in text.lower():
            summary += ' A bachelor’s degree in Architecture is required.'
            if 'interior design or landscape architecture' in text.lower():
                summary += ' Interior Design and Landscape Architecture'
                summary += ' degrees are excluded.'
        elif 'degree in a similar field' in text.lower():
            summary += ' A bachelor’s degree in a related field is required.'
        elif "bachelor's degree" in text.lower():
            summary += ' Applicants need a bachelor’s degree.'
        docs = re.search(
            rf'deadline to upload the admission documents[^:]*:\s*({DAY})',
            window, re.I)
        if docs:
            summary += f' Qualified applicants upload documents by {docs[1]}.'
        summary += f' Classes begin on {classes[1]}.'
        yield key, name, opening, deadline, closing, class_day, summary, closed


def format_records(pages, previous, checked):
    """Keep the original cohort ID and timestamps across ordinary refreshes."""
    today = checked.astimezone(WARSAW).date()
    now = stamp(checked)
    prior = {item['id']: item for item in previous}
    records = {}
    seen = {}
    for url, (heading, text, _) in pages.items():
        for facts in schedules(url, heading, text):
            key, name, opening, deadline, closing, classes, summary, closed = facts
            identifier = f'{SOURCE}-{key}'
            if identifier in seen:
                if seen[identifier] == facts:
                    continue
                raise AdmissionError(f'Ambiguous intake {key}')
            seen[identifier] = facts
            print(f'{key}: registration {opening}, cutoff {deadline}')
            elapsed = closed or (checked > closing if closing else
                       deadline is not None and today > deadline)
            if (elapsed and identifier not in prior) or (
                    not elapsed and today >= classes):
                print(f'Excluded past intake {key}')
                continue
            is_open = opening and opening <= today and deadline
            status = 'open' if is_open else 'unknown'
            if elapsed:
                status = 'expired'
            cutoff = (stamp(closing) if closing else
                      deadline.isoformat() if deadline else None)
            if closed and not cutoff:
                cutoff = prior[identifier].get('deadline')
            record = {
                'id': identifier,
                'title': f'{name} for international applicants',
                'url': url, 'source': SOURCE, 'source_url': CALENDAR,
                'published_at': None, 'summary': summary,
                'tags': ['masters', 'admissions', 'international-students'],
                'location': None,
                'deadline': cutoff,
                'language': 'en', 'summary_language': 'en',
                'category': 'other', 'categories': ['other'],
                'kind': 'opportunity', 'host_countries': ['PL'],
                'eligible_countries': [], 'publisher_country': 'PL',
                'status': status,
                'classification': {
                    'method': 'publisher-admissions-calendar',
                    'status': 'unknown',
                    'evidence': [f'{name} published by {DISPLAY}'],
                },
            }
            old = prior.get(identifier, {})
            unchanged = all(old.get(k) == v for k, v in record.items())
            record.update(
                created_at=old.get('created_at', now),
                first_seen_at=old.get('first_seen_at', now),
                updated_at=old.get('updated_at', now) if unchanged else now,
                last_seen_at=now, last_checked_at=now)
            records[identifier] = record
    print(f'{len(pages)} pages, {len(seen)} rounds, {len(records)} records')
    return list(records.values())


def utc_now():
    return datetime.now(timezone.utc)


def publish(result):
    """Commit a complete pair or preserve the previous successful records."""
    from common import data_source

    previous = result['previous']
    state = result['state']
    success = state == 'success'
    if not success and not previous.get('last_success_at'):
        return 1
    attempt = stamp(datetime.fromisoformat(result['attempt']))
    message = result['message']
    metadata = {
        'display_name': DISPLAY, 'source': SOURCE, 'source_url': CALENDAR,
        'website_url': WEBSITE, 'language': 'en', 'publisher_country': 'PL',
        'publisher_type': 'university', 'attribution': DISPLAY,
        'state': state, 'status': 'success' if success else 'fail',
        'last_attempt_at': attempt,
        'last_success_at': attempt if success else previous['last_success_at'],
        'last_checked_at': (stamp(utc_now()) if success
                            else previous.get('last_checked_at')),
        'record_count': len(result['records']) if success else result['count'],
        'message': message, 'failure_stage': result.get('stage'),
        'error': None if success else message, 'timing': result['timing'],
    }
    files = {'metadata.json': metadata}
    if success:
        files['data.json'] = result['records']
        revision = data_source.commit(
            SOURCE, result['baseline'], files, date_zone=WARSAW)
    else:
        revision = data_source.commit(SOURCE, result['baseline'], files)
    print(f"{state}: {metadata['message']} "
          f"({metadata['record_count']} stored, {revision})")
    return 0 if success else 1
