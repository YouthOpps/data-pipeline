"""Format the Academy inventory and publish the atomic source pair."""

from datetime import timedelta, timezone

from common import data_source
from get_data import ENTRY, WEBSITE

SOURCE_ID = 'it-unina-apple-academy-foundation'
SOURCE_URL = ENTRY
DISPLAY_NAME = 'Università degli Studi di Napoli Federico II'
ATTRIBUTION = 'Source: Università degli Studi di Napoli Federico II, Apple Developer Academy'

def record_for(call, checked):
    stamp = checked.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    year, cohort = call['year'], call['cohort']
    places = call['shared_places']
    allocation = 'The university gives '
    if places:
        scope = 'shared places in this two-cohort call' if call['group_size'] == 2 else 'places'
        allocation = f'The university lists {places} {scope} and gives '
    summary = (f'Apply to the Federico II Foundation Program for the {year}/{year + 1} academic year. ' +
               allocation +
               f'cohort {cohort} a {call["deadline"].isoformat()} cutoff at {call["clock"]} '
               'with the time zone unspecified. Check the official call for eligibility and application instructions.')
    return {
        'id': f'{SOURCE_ID}-{year}-{cohort}', 'source': SOURCE_ID, 'source_url': ENTRY, 'url': ENTRY,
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
    today = checked.astimezone(timezone(timedelta(hours=-12))).date()
    prior = {row['id']: row for row in previous}
    records = []
    for call in calls:
        if call['closed'] or call['deadline'] < today:
            print(f"Excluded {call['year']} {call['cohort']} due {call['deadline']}")
            continue
        row = record_for(call, checked)
        old = prior.get(row['id'])
        if old:
            for field in ('created_at', 'first_seen_at'):
                row[field] = old[field]
            if all(old.get(key) == value for key, value in row.items()
                   if key not in ('last_checked_at', 'last_seen_at', 'updated_at')):
                row['updated_at'] = old['updated_at']
        records.append(row)
    return sorted(records, key=lambda row: row['id'])


def publish(baseline, previous, records, stamp, retry_at, strikes, state, message, stage=None):
    if records is None and not baseline['files']:
        return
    metadata = dict(previous)
    metadata.update(status='success' if state == 'success' else 'fail', state=state,
                    last_attempt_at=stamp, message=message, retry_at=retry_at,
                    strikes=strikes)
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
    print('Published revision', data_source.commit(SOURCE_ID, baseline, files))
