"""Format ENS rounds and publish only a complete source refresh."""

from datetime import timezone
from zoneinfo import ZoneInfo

from common import data_source
from get_data import SOURCE, URL

LABELS = {'arts-humanities': 'Arts and Humanities', 'sciences': 'Sciences'}
TIMESTAMPS = ('created_at', 'updated_at', 'first_seen_at', 'last_seen_at',
              'last_checked_at')


def utc_iso(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def format_records(windows, previous, checked_at):
    """Keep each track's identity and original timestamps across edits."""
    old = {item['id']: item for item in previous}
    stamp = utc_iso(checked_at)
    records = []
    for (track, year), (opening, closing, closed) in sorted(windows.items()):
        identifier = f'{SOURCE}-{track}-{year}'
        print(identifier, opening.isoformat(), closing.isoformat())
        expired = checked_at >= closing
        if (closed or expired) and identifier not in old:
            continue
        status = 'unknown'
        if closed or expired:
            status = 'expired'
        elif checked_at >= opening:
            status = 'open'
        label = LABELS[track]
        record = {
            'id': identifier,
            'title': f'ENS Paris International Selection {year} — {label}',
            'url': URL,
            'source_url': URL,
            'source': SOURCE,
            'published_at': None,
            'summary': (
                f'International admissions for the {label} track at ENS Paris. '
                'See the official selection page for applicant requirements '
                'and the next steps.'
            ),
            'tags': ['university-admissions', 'international-selection'],
            'location': 'Paris, France',
            'deadline': utc_iso(closing),
            'language': 'fr',
            'summary_language': 'en',
            'category': 'other',
            'categories': ['other'],
            'kind': 'opportunity',
            'host_countries': ['FR'],
            'eligible_countries': [],
            'publisher_country': 'FR',
            'status': status,
            'classification': {
                'method': 'publisher-french-admission-calendar',
                'status': 'unknown',
                'evidence': ['Agreed official French application calendars'],
            },
            **dict.fromkeys(TIMESTAMPS, stamp),
        }
        if identifier in old:
            prior = old[identifier]
            for field in ('created_at', 'first_seen_at'):
                record[field] = prior[field]
            if all(prior.get(key) == value for key, value in record.items()
                   if key not in TIMESTAMPS):
                record['updated_at'] = prior['updated_at']
        records.append(record)
    print(f'Read {len(windows)} calendars, excluded {len(windows) - len(records)}')
    return records


def publish(result):
    """Keep the previous data and success time on any incomplete scan."""
    baseline = result['baseline']
    previous = result['previous']
    success = result['state'] == 'success'
    if not success and not baseline['files']:
        return
    metadata = {
        'display_name': 'ENS Paris',
        'source': SOURCE,
        'source_url': URL,
        'website_url': URL,
        'language': 'fr',
        'publisher_country': 'FR',
        'publisher_type': 'university',
        'attribution': 'ENS Paris',
        'status': 'success' if success else 'fail',
        'state': result['state'],
        'last_attempt_at': result['attempt'],
        'last_success_at': (result['attempt'] if success
                            else previous.get('last_success_at')),
        'last_checked_at': (result['checked'] if success
                            else previous.get('last_checked_at')),
        'record_count': (len(result['records']) if success
                         else result['count']),
        'message': ('Verified French ENS selection calendars' if success
                    else 'Collection failed; retained the previous dataset'),
        'failure_stage': None if success else 'collection',
        'error': result.get('error'),
        'timing': result['timing'],
    }
    files = {'metadata.json': metadata}
    if success:
        files['data.json'] = result['records']
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=ZoneInfo('Europe/Paris'))
    count = files['metadata.json']['record_count']
    print(f'Published {SOURCE} {revision} with {count} records')
