"""Collect anonymously before the production Action obtains a write token."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time

from common import data_source, timing
from common.robots import Blocked
from .get_data import AdmissionsClient, SOURCE, get_data
from .publish import format_records, publish, timestamp

WORKFLOW = 423765169
BACKUP = 'erasmus-mundus-glodep-timing'


def collect(directory):
    attempt = timestamp()
    client = AdmissionsClient()
    limiter = client.limiter
    saved = timing.restore(WORKFLOW, BACKUP)
    timing.apply(limiter, saved)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    timing.apply(limiter, previous.get('timing', {}))
    # Leave time for the final request and the Action's publication steps.
    limiter.collect_until = time.monotonic() + 6 * 3600 - 300
    stage = 'HTTP access'
    try:
        print(stage)
        response = client.check_access()
        stage = 'robots'
        print(stage)
        client.check_robots(response)
        stage = 'collection'
        print(stage)
        calls = get_data(client)
        stage = 'formatting'
        print(stage)
        old = data_source.read(SOURCE, baseline, 'data.json', [])
        records = format_records(calls, old, datetime.now(timezone.utc))
        current_count = sum(row['status'] != 'expired' for row in records)
        message = (
            f'1 calendar, {len(calls)} intakes, {len(calls)} self-paid '
            f'rounds excluded, {len(calls) - current_count} closed or expired '
            f'funded rounds, {current_count} current scholarships'
        )
        result = dict(state='success', records=records, message=message)
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = str(error) if isinstance(error, (Blocked, RuntimeError)) \
            else type(error).__name__
        result = dict(state=state, stage=stage, message=f'{stage}: {reason}')
    finally:
        current = timing.snapshot(limiter)
        (directory / 'timing.json').write_text(json.dumps(current))
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            print('timing_ready=true', file=out)
    result.update(attempt=attempt, timing=current)
    handoff = dict(baseline=baseline, previous=previous, result=result)
    (directory / 'glodep.json').write_text(
        json.dumps(handoff, ensure_ascii=False), encoding='utf-8'
    )
    print(result['state'], result['message'])


def main():
    directory = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        collect(directory)
    elif sys.argv[1:] == ['publish']:
        handoff = json.loads(
            (directory / 'glodep.json').read_text(encoding='utf-8')
        )
        publish(**handoff)
        if handoff['result']['state'] != 'success':
            raise SystemExit(1)
    else:
        raise SystemExit('Expected collect or publish')


if __name__ == '__main__':
    main()
