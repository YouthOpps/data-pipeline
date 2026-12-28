"""Run ENS access, collection, formatting and publication in order."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from get_data import Client, SOURCE, get_data
from publish import format_records, publish

ARTIFACT = SOURCE + '-timing'


def collect(folder):
    """Save timing independently of the publication token."""
    backup = timing.restore(423763040, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    old = data_source.read(SOURCE, baseline, 'data.json', [])
    client = Client(backup, previous.get('timing', {}))
    attempt = datetime.now(timezone.utc)
    result = {'baseline': baseline, 'previous': previous,
              'attempt': attempt.isoformat(), 'count': len(old)}
    try:
        windows = get_data(client)
        checked = datetime.now(timezone.utc)
        result['records'] = format_records(windows, old, checked)
        result['checked'] = checked.isoformat()
        result['state'] = 'success'
    except Exception as error:
        result['state'] = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = str(error) if isinstance(error, RuntimeError) else ''
        result['error'] = f'{type(error).__name__}: {reason}'[:240]
        print(result['state'], result['error'], file=sys.stderr)
        raise
    finally:
        result['timing'] = timing.snapshot(client.limiter)
        (folder / 'timing.json').write_text(
            json.dumps(result['timing']), encoding='utf-8')
        (folder / 'result.json').write_text(
            json.dumps(result), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            print('ready=true', file=output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['collect', 'publish'])
    stage = parser.parse_args().stage
    if (os.environ.get('GITHUB_ACTIONS') != 'true'
            or os.environ.get('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'):
        raise RuntimeError('Use the owning main workflow')
    folder = Path(os.environ['RUNNER_TEMP'])
    if stage == 'collect':
        collect(folder)
    else:
        result = (folder / 'result.json').read_text(encoding='utf-8')
        publish(json.loads(result))


if __name__ == '__main__':
    main()
