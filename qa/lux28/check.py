import ast, copy, hashlib, importlib.util, io, json, pathlib, sys, zipfile
sys.dont_write_bytecode=True
# Private inert controls have no hosted publishing identity or credentials.
# All HTTP is replaced below before the sole retained-ZIP decoder call.
import os
os.environ.pop("GITHUB_ACTIONS", None)
root=pathlib.Path(sys.argv[1]);spec=importlib.util.spec_from_file_location('adapter',root/'adapters/lu-luxembourg-cooperation/adapter.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
pins=json.load(open(root/'qa/lux28/pins.json'))
archive=pathlib.Path(root/'qa/lux28/predecessor.zip').read_bytes()
assert hashlib.sha256(archive).hexdigest()==a._PRETRANSPORT_ARTIFACT[1].split(':')[1]
with zipfile.ZipFile(io.BytesIO(archive)) as z: state=json.loads(z.read(z.namelist()[0]))['state']
art={'id':a._PRETRANSPORT_ARTIFACT[0],'digest':a._PRETRANSPORT_ARTIFACT[1]}
out=a.preserve_pretransport_bounds(a._PRETRANSPORT_PREDECESSOR,art,state)
assert out==a.preserve_pretransport_bounds(a._PRETRANSPORT_PREDECESSOR,art,state)
assert out['starts']==state['starts']
for key in state:
 if key not in ('observed_at','until'): assert out[key]==state[key],key
assert out['until']>=state['until'] and out['observed_at']>=state['observed_at']
assert state['until']==1795670260.6832273
cases=1
for identity,p in pins.items():
 job=p['jobs'][0]
 run={'id':int(identity),'run_attempt':1,'head_sha':p['head'],'conclusion':'failure','status':'completed','workflow_id':a._LEGACY_PROTOCOL_PINS['workflow_id'],'path':a._LEGACY_PROTOCOL_PINS['workflow_path'],'repository':{'full_name':'YouthOpps/data-pipeline'},'head_repository':{'full_name':'YouthOpps/data-pipeline'},'head_branch':'main'}
 def api(path):
  if '/jobs?' in path:return {'jobs':copy.deepcopy(p['jobs']),'total_count':len(p['jobs'])}
  if '/artifacts?' in path:return {'artifacts':[],'total_count':0}
  raise AssertionError(path)
 a.workflow_api=api
 assert a.reviewed_pretransport_failure(run);cases+=1
 for field,value in [('run_attempt',2),('head_sha','0'*40),('conclusion','success'),('status','in_progress'),('head_branch','other')]:
  changed={**run,field:value}
  try:a.reviewed_pretransport_failure(changed)
  except a.AdapterError:pass
  else:raise AssertionError(field)
  cases+=1
 a.workflow_api=lambda path: {'jobs':p['jobs'],'total_count':len(p['jobs'])} if '/jobs?' in path else {'artifacts':[{}],'total_count':1}
 try:a.reviewed_pretransport_failure(run)
 except a.AdapterError:pass
 else:raise AssertionError('new artifact')
 cases+=1
assert not a.reviewed_pretransport_failure({'id':999999})
try:a.preserve_pretransport_bounds(a._PRETRANSPORT_PREDECESSOR,{**art,'id':1},state)
except a.AdapterError:pass
else:raise AssertionError('artifact mismatch')
cases+=2
# Replay the actual unchanged authenticated ZIP decoder with retained bytes.
def inert_http(url, **kwargs):
 if url.startswith(a._WORKFLOW_GITHUB):return 302, {'Location':'https://retained.example.org/archive'}, b''
 assert url=='https://retained.example.org/archive'
 return 200, {}, archive
a.http_bytes=inert_http
assert a.download_inert_artifact((45760153863,1,a.SOURCE_ID),art['id'],art['digest'])==out
cases+=1
# Only history/restoration helpers changed; preserve the complete collector.
base=(root/'qa/lux28/original.py').read_text()
old={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(base).body if isinstance(n,ast.FunctionDef)}
new={n.name:ast.dump(n,include_attributes=False) for n in ast.parse((root/'adapters/lu-luxembourg-cooperation/adapter.py').read_text()).body if isinstance(n,ast.FunctionDef)}
allowed={'protocol_fresh_history','scan_family_history','download_inert_artifact'}
assert {k for k in old if old[k]!=new[k]}==allowed
print(json.dumps({'checks':cases,'genuine_predecessor':True,'deterministic_bounds':True,'collector_ast_unchanged':True}))
# Both original selectors use genuine retained metadata; coordination-only stubs
# make this an inert private check, never an authorization for publisher access.
api_data=json.load(open(root/'qa/lux28/api.json'))
workflow_path='/actions/workflows/'+a._LEGACY_PROTOCOL_PINS['workflow_file']
runs=[api_data[f'/actions/runs/{n}/attempts/1'] for n in (46109196673,45944321543,45760153863)]
def history_api(path):
 if path==workflow_path:return {**api_data[path],'state':'disabled_manually'}
 if path.startswith(workflow_path+'/runs?'):return {'workflow_runs':copy.deepcopy(runs),'total_count':len(runs)}
 return copy.deepcopy(api_data[path])
a.workflow_api=history_api
a.protocol_purpose=lambda:'local'
a.protocol_approval=lambda purpose:None
a.current_run_identity=lambda:(99999999999,1)
assert a.protocol_fresh_history()[0][1:3]==(45760153863,1)
assert a.scan_family_history()==(45760153863,1,a.SOURCE_ID)
# A new unreviewed failed owner must prevent the known predecessor recovery.
extra=copy.deepcopy(runs[0]);extra['id']=99999999998
jobs=copy.deepcopy(api_data['/actions/runs/46109196673/attempts/1/jobs?per_page=100'])
for j in jobs['jobs']:j['run_id']=extra['id'];j['completed_at']='2026-11-28T05:48:56Z'
api_data[f"/actions/runs/{extra['id']}/attempts/1"]=extra
api_data[f"/actions/runs/{extra['id']}/attempts/1/jobs?per_page=100"]=jobs
api_data[f"/actions/runs/{extra['id']}/artifacts?per_page=100"]={'total_count':0,'artifacts':[]}
runs.insert(0,extra)
try:a.protocol_fresh_history()
except a.AdapterError as e:assert str(e)=='Newest protocol artifact required'
else:raise AssertionError('unreviewed owner')
assert a.scan_family_history()[0]==extra['id']
print(json.dumps({'selector_controls':4,'newer_unreviewed_owner_retained':True}))
