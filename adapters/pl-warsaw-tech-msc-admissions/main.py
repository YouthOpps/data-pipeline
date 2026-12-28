"""Collect the Warsaw calendars before granting publication credentials."""

import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import CalendarClient, get_data
from .publish import SOURCE, format_records, publish, utc_now

ARTIFACT = SOURCE + '-timing'


def collect(folder):
    """Keep the timing backup independent of the publication step."""
    attempt = utc_now()
    step = 'snapshot'
    client = None
    result = {}
    try:
        baseline = data_source.snapshot(SOURCE)
        metadata = data_source.read(SOURCE, baseline, 'metadata.json', {})
        previous = data_source.read(SOURCE, baseline, 'data.json', [])
        backup = timing.restore(421916652, ARTIFACT)
        client = CalendarClient(backup, metadata.get('timing', {}))
        result.update(baseline=baseline, previous=metadata,
                      count=len(previous), attempt=attempt.isoformat())
        step = 'HTTP access'
        response = client.check_access()
        step = 'robots'
        client.check_robots(response)
        step = 'collection'
        pages = get_data(client)
        step = 'formatting'
        records = format_records(pages, previous, utc_now())
        result.update(state='success', records=records,
                      message=f'Collected {len(records)} current MSc rounds')
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = type(error).__name__
        if isinstance(error, (Blocked, RuntimeError)):
            reason = str(error)
        message = f'{step}: {reason}'
        print(f'{state}: {message}', flush=True)
        if client is None:
            return 1
        result.update(state=state, message=message, stage=step)
    finally:
        if client is not None:
            result['timing'] = timing.snapshot(client.limiter)
            (folder / 'timing.json').write_text(
                json.dumps(result['timing']), encoding='utf-8')
            output = Path(os.environ['GITHUB_OUTPUT'])
            with output.open('a', encoding='utf-8') as out:
                print('timing_ready=true', file=out)
    (folder / 'warsaw-result.json').write_text(
        json.dumps(result, ensure_ascii=False), encoding='utf-8')
    return 0


def main():
    if (os.getenv('GITHUB_ACTIONS') != 'true'
            or os.getenv('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.getenv('GITHUB_REF') != 'refs/heads/main'):
        raise SystemExit('Use the ordinary main workflow')
    folder = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        return collect(folder)
    if sys.argv[1:] == ['publish']:
        result = json.loads(
            (folder / 'warsaw-result.json').read_text(encoding='utf-8'))
        return publish(result)
    raise SystemExit('Expected collect or publish')


if __name__ == '__main__':
    sys.exit(main())
