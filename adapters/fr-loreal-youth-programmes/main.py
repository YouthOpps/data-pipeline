"""Collect the L'Oréal programme inventory before requesting write access."""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys

from common import data_source, rate_limit, timing
from common.robots import Blocked
from . import get_data, publish


def timestamp():
    return datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')


def validate_timing(saved, limit):
    if not isinstance(saved, dict):
        raise ValueError('Invalid timing backup')
    if not saved:
        return
    if not saved.keys() >= timing.snapshot(limit).keys():
        raise ValueError('Incomplete timing backup')
    for key, value in saved.items():
        if key == 'quota_interval' and value is None:
            continue
        if (type(value) not in (int, float) or not math.isfinite(value)
                or value < 0 or value >= 253402300799):
            raise ValueError('Invalid timing value')
    if type(saved['strikes']) is not int:
        raise ValueError('Invalid throttle history')


def collect(result):
    """Keep the pinned baseline and completed pages across interruptions."""
    source = publish.SOURCE
    pages = {}
    previous = []
    result.update(attempt=timestamp(), stage='snapshot', records=[])
    try:
        with rate_limit.collection_window() as window:
            baseline = data_source.snapshot(source)
            result.update(baseline=baseline, previous={}, timing={})
            metadata = data_source.read(source, baseline, 'metadata.json', {})
            result.update(previous=metadata,
                          timing=metadata.get('timing', {}))
            previous = data_source.read(source, baseline, 'data.json', [])
            result['stage'] = 'timing'
            window.check()
            client = get_data.Careers(window)
            limit = client.limiter
            window.check()
            saved = timing.restore(435635322, source + '-timing')
            validate_timing(saved, limit)
            validate_timing(result['timing'], limit)
            timing.apply(limit, result['timing'], saved)
            result['timing_ready'] = True
            try:
                window.check()
                result['stage'] = 'access'
                response = client.check_access()
                window.check()
                result['stage'] = 'robots'
                client.check_robots(response)
                result['stage'] = 'collection'
                get_data.get_data(client, pages)
            finally:
                result['remaining'] = window.remaining()
                limit.retry_at = max(limit.retry_at,
                                     limit.next_request_at(inventory=True),
                                     limit.inventory_at + limit.inventory_gap)
                result['timing'] = timing.snapshot(limit)
    except Exception as error:
        failure(result, error)

    if pages:
        if 'state' not in result:
            result['stage'] = 'format'
        try:
            publish.format_records(pages, previous, result)
        except Exception as error:
            failure(result, error)
    if 'state' not in result:
        result.update(state='success', checked=timestamp())
    elif result['records'] and result['state'] != 'blocked':
        result['state'] = 'partial'
    print(f"{result['state']}: {len(pages)} pages read, "
          f"{len(result['records'])} verified results")
    if 'reason' in result:
        print(f"{result['stage']}: {result['reason']}")


def failure(result, error):
    blocked = isinstance(error, Blocked) or result.get('state') == 'blocked'
    reason = type(error).__name__
    if isinstance(error, (Blocked, RuntimeError, publish.CoverageError)):
        reason = str(error)
    elif result['stage'] == 'timing':
        reason = f'Timing recovery failed ({type(error).__name__})'
    if 'reason' in result:
        reason = f"{result['reason']} | {reason}"
    result.update(state='blocked' if blocked else 'failed', reason=reason)


def handoff(directory):
    result = {}
    collect(result)
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        (directory / 'result.json').write_text(
            json.dumps(result, ensure_ascii=False), encoding='utf-8')
        print('publish=true', file=output)
        if result.get('timing_ready'):
            (directory / 'timing.json').write_text(
                json.dumps(result['timing']), encoding='utf-8')
            print('ready=true', file=output)
    if result['state'] != 'success':
        raise SystemExit(1)


if __name__ == '__main__':
    directory = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['publish']:
        publish.publish(directory)
    else:
        handoff(directory)
