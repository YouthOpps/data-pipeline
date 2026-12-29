"""Map Dell requisitions and update the source pair in production."""

from collections import Counter
from datetime import datetime, timezone
import re

from adapters.dell.get_data import CLOSURE, SITE, classify
from common import data_source, timing

SOURCE = 'dell'
ATTRIBUTION = 'Dell Technologies official early-career job listings'
TIMESTAMPS = {'created_at', 'updated_at', 'first_seen_at', 'last_seen_at',
              'last_checked_at'}
NOTICE = rf'(?:\({CLOSURE.pattern}\)|\[{CLOSURE.pattern}\]|{CLOSURE.pattern})'
TITLE_CLOSURE = re.compile(
    rf'^\s*{NOTICE}(?:\s*[-–—:]\s*)?|(?:\s*[-–—:]\s*)?{NOTICE}\s*$', re.I)


def normalized_title(title):
    return ' '.join(title.split()).casefold()


def posting_date(value, closing=False):
    if value is None:
        return None
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        if closing:
            raise ValueError('Unverified Dell closing timezone')
        return datetime.strptime(value, '%Y-%m-%d').date().isoformat()
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError('Missing Dell timestamp offset')
    return stamp.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def format_records(jobs, previous, now):
    """Classify every requisition and carry forward stable record history."""
    prior = {record['id']: record for record in previous}
    checked = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    counts = Counter()
    records = []
    for key, job in sorted(jobs.items()):
        country = job['PrimaryLocationCountry']
        if not re.fullmatch(r'[A-Z]{2}', country) or not job['Title'].strip():
            raise ValueError(f'Missing Dell location or title for {key}')
        if country != 'US':
            counts['outside US'] += 1
            continue
        identifier = 'dell-' + key
        old = prior.get(identifier, {})
        category, closed = classify(job)
        if closed:
            title = TITLE_CLOSURE.sub('', job['Title'])
            if (category != old.get('category')
                    or normalized_title(title) != normalized_title(old['title'])):
                counts['closed'] += 1
                continue
            deadline = (posting_date(job.get('PostingEndDate'), closing=True)
                        or old.get('deadline'))
            if not deadline:
                counts['closed'] += 1
                continue
        else:
            deadline = (posting_date(job['PostingEndDate'], closing=True)
                        if old or category else None)
        if deadline and (closed or datetime.fromisoformat(deadline) <= now):
            counts['expired'] += 1
            if old and (closed or deadline != old.get('deadline')):
                changed = (old.get('status') != 'expired'
                           or deadline != old.get('deadline'))
                records.append(dict(
                    old, status='expired', deadline=deadline,
                    updated_at=checked if changed else old['updated_at'],
                    last_checked_at=checked))
            continue
        if not category:
            counts['other title or pool'] += 1
            continue
        if not job['PrimaryLocation'].strip():
            raise ValueError(f'Missing Dell location for {key}')
        url = SITE + '/job/' + key
        record = {
            'id': identifier,
            'source': SOURCE,
            'source_url': SITE,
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
            'published_at': posting_date(job['PostedDate']),
            'host_countries': ['US'],
            'eligible_countries': [],
            'location': job['PrimaryLocation'],
            'employer': 'Dell',
            'publisher_country': 'US',
            'attribution': ATTRIBUTION,
            'source_documents': [SITE, url],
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
        records.append(record)
    print(f'Read {len(jobs)}, excluded {dict(counts)}, retained {len(records)}')
    return records


def publish(client, baseline, metadata, records, state, message):
    """Preserve the previous pair on any incomplete collection."""
    now = datetime.now(timezone.utc)
    stamp = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    files = {}
    if state == 'success':
        files['data.json'] = records
        metadata.update(last_success_at=stamp, last_checked_at=stamp,
                        record_count=len(records))
        message = f'Complete US early-career inventory retains {len(records)}'
    elif not baseline['files']:
        return
    metadata.update(
        source=SOURCE, display_name='Dell US early-career vacancies',
        source_url=SITE, website_url=SITE, publisher_country='US',
        attribution=ATTRIBUTION, last_attempt_at=stamp, state=state,
        status='success' if state == 'success' else 'fail',
        message=message, error=None if state == 'success' else message,
        timing=timing.snapshot(client.limiter),
    )
    files['metadata.json'] = metadata
    print('Published', data_source.commit(
        SOURCE, baseline, files, date_zone=timezone.utc))
