"""Complete hosted pladis native observer; source admission is authoritative."""
import base64, contextlib, copy, datetime, hashlib, importlib.machinery, io, json, os
from pathlib import Path
import runpy, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'adapters/yildiz-pladis-careers/adapter.py'
TEST=SOURCE.with_name('test_adapter.py')
REF='refs/heads/qa/pladis540-native-capacity'
WEBSITE_HEAD='e399305b8e1db93891a0ecb76cc11bd8d3d7a6e9'
CAP={'requests':[],'persistence':[],'observer_errors':[], 'original_test_outcome':'not_started'}
def digest(raw):return hashlib.sha256(raw).hexdigest()
def api(path):
 request=urllib.request.Request('https://api.github.com/repos/YouthOpps/data-pipeline'+path,headers={'Accept':'application/vnd.github+json','Authorization':'Bearer '+os.environ['GITHUB_TOKEN']})
 with urllib.request.urlopen(request,timeout=30) as response:return json.load(response)
def context():
 assert os.environ['GITHUB_ACTIONS']=='true' and os.environ['GITHUB_REPOSITORY']=='YouthOpps/data-pipeline'
 assert os.environ['GITHUB_REF']==REF and os.environ['GITHUB_RUN_ATTEMPT']=='1' and os.environ['GITHUB_EVENT_NAME']=='push'
 assert not any(os.environ.get(k) for k in ('DATA_SOURCE_TOKEN','WEBSITE_APP_ID','WEBSITE_APP_INSTALLATION_ID','WEBSITE_APP_PRIVATE_KEY'))
 event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes());assert event['created'] and not event['forced'] and not event['deleted']
 owner=api('/actions/runs/'+os.environ['GITHUB_RUN_ID']);assert owner['head_sha']==os.environ['GITHUB_SHA'] and owner['run_attempt']==1 and owner['event']=='push'
 assert owner['path']=='.github/workflows/qa-pladis540-native-capacity.yml'
 for p in (SOURCE,TEST,Path(__file__).resolve(),ROOT/'qa/pladis540/consumer.mjs',ROOT/'qa/pladis540/reviewer.pem'):
  item=api('/contents/'+str(p.relative_to(ROOT))+'?ref='+owner['head_sha']);assert base64.b64decode(item['content'])==p.read_bytes()
 assert subprocess.check_output(['git','-C',str(ROOT/'qa/pladis540/website'),'rev-parse','HEAD'],text=True).strip()==WEBSITE_HEAD
 CAP.update(owner={k:owner[k] for k in ('id','head_sha','run_attempt','path')},source_sha256=digest(SOURCE.read_bytes()),test_sha256=digest(TEST.read_bytes()),observer_sha256=digest(Path(__file__).read_bytes()))
def consumer(a,records,stamp):
 result=subprocess.run(['node',str(ROOT/'qa/pladis540/consumer.mjs')],input=json.dumps({'records':records,'metadata':a.metadata(records,stamp)}),capture_output=True,text=True,timeout=60,check=True)
 value=json.loads(result.stdout);assert value['ids']==sorted(r['id'] for r in records);return value
def instrument(a):
 old_init=a.Transport.__init__;old_save=a.PrivateJournal.save;old_close=a.PrivateJournal.close
 def attach(response,event):
  event.update(status=response.status,headers=list(response.headers.items()))
  read,close=response.read,response.close
  def observed_read(*args,**kwargs):
   try:
    part=read(*args,**kwargs);event['segments'].append(base64.b64encode(part).decode());return part
   except BaseException as e:
    partial=getattr(e,'partial',b'')
    if isinstance(partial,bytes) and partial:event['segments'].append(base64.b64encode(partial).decode())
    event['read_error']=type(e).__name__;raise
  def observed_close(*args,**kwargs):
   try:
    value=close(*args,**kwargs);event['closed']=True;return value
   except BaseException as e:event['close_error']=type(e).__name__;raise
   finally:event.setdefault('completion',time.monotonic());event.setdefault('wall_completion',time.time())
  response.read,response.close=observed_read,observed_close
 def init(self,journal):
  old_init(self,journal)
  if journal is None:return
  opened=self.opener.open
  def observe(request,*args,**kwargs):
   state=journal.load()
   assert urllib.parse.urlsplit(request.full_url).netloc=='pladis.wd3.myworkdayjobs.com' and request.get_method()=='GET'
   assert request.get_header('User-agent')=='YouthOppsBot/1.0 (+https://youthopps.org/bot/)'
   assert state['pending'] and digest(SOURCE.read_bytes())==CAP['source_sha256']
   event={'url':request.full_url,'start':time.monotonic(),'wall_start':time.time(),'startup_until':self.startup_until,'inventory':request.full_url==a.SITEMAP,'request_headers':list(request.header_items()),'reserved_state':copy.deepcopy(state),'segments':[],'closed':False}
   CAP['requests'].append(event)
   try:response=opened(request,*args,**kwargs)
   except urllib.error.HTTPError as error:attach(error,event);raise
   except BaseException as error:event.update(open_error=type(error).__name__,completion=time.monotonic(),wall_completion=time.time());raise
   attach(response,event);return response
  self.opener.open=observe
 def save(self,state):
  event={'input':copy.deepcopy(state),'at':time.time(),'success':False};CAP['persistence'].append(event)
  try:value=old_save(self,state);event['success']=True;return value
  except BaseException as e:event['error']=type(e).__name__;raise
  finally:
   event['ram']=copy.deepcopy(state)
   try:
    size=os.fstat(self.fd).st_size;assert 0<=size<=1048576
    raw=os.pread(self.fd,size+1,0);assert len(raw)==size
    event['journal_base64']=base64.b64encode(raw).decode()
    if raw:event['persisted']=json.loads(raw)
   except BaseException as e:CAP['observer_errors'].append({'phase':'persistence_capture','type':type(e).__name__})
 def close(self):
  try:
   raw=self.read_raw();CAP['terminal_base64']=base64.b64encode(raw).decode();CAP['terminal_state']=a.validate(json.loads(raw))
  except BaseException as e:CAP['observer_errors'].append({'phase':'terminal_capture','type':type(e).__name__})
  finally:old_close(self)
 a.Transport.__init__,a.PrivateJournal.save,a.PrivateJournal.close=init,save,close

