"""Synthetic observer consumer readiness only; no source access."""
import copy,datetime,hashlib,importlib.util,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
P=Path(sys.argv[1]).resolve();spec=importlib.util.spec_from_file_location('pladis540_readiness',P);a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
now=datetime.datetime.now(datetime.timezone.utc);stamp=now.isoformat()
job={'@type':'JobPosting','identifier':{'value':'JR999999'},'title':'Synthetic Graduate Intern','hiringOrganization':{'name':'Synthetic employer'},'description':'Synthetic observer readiness fixture, not a publisher record.','jobLocation':{'address':{'addressCountry':'United Kingdom','addressLocality':'London'}},'datePosted':'2026-01-01'}
text='<script type="application/ld+json">'+json.dumps(job)+'</script><script>postingAvailable: true</script>'
_,record=a.parse_job(text,a.ORIGIN+'/pladis_Careers/job/London/Synthetic-Graduate-Intern_JR999999',stamp);a.validate_records([record]);cases=[]
for mode in ('raw','current','empty','expired','wrong_source','wrong_record'):
 rows=[] if mode=='empty' else [copy.deepcopy(record)]
 if mode=='current':rows=a.successful_refresh(rows,rows,now);assert len(rows)==1
 if mode=='expired':rows[0]['deadline']='2020-01-01';rows=a.successful_refresh(rows,rows,now);assert rows==[]
 meta=a.metadata(rows,stamp)
 if mode=='wrong_source':meta['source']='other'
 if mode=='wrong_record':rows[0]['source']='other'
 result=subprocess.run(['node',str(ROOT/'consumer.mjs')],input=json.dumps({'records':rows,'metadata':meta}),capture_output=True,text=True,timeout=60)
 assert (result.returncode==0)==(not mode.startswith('wrong_')),result.stderr
 if result.returncode==0:assert json.loads(result.stdout)['ids']==sorted(r['id'] for r in rows)
 cases.append({'case':mode,'accepted':result.returncode==0,'input_records':len(rows),'synthetic':True})
report={'source_sha256':hashlib.sha256(P.read_bytes()).hexdigest(),'consumer_revision':subprocess.check_output(['git','-C',str(ROOT/'website'),'rev-parse','HEAD'],text=True).strip(),'cases':cases,'publisher_requests':0}
print(json.dumps(report))
