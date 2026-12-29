"""Format funded GLODEP rounds and publish the source pair atomically."""

from datetime import datetime, timezone

from common import data_source
from .get_data import SOURCE, URL

NAME = 'GLODEP consortium'


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def format_records(calls, previous, checked_at):
    """Keep intake identities and distinguish edits from observations."""
    stamp = checked_at.astimezone(timezone.utc).isoformat()
    stamp = stamp.replace('+00:00', 'Z')
    today = checked_at.astimezone(data_source.LATEST_DAY).date()
    prior = {row['id']: row for row in previous}
    records = []
    for call in calls:
        start, end = call.intake_start, call.intake_end
        key = f'{SOURCE}-{start}-{end}'
        if call.closed or today > call.deadline:
            if key not in prior:
                continue
            status = 'expired'
        else:
            status = 'open' if today >= call.opens else 'unknown'
        row = {
            'id': key,
            'title': f'{NAME} scholarship applications {start}–{end}',
            'source': SOURCE,
            'source_url': URL,
            'url': URL,
            'published_at': None,
            'summary': (
                'Applicants worldwide may compete for a consortium '
                'scholarship in the first admissions round. EMJM funding is '
                'described as potential. Selection is competitive and '
                'shortlisted admitted applicants interview online. The '
                'programme requires C1 English and at least 60 ECTS or '
                'equivalent in economics during bachelor’s study. Apply '
                'using the official admissions page.'
            ),
            'summary_language': 'en',
            'tags': ['erasmus-mundus', 'masters', 'development-policy'],
            'deadline': call.deadline.isoformat(),
            'language': 'en',
            'kind': 'opportunity',
            'category': 'scholarships',
            'categories': ['scholarships'],
            'host_countries': [],
            'eligible_countries': [],
            'status': status,
        }
        old = prior.get(key, {})
        unchanged = all(k in old and old[k] == v for k, v in row.items())
        row.update(
            created_at=old.get('created_at', stamp),
            updated_at=old.get('updated_at', stamp) if unchanged else stamp,
            first_seen_at=old.get('first_seen_at', stamp),
            last_seen_at=stamp,
            last_checked_at=stamp,
        )
        records.append(row)
    return records


def publish(baseline, previous, result):
    """On failure, retain the previous data and last successful refresh."""
    success = result['state'] == 'success'
    if not success and not previous.get('last_success_at'):
        return
    checked = timestamp()
    metadata = dict(
        display_name=NAME, source=SOURCE, source_url=URL, website_url=URL,
        language='en', publisher_type='consortium', attribution=NAME,
        status='success' if success else 'fail', state=result['state'],
        last_attempt_at=result['attempt'], last_checked_at=checked,
        last_success_at=checked if success else previous.get('last_success_at'),
        record_count=(len(result['records']) if success
                      else previous['record_count']),
        message=result['message'], failure_stage=result.get('stage'),
        error=None if success else result['message'], timing=result['timing'],
    )
    files = {'metadata.json': metadata}
    if success:
        files['data.json'] = result['records']
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=data_source.LATEST_DAY
    )
    confirmed = files['metadata.json']
    print(f"Published {result['state']} metadata at {revision}, "
          f"{confirmed['record_count']} records. {confirmed['message']}")
