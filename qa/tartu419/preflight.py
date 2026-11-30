"""Read authentic Tartu successor state with publisher transport disabled."""
import importlib.util
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

source = Path('adapters/ee-university-of-tartu/adapter.py')
spec = importlib.util.spec_from_file_location('adapter', source)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
assert os.environ.get('GITHUB_ACTIONS') == 'true'
assert os.environ.get('GITHUB_REPOSITORY') == 'YouthOpps/data-pipeline'
assert 'DATA_SOURCE_TOKEN' not in os.environ
original_open = a._OPENER.open

def infrastructure_only(request, *args, **kwargs):
    url = request.full_url if hasattr(request, 'full_url') else request
    host = urlsplit(url).hostname or ''
    if not (host == 'api.github.com' or host.endswith('.blob.core.windows.net')
            or host.endswith('.githubusercontent.com')):
        raise RuntimeError('Publisher transport is disabled in this preflight')
    return original_open(request, *args, **kwargs)

a._OPENER.open = infrastructure_only
os.environ.pop('GITHUB_ACTIONS')
with a.execution():
    with a.phase('restore', 180):
        state, owner = a.resolve_remote_continuity()
        assert owner == (44169842563, 1, a.SOURCE_ID)
        assert len(a._SCANNED_HISTORY) == 45
        assert len(state['starts']) == 48
        assert not state['blocked'] and not state['in_flight']
        assert all(not state[k]['pending'] for k in ('physical','policy','logical'))
        assert state['legacy_429_history'] == 'unknown'
        assert state['legacy_hold_history'] == 'unlogged_fields_unknown'
print(json.dumps({'passed': True, 'production_attempts':45, 'retained_starts':48,
                  'publisher_requests':0, 'state_sha256':a.canonical_digest(state)}))
