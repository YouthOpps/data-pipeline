"""Capture the complete original native collection with the original Youth for Europe transport."""
import hashlib
import contextlib
import io
import tempfile
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.parse

sys.path.insert(0, str(Path('adapters/youth-for-europe').resolve()))
import adapter as a

REPO = 'YouthOpps/data-pipeline'
BRANCH = 'qa/524-yfe-complete-capture'
BASE = '3f10aee86b7b08feacddeb33634e7f4abe5fbbdf'
OWNER = (46164935314, 1, a.SOURCE_ID, '95d5622369c5cbaf4c2edc4950b54c911fe6f3a4')
ARTIFACT = 15270749662
DIGEST = 'sha256:a52913c45c7b4b94fcccbcdcc7541085ebbbf3da2a6142830b3185a8abee4290'
ALLOWED_DETAILS = set()
MAX_PAGES = 1
OUT = Path(os.environ['RUNNER_TEMP']) / 'yfe524-evidence'
ROOT = Path(__file__).resolve().parent
receipts = []
states = []

def check(ok, message):
    if not ok:
        raise RuntimeError(message)

def persist(name, value):
    target = OUT / name
    temporary = target.with_suffix('.tmp')
    with temporary.open('w') as stream:
        json.dump(value, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(target)
    descriptor = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)

def authority():
    workflow = a.workflow_api('/actions/workflows/fetch-youth-for-europe.yml')
    check(workflow['id'] == 384792184 and workflow['state'] == 'disabled_manually', 'production must be paused')
    run_id = int(os.environ['GITHUB_RUN_ID'])
    run = a.workflow_api(f'/actions/runs/{run_id}/attempts/1')
    check(run['head_sha'] == os.environ['GITHUB_SHA'] and run['head_branch'] == BRANCH
          and run['path'] == '.github/workflows/qa-yfe524-complete.yml'
          and run['event'] == 'push' and run['run_attempt'] == 1 and run['status'] == 'in_progress'
          and all(run[k]['full_name'] == REPO for k in ('repository', 'head_repository'))
          and all(run[k]['id'] == 12278069 for k in ('actor', 'triggering_actor')), 'unexpected research owner')
    history = a.workflow_api(f"/actions/workflows/{run['workflow_id']}/runs?per_page=2")
    check(history['total_count'] == 1 and [r['id'] for r in history['workflow_runs']] == [run_id], 'research is single use')
    latest = a.workflow_api('/actions/workflows/fetch-youth-for-europe.yml/runs?per_page=1')['workflow_runs'][0]
    check(latest['id'] == OWNER[0] and latest['run_attempt'] == OWNER[1]
          and latest['head_sha'] == OWNER[3] and latest['status'] == 'completed', 'production owner moved')

def previous_research():
    workflow = a.workflow_api('/actions/workflows/433873033')
    check(workflow['state'] == 'disabled_manually' and workflow['path'] == '.github/workflows/qa-yfe524-inventory.yml', 'prior research not retired')
    run = a.workflow_api('/actions/runs/46165764915/attempts/1')
    check(run['head_sha'] == '2412b0cf1c1a13b7b9f88e3ed83900ecb5fdc785' and run['conclusion'] == 'success'
          and run['status'] == 'completed' and run['run_attempt'] == 1
          and run['workflow_id'] == 433873033 and run['head_branch'] == 'qa/524-yfe-inventory-capture', 'prior research differs')
    history = a.workflow_api('/actions/workflows/433873033/runs?per_page=100')
    check(history['total_count'] == 1 and len(history['workflow_runs']) == 1 and history['workflow_runs'][0]['id'] == run['id'], 'prior research history changed')
    artifacts = a.workflow_api('/actions/runs/46165764915/artifacts')['artifacts']
    check(len(artifacts) == 1 and artifacts[0]['id'] == 15271019596 and not artifacts[0]['expired']
          and artifacts[0]['digest'] == 'sha256:9d1a2a4d25adf0ea22f74b6933320ffef85367f1a544744465681b3a1281f860', 'prior research archive differs')


def authorize():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    head = os.environ['GITHUB_SHA']
    check(event.get('created') is True and event.get('before') == '0' * 40
          and event.get('after') == head and event.get('ref') == 'refs/heads/' + BRANCH
          and os.environ['GITHUB_RUN_ATTEMPT'] == '1' and not os.environ.get('DATA_SOURCE_TOKEN'), 'unexpected activation')
    check(subprocess.check_output(['git', 'rev-parse', 'HEAD^'], text=True).strip() == BASE, 'source base moved')
    grant = 'Approved Youth for Europe complete capture head ' + head
    comments = a.workflow_api('/issues/524/comments?per_page=100')
    check(any(c['user']['id'] == 12278069 and grant in c['body'].splitlines() for c in comments), 'missing independent exact review')
    authority()
    previous_research()

