"""Run collection separately from the credentialed publication step."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Publisher, SourceFormatError, extract_facts, get_data
from publish import SOURCE, format_records, publish, stamp

BACKUP = SOURCE + '-timing'


def collect(directory):
    client = Publisher()
    attempt = datetime.now(timezone.utc)
    timing.apply(client.limiter, timing.restore(423714965, BACKUP))
    result = {}
    baseline = None
    try:
        baseline = data_source.snapshot(SOURCE)
        previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
        timing.apply(client.limiter, previous.get('timing', {}))
        old = data_source.read(SOURCE, baseline, 'data.json', [])
        document, headers = get_data(client)
        facts = extract_facts(document, headers)
        checked = datetime.now(timezone.utc)
        records, closed = format_records(facts, old, previous, checked)
        message = (f'ETH cohort {facts.start.year} closed or expired'
                   if closed else f'ETH cohort {facts.start.year} collected')
        print(f'Pages 1, read 1, excluded {int(bool(closed))}, '
              f'current {len(records) if not closed else 0}')
        result.update(state='success', records=records, closed=closed,
                      message=message)
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = type(error).__name__
        if isinstance(error, (Blocked, SourceFormatError, RuntimeError)):
            reason = str(error)
        print(state, reason)
        result.update(state=state, message=reason)
    finally:
        waits = timing.snapshot(client.limiter)
        (directory / 'timing.json').write_text(json.dumps(waits))
    result.update(baseline=baseline, attempt=stamp(attempt),
                  checked=stamp(datetime.now(timezone.utc)), timing=waits)
    (directory / 'result.json').write_text(json.dumps(result), encoding='utf-8')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        print('timing_ready=true', file=output)
    return result['state'] == 'success'


def main():
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise SystemExit('Use the ordinary source workflow')
    directory = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        return 0 if collect(directory) else 1
    if sys.argv[1:] == ['publish']:
        result = json.loads((directory / 'result.json').read_text('utf-8'))
        publish(result)
        return 0
    raise SystemExit('Expected collect or publish')


if __name__ == '__main__':
    sys.exit(main())