def original_test():
 stdout,stderr=io.StringIO(),io.StringIO();old_exec=importlib.machinery.SourceFileLoader.exec_module;old_path=list(sys.path);old_argv=sys.argv;modules=[]
 assert 'adapter' not in sys.modules
 def loaded(loader,module):
  old_exec(loader,module)
  if Path(loader.path).resolve()==SOURCE.resolve():
   assert not modules and module.__name__=='adapter';instrument(module);modules.append(module)
 try:
  importlib.machinery.SourceFileLoader.exec_module=loaded;sys.path.insert(0,str(SOURCE.parent));sys.argv=[str(TEST)]
  with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):runpy.run_path(str(TEST),run_name='__main__')
  CAP['original_test_outcome']='success'
 except BaseException:
  CAP['original_test_outcome']='failure';raise
 finally:
  importlib.machinery.SourceFileLoader.exec_module=old_exec;sys.path[:]=old_path;sys.argv=old_argv
  CAP.update(original_stdout=stdout.getvalue(),original_stderr=stderr.getvalue())
 a=modules[0];records=json.loads(stdout.getvalue());a.validate_records(records);assert records
 now=datetime.datetime.now(datetime.timezone.utc);current=a.successful_refresh(records,records,now)
 CAP['consumer']={name:consumer(a,rows,now.isoformat()) for name,rows in {'raw':records,'current':current,'synthetic_empty_envelope':[]}.items()};CAP['current_records']=current
 expired=[r for r in records if a.expired(r,now)];CAP['actual_expired_subset']=len(expired)
 if expired:
  derived=a.successful_refresh(expired,expired,now);assert not derived
  CAP['consumer']['derived_expired_empty']=consumer(a,derived,now.isoformat())
 assert all(e['success'] and e.get('persisted')==e['input'] for e in CAP['persistence'])
 assert not CAP['observer_errors'];assert all(e['closed'] for e in CAP['requests'])
 first_status=CAP['requests'][0]['status'];assert first_status==200 or (400<=first_status<500 and first_status!=429)
 assert all(e['status']==200 for e in CAP['requests'][1:])
 events=CAP['requests'];assert events[0]['url']==a.ORIGIN+'/robots.txt' and events[1]['url']==events[-1]['url']==a.SITEMAP
 body=lambda e:b''.join(base64.b64decode(x) for x in e['segments']).decode()
 urls=a.sitemap_urls(body(events[1]),CAP['terminal_state']);assert set(urls)==set(a.sitemap_urls(body(events[-1]),CAP['terminal_state']))=={e['url'] for e in events[2:-1]}
 assert len(urls)==len(events)-3
 for index,event in enumerate(events):
  assert event['start']>=event['startup_until']
  if index:assert event['start']-events[index-1]['completion']>=max(12.2,event['reserved_state']['interval'])-0.01
  assert sum(event['start']-prior['start']<60 for prior in events[:index+1])<=5
 assert events[-1]['start']-events[1]['completion']>=max(30,events[-1]['reserved_state']['page_interval'])-0.01
 envelope=json.loads(Path(os.environ['PLADIS_PACING_ARTIFACT_PATH']).read_bytes());assert envelope['state']==CAP['terminal_state'] and envelope['state_sha256']==a.digest(a.canonical(envelope['state']))
 assert envelope['run_id']==int(os.environ['GITHUB_RUN_ID']) and envelope['run_attempt']==1 and envelope['head_sha']==os.environ['GITHUB_SHA'] and envelope['adapter_sha256']==CAP['source_sha256']
 assert not envelope['state']['pending'] and not envelope['state']['events'];CAP['exported_envelope']=envelope

def main():
 outcome='failure'
 try:context();original_test();outcome='success'
 except BaseException as error:
  CAP['observer_exception']=type(error).__name__;raise
 finally:
  CAP['observer_outcome']=outcome
  output=Path(os.environ['RUNNER_TEMP'])/'pladis540-native-evidence';output.mkdir(mode=0o700,exist_ok=True)
  ciphertext=subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-cbc','-outform','DER',str(ROOT/'qa/pladis540/reviewer.pem')],input=json.dumps(CAP).encode(),capture_output=True,check=True).stdout
  (output/'capture.cms').write_bytes(ciphertext)
  summary={'outcome':outcome,'original_test_outcome':CAP['original_test_outcome'],'source_sha256':CAP.get('source_sha256'),'owner':CAP.get('owner'),'physical_requests':len(CAP['requests']),'writes':len(CAP['persistence']),'counts':{k:v['count'] for k,v in CAP.get('consumer',{}).items()},'consumer_revision':WEBSITE_HEAD,'observer_errors':CAP['observer_errors']}
  (output/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary))
if __name__=='__main__':main()