def history():
    authority()
    candidates, seen, total = [], set(), None
    path = '/actions/workflows/fetch-youth-for-europe.yml/runs'
    for page in range(1, 101):
        result = a.workflow_api(path + f'?per_page=100&page={page}')
        count, runs = result['total_count'], result['workflow_runs']
        check(type(count) is int and isinstance(runs, list) and
              (total is None or count == total), 'unstable source history')
        total = count
        for run in runs:
            check(run['id'] not in seen and run['status'] == 'completed', 'duplicate/active source')
            seen.add(run['id'])
            for attempt in range(1, run['run_attempt'] + 1):
                detail = a.workflow_api(f"/actions/runs/{run['id']}/attempts/{attempt}")
                candidates.append(a.completed_identity(detail))
        if len(seen) == total:
            break
        check(len(runs) == 100 and len(seen) < total, 'incomplete source history')
    else:
        raise RuntimeError('history bound')
    ordered = sorted(candidates)
    check(ordered and (len(ordered) == 1 or ordered[-1][0] != ordered[-2][0]), 'ambiguous latest owner')
    latest = ordered[-1][2:]
    check(latest == OWNER[:3] and a._ATTEMPT_HEADS[latest[:2]] == OWNER[3], 'latest source changed')
    artifacts = a.workflow_api(f'/actions/runs/{OWNER[0]}/artifacts')['artifacts']
    check(len(artifacts) == 1 and artifacts[0]['id'] == ARTIFACT
          and artifacts[0]['digest'] == DIGEST and not artifacts[0]['expired'], 'prior archive changed')
    return latest


