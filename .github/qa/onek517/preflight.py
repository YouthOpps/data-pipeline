"""Exercise original preparation with a genuine archive and no publisher access."""
import json
import os
import urllib.parse
import capture as c

a = c.a
opener = a._OPENER.open

def infrastructure_only(request, **kwargs):
    parsed = urllib.parse.urlsplit(request.full_url)
    c.check(parsed.scheme == 'https' and (parsed.hostname == 'api.github.com' or
            parsed.hostname.endswith(('.blob.core.windows.net', '.actions.githubusercontent.com'))),
            'publisher access forbidden in preflight')
    return opener(request, **kwargs)

a._OPENER.open = infrastructure_only
# This private source-free probe exercises the exact original preparation logic.
# Authentication itself is independently inspected on the one-shot capture workflow.
a.workflow_mode_guard = lambda: None
a.current_job_context = lambda: None
a.latest_family_run = c.history
with a.execution():
    with a.phase('prepublication', 600):
        a.prepare_collection()
        with a.locked_budget():
            state = a.load_budget()
        c.check(a._STATE_TRUSTED and a._RESTORED and not state['in_flight'] and not state['blocked'], 'preparation failed')
        c.check(state['interval'] >= 12.2 and state['page_interval'] >= 30, 'pacing weakened')
        c.check(state['legacy_rate_history_unknown'], 'ancestry changed')
        print('PASS original prepare_collection with genuine latest owner, trusted state, preserved limits and no publisher access')

import copy
approval = json.loads(os.environ['ONEK_PACING_MAINTENANCE'])
assert len(approval['state']['starts']) == 234
held = copy.deepcopy(state)
held['blocked'] = True
held['not_before'] += 3600
held['interval'] = 24.4
held['page_interval'] = 60
combined = a.production_maintenance_state(held)
assert combined['blocked'] and combined['not_before'] >= held['not_before']
assert combined['interval'] >= 24.4 and combined['page_interval'] >= 60
assert set(approval['state']['starts']) <= set(combined['starts'])
invalid = copy.deepcopy(approval)
invalid['evidence'] = 'https://github.com/YouthOpps/data-pipeline/issues/517#issuecomment-1'
os.environ['ONEK_PACING_MAINTENANCE'] = json.dumps(invalid)
try:
    a.production_maintenance_state(state)
except a.AdapterError:
    pass
else:
    raise AssertionError('Unreviewed evidence accepted')
print('PASS full234 starts, stronger hold/gaps/embargo preserved, wrong evidence rejected')
