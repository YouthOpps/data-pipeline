"""Format verified GM vacancies and publish only a complete source pair."""

from datetime import datetime, timedelta, timezone
import json
import re

from common import data_source, timing

from . import get_data as gm


def timestamp(value):
    if len(value) == 10:
        return value
    return datetime.fromisoformat(value).astimezone(
        timezone.utc).isoformat().replace('+00:00', 'Z')


def expired(deadline, now):
    if not deadline:
        return False
    closing = datetime.fromisoformat(deadline)
    if closing.tzinfo is None:
        # Match the site's conservative end of day for an unknown zone.
        closing = closing.replace(tzinfo=timezone.utc) + timedelta(hours=36)
    return closing <= now


def format_records(result, previous, now):
    cards, details = result
    old = {item['id']: item for item in previous}
    checked = timestamp(now.isoformat())
    records = []
    for identifier, card in cards.items():
        page, job, title, team, posted = details[identifier]
        if title != card['title'] or team != card['team']:
            raise gm.DetailError(f'{identifier}: featured detail changed')
        if team != gm.YOUTH_TEAM:
            print(identifier, 'outside youth team')
            continue
        locations = gm.us_locations(job)
        if not locations:
            print(identifier, 'outside US')
            continue
        deadline = job.get('validThrough')
        if deadline:
            deadline = timestamp(gm.gm_timestamp(deadline))
        if expired(deadline, now):
            print(identifier, 'expired')
            continue
        if any(re.search(
                r'\b(?:this (?:job|position|vacancy|posting) (?:is|has been) '
                r'(?:closed|filled|no longer available)|'
                r'no longer accepting applications)\b', gm.normalized(parts),
                re.I) for parts in page.statements):
            print(identifier, 'closed')
            continue
        if len(page.apply) != 1 or not re.search(
                r'\bapply\b', gm.normalized(page.apply[0][1]), re.I):
            raise gm.DetailError(f'{identifier}: unverified application')
        gm.validate_application_link(page.apply[0][0] or '', identifier)
        employer = ' '.join(job['hiringOrganization']['name'].split())
        if not employer:
            raise gm.DetailError(f'{identifier}: missing employer')
        category = 'other'
        if re.search(r'\b(intern|internship|co-op|co op)\b', title, re.I):
            category = 'internships'
        elif re.search(
                r'\b(track|rotational|graduate programme?)\b', title, re.I):
            category = 'training'
        key = 'general-motors-' + identifier.lower()
        record = {
            'id': key,
            'source': 'general-motors',
            'source_url': gm.FEATURED_URL,
            'title': title,
            'url': card['url'],
            'category': category,
            'summary': (
                'A US opportunity featured by General Motors for students and '
                'recent graduates. Review the official vacancy for enrollment, '
                'work authorization and application requirements.'),
            'status': 'open',
            'deadline': deadline,
            'published_at': timestamp(posted),
            'host_countries': ['US'],
            'eligible_countries': [],
            'location': '; '.join(locations),
            'employer': employer,
            'publisher_country': 'US',
            'attribution': gm.FEATURED_ATTRIBUTION,
            'source_documents': [gm.FEATURED_URL, card['url']],
        }
        prior = old.get(key, {})
        changed = any(prior.get(k) != v for k, v in record.items())
        record.update(
            created_at=prior.get('created_at', checked),
            first_seen_at=prior.get('first_seen_at', checked),
            updated_at=checked if changed else prior.get('updated_at', checked),
            last_seen_at=checked, last_checked_at=checked)
        records.append(record)
    print(f'{len(cards)} featured, {len(records)} US open, '
          f'{len(cards) - len(records)} excluded')
    return sorted(records, key=lambda row: row['id'])


def metadata(state, attempted, previous, count, timing, message):
    success = state == 'success'
    return {
        'source': 'general-motors',
        'display_name': 'General Motors US early-career vacancies',
        'source_url': gm.FEATURED_URL,
        'website_url': gm.FEATURED_URL,
        'publisher_country': 'US',
        'attribution': gm.FEATURED_ATTRIBUTION,
        'status': 'success' if success else 'fail',
        'state': state,
        'last_attempt_at': attempted,
        'last_success_at': (
            attempted if success else previous['last_success_at']),
        'last_checked_at': attempted,
        'record_count': count,
        'message': message,
        'error': None if success else message,
        'timing': timing,
    }


def publish(directory, snapshot):
    outcome = json.loads((directory / 'outcome.json').read_text('utf-8'))
    saved = json.loads((directory / 'timing.json').read_text('utf-8'))
    baseline, previous = snapshot()
    if outcome.get('baseline', baseline)['files'] != baseline['files']:
        raise RuntimeError('Source changed during collection')
    limiter = gm.GMClient().limiter
    timing.apply(limiter, saved, previous.get('timing', {}))
    state = outcome['state']
    files = {}
    if state == 'success':
        files['data.json'] = outcome['records']
        count = len(outcome['records'])
    elif previous.get('last_success_at'):
        count = len(data_source.read(
            'general-motors', baseline, 'data.json', []))
    else:
        return 1
    files['metadata.json'] = metadata(
        state, outcome['attempted'], previous, count,
        timing.snapshot(limiter), outcome['message'])
    print(state, count, data_source.commit('general-motors', baseline, files))
    return state != 'success'
