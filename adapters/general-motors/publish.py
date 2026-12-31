"""Format verified GM vacancies and publish the source result."""

import datetime
import json
import re

from common import data_source

from . import get_data as gm

# Verified pre-gap observations for #1257, independent of discovery.
PROVENANCE_REVISION = '4b67a27e5be16b0ebc5d238bf03aafad5c3cd05d'


def timestamp(value, *, preserve_offset=False):
    if len(value) == 10:
        return value
    parsed = datetime.datetime.fromisoformat(value)
    if not preserve_offset:
        parsed = parsed.astimezone(datetime.timezone.utc)
    return parsed.isoformat().replace('+00:00', 'Z')


def closing(value):
    instant = datetime.datetime.fromisoformat(value)
    if instant.tzinfo is None:
        instant = instant.replace(tzinfo=data_source.LATEST_DAY)
        instant += datetime.timedelta(days=1)
    return instant


def format_record(identifier, card, detail, old, now):
    checked = timestamp(now.isoformat())
    page, job, title, team, posted = detail
    if title != card['title'] or team != card['team']:
        raise gm.DetailError(f'{identifier}: featured detail changed')
    if team != gm.YOUTH_TEAM:
        print(identifier, 'outside youth team')
        return None
    locations = gm.us_locations(job)
    if not locations:
        print(identifier, 'outside US')
        return None
    deadline = job.get('validThrough')
    if deadline:
        deadline = timestamp(
            gm.gm_timestamp(deadline), preserve_offset=True)
    key = 'general-motors-' + identifier.lower()
    prior = old.get(key, {})
    closed = any(re.search(
        r'\b(?:this (?:job|position|vacancy|posting) (?:is|has been) '
        r'(?:closed|filled|no longer available)|'
        r'no longer accepting applications)\b', gm.normalized(parts),
        re.I) for parts in page.statements)
    elapsed = deadline and closing(deadline) <= now
    if prior and (closed or elapsed):
        if (prior['url'] != card['url'] or
                prior['published_at'] != timestamp(posted)):
            raise gm.DetailError(f'{identifier}: conflicting posting period')
    if closed:
        print(identifier, 'closed')
        return dict(prior, status='closed') if prior else None
    if prior and deadline:
        previous_deadline = prior.get('deadline')
        if (previous_deadline and
                closing(deadline) < closing(previous_deadline) and
                closing(previous_deadline) > now):
            raise gm.DetailError(f'{identifier}: earlier closing date')
    if elapsed:
        print(identifier, 'expired')
        if prior:
            return dict(prior, status='expired')
        return None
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
    changed = any(prior.get(k) != v for k, v in record.items())
    record.update(
        created_at=prior.get('created_at', checked),
        first_seen_at=prior.get('first_seen_at', checked),
        updated_at=checked if changed else prior.get('updated_at', checked),
        last_seen_at=checked, last_checked_at=checked)
    return record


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
            attempted if success else previous.get('last_success_at')),
        'last_checked_at': attempted,
        'record_count': count,
        'message': message,
        'error': None if success else message,
        'timing': timing,
    }


def publish(directory, snapshot):
    outcome = json.loads((directory / 'outcome.json').read_text('utf-8'))
    baseline, previous = snapshot()
    if outcome.get('baseline', baseline)['files'] != baseline['files']:
        raise RuntimeError('Source changed during collection')
    saved = previous.get('timing', {})
    path = directory / 'timing.json'
    if path.exists():
        saved = json.loads(path.read_text('utf-8'))
    state = outcome['state']
    records = outcome['records']
    files = {
        'data.json': records,
        'metadata.json': metadata(
            state, outcome['attempted'], previous, len(records),
            saved, outcome['message']),
    }
    revision = data_source.commit(
        'general-motors', baseline, files,
        date_zone=data_source.LATEST_DAY, partial=state != 'success',
        history_revision=PROVENANCE_REVISION if records else None)
    print(state, files['metadata.json']['record_count'], revision)
    return state != 'success'
