"""Inspect official news discovery and the two observed catalogue changes."""
import hashlib
import json
from pathlib import Path
import sys
import urllib.parse
sys.path.insert(0, '/src/adapters/pl-frse')
import adapter as a
urls = [
 'https://www.frse.org.pl/aktualnosci',
 'https://www.frse.org.pl/aktualnosci/konkurs%C2%A0nasz-projekt-etwinning-2027',
 'https://www.frse.org.pl/aktualnosci/skillspoland-2026-za-nami-poznaj-laureatow',
]
approved = set(urls + ['https://www.frse.org.pl/robots.txt'])
wire = a._OPENER.open
def scoped(request, *args, **kwargs):
    if urllib.parse.urlsplit(request.full_url).hostname in a._PUBLISHER_HOSTS and request.full_url not in approved:
        raise a.AdapterError('Research redirect outside exact approved routes', 'access')
    return wire(request, *args, **kwargs)
a._OPENER.open = scoped
facts = []
with a.execution(), a.phase('prepublication', 800):
    a.prepare_collection()
    for url in urls:
        doc = a.read_html(url, inventory=url == urls[0])
        main = a.one(a.nodes(doc, 'main'), 'main')
        facts.append({'url':url, 'pagination_attributes':[{k:n.attrs[k] for k in ('data-page','data-pagescount') if k in n.attrs} for n in doc.walk() if any(k in n.attrs for k in ('data-page','data-pagescount'))],
          'classes':sorted({n.attrs.get('class','') for n in main.walk() if n.attrs.get('class')}),
          'links':[{'text':n.text()[:90], 'href':n.attrs['href']} for n in a.nodes(main,'a') if n.attrs.get('href') and (n.attrs['href'].startswith('/aktualnosci') or 'page' in n.attrs['href'])],
          'heading':[n.text()[:150] for n in main.walk() if n.tag in ('h1','h2')],
          'dates':[n.text() for n in main.walk() if n.tag == 'time'],
          'body_sha256':hashlib.sha256(main.text().encode()).hexdigest()})
        Path('/ram/facts.json').write_text(json.dumps(facts, ensure_ascii=False))
print('Exact three-page research complete; full responses encrypted for independent review.')
