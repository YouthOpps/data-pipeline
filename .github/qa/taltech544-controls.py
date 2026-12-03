"""Synthetic actual-helper consumer readiness; no publisher access."""
import copy
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'adapters/ee-taltech/adapter.py'
if len(sys.argv) == 2:
    SOURCE = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location('taltech_readiness', SOURCE)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
record = a.make_record('Synthetic TalTech readiness award', a.SOURCE_URL+'#synthetic-readiness',
                       ['scholarships'], host_countries=['EE'])
record['summary'] = 'Synthetic fixture for actual consumer readiness, never a publisher record.'
record['deadline'] = '2099-12-31'
a.validate_records([record])
checked = a.utc_now()
current = a.remove_expired_records([record], checked)
assert current == [record]
expired = copy.deepcopy(record)
expired['deadline'] = '2000-01-01'
assert a.remove_expired_records([expired], checked) == []
wrong = copy.deepcopy(record)
wrong['source'] = 'wrong-source'
for name, rows in {'positive': [record], 'current': current, 'empty': [],
                   'wrong-source': [wrong]}.items():
    directory = Path('/dev/shm/taltech544/readiness') / name / a.SOURCE_ID
    directory.mkdir(parents=True, exist_ok=True)
    (directory/'data.json').write_text(json.dumps(rows))
    (directory/'metadata.json').write_text(json.dumps(a.metadata(checked, {}, rows)))
print('Synthetic readiness envelopes created with original normalizer, expiry, metadata contracts.')
