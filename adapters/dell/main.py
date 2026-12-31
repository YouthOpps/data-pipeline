"""Run Dell collection before granting the source publication credential."""

import datetime
import json
import os
import pathlib
import sys

from adapters.dell import get_data, publish
from common import data_source, rate_limit, robots, timing

WORKFLOW = 442551777
BACKUP = 'dell-publisher-timing'


def collect():
    folder = pathlib.Path(os.environ['RUNNER_TEMP'])
    state, message, jobs = 'failed', '', {}
    step = 'timing restore'
    current = saved = None
    ready = False
    with rate_limit.collection_window() as window:
        try:
            window.check()
            client = get_data.DellClient()
            rate = client.limiter
            timing.apply(rate, timing.restore(WORKFLOW, BACKUP))
            step = 'source snapshot'
            window.check()
            current = data_source.snapshot(publish.SOURCE)
            window.check()
            metadata = data_source.read(
                publish.SOURCE, current, 'metadata.json', {})
            timing.apply(rate, metadata.get('timing', {}))
            ready = True
            step = 'HTTP access'
            response = client.check_access()
            step = 'robots'
            client.check_robots(response)
            step = 'inventory'
            jobs = get_data.get_data(client, jobs, window)
            state = 'success'
        except robots.Blocked as error:
            state, message = 'blocked', f'{step}: {error}'
        except Exception as error:
            message = f'{step}: {type(error).__name__}'
            if isinstance(error, (rate_limit.CollectionStopped,
                                  get_data.PageError)):
                message += f' {error}'
            elif str(error).startswith('HTTP 429'):
                message += f' {error}'
        finally:
            if ready:
                rate.retry_at = rate.next_request_at(inventory=True)
                saved = timing.snapshot(rate)
            remaining = window.remaining()
    print(state, message, flush=True)
    result = dict(state=state, message=message, jobs=jobs, baseline=current,
                  timing=saved, remaining=remaining)
    (folder / 'dell.json').write_text(json.dumps(result), encoding='utf-8')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
        print('payload=ready', file=out)
        if saved is not None:
            (folder / 'timing.json').write_text(
                json.dumps(saved), encoding='utf-8')
            print('timing=ready', file=out)


def finish():
    folder = pathlib.Path(os.environ['RUNNER_TEMP'])
    result = json.loads((folder / 'dell.json').read_bytes())
    current = data_source.snapshot(publish.SOURCE)
    original = result['baseline']
    if original and original['files'] != current['files']:
        raise RuntimeError('Dell snapshot changed during collection')
    metadata = data_source.read(publish.SOURCE, current, 'metadata.json', {})
    previous = data_source.read(publish.SOURCE, current, 'data.json', [])
    state, message = result['state'], result['message']
    now = datetime.datetime.now(datetime.timezone.utc)
    records, gaps = publish.format_records(
        result['jobs'], previous, now, partial=state != 'success')
    if gaps:
        message = ', '.join(filter(None, [message, gaps]))
        if state == 'success':
            state = 'failed'
            records, _ = publish.format_records(
                result['jobs'], previous, now, partial=True)
    if state == 'failed' and records:
        state = 'partial'
    if result['timing'] is not None:
        metadata['timing'] = result['timing']
    publish.publish(current, metadata, records, state, message)
    if state != 'success':
        raise SystemExit(f'{state}: {message}')


if __name__ == '__main__':
    if sys.argv[1:] == ['collect']:
        collect()
    elif sys.argv[1:] == ['publish']:
        finish()
    else:
        raise SystemExit('Expected collect or publish')
