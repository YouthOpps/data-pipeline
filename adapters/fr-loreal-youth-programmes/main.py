"""Collect the L'Oréal programme inventory before requesting write access."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

from common import data_source, timing
from common.robots import Blocked
from .get_data import Careers, get_data
from .publish import SOURCE, format_records, publish


def collect(directory):
    client = Careers()
    saved = timing.restore(435635322, SOURCE + '-timing')
    timing.apply(client.limiter, saved)
    stamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    result = {'attempt': stamp}
    try:
        result['stage'] = 'snapshot'
        baseline = data_source.snapshot(SOURCE)
        metadata = data_source.read(SOURCE, baseline, 'metadata.json', {})
        timing.apply(client.limiter, metadata.get('timing', {}))
        previous = data_source.read(SOURCE, baseline, 'data.json', [])
        result.update(baseline=baseline, previous=metadata)
        result['stage'] = 'access'
        response = client.check_access()
        result['stage'] = 'robots'
        client.check_robots(response)
        result['stage'] = 'collection'
        pages = get_data(client)
        result['stage'] = 'format'
        stamp = datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
        records = format_records(pages, previous, stamp)
        result.update(state='success', checked=stamp, records=records)
        print(f'{len(pages)} overviews read, {len(records)} retained, '
              f'{len(pages) - len(records)} excluded')
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        reason = (str(error) if isinstance(error, Blocked)
                  else type(error).__name__)
        result.update(state=state, reason=reason)
        print(f"{state} at {result['stage']} ({reason})")
        raise
    finally:
        result['timing'] = timing.snapshot(client.limiter)
        (directory / 'timing.json').write_text(
            json.dumps(result['timing']), encoding='utf-8')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            print('ready=true', file=output)
        if 'baseline' in result:
            (directory / 'result.json').write_text(
                json.dumps(result, ensure_ascii=False), encoding='utf-8')
            with open(os.environ['GITHUB_OUTPUT'], 'a',
                      encoding='utf-8') as output:
                print('publish=true', file=output)


if __name__ == '__main__':
    directory = Path(os.environ['RUNNER_TEMP'])
    if sys.argv[1:] == ['publish']:
        publish(directory)
    else:
        collect(directory)
