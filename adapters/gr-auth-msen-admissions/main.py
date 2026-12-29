"""Run the MSEn refresh in two Action steps around the timing backup."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import AdmissionsClient, get_data
from publish import CLOSING_ZONE, format_records, metadata, SOURCE_ID

ARTIFACT = 'gr-auth-msen-admissions-timing'


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def collect(folder):
    """Restore timing before contact and retain it even on collection errors."""
    backup = timing.restore(421918285, ARTIFACT)
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, 'metadata.json', {})
    old = data_source.read(SOURCE_ID, baseline, 'data.json', [])
    client = AdmissionsClient(backup, previous.get('timing', {}))
    attempt = timestamp()
    stage = 'access'
    try:
        page = get_data(client)
        stage = 'format'
        records = format_records(page, old, datetime.now(timezone.utc))
        state = 'success'
        message = 'Checked the official MSEn admissions page'
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        if client.rules is not None and stage != 'format':
            stage = 'collection'
        message = f'{stage}: {type(error).__name__}'
        if isinstance(error, Blocked):
            message = str(error).split('?')[0]
        print(f'{state}: {message}')
        records = old
    finally:
        waits = timing.snapshot(client.limiter)
        (folder / 'timing.json').write_text(
            json.dumps(waits), encoding='utf-8'
        )
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            print('timing_ready=true', file=out)

    details = metadata(previous, state, attempt, timestamp(), message,
                       len(records), waits)
    result = {'baseline': baseline, 'metadata': details, 'records': records}
    (folder / 'result.json').write_text(
        json.dumps(result), encoding='utf-8'
    )


def publish(folder):
    """Commit a complete pair or preserve the previous successful data."""
    result = json.loads((folder / 'result.json').read_text(encoding='utf-8'))
    baseline = result['baseline']
    details = result['metadata']
    success = details['state'] == 'success'
    files = {'metadata.json': details}
    if success:
        files['data.json'] = result['records']
    if success or (baseline['files'] and details.get('last_success_at')):
        revision = data_source.commit(
            SOURCE_ID, baseline, files,
            date_zone=CLOSING_ZONE if success else None,
        )
        print(f'{details["state"]}: {revision}, '
              f'records {files["metadata.json"]["record_count"]}')
    if not success:
        raise SystemExit(details['message'])


if __name__ == '__main__':
    folder = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        collect(folder)
    elif sys.argv[1:] == ['publish']:
        publish(folder)
    else:
        raise SystemExit('Expected collect or publish')
