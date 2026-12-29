"""Run Ford's ordinary collection and publication steps in GitHub Actions."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from get_data import FordClient, get_data
from publish import format_records, metadata, SOURCE_ID

WORKFLOW = 442481560
BACKUP = 'us-ford-timing'


def collect(folder):
    """Restore timing, collect anonymously and prepare the publication pair."""
    client = FordClient()
    limit = client.limiter
    # The job reserves its final minutes for timing and publication.
    limit.collect_until = time.monotonic() + int(os.environ['FORD_WINDOW'])
    try:
        timing.apply(limit, timing.restore(WORKFLOW, BACKUP))
    except Exception as error:
        raise SystemExit(
            f'Failed to restore Ford timing: {type(error).__name__}'
        ) from None
    prior = {}
    previous = None
    ready = False
    step = 'Read previous snapshot'
    try:
        baseline = data_source.snapshot(SOURCE_ID)
        prior = data_source.read(SOURCE_ID, baseline, 'metadata.json', {})
        timing.apply(limit, prior.get('timing', {}))
        previous = data_source.read(SOURCE_ID, baseline, 'data.json', [])
        step = '1. HTTP access'
        print(step)
        policy = client.check_access()
        step = '2. Robots policy'
        print(step)
        client.check_robots(policy)
        step = '3. Inventory and details'
        print(step)
        catalog = get_data(client)
        step = '4. Format records'
        print(step)
        now = datetime.now(timezone.utc)
        records = format_records(catalog, previous, now)
        message = 'Complete Ford search'
        info = metadata(prior, 'success', message, len(records), limit)
        save(folder, baseline, info, records)
        ready = True
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        message = f'{step}: {state} ({type(error).__name__})'
        if isinstance(error, Blocked):
            message += f' ({error})'
        print(message, flush=True)
        if prior.get('last_success_at') and previous is not None:
            info = metadata(prior, state, message, len(previous), limit)
            save(folder, baseline, info)
            ready = True
        raise SystemExit(1) from None
    finally:
        (folder / 'timing.json').write_text(
            json.dumps(timing.snapshot(limit)), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            print('timing_ready=true', file=output)
            if ready:
                print('publish=true', file=output)


def save(folder, baseline, info, records=None):
    """Pass only the intended source files to the credentialed step."""
    files = {'metadata.json': info}
    if records is not None:
        files['data.json'] = records
    (folder / 'ford.json').write_text(
        json.dumps([baseline, files]), encoding='utf-8')


def publish(folder):
    """Commit against the exact source snapshot used for formatting."""
    handoff = folder / 'ford.json'
    baseline, files = json.loads(handoff.read_text(encoding='utf-8'))
    if 'data.json' in files:
        revision = data_source.commit(
            SOURCE_ID, baseline, files, date_zone=data_source.LATEST_DAY)
    else:
        revision = data_source.commit(SOURCE_ID, baseline, files)
    print('Published', revision, 'records',
          files['metadata.json']['record_count'])


if __name__ == '__main__':
    folder = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        collect(folder)
    elif sys.argv[1:] == ['publish']:
        publish(folder)
    else:
        raise SystemExit('Expected collect or publish')
