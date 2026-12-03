"""Synthetic observer readiness against the actual source and website loader."""
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def load(path):
    spec = importlib.util.spec_from_file_location('raus_readiness', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    source = Path(sys.argv[1]).resolve()
    a = load(source)
    root = Path(__file__).parent
    now = datetime.now(timezone.utc)
    stamp = now.isoformat(timespec='milliseconds').replace('+00:00', 'Z')
    rows = []
    for identity, year in [('999999001', 2099), ('999999002', 2020)]:
        title = 'Synthetic observer readiness ' + identity
        card = {'url': '/lastminute/detail/' + identity,
                'title': title, 'programme': 'Workcamp',
                'paragraphs': [title, '18-30 Jahre', 'Deutschland',
                               f'01.08.{year} bis 30.08.{year}',
                               f'Bewerbungsschluss: 01.07.{year}']}
        rows.append(a.card_record(card, now.date()))
    a.validate_records(rows)
    current = a.remove_expired_records(copy.deepcopy(rows), now)
    expired = [row for row in rows if row['id'] not in {r['id'] for r in current}]
    assert len(current) == len(expired) == 1
    assert not a.remove_expired_records(copy.deepcopy(expired), now)
    results = {}
    for name, records in [('raw', rows), ('current', current), ('empty', [])]:
        metadata = a.metadata(stamp, {}, records)
        payload = {'records': records, 'metadata': metadata}
        completed = subprocess.run(['node', str(root / 'raus549-consumer.mjs')],
                                   input=json.dumps(payload), text=True,
                                   capture_output=True, check=True, timeout=30)
        result = json.loads(completed.stdout)
        assert result['ids'] == sorted(row['id'] for row in records)
        results[name] = result['count']
    wrong = {'records': rows, 'metadata': a.metadata(stamp, {}, rows)}
    wrong['metadata']['source'] = 'wrong-source'
    completed = subprocess.run(['node', str(root / 'raus549-consumer.mjs')],
                               input=json.dumps(wrong), text=True,
                               capture_output=True, timeout=30)
    assert completed.returncode != 0
    print(json.dumps({'synthetic_readiness': True, 'counts': results,
                      'wrong_source_rejected': True, 'publisher_requests': 0,
                      'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()
