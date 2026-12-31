"""Map Dell requisitions and update the source pair in production."""

import collections
import datetime
import re

from adapters.dell import get_data
from common import data_source

SOURCE = 'dell'
ATTRIBUTION = 'Dell Technologies official early-career job listings'
TIMESTAMPS = {'created_at', 'updated_at', 'first_seen_at', 'last_seen_at',
              'last_checked_at'}
CLOSURE = get_data.CLOSURE.pattern
NOTICE = rf'(?:\({CLOSURE}\)|\[{CLOSURE}\]|{CLOSURE})'
TITLE_CLOSURE = re.compile(
    rf'^\s*{NOTICE}(?:\s*[-–—:]\s*)?|(?:\s*[-–—:]\s*)?{NOTICE}\s*$', re.I)


def normalized_title(title):
    return ' '.join(title.split()).casefold()


def posting_date(value, closing=False):
    if value is None:
        return None
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return datetime.datetime.strptime(value, '%Y-%m-%d').date().isoformat()
    stamp = datetime.datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError('Missing Dell timestamp offset')
    if not closing:
        stamp = stamp.astimezone(datetime.timezone.utc)
    return stamp.isoformat().replace('+00:00', 'Z')


def closing_instant(value):
    stamp = datetime.datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        return stamp.replace(
            tzinfo=data_source.LATEST_DAY) + datetime.timedelta(days=1)
    return stamp


def format_record(key, job, old, checked, partial):
    """Match the requisition and posting period before removing a vacancy."""
    if job is None:
        raise ValueError('Conflicting requisition')
    if job['PrimaryLocationCountry'] != 'US':
        return None
    category, closed = get_data.classify(job)
    if not category:
        return None
    identifier = 'dell-' + key
    posted = posting_date(job['PostedDate'])
    if old and (closed or partial):
        if not posted:
            raise ValueError('Missing posting period')
        title = TITLE_CLOSURE.sub('', job['Title']) if closed else job['Title']
        if (category != old['category']
                or normalized_title(title) != normalized_title(old['title'])
                or posted != old.get('published_at')):
            raise ValueError('Different posting period or role')
    if closed:
        return dict(old, status='closed') if old else None
    deadline = posting_date(job['PostingEndDate'], closing=True)
    if old and partial:
        previous = old.get('deadline')
        if previous and (not deadline or closing_instant(deadline)
                         < closing_instant(previous)):
            raise ValueError('Possible earlier deadline')
    location = job['PrimaryLocation']
    if not isinstance(location, str) or not location.strip():
        raise ValueError('Missing Dell location')
    url = get_data.SITE + '/job/' + key
    record = {
        'id': identifier,
        'source': SOURCE,
        'source_url': get_data.SITE,
        'title': job['Title'],
        'url': url,
        'category': category,
        'summary': (
            'Dell lists this US early-career vacancy. See the original '
            'listing for qualifications, application details and '
            'work-authorization requirements.'
        ),
        'status': 'unknown',
        'deadline': deadline,
        'published_at': posted,
        'host_countries': ['US'],
        'eligible_countries': [],
        'location': location,
        'employer': 'Dell',
        'publisher_country': 'US',
        'attribution': ATTRIBUTION,
        'source_documents': [get_data.SITE, url],
    }
    unchanged = record == {k: v for k, v in old.items()
                           if k not in TIMESTAMPS}
    record.update(
        created_at=old.get('created_at', checked),
        first_seen_at=old.get('first_seen_at', checked),
        updated_at=old['updated_at'] if unchanged else checked,
        last_seen_at=checked,
        last_checked_at=checked,
    )
    return record


def format_records(jobs, previous, now, partial=False):
    """Keep independent records when one requisition cannot be verified."""
    prior = {record['id']: record for record in previous}
    checked = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    records = []
    gaps = collections.Counter()
    for key, job in sorted(jobs.items()):
        try:
            record = format_record(
                key, job, prior.get('dell-' + key, {}), checked, partial)
        except (AttributeError, KeyError, TypeError, ValueError,
                OverflowError) as error:
            gaps[type(error).__name__] += 1
            print(f'Dell requisition {key}: {type(error).__name__}')
            continue
        if record:
            records.append(record)
    print(f'Read {len(jobs)}, formatted {len(records)}, gaps {dict(gaps)}')
    return records, f'Formatting gaps {dict(gaps)}' if gaps else ''


def publish(baseline, metadata, records, state, message):
    """Apply expiry and new-entry filtering on every attempt."""
    now = datetime.datetime.now(datetime.timezone.utc)
    stamp = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    files = {'data.json': records, 'metadata.json': metadata}
    if state == 'success':
        metadata.update(last_success_at=stamp, last_checked_at=stamp)
        message = f'Complete US early-career inventory: {len(records)} rows'
    metadata.update(
        source=SOURCE, display_name='Dell US early-career vacancies',
        source_url=get_data.SITE, website_url=get_data.SITE,
        publisher_country='US',
        attribution=ATTRIBUTION, last_attempt_at=stamp, state=state,
        status='success' if state == 'success' else 'fail',
        message=message, error=None if state == 'success' else message,
    )
    print('Published', data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=state != 'success'))
