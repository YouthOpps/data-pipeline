"""Format the Academy inventory and publish the atomic source pair."""

from datetime import timezone
import re

from common import data_source
from get_data import ENTRY, WEBSITE

SOURCE_ID = 'it-unina-apple-academy-foundation'
SOURCE_URL = ENTRY
DISPLAY_NAME = 'Università degli Studi di Napoli Federico II'
ATTRIBUTION = 'Source: Università degli Studi di Napoli Federico II, Apple Developer Academy'


def record_for(call, record_id, stamp, old):
    year, cohort = call['year'], call['cohort']
    places = call['shared_places']
    allocation = 'The university gives '
    scope = 'shared places in this two-cohort call' if call['group_size'] == 2 else 'places'
    if not places and old:
        previous = re.search(rf'The university lists (\d+) {scope} and gives ', old['summary'])
        if previous:
            places = int(previous[1])
    if places:
        allocation = f'The university lists {places} {scope} and gives '
    summary = (f'Apply to the Federico II Foundation Program for the {year}/{year + 1} academic year. ' +
               allocation +
               f'cohort {cohort} a {call["deadline"].isoformat()} cutoff at {call["clock"]} '
               'with the time zone unspecified. Check the official call for eligibility and application instructions.')
    return {
        'id': record_id, 'source': SOURCE_ID, 'source_url': ENTRY, 'url': ENTRY,
        'title': f'Federico II Foundation Program · {year}/{year + 1} cohort {cohort}',
        'summary': summary, 'category': 'training', 'categories': ['training'], 'kind': 'opportunity',
        'tags': ['foundation-program', 'training', 'apple-developer-academy'],
        'host_countries': [], 'eligible_countries': [], 'publisher_country': 'IT',
        'language': 'it', 'summary_language': 'en', 'attribution': ATTRIBUTION,
        'deadline': call['deadline'].isoformat(), 'published_at': call['published'].isoformat() if call['published'] else None,
        'status': 'unknown',
        'created_at': stamp, 'first_seen_at': stamp, 'updated_at': stamp, 'last_seen_at': stamp,
        'last_checked_at': stamp, 'classification': {'method': 'editorial-review', 'status': 'unknown', 'evidence': [ENTRY]},
    }


def format_records(calls, previous, checked):
    stamp = checked.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    today = checked.astimezone(data_source.LATEST_DAY).date()
    prior = {row['id']: row for row in previous}
    records = []
    for call in calls:
        record_id = f"{SOURCE_ID}-{call['year']}-{call['cohort']}"
        old = prior.get(record_id)
        deadline = call['deadline']
        expired = call['closed'] or (deadline is not None and deadline < today)
        if expired and not old:
            print(f"Excluded {call['year']} {call['cohort']} due {call['deadline']}")
            continue
        if deadline is None and not old.get('deadline'):
            continue
        if deadline is None:
            row = dict(old, last_seen_at=stamp, last_checked_at=stamp, updated_at=stamp)
        else:
            row = record_for(call, record_id, stamp, old)
            if old and not row['published_at']:
                row['published_at'] = old.get('published_at')
        if expired:
            row['status'] = 'expired'
        if old:
            for field in ('created_at', 'first_seen_at'):
                row[field] = old[field]
            if all(old.get(key) == value for key, value in row.items()
                   if key not in ('last_checked_at', 'last_seen_at', 'updated_at')):
                row['updated_at'] = old['updated_at']
        records.append(row)
    return sorted(records, key=lambda row: row['id'])


def publish(baseline, previous, records, stamp, timing, state, message, stage=None):
    if records is None and not baseline['files']:
        return message
    metadata = dict(previous)
    metadata.update(timing)
    metadata.update(status='success' if state == 'success' else 'fail', state=state,
                    last_attempt_at=stamp, message=message)
    files = {'metadata.json': metadata}
    if records is None:
        metadata.update(failure_stage=stage, error=message)
    else:
        metadata.update(source=SOURCE_ID, source_url=ENTRY, website_url=WEBSITE,
                        display_name=DISPLAY_NAME, attribution=ATTRIBUTION, language='it',
                        publisher_type='university', publisher_country='IT',
                        record_count=len(records), last_checked_at=stamp, last_success_at=stamp)
        metadata.pop('error', None)
        metadata.pop('failure_stage', None)
        files['data.json'] = records
    revision = data_source.commit(SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY)
    print('Published revision', revision)
    return files['metadata.json']['message']
