"""Run Dell collection before granting the source publication credential."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from adapters.dell.get_data import DellClient, PageError, get_data
from adapters.dell.publish import SOURCE, format_records, publish
from common import data_source, timing
from common.robots import Blocked

WORKFLOW = 442551777
BACKUP = 'dell-publisher-timing'


def baseline(client):
    saved = timing.restore(WORKFLOW, BACKUP)
    timing.apply(client.limiter, saved)
    current = data_source.snapshot(SOURCE)
    metadata = data_source.read(SOURCE, current, 'metadata.json', {})
    timing.apply(client.limiter, metadata.get('timing', {}))
    return current, metadata


def collect():
    client = DellClient()
    current, _ = baseline(client)
    folder = Path(os.environ['RUNNER_TEMP'])
    state, message, jobs = 'failed', '', {}
    step = 'HTTP access'
    try:
        response = client.check_access()
        step = 'robots'
        client.check_robots(response)
        step = 'inventory'
        jobs = get_data(client)
        state = 'success'
    except Blocked as error:
        state, message = 'blocked', f'{step}: {error}'
    except Exception as error:
        message = f'{step}: {type(error).__name__}'
        if isinstance(error, (RuntimeError, PageError)):
            message += f' {error}'
    finally:
        saved = timing.snapshot(client.limiter)
        (folder / 'timing.json').write_text(json.dumps(saved), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            print('timing=ready', file=out)
    print(state, message, flush=True)
    result = dict(state=state, message=message, jobs=jobs, baseline=current)
    (folder / 'dell.json').write_text(json.dumps(result), encoding='utf-8')


def finish():
    client = DellClient()
    folder = Path(os.environ['RUNNER_TEMP'])
    saved = json.loads((folder / 'timing.json').read_bytes())
    timing.apply(client.limiter, saved)
    current, metadata = baseline(client)
    result = json.loads((folder / 'dell.json').read_bytes())
    if result['baseline']['files'] != current['files']:
        raise RuntimeError('Dell snapshot changed during collection')
    previous = data_source.read(SOURCE, current, 'data.json', [])
    state, message = result['state'], result['message']
    records = []
    if state == 'success':
        try:
            records = format_records(result['jobs'], previous,
                                     datetime.now(timezone.utc))
        except (KeyError, TypeError, ValueError) as error:
            state, message = 'failed', f'Formatting: {type(error).__name__}'
    publish(client, current, metadata, records, state, message)
    if state != 'success':
        raise SystemExit(f'{state}: {message}')


if __name__ == '__main__':
    if sys.argv[1:] == ['collect']:
        collect()
    elif sys.argv[1:] == ['publish']:
        finish()
    else:
        raise SystemExit('Expected collect or publish')
