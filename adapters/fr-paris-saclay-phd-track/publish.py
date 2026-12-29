"""Format the annual call and publish only a complete source refresh."""

from datetime import date, datetime, time, timedelta, timezone
import json
import os
from pathlib import Path

from common import data_source
from get_data import ENTRY, SITE

SOURCE = 'fr-paris-saclay-phd-track'
ATTRIBUTION = 'Source: Université Paris-Saclay, PhD Track'
DISPLAY_NAME = 'Université Paris-Saclay'


def closed_record(call, old, stamp):
    """Keep the published facts when the announcement becomes a closure."""
    if not old:
        return []
    deadline = call['deadline']
    if deadline is None:
        value = old.get('deadline')
        if not isinstance(value, str):
            return []
        try:
            deadline = date.fromisoformat(value)
        except ValueError:
            return []
        if deadline.isoformat() != value or deadline.year != call['cohort']:
            return []
    record = dict(old, status='expired', deadline=deadline.isoformat(),
                  last_seen_at=stamp, last_checked_at=stamp)
    if old.get('deadline') != record['deadline']:
        # A revised date does not verify the previously advertised hour.
        summary = old.get('summary', '')
        if summary.startswith('Applications: ') and ' to ' in summary:
            opening = summary.partition(' to ')[0]
            details = summary.partition('. ')[2]
            record['summary'] = f'{opening} to {deadline}. {details}'.strip()
    if old.get('deadline') != record['deadline'] or old['status'] != 'expired':
        record['updated_at'] = stamp
    return [record]


def format_records(call, previous, checked):
    """Use the latest possible cutoff without assigning a publisher zone."""
    if not call:
        return []
    key = f'{SOURCE}-{call["cohort"]}'
    old = next((row for row in previous if row['id'] == key), {})
    stamp = checked.isoformat(timespec='milliseconds')
    if call.get('closed'):
        return closed_record(call, old, stamp)
    bound = data_source.LATEST_DAY
    cutoff = datetime.combine(call['deadline'],
                              time.fromisoformat(call['documented_hour']),
                              tzinfo=bound)
    elapsed = checked >= cutoff
    if elapsed and not old:
        return []
    earliest = checked.astimezone(bound).date()
    latest = checked.astimezone(timezone(timedelta(hours=14))).date()
    status = 'unknown'
    if elapsed:
        status = 'expired'
    elif (call['submission_enabled']
            and call['opens'] <= earliest and latest < call['deadline']):
        status = 'open'
    record = {
        'id': key,
        'title': f'{DISPLAY_NAME} PhD Track · {call["cohort"]} call',
        'url': ENTRY,
        'source': SOURCE,
        'source_url': ENTRY,
        'published_at': None,
        'summary': (
            f'Applications: {call["opens"]} to {call["deadline"]}, '
            f'{call["documented_hour"]} closing time (time zone unspecified). '
            f'{call["places"]} places for current Paris-Saclay M1 students '
            'or second-year engineering students who will pursue a '
            'Paris-Saclay M2 in year three. Contact the relevant Graduate '
            'School before applying. The track offers mentoring and master’s '
            'funding. The doctoral contract requires doctoral-school approval.'
        ),
        'tags': ['doctoral-pathway', 'university-admissions', 'research',
                 'master-students'],
        'category': 'scholarships',
        'categories': ['scholarships'],
        'kind': 'opportunity',
        'location': 'Paris-Saclay, France',
        'language': 'fr',
        'summary_language': 'en',
        'host_countries': ['FR'],
        'eligible_countries': [],
        'publisher_country': 'FR',
        'attribution': ATTRIBUTION,
        'deadline': call['deadline'].isoformat(),
        'status': status,
        'classification': {'method': 'editorial-review', 'status': 'unknown',
                           'evidence': [ENTRY]},
    }
    changed = any(old.get(field) != value for field, value in record.items())
    record.update(
        created_at=old.get('created_at', stamp),
        first_seen_at=old.get('first_seen_at', stamp),
        updated_at=stamp if changed else old.get('updated_at', stamp),
        last_seen_at=stamp,
        last_checked_at=stamp,
    )
    return [record]


def metadata(prior, result, operating):
    """Carry the last successful pair through a blocked or failed check."""
    success = result['state'] == 'success'
    checked = result['checked']
    return {
        'source': SOURCE,
        'display_name': DISPLAY_NAME,
        'source_url': ENTRY,
        'website_url': SITE,
        'language': 'fr',
        'publisher_type': 'university',
        'publisher_country': 'FR',
        'attribution': ATTRIBUTION,
        'status': 'success' if success else 'fail',
        'state': result['state'],
        'record_count': len(result['records']),
        'last_attempt_at': result['attempt'],
        'last_success_at': checked if success else prior['last_success_at'],
        'last_checked_at': checked,
        'message': result['message'],
        'failure_stage': None if success else result['stage'],
        'error': None if success else result['message'],
        'timing': operating,
    }


def publish():
    """Publish the local handoff only after the timing backup is saved."""
    if (os.getenv('GITHUB_ACTIONS') != 'true'
            or os.getenv('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.getenv('GITHUB_REF') != 'refs/heads/main'
            or not os.getenv('DATA_SOURCE_TOKEN')):
        raise RuntimeError('Publication requires the source Action on main')
    folder = Path(os.environ['RUNNER_TEMP'])
    result = json.loads((folder / 'result.json').read_text(encoding='utf-8'))
    operating = json.loads(
        (folder / 'timing.json').read_text(encoding='utf-8'))
    baseline = result['baseline']
    success = result['state'] == 'success'
    if not success and not result['prior'].get('last_success_at'):
        raise RuntimeError('No successful pair to update')
    files = {'metadata.json': metadata(result['prior'], result, operating)}
    if success:
        files['data.json'] = result['records']
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY)
    print('Published revision', revision)
    if not success:
        raise SystemExit(1)
    print('Published records', files['metadata.json']['record_count'])


if __name__ == '__main__':
    publish()
