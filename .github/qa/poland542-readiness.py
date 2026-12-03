"""Offline observer checks; synthetic inputs, no publisher or workflow calls."""
import copy
from datetime import datetime
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('poland542_readiness', SOURCE)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
stamp = a.utc_now()
record = a.make_record(
    'Synthetic observer readiness programme', a.SOURCE_URL,
    ['scholarships'], kind='programme-overview', tags=['Study'],
    method='publisher-financial-support-catalogue',
    evidence=['CampusBourses financial-support programme'],
)
record.update(summary_language='en',
              summary='Synthetic observer readiness only.')
a.validate_records([record])
cases = []
for mode in ('raw', 'current', 'empty', 'expired', 'wrong_source', 'wrong_record'):
    rows = [] if mode == 'empty' else [copy.deepcopy(record)]
    if mode == 'current':
        rows = a.remove_expired_records(rows, datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        assert len(rows) == 1
    if mode == 'expired':
        rows[0].update(deadline='2020-01-01', deadline_date_precision='day',
                       deadline_timezone='UTC')
        rows = a.remove_expired_records(rows, datetime.fromisoformat(stamp.replace("Z", "+00:00")))
        assert not rows
    meta = a.metadata(stamp, {}, rows)
    if mode == 'wrong_source':
        meta['source'] = 'other'
    if mode == 'wrong_record':
        rows[0]['source'] = 'other'
    result = subprocess.run(['node', str(ROOT / 'poland542-consumer.mjs')],
        input=json.dumps({'records': rows, 'metadata': meta}),
        capture_output=True, text=True, timeout=30)
    assert (result.returncode == 0) == (not mode.startswith('wrong_')), result.stderr
    if result.returncode == 0:
        assert json.loads(result.stdout)['ids'] == sorted(r['id'] for r in rows)
    cases.append({'case': mode, 'accepted': result.returncode == 0,
                  'input_records': len(rows), 'synthetic': True})
report = {'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
          'consumer_revision': 'd98d52a8cb6c7fdec402a3a042b2d28c585a7f29',
          'cases': cases, 'publisher_requests': 0,
          'files': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in (ROOT / 'poland542-consumer.mjs', ROOT / 'website/scripts/data.mjs',
                              ROOT / 'website/assets/discovery.js')}}
(ROOT / 'readiness.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
