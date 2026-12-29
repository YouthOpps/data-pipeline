"""Format Coimbra undergraduate rounds and publish the source pair."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

from common import data_source
from .get_data import ENTRY, SOURCE

LISBON = ZoneInfo('Europe/Lisbon')
LABELS = {
    'round-1': 'first round',
    'round-2': 'second round',
    'round-3': 'third round',
    'extraordinary': 'extraordinary round',
}
TIMESTAMPS = ('created_at', 'updated_at', 'first_seen_at', 'last_seen_at',
              'last_checked_at')


def day_label(day):
    return day.strftime('%d %B %Y').lstrip('0')


def verified_deadline(value):
    """Accept an ISO calendar date or an instant with an explicit offset."""
    if not isinstance(value, str):
        return False
    try:
        closing = datetime.fromisoformat(value)
    except ValueError:
        return False
    return closing.tzinfo is not None or value == closing.date().isoformat()


def format_records(windows, previous, checked_at):
    """Keep the original round identities and Lisbon deadline semantics."""
    local = checked_at.astimezone(LISBON)
    stamp = checked_at.astimezone(timezone.utc).isoformat().replace(
        '+00:00', 'Z')
    prior = {row['id']: row for row in previous}
    records = []
    for (year, phase), (closed, window) in windows.items():
        record_id = f'{SOURCE}-{year}-{phase}'
        old = prior.get(record_id, {})
        if window is None:
            if closed and verified_deadline(old.get('deadline')):
                record = dict(old, status='expired', last_seen_at=stamp,
                              last_checked_at=stamp)
                if old.get('status') != 'expired':
                    record['updated_at'] = stamp
                records.append(record)
            continue
        opening, deadline, cutoff = window
        if cutoff:
            cutoff = cutoff.replace(tzinfo=LISBON)
        elapsed = local >= cutoff if cutoff else local.date() > deadline
        if (closed or elapsed) and not old:
            continue
        name = phase.removeprefix('round-')
        label = LABELS.get(phase, f'round {name.replace("-", " ")}')
        status = 'unknown'
        if closed or elapsed:
            status = 'expired'
        elif opening <= local.date() and name.isdecimal():
            status = 'open'
        closing = day_label(deadline)
        if cutoff:
            closing += cutoff.strftime(' at %H:%M Lisbon time')
        record = {
            'id': record_id,
            'title': (
                f'University of Coimbra undergraduate admissions '
                f'{year}/{(year + 1) % 100:02d}, {label}'
            ),
            'url': ENTRY,
            'source': SOURCE,
            'source_url': ENTRY,
            'published_at': None,
            'summary': (
                "The University of Coimbra's Brazil-facing admissions "
                f'calendar lists {day_label(opening)} to {closing} as the '
                'application window. Check the official page for degree '
                'availability, requirements and application instructions.'
            ),
            'tags': ['undergraduate', 'admissions', 'international-students'],
            'location': None,
            'deadline': cutoff.isoformat() if cutoff else deadline.isoformat(),
            'language': 'en',
            'category': 'other',
            'categories': ['other'],
            'kind': 'opportunity',
            'host_countries': ['PT'],
            'eligible_countries': [],
            'publisher_country': 'PT',
            'status': status,
            'classification': {
                'method': 'publisher-admissions-calendar',
                'status': 'unknown',
                'evidence': [
                    "University of Coimbra's Brazil-facing undergraduate "
                    'application calendar'
                ],
            },
        }
        unchanged = record == {key: value for key, value in old.items()
                               if key not in TIMESTAMPS}
        record.update(dict.fromkeys(TIMESTAMPS, stamp))
        if old:
            record['created_at'] = old['created_at']
            record['first_seen_at'] = old['first_seen_at']
            if unchanged:
                record['updated_at'] = old['updated_at']
        records.append(record)
    return records


def publish(result):
    """Publish a complete pair or update only a previous success's metadata."""
    baseline = result['baseline']
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    state = result['state']
    success = state == 'success'
    if not success and not previous.get('last_success_at'):
        raise SystemExit('No prior success to update')
    attempt = result['attempt']
    metadata = {
        'display_name': 'University of Coimbra',
        'source': SOURCE,
        'source_url': ENTRY,
        'website_url': ENTRY,
        'language': 'en',
        'publisher_country': 'PT',
        'publisher_type': 'university',
        'attribution': 'University of Coimbra',
        'state': state,
        'status': 'success' if success else 'fail',
        'last_attempt_at': attempt,
        'last_success_at': attempt if success else previous['last_success_at'],
        'last_checked_at': datetime.now(timezone.utc).isoformat(),
        'timing': result['timing'],
        'failure_stage': None if success else result['stage'],
        'error': result.get('reason'),
    }
    files = {'metadata.json': metadata}
    if success:
        files['data.json'] = result['records']
        metadata['message'] = 'Refreshed undergraduate admissions calendar'
        revision = data_source.commit(SOURCE, baseline, files, date_zone=LISBON)
    else:
        metadata['record_count'] = previous['record_count']
        metadata['message'] = (
            f"{state} during {result['stage']}: {result['reason']}"
        )
        revision = data_source.commit(SOURCE, baseline, files)
    count = files['metadata.json']['record_count']
    print(f'{state}: {count} records at {revision}')
    if not success:
        raise SystemExit(metadata['message'])


if __name__ == '__main__':
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Publication requires the source Action')
    path = Path(os.environ['RUNNER_TEMP']) / 'result.json'
    publish(json.loads(path.read_text(encoding='utf-8')))
