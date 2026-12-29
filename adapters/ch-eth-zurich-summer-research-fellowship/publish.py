"""Format ETH's cohort and publish the source pair atomically."""

from datetime import datetime, timezone

from common import data_source
from get_data import ENTRY, MONTHS, SourceFormatError, ZURICH

SOURCE = 'ch-eth-zurich-summer-research-fellowship'
TITLE = 'ETH Zürich Student Summer Research Fellowship'
WEBSITE = 'https://inf.ethz.ch/studies/summer-research-fellowship.html'
DISPLAY_NAME = 'ETH Zürich'


def stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def day_label(day):
    return f'{day.day} {MONTHS[day.month - 1]} {day.year}'


def format_records(facts, old, previous, checked):
    """Retire only confirmed closures and keep the original cohort dates."""
    year = facts.start.year
    identity = f'{SOURCE}-{year}'
    # Retained cohorts follow current records, so use the latest programme year.
    prior = max(old, key=lambda row: row['id'],
                default=previous.get('closed_cohort', {}))
    if prior and prior['id'] != identity:
        if datetime.fromisoformat(prior['deadline']) > checked:
            raise SourceFormatError('Previous cohort may still be open')
    if facts.deadline is None:
        if (prior.get('id') != identity
                or datetime.fromisoformat(prior['deadline']) > checked):
            raise SourceFormatError('No verified cutoff for closed cohort')
        return [], {'id': identity, 'deadline': prior['deadline']}
    deadline = stamp(facts.deadline)
    if facts.undated_closure and checked < facts.deadline:
        # A lingering closure needs a verified earlier cohort, including
        # on refreshes after the new record has become the current one.
        earlier = prior if prior.get('id') != identity else (
            previous.get('closed_cohort'))
        if not earlier or earlier['id'] >= identity:
            raise SourceFormatError('Undated closure conflicts with period')
        cutoff = datetime.fromisoformat(earlier['deadline'])
        if (cutoff > checked
                or cutoff.astimezone(ZURICH).date() >= facts.opening):
            raise SourceFormatError('Undated closure conflicts with period')
    closed = None
    if facts.closed or checked >= facts.deadline:
        if (facts.closed and prior.get('id') == identity
                and (prior['deadline'] != deadline
                     or checked < facts.deadline)):
            raise SourceFormatError('Closure conflicts with previous cutoff')
        closed = {'id': identity, 'deadline': deadline}
        if not old or prior['id'] != identity:
            return [], closed
        if facts.closed:
            # A closure notice may omit the funding and eligibility details.
            return [dict(prior, status='expired')], closed

    status = 'unknown'
    if closed:
        status = 'expired'
    elif checked.astimezone(ZURICH).date() >= facts.opening:
        status = 'open'
    cutoff = f'{day_label(facts.deadline)} at {facts.deadline:%H:%M %Z}'
    record = {
        'id': identity, 'title': f'{TITLE} {year}', 'url': ENTRY,
        'source': SOURCE, 'source_url': ENTRY, 'published_at': None,
        'summary': (
            f'Summer research from {day_label(facts.start)} to '
            f'{day_label(facts.end)} for bachelor’s and master’s students '
            'in computer science and related fields. Applicants need two '
            'years of study by the start, working English and an expected '
            'graduation year after the fellowship year. ETH offers CHF '
            f'{facts.stipend_chf:,} toward housing and living costs and '
            f'covers travel and visa expenses. Applications close {cutoff}.'
        ),
        'tags': ['summer-research', 'computer-science', 'fellowship'],
        'location': 'Zürich, Switzerland', 'deadline': deadline,
        'language': 'en', 'category': 'fellowships',
        'categories': ['fellowships'], 'kind': 'opportunity',
        'host_countries': ['CH'], 'eligible_countries': [],
        'publisher_country': 'CH', 'status': status,
        'classification': {
            'method': 'publisher-fellowship-page', 'status': 'unknown',
            'evidence': ['Official application and funding information'],
        },
    }
    now = stamp(checked)
    record.update(created_at=now, first_seen_at=now, updated_at=now,
                  last_seen_at=now, last_checked_at=now)
    if old and prior['id'] == identity:
        record.update(created_at=prior['created_at'],
                      first_seen_at=prior['first_seen_at'])
        if all(prior.get(key) == value for key, value in record.items()
               if key not in ('updated_at', 'last_seen_at', 'last_checked_at')):
            record['updated_at'] = prior['updated_at']
    return [record], closed


def metadata(previous, records, closed, attempt, checked, timing, state,
             message):
    success = state == 'success'
    result = {
        'display_name': DISPLAY_NAME, 'source': SOURCE, 'source_url': ENTRY,
        'website_url': WEBSITE, 'language': 'en', 'publisher_country': 'CH',
        'publisher_type': 'university', 'attribution': DISPLAY_NAME,
        'status': 'success' if success else 'fail', 'state': state,
        'last_attempt_at': stamp(attempt),
        'last_success_at': stamp(checked) if success else previous.get(
            'last_success_at'),
        'last_checked_at': stamp(checked) if success else previous.get(
            'last_checked_at'),
        'record_count': len(records), 'message': message, 'timing': timing,
        'failure_stage': None if success else 'collection',
        'error': None if success else message,
    }
    if closed:
        result['closed_cohort'] = closed
    elif previous.get('closed_cohort'):
        result['closed_cohort'] = previous['closed_cohort']
    return result


def publish(result):
    baseline = result['baseline'] or data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    old = data_source.read(SOURCE, baseline, 'data.json', [])
    state = result['state']
    if state != 'success' and not previous.get('last_success_at'):
        raise RuntimeError('No previous successful pair')
    records = result['records'] if state == 'success' else old
    closed = (result['closed'] if state == 'success'
              else previous.get('closed_cohort'))
    info = metadata(previous, records, closed,
                    datetime.fromisoformat(result['attempt']),
                    datetime.fromisoformat(result['checked']),
                    result['timing'], state, result['message'])
    if state == 'success' and records and old and not closed:
        prior = max(old, key=lambda row: row['id'])
        if records[0]['id'] != prior['id']:
            info['closed_cohort'] = {
                'id': prior['id'], 'deadline': prior['deadline'],
            }
    files = {'metadata.json': info}
    if state == 'success':
        files['data.json'] = records
        revision = data_source.commit(SOURCE, baseline, files, date_zone=ZURICH)
    else:
        revision = data_source.commit(SOURCE, baseline, files)
    print('Published revision', revision, 'records',
          files['metadata.json']['record_count'])
