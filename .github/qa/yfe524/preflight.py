"""Exercise real state restoration with publisher transport prohibited."""
import json
import os
from pathlib import Path
import sys
import urllib.parse
sys.path.insert(0,str(Path('.github/qa/yfe524').resolve()))
import capture as c

a=c.a
# These coordination callbacks are inert only in this publisher-free control.
c.authority=lambda:None
original_open=a._OPENER.open
requests=[]
def no_publisher(request,**kwargs):
    if urllib.parse.urlsplit(request.full_url).hostname in {'youthforeurope.eu','www.youthforeurope.eu'}:
        raise AssertionError('publisher access prohibited in preflight')
    requests.append(request.full_url.split('?')[0])
    return original_open(request,**kwargs)
a._OPENER.open=no_publisher
a.latest_family_run=c.history
with a.execution():
    with a.phase('restore-preflight',600):
        a.prepare_collection()
        with a.locked_budget():
            state=a.load_budget()
        assert a._STATE_TRUSTED and not a._GUARD_FATAL and not state['blocked']
        assert state['legacy_429_history']=='unknown'
        assert state['interval']==12.2 and state['page_gap']==30
        assert state['completed']==1795876235.2975886
        assert state['starts']==[1795876234.6859934]
        assert state['inventory_completed']==1795793884.7934208
        assert state['observed_429_since_transition']==0
        print(json.dumps({'genuine_archive':c.ARTIFACT,'restored':True,'publisher_requests':0,'state':state}))
