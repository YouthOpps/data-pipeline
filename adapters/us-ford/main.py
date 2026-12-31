"""Run Ford's ordinary collection and publication steps in GitHub Actions."""

import datetime
import json
import os
import pathlib
import sys

from common import data_source
from common import rate_limit
from common import robots
from common import timing
import get_data
import publish as ford

WORKFLOW = 442481560
BACKUP = 'us-ford-timing'


def collect(folder):
    """Prepare a verified subset even when collection cannot finish."""
    prior = None
    previous = {}
    baseline = None
    limit = None
    restored = False
    records = {}
    guarded = set()
    conflicts = set()
    step = 'Read previous snapshot'

    def verify(card, detail):
        key = card['id']
        old = previous.get(ford.SOURCE_ID + '-' + key, {})
        now = datetime.datetime.now(datetime.timezone.utc)
        record, reason = ford.format_record(card, detail, old, now)
        if record is None:
            print(f'Excluded {key}: {reason}')
            return
        if ford.protects_extension(old, record, now):
            guarded.add(key)
        records[key] = record

    try:
        baseline = data_source.snapshot(ford.SOURCE_ID)
        prior = data_source.read(ford.SOURCE_ID, baseline, 'metadata.json', {})
        with rate_limit.collection_window() as window:
            step = 'Restore Ford timing'
            client = get_data.FordClient()
            limit = client.limiter
            timing.apply(limit, prior.get('timing', {}))
            timing.apply(limit, timing.restore(WORKFLOW, BACKUP))
            restored = True
            step = 'Read previous vacancies'
            rows = data_source.read(ford.SOURCE_ID, baseline, 'data.json', [])
            previous = {row['id']: row for row in rows}
            step = '1. HTTP access'
            window.check()
            policy = client.check_access()
            step = '2. Robots policy'
            window.check()
            client.check_robots(policy)
            step = '3. Inventory and details'
            get_data.get_data(client, window, verify, conflicts)
        state = 'success'
        message = 'Complete Ford search'
    except Exception as error:
        for key in conflicts | guarded:
            records.pop(key, None)
        if isinstance(error, robots.Blocked):
            state = 'blocked'
        elif records or isinstance(error, rate_limit.CollectionStopped):
            state = 'partial'
        else:
            state = 'failed'
        reason = type(error).__name__
        if isinstance(error, (robots.Blocked, rate_limit.CollectionStopped,
                              get_data.Deferred, get_data.AdapterError)):
            reason += f' ({error})'
        message = f'{step}: {state} ({reason})'

    print(message, flush=True)
    saved = None if prior is None else prior.get('timing', {})
    if restored:
        limit.retry_at = max(limit.retry_at,
                             limit.next_request_at(inventory=True),
                             limit.inventory_at)
        saved = timing.snapshot(limit)
        (folder / 'timing.json').write_text(json.dumps(saved), encoding='utf-8')
    if baseline is not None:
        info = ford.metadata(prior or {}, state, message, len(records), saved)
        save(folder, baseline, info, list(records.values()))
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        if restored:
            print('timing_ready=true', file=output)
        if baseline is not None:
            print('publish=true', file=output)
    if state != 'success':
        raise SystemExit(1)


def save(folder, baseline, info, records):
    """Pass only the intended source files to the credentialed step."""
    files = {'metadata.json': info, 'data.json': records}
    (folder / 'ford.json').write_text(
        json.dumps([baseline, files]), encoding='utf-8')


def publish(folder):
    """Commit against the exact source snapshot used for formatting."""
    handoff = folder / 'ford.json'
    baseline, files = json.loads(handoff.read_text(encoding='utf-8'))
    info = files['metadata.json']
    if info['timing'] is None:
        # The collector could not read metadata. Recover the pinned wait
        # before submitting cleanup, or let the read failure stop the write.
        prior = data_source.read(ford.SOURCE_ID, baseline, 'metadata.json', {})
        info['timing'] = prior.get('timing', {})
    revision = data_source.commit(
        ford.SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY,
        partial=info['status'] == 'fail')
    print('Published', revision, 'records',
          files['metadata.json']['record_count'])


if __name__ == '__main__':
    folder = pathlib.Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        collect(folder)
    elif sys.argv[1:] == ['publish']:
        publish(folder)
    else:
        raise SystemExit('Expected collect or publish')
