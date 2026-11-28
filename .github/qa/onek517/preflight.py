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
