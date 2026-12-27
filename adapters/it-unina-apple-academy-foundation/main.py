"""Refresh the Federico II Foundation Program snapshot."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source
from common.robots import Blocked
from get_data import AcademyClient, WEBSITE, get_data
from publish import SOURCE_ID, format_records, publish
import timing


def collect():
    baseline = data_source.snapshot(SOURCE_ID)
    previous = data_source.read(SOURCE_ID, baseline, 'metadata.json', {})
    old = data_source.read(SOURCE_ID, baseline, 'data.json', [])
    client = AcademyClient(WEBSITE)
    timing.apply(client.limiter, previous, timing.restore())
    try:
        calls = get_data(client)
        client.stage = 'formatting'
        checked = datetime.now(timezone.utc)
        records = format_records(calls, old, checked)
        state = 'success'
        message = f'Collected {len(calls)} dated cohorts and formatted {len(records)} records'
    except Exception as error:
        checked = datetime.now(timezone.utc)
        records = None
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        message = str(error) if isinstance(error, RuntimeError) else type(error).__name__
    return dict(baseline=baseline, previous=previous, records=records,
                stamp=checked.isoformat(timespec='milliseconds'), state=state,
                message=message, stage=client.stage, timing=timing.snapshot(client.limiter))


def main():
    handoff = Path(os.environ['RUNNER_TEMP']) / f'{SOURCE_ID}.json'
    if sys.argv[1:] == ['collect']:
        outcome = collect()
        handoff.with_name('unina-timing.json').write_text(
            json.dumps(outcome['timing']), encoding='utf-8')
        handoff.write_text(json.dumps(outcome), encoding='utf-8')
    elif sys.argv[1:] == ['publish']:
        try:
            outcome = json.loads(handoff.read_text(encoding='utf-8'))
            publish(**outcome)
            print(outcome['state'], outcome['message'])
            if outcome['state'] != 'success':
                sys.exit(1)
        finally:
            handoff.unlink(missing_ok=True)
    else:
        sys.exit('Expected collect or publish')


if __name__ == '__main__':
    main()