def main():
    OUT.mkdir(mode=0o700)
    baseline = json.loads(Path('data-source/datas/youth-for-europe/data.json').read_bytes())
    consumer(baseline, 'previous')
    consumer(a.remove_expired_records(baseline, a.utc_now()), 'previous-filtered')
    consumer([], 'previous-empty')
    try:
        consumer(baseline, 'wrong-source', source='incorrect-source')
    except subprocess.CalledProcessError:
        pass
    else:
        raise RuntimeError('consumer wrapper accepted wrong source')
    opener, save = a._OPENER.open, a.write_budget
    artifact_destinations = set()

    class Response:
        def __init__(self, response, row):
            self.response, self.row = response, row
        def __getattr__(self, name):
            return getattr(self.response, name)
        def __enter__(self):
            self.response.__enter__()
            return self
        def seal(self, body, suffix):
            encrypted = OUT / (str(len(receipts)) + '-' + suffix + '.cms')
            payload = json.dumps({'url': self.row['url'], 'status': self.response.status,
                                  'headers': list(self.response.headers.items()), 'body_hex': body.hex()}).encode()
            subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-aes256', '-outform', 'DER',
                            '-out', str(encrypted), str(ROOT / 'reviewer.pem')], input=payload, check=True)
            with encrypted.open('rb') as stream:
                os.fsync(stream.fileno())
            self.row[suffix + '_sha256'] = hashlib.sha256(body).hexdigest()
            self.row[suffix + '_bytes'] = len(body)
            persist('requests.json', receipts)
        def read(self, size=-1):
            try:
                body = self.response.read(size)
            except BaseException as error:
                partial = error.partial if isinstance(error, http.client.IncompleteRead) else b''
                self.row['read_error'] = type(error).__name__
                self.seal(partial, 'partial')
                raise
            self.seal(body, 'body')
            return body
        def __exit__(self, *exc):
            try:
                result = self.response.__exit__(*exc)
            except BaseException as error:
                self.row['close_error'] = type(error).__name__
                raise
            else:
                self.row['closed'] = True
                return result
            finally:
                self.row['completed_wall'] = time.time()
                self.row['completed_monotonic'] = time.monotonic()
                if exc[0]:
                    self.row['assessment_error'] = exc[0].__name__
                persist('requests.json', receipts)

    def limited(request, **kwargs):
        parsed = urllib.parse.urlsplit(request.full_url)
        if parsed.hostname != 'youthforeurope.eu':
            check(parsed.scheme == 'https' and not parsed.username and not parsed.password and not parsed.port
                  and (request.full_url in artifact_destinations or
                       parsed.hostname == 'api.github.com' and parsed.path.startswith('/repos/' + REPO + '/')),
                  'unreviewed infrastructure destination')
            try:
                response = opener(request, **kwargs)
            except urllib.error.HTTPError as error:
                response = error
            if request.full_url == a._WORKFLOW_GITHUB + f'/actions/artifacts/{ARTIFACT}/zip' and response.status == 302:
                artifact_destinations.add(response.headers.get('Location', ''))
            return response
        query = urllib.parse.parse_qs(parsed.query)
        inventory = (parsed.path == '/explore/' and query.get('type') == ['general']
                     and query.get('sort') == ['latest'] and set(query) == {'type','sort','pg'}
                     and len(query['pg']) == 1 and query['pg'][0].isdigit()
                     and 1 <= int(query['pg'][0]) <= MAX_PAGES)
        permitted = (request.full_url == 'https://youthforeurope.eu/robots.txt'
                     or request.full_url in ALLOWED_DETAILS or inventory)
        check(permitted and parsed.scheme == 'https' and not parsed.username and not parsed.password
              and not parsed.port and not parsed.fragment and request.method == 'GET'
              and request.get_header('User-agent') == a._USER_AGENT, 'unexpected publisher request')
        authority()
        row = {'url': request.full_url}
        receipts.append(row)
        persist('requests.json', receipts)
        row['started_wall'], row['started_monotonic'] = time.time(), time.monotonic()
        try:
            response = opener(request, **kwargs)
        except urllib.error.HTTPError as error:
            response = error
        except BaseException as error:
            row['open_error'] = type(error).__name__
            persist('requests.json', receipts)
            raise
        row['status'] = response.status
        persist('requests.json', receipts)
        observed_response = Response(response, row)
        observed_response.seal(b'', 'headers')
        return observed_response

    def observed(state):
        result = save(state)
        a.journal_verify()
        raw = os.pread(a._GUARD_FD, 16385, 0)
        check(json.loads(raw) == state, 'acknowledged state mismatch')
        states.append(json.loads(raw))
        persist('acknowledged-state.json', json.loads(raw))
        persist('state-history.json', states)
        return result

    a._OPENER.open = limited
    a.write_budget = observed
    a.latest_family_run = history
    original_explore = a.explore_page
    def explore(*args, **kwargs):
        global MAX_PAGES
        result = original_explore(*args, **kwargs)
        MAX_PAGES = result[1]['max_num_pages']
        ALLOWED_DETAILS.update(card['url'] for card in result[2].values())
        return result
    a.explore_page = explore
    original_collect = a.collect
    collected = []
    def collect():
        result = original_collect()
        collected[:] = result
        subprocess.run(['openssl','cms','-encrypt','-binary','-aes256','-outform','DER',
                        '-out',str(OUT/'native-records.cms'),str(ROOT/'reviewer.pem')],
                       input=json.dumps(result).encode(),check=True)
        return result
    a.collect = collect
    import test_adapter
    with a.execution():
        with a.phase('research-restore', 600):
            authorize()
            previous_research()
            a.prepare_collection()
            carried = a.validate_budget(json.loads((ROOT / 'carried-state.json').read_bytes()))
            with a.locked_budget():
                a.write_budget(a.merge_budget(a.load_budget(), carried))
        try:
            with contextlib.redirect_stdout(io.StringIO()) as captured:
                test_adapter.LiveAdapterTest('test_live_collection').test_live_collection()
            check(json.loads(captured.getvalue()) == collected, 'complete native stdout differs')
            with a.phase('consumer', 120):
                filtered = a.remove_expired_records(collected, a.utc_now())
                consumer(collected, 'raw')
                consumer(filtered, 'filtered')
                consumer([], 'empty')
                persist('assessment.json', {'native_success': True, 'raw': len(collected), 'filtered': len(filtered)})
        except BaseException as error:
            persist('assessment.json', {'native_success': False, 'error': str(error)[:500]})
            raise


def consumer(records, name, source=None):
    source = source or a.SOURCE_ID
    with tempfile.TemporaryDirectory(prefix='yfe524-consumer-',dir='/dev/shm') as directory:
        folder = Path(directory) / source
        folder.mkdir()
        (folder / 'data.json').write_text(json.dumps(records))
        (folder / 'metadata.json').write_text(json.dumps(a.metadata(a.utc_now(), {}, records)))
        expected = sorted(record['id'] for record in records)
        module = Path('website/scripts/data.mjs').resolve().as_uri()
        program = ("import {loadData} from " + json.dumps(module) + ";"
                   "const d=await loadData(process.argv[1]);"
                   "if(d.sources.length!==1||d.sources[0].source!==process.argv[3])throw Error('consumer source mismatch');"
                   "const ids=d.opportunities.map(r=>r.id).sort();"
                   "if(JSON.stringify(ids)!==process.argv[2])throw Error('consumer IDs mismatch');")
        subprocess.run(['node','--input-type=module','-e',program,str(folder.parent),
                        json.dumps(expected,separators=(',',':')),a.SOURCE_ID],check=True,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE)


if __name__ == '__main__':
    main()
