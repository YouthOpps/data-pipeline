"""Run the GM collection and publication steps in the ordinary Action."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from . import get_data, publish

SOURCE = 'general-motors'
ARTIFACT = 'general-motors-timing-v1'


def snapshot():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    return baseline, previous


def collect(directory):
    client = get_data.GMClient()
    limiter = client.limiter
    timing.apply(limiter, timing.restore(442481659, ARTIFACT))
    attempted = datetime.now(timezone.utc)
    step = 'read previous snapshot'
    outcome = {'attempted': publish.timestamp(attempted.isoformat())}
    try:
        baseline, previous = snapshot()
        timing.apply(limiter, previous.get('timing', {}))
        outcome['baseline'] = baseline
        records = data_source.read(SOURCE, baseline, 'data.json', [])
        step = 'HTTP access'
        response = client.check_access()
        step = 'robots'
        client.check_robots(response)
        step = 'collection'
        result = get_data.get_data(client)
        step = 'format'
        outcome['records'] = publish.format_records(
            result, records, datetime.now(timezone.utc))
        outcome.update(state='success', message='Complete featured inventory')
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = type(error).__name__
        if isinstance(error, (Blocked, get_data.RequestError,
                              get_data.InventoryError, get_data.DetailError)):
            reason = str(error)
        outcome.update(state=state, message=f'{step}: {reason}')
        print(outcome['message'], flush=True)
    finally:
        (directory / 'timing.json').write_text(
            json.dumps(timing.snapshot(limiter)), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            print('timing_ready=true', file=output)
    (directory / 'outcome.json').write_text(
        json.dumps(outcome), encoding='utf-8')
    return outcome['state'] != 'success'


if __name__ == '__main__':
    if (os.environ.get('GITHUB_ACTIONS') != 'true'
            or os.environ.get('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'):
        raise SystemExit('Run only in the ordinary production Action')
    work = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        sys.exit(collect(work))
    if sys.argv[1:] == ['publish']:
        sys.exit(publish.publish(work, snapshot))
    raise SystemExit('Expected collect or publish')
