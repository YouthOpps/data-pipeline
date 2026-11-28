import ast,copy,hashlib,importlib.util,json,pathlib,sys,zipfile
sys.dont_write_bytecode=True
root=pathlib.Path(sys.argv[1]);ev=root/'qa/yfe524/evidence'
spec=importlib.util.spec_from_file_location('a',root/'adapters/youth-for-europe/adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
with zipfile.ZipFile(root/'qa/yfe524/prior.zip') as z:old=json.loads(z.read(z.namelist()[0]))['state']
rows=json.loads((ev/'state-history.json').read_text());receipts=json.loads((ev/'requests.json').read_text());allstates=[old,json.load(open(root/'qa/yfe524/robots-state.json')),json.load(open(root/'qa/yfe524/inventory-state.json'))]+rows
carried=a.YFE_ROBOTS_RESEARCH_HANDOFF
assert carried['starts']==sorted(set(t for s in allstates for t in s['starts'])|{r['started_wall'] for r in receipts})
for k in ('interval','until','page_gap','completed','inventory_completed','observed_429_since_transition','rate_limit_until','observed_at'):
 assert carried[k]>=max(s[k] for s in allstates)
assert carried['blocked']==any(s['blocked'] for s in allstates)
assert carried['legacy_429_history']=='unknown'
api={
 '/actions/workflows/433880139':'workflow.json',
 '/actions/workflows/433880139/runs?per_page=100':'history.json',
 '/actions/runs/46166570202/attempts/1':'run.json',
 '/actions/runs/46166570202/attempts/1/jobs?per_page=100':'jobs.json',
 '/actions/runs/46166570202/artifacts?per_page=100':'artifacts.json',
}
objects={p:json.loads((ev/name).read_text()) for p,name in api.items()}
a.workflow_api=lambda p:copy.deepcopy(objects[p]);owner=(46164935314,1,a.SOURCE_ID)
a._ATTEMPT_HEADS[owner[:2]]='95d5622369c5cbaf4c2edc4950b54c911fe6f3a4'
result=a.robots_research_handoff(owner,old)
for k in carried:
 if k!='observed_at':assert result[k]==carried[k],k
assert old['completed']==1795883345.4345636
checks=1
for path,key,value in [
 ('/actions/workflows/433880139','state','active'),
 ('/actions/workflows/433880139/runs?per_page=100','total_count',2),
 ('/actions/runs/46166570202/attempts/1','head_sha','0'*40),
 ('/actions/runs/46166570202/attempts/1','conclusion','failure'),
 ('/actions/runs/46166570202/attempts/1/jobs?per_page=100','total_count',0),
 ('/actions/runs/46166570202/artifacts?per_page=100','total_count',0),
]:
 prior=objects[path][key];objects[path][key]=value
 try:a.robots_research_handoff(owner,old)
 except a.AdapterError:pass
 else:raise AssertionError((path,key))
 objects[path][key]=prior;checks+=1
prior=objects['/actions/runs/46166570202/artifacts?per_page=100']['artifacts'][0]['digest']
objects['/actions/runs/46166570202/artifacts?per_page=100']['artifacts'][0]['digest']='sha256:'+'0'*64
try:a.robots_research_handoff(owner,old)
except a.AdapterError:pass
else:raise AssertionError('digest')
objects['/actions/runs/46166570202/artifacts?per_page=100']['artifacts'][0]['digest']=prior;checks+=1
later=(999999999,1,a.SOURCE_ID);a._ATTEMPT_HEADS[later[:2]]='a'*40
a.capacity_immutable_file=lambda *_:(root/'adapters/youth-for-europe/adapter.py').read_text()
assert a.robots_research_handoff(later,result)==result;checks+=1
bad=dict(result,interval=12.19)
try:a.robots_research_handoff(later,bad)
except a.AdapterError:pass
else:raise AssertionError('lost constraint')
checks+=1
a.capacity_immutable_file=lambda *_:'YFE_ROBOTS_RESEARCH_HANDOFF = {}'
try:a.robots_research_handoff(later,result)
except a.AdapterError:pass
else:raise AssertionError('lost marker')
checks+=1
# Retained genuine robots body is replayed only to the original parser.
a.fetch_source=lambda _: (ev/'robots-body.bin').read_text();a._ROBOTS_CACHE.clear()
assert a.check_robots(a.SOURCE_URL)==12.2;checks+=1
a.fetch_source=lambda _:'<html><title>Transient error</title></html>';a._ROBOTS_CACHE.clear()
try:a.check_robots(a.SOURCE_URL)
except a.AdapterError as e:assert 'kind=HTML' in str(e) and 'sha256=' in str(e)
else:raise AssertionError('invalid policy accepted')
checks+=1
print(json.dumps({'checks':checks,'actual_state_MAX_and_union':True,'genuine_robots_parser':True,'invalid_policy_still_rejected':True}))

old={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((root/'qa/yfe524/original.py').read_text()).body if isinstance(n,ast.FunctionDef)}
new={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((root/'adapters/youth-for-europe/adapter.py').read_text()).body if isinstance(n,ast.FunctionDef)}
assert {k for k in old if old[k]!=new[k]}=={'robots_research_handoff'}
print(json.dumps({'complete_native_collector_unchanged':True}))
