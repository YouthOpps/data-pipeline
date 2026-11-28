"""Capture one official news response with the original ONEK transport."""
import contextlib
import io
import unittest
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.parse

sys.path.insert(0, str(Path('adapters/cy-onek-youth-funds').resolve()))
import adapter as a

REPO = 'YouthOpps/data-pipeline'
BRANCH = 'qa/517-onek-native-500'
BASE = '12bed101d0c39b88f8f502467c85374bc7990c58'
OWNER = (46163023286, 1, a.SOURCE_ID, '7b907a918cf5ba6ff8ee0865e4ba47574bc6a57e')
ARTIFACT = 15270174803
DIGEST = 'sha256:5462c751e64584951b882d6a88601e13ecba00191f314a1e401a6d3f0621ac00'
NEWS = a.WEBSITE_URL + 'nea-anakoinoseis/'
MAX_REQUESTS = 200
OUT = Path(os.environ['RUNNER_TEMP']) / 'onek517-evidence'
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
    workflow = a.workflow_api('/actions/workflows/fetch-cy-onek-youth-funds.yml')
    check(workflow['id'] == a._WORKFLOW_ID and workflow['state'] == 'disabled_manually', 'production must be paused')
    run_id = int(os.environ['GITHUB_RUN_ID'])
    run = a.workflow_api(f'/actions/runs/{run_id}/attempts/1')
    check(run['head_sha'] == os.environ['GITHUB_SHA'] and run['head_branch'] == BRANCH
          and run['path'] == '.github/workflows/qa-onek517-native.yml'
          and run['event'] == 'push' and run['run_attempt'] == 1 and run['status'] == 'in_progress'
          and all(run[k]['full_name'] == REPO for k in ('repository', 'head_repository'))
          and all(run[k]['id'] == 12278069 for k in ('actor', 'triggering_actor')), 'unexpected research owner')
    history = a.workflow_api(f"/actions/workflows/{run['workflow_id']}/runs?per_page=2")
    check(history['total_count'] == 1 and [r['id'] for r in history['workflow_runs']] == [run_id], 'research is single use')
    latest = a.workflow_api('/actions/workflows/fetch-cy-onek-youth-funds.yml/runs?per_page=1')['workflow_runs'][0]
    check(latest['id'] == OWNER[0] and latest['run_attempt'] == OWNER[1]
          and latest['head_sha'] == OWNER[3] and latest['status'] == 'completed', 'production owner moved')

def authorize():
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    head = os.environ['GITHUB_SHA']
    check(event.get('created') is True and event.get('before') == '0' * 40
          and event.get('after') == head and event.get('ref') == 'refs/heads/' + BRANCH
          and os.environ['GITHUB_RUN_ATTEMPT'] == '1' and not os.environ.get('DATA_SOURCE_TOKEN'), 'unexpected activation')
    check(subprocess.check_output(['git', 'rev-parse', 'HEAD^'], text=True).strip() == BASE, 'source base moved')
    grant = 'Approved ONEK original native retry test head ' + head
    comments = a.workflow_api('/issues/517/comments?per_page=100')
    check(any(c['user']['id'] == 12278069 and grant in c['body'].splitlines() for c in comments), 'missing independent exact review')
    authority()

def history():
    # The ordinary paused-maintenance inventory includes every production attempt.
    hosted = os.environ.pop('GITHUB_ACTIONS')
    try:
        latest = a.scan_family_history()
    finally:
        os.environ['GITHUB_ACTIONS'] = hosted
    check(latest == OWNER, 'latest complete production owner changed')
    artifacts = a.workflow_api(f'/actions/runs/{OWNER[0]}/artifacts')['artifacts']
    check(len(artifacts) == 1 and artifacts[0]['id'] == ARTIFACT
          and artifacts[0]['digest'] == DIGEST and not artifacts[0]['expired'], 'prior archive changed')
    return latest

def verify_records(records):
    stamp = a.datetime.now(a.timezone.utc).isoformat().replace('+00:00', 'Z')
    current = a.remove_expired_records(records, stamp)
    expired = [row for row in records if row not in current]
    empty = a.remove_expired_records(expired, stamp) if expired else []
    check(not empty, 'expired records remain')
    consumer = []
    for label, rows in [('raw', records), ('current', current), ('expired', empty)]:
        metadata = a.metadata(stamp, {}, rows, checked_at=stamp)
        response = subprocess.run(['node', str(ROOT / 'consumer.mjs')],
            input=json.dumps({'metadata': metadata, 'records': rows}).encode(), capture_output=True, check=True)
        consumer.append({'label': label, 'result': json.loads(response.stdout)})
    return current, consumer

def main():
    OUT.mkdir(mode=0o700)
    opener, save = a._OPENER.open, a.save_budget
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
        if parsed.hostname != 'youthfunds.onek.org.cy':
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
        check(len(receipts) < MAX_REQUESTS and request.get_header('User-agent') == a._USER_AGENT
              and (request.method == 'GET' or request.method == 'POST' and request.full_url == a.WEBSITE_URL + 'em-ajax/get_listings/'), 'unexpected publisher request')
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
        a.verify_journal()
        raw = os.pread(a._JOURNAL_FD, 16385, 0)
        check(json.loads(raw) == state, 'acknowledged state mismatch')
        states.append(json.loads(raw))
        persist('acknowledged-state.json', json.loads(raw))
        persist('state-history.json', states)
        return result

    a._OPENER.open = limited
    a.save_budget = observed
    a.workflow_mode_guard = authorize
    a.current_job_context = authority
    a.latest_family_run = history
    with a.execution():
        with a.phase('prepublication', a.COLLECTION_TIMEOUT):
            a.prepare_collection()
            import test_adapter
            captured = io.StringIO()
            with contextlib.redirect_stdout(captured):
                result = unittest.TextTestRunner(stream=sys.stderr).run(unittest.defaultTestLoader.loadTestsFromModule(test_adapter))
            check(result.wasSuccessful() and result.testsRun == 1, 'original native test failed')
            raw = captured.getvalue().encode()
            records = json.loads(raw)
            subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-aes256', '-outform', 'DER',
                            '-out', str(OUT / 'records.cms'), str(ROOT / 'reviewer.pem')], input=raw, check=True)
            current, consumer = verify_records(records)
            check(not states[-1]['in_flight'], 'unsettled terminal state')
            persist('assessment.json', {'source': a.SOURCE_ID, 'records': len(records),
                'current': len(current), 'requests': len(receipts), 'consumer': consumer})

if __name__ == '__main__':
    main()
