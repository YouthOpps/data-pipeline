"""Collect the PhD Track call and prepare the Action's local handoff."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from get_data import Client, get_data
from publish import SOURCE, format_records

ARTIFACT = 'fr-paris-saclay-phd-track-timing'


def stamp(instant):
    return instant.isoformat(timespec='milliseconds')


def main():
    attempt = datetime.now(timezone.utc)
    folder = Path(os.environ['RUNNER_TEMP'])
    restored = timing.restore(421943254, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    prior = data_source.read(SOURCE, baseline, 'metadata.json', {})
    previous = data_source.read(SOURCE, baseline, 'data.json', [])
    client = Client(restored, prior.get('timing', {}))

    os.environ.pop('GITHUB_TOKEN', None)
    stage = 'collection'
    records = previous
    try:
        call = get_data(client)
        stage = 'format'
        checked = datetime.now(timezone.utc)
        records = format_records(call, previous, checked)
        state = 'success'
        message = 'Checked the official PhD Track announcement'
        current = sum(row['status'] != 'expired' for row in records)
        print(f'Pages 1, calls 1, excluded {1 - current}, current {current}')
    except Exception as error:
        checked = datetime.now(timezone.utc)
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        message = f'PhD Track {stage} {state} ({type(error).__name__})'
        if isinstance(error, RuntimeError):
            message += f': {error}'
        print(message)
    finally:
        operating = timing.snapshot(client.limiter)
        (folder / 'timing.json').write_text(
            json.dumps(operating), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            print('timing_ready=true', file=out)
    result = dict(baseline=baseline, prior=prior, records=records,
                  attempt=stamp(attempt), checked=stamp(checked),
                  state=state, stage=stage, message=message)
    (folder / 'result.json').write_text(
        json.dumps(result), encoding='utf-8')
    if state != 'success':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
