"""Synthetic actual-function controls; no publisher requests or publication."""
import copy
import importlib.util
import json
from pathlib import Path
source=Path('adapters/be-fulbright-belgium-luxembourg/adapter.py')
spec=importlib.util.spec_from_file_location('adapter',source);a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
def denied(*args,**kwargs):raise AssertionError('Unexpected network')
a._OPENER.open=denied
assert a.current_cycle({'text':'2028-29 Application Call open until 1 December 2027'})==('2028-29',a.datetime.date(2027,12,1),False)
assert a.current_cycle({'text':'2027-28 Application Call Closed'})==('2027-28',None,True)
for text in ['2028-30 Application Call Closed','2028-29 Application Call Closed 2027-28 Application Call Closed','No current call']:
 try:a.current_cycle({'text':text})
 except a.AdapterError:pass
 else:raise AssertionError(text)
text='academic year of 2027-2028, you will need to apply for a grant between September 15 and December 1, 2026. December 1 at noon CET. CALL CLOSED'
assert a.commission_deadline({'text':text},'2027-28',None,True)=='2026-12-01T11:00:00.000Z'
opened=text.replace('CALL CLOSED','Start Application (2027-28)')
assert a.commission_deadline({'text':opened},'2027-28',a.datetime.date(2026,12,1))=='2026-12-01T11:00:00.000Z'
for value in [opened+' CALL CLOSED',opened+' Start Application (2028-29)',text.replace('2027-2028','2026-2027')]:
 try:a.commission_deadline({'text':value},'2027-28',None,True)
 except a.AdapterError:pass
 else:raise AssertionError('Conflicting labels/cohort accepted')
page={'native':'999999','title':'Synthetic readiness','url':a.SOURCE_URL+'graduate-studies-pre-doctoral-research/'}
base=a.datetime.datetime
class Frozen(base):
 reference=None
 @classmethod
 def now(cls,tz=None):return cls.reference.astimezone(tz) if tz else cls.reference.replace(tzinfo=None)
try:
 a.datetime.datetime=Frozen
 for hour,minute,second,status,count in [(11,59,59,'unknown',1),(12,0,0,'expired',0)]:
  Frozen.reference=base(2026,12,2,hour,minute,second,tzinfo=a.datetime.timezone.utc)
  record=a.application_state(a.funded_record(page,'999999','Synthetic readiness','scholarships','Synthetic consumer readiness.',['US'],['BE'],'2026-12-01','opportunity'),True)
  a.validate_records([record]);assert record['status']==status
  assert len(a.remove_expired_records([record],a.utc_now()))==count
finally:a.datetime.datetime=base
state=copy.deepcopy(a._REVIEWED_MAINTENANCE_STATE)
state.update(interval=40,page_gap=90,until=state['until']+60,blocked={'status':403,'path':'/retained'})
merged=a.merge_reviewed_maintenance_state(state)
assert merged['interval']==40 and merged['page_gap']==90 and merged['until']==state['until']
assert merged['blocked']==state['blocked'] and merged['research_history']==state['research_history']
record=a.funded_record(page,'999999','Synthetic readiness','scholarships','Synthetic consumer readiness.',['US'],['BE'])
a.validate_records([record])
for name,rows in {'positive':[record],'empty':[],'wrong-source':[{**record,'source':'incorrect-source'}]}.items():
 directory=Path('/dev/shm/belgium539/readiness')/name/a.SOURCE_ID;directory.mkdir(parents=True)
 (directory/'data.json').write_text(json.dumps(rows))
 (directory/'metadata.json').write_text(json.dumps(a.metadata(a.utc_now(),{},rows)))
print('Synthetic open/closed/cohort/UTC-12/closure/retained-MAX controls passed; no publisher access.')
