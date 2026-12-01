"""Inert actual-function regression and consumer readiness, never publisher QA."""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path.cwd()/'adapters/pl-frse'))
import adapter as a
a.request_bytes=lambda *args,**kwargs: (_ for _ in ()).throw(AssertionError('Unexpected network'))
record=a.make_record('Synthetic readiness',a.SOURCE_URL+'aktualnosci/readiness',['competitions'],method='publisher-html',evidence=[a.SOURCE_URL])
a.validate_records([record])
assert a.known_news_candidates([record],{'news_revalidation_version':1})
for updates in [{'deadline':'2020-01-01'},{'application_closed':True}]:
 assert not a.known_news_candidates([{**record,**updates}],{'news_revalidation_version':1})
seen=[]
a.read_public_source_snapshot=lambda rev=None:(seen.append(rev) or ([record],{}))
assert a.known_news_candidates([], {}) and seen == [a._NEWS_RECOVERY_REVISION]
seen.clear();assert a.known_news_candidates([record],{'news_revalidation_version':1}) and not seen
class Frozen(datetime):
 hour=1
 @classmethod
 def now(cls,tz=None):
  return datetime(2030,1,2,cls.hour,tzinfo=timezone.utc).astimezone(tz)
a.datetime=Frozen
for phrase in ['Zapraszamy do udziału.','Zgłoszenia do konkursu przyjmujemy.','Zgłoś projekt.','Weź udział.']:
 content=a.document_root('<main><p>'+phrase+' Termin nadsyłania zgłoszeń upływa 1 stycznia 2030 r.</p></main>',complete=False)
 Frozen.hour=1;assert not a.results_only_news(record['url'],'Konkurs za nami',content)
 Frozen.hour=14;assert a.results_only_news(record['url'],'Konkurs za nami',content)
a.datetime=datetime
now=a.utc_now()
for name,records in {'positive':[record],'empty':[],'wrong_source':[{**record,'source':'wrong-source'}]}.items():
 p=Path('/dev/shm/frse537/readiness')/name/'pl-frse';p.mkdir(parents=True)
 (p/'data.json').write_text(json.dumps(records))
 (p/'metadata.json').write_text(json.dumps(a.metadata(now,{},records,checked_at=now)))
print('Synthetic actual-function controls passed; no publisher requests or publication.')
