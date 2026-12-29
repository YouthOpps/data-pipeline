"""Run the four Coimbra stages in the ordinary source workflow."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path

from common import data_source, timing
from common.robots import Blocked
from .get_data import AdmissionError, CalendarClient, SOURCE, get_data
from .publish import format_records

ARTIFACT = SOURCE + '-timing'


def collect(directory):
    """Prepare a result and save publisher timing before requesting a token."""
    client = CalendarClient()
    backup = timing.restore(421932186, ARTIFACT)
    baseline = data_source.snapshot(SOURCE)
    previous = data_source.read(SOURCE, baseline, 'metadata.json', {})
    timing.apply(client.limiter, backup, previous.get('timing', {}))
    result = {
        'baseline': baseline,
        'attempt': datetime.now(timezone.utc).isoformat(),
        'stage': 'collection',
    }
    try:
        old = data_source.read(SOURCE, baseline, 'data.json', [])
        windows = get_data(client)
        result['stage'] = 'formatting'
        records = format_records(windows, old, datetime.now(timezone.utc))
        result.update(state='success', records=records)
        print(f'Pages: 1, rounds: {len(windows)}, '
              f'excluded: {len(windows) - len(records)}, '
              f'submitted for publication: {len(records)}')
    except Exception as error:
        state = 'blocked' if isinstance(error, Blocked) else 'failed'
        if isinstance(error, (Blocked, AdmissionError, RuntimeError)):
            reason = str(error)
        else:
            reason = type(error).__name__
        result.update(state=state, reason=reason)
        print(f"{state}: {result['stage']} ({reason})")
    finally:
        saved = timing.snapshot(client.limiter)
        (directory / 'timing.json').write_text(
            json.dumps(saved), encoding='utf-8')
    result['timing'] = saved
    (directory / 'result.json').write_text(
        json.dumps(result, ensure_ascii=False), encoding='utf-8')


if __name__ == '__main__':
    collect(Path(os.environ['RUNNER_TEMP']))
