"""Run the GM collection and publication steps in the ordinary Action."""

import datetime
import json
import os
import pathlib
import sys

from common import data_source, rate_limit, robots, timing
from . import get_data, publish

SOURCE = 'general-motors'
ARTIFACT = 'general-motors-timing-v1'


def snapshot():
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    return baseline, previous


def collect(directory):
    attempted = datetime.datetime.now(datetime.timezone.utc)
    outcome = {'attempted': publish.timestamp(attempted.isoformat())}
    records = {}
    limiter = None
    step = 'read previous snapshot'

    def accept(identifier, card, detail):
        row = publish.format_record(
            identifier, card, detail, old,
            datetime.datetime.now(datetime.timezone.utc))
        if row:
            records[identifier] = row

    with rate_limit.collection_window() as window:
        try:
            baseline, previous = snapshot()
            outcome['baseline'] = baseline
            prior = data_source.read(SOURCE, baseline, 'data.json', [])
            old = {item['id']: item for item in prior}
            step = 'restore publisher timing'
            backup = timing.restore(442481659, ARTIFACT)
            window.check()
            client = get_data.GMClient(window)
            timing.apply(client.limiter, backup, previous.get('timing', {}))
            limiter = client.limiter
            step = 'HTTP access'
            response = client.check_access()
            window.check()
            step = 'robots'
            client.check_robots(response)
            step = 'collection'
            get_data.get_data(
                client, accept, lambda key: records.pop(key, None))
            outcome.update(
                state='success', message='Complete featured inventory')
        except Exception as error:
            state = 'partial' if records else 'failed'
            if isinstance(error, robots.Blocked):
                state = 'blocked'
            reason = type(error).__name__
            if isinstance(error, (robots.Blocked, get_data.RequestError,
                                  get_data.InventoryError,
                                  rate_limit.CollectionStopped)):
                reason = str(error)
            outcome.update(state=state, message=f'{step}: {reason}')
            print(outcome['message'], flush=True)
        outcome['remaining'] = window.remaining()

    outcome['records'] = [records[key] for key in sorted(records)]
    if limiter is not None:
        limiter.retry_at = max(
            limiter.next_request_at(inventory=True),
            limiter.inventory_at + limiter.inventory_gap)
        (directory / 'timing.json').write_text(
            json.dumps(timing.snapshot(limiter)), encoding='utf-8')
    (directory / 'outcome.json').write_text(
        json.dumps(outcome), encoding='utf-8')
    if limiter is not None:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
            print('timing_ready=true', file=out)
    return outcome['state'] != 'success'


if __name__ == '__main__':
    if (os.environ.get('GITHUB_ACTIONS') != 'true'
            or os.environ.get('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'):
        raise SystemExit('Run only in the ordinary production Action')
    work = pathlib.Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['collect']:
        sys.exit(collect(work))
    if sys.argv[1:] == ['publish']:
        sys.exit(publish.publish(work, snapshot))
    raise SystemExit('Expected collect or publish')
