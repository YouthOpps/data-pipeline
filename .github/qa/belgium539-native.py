"""Bounded official cycle research using the actual source and owned state."""
import base64
import copy
import hashlib
import importlib.util
import contextlib
import io
import runpy
import json
import os
import stat
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'adapters/be-fulbright-belgium-luxembourg/adapter.py'
SOURCE_SHA = 'fa66a0c16e2ccc467b5c1b673d4707377d72cca2d6c4e5ba9458f7761c2a7136'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
spec = importlib.util.spec_from_file_location('adapter', SOURCE)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
TEST = SOURCE.with_name('test_adapter.py')
assert hashlib.sha256(TEST.read_bytes()).hexdigest() == '4ffede7e5ea5588f414f9521ac4f2c026091db26b7661bf7be142de69b67e4d2'
REPO = 'YouthOpps/data-pipeline'
WORKFLOW = 385542555
OWNER = 46822535639
HEAD = '345d1569b0963a906aaf9a671cecd62c3a4acd04'
ARTIFACT = 15576471833
ZIP_SHA = 'a659c83a6e3dd0f7511a16686abe01bdc6cb7a69966386a03c487c29a25cfe62'
LIVE = os.environ.get('GITHUB_REF') == 'refs/heads/qa/539-belgium-native-r2-live'
assert os.environ.get('GITHUB_REPOSITORY') == REPO
assert not os.environ.get('DATA_SOURCE_TOKEN')
if LIVE:
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    assert os.environ['GITHUB_EVENT_NAME'] == 'push'
    assert os.environ['GITHUB_RUN_ATTEMPT'] == '1'
    assert event.get('created') is True and event.get('deleted') is False
    assert event.get('forced') is False
OUT = Path(os.environ['RUNNER_TEMP']) / 'belgium539-native-evidence'
OUT.mkdir(mode=0o700)


def api(path):
    request = urllib.request.Request('https://api.github.com/repos/' + REPO + path,
        headers={'Accept': 'application/vnd.github+json',
                 'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN']})
    with urllib.request.urlopen(request, timeout=30) as response:
        assert response.status == 200
        return json.load(response)


def coordination(require_pause):
    workflow = api('/actions/workflows/' + str(WORKFLOW))
    assert workflow['id'] == WORKFLOW
    assert workflow['path'] == '.github/workflows/fetch-' + a.SOURCE_ID + '.yml'
    if require_pause:
        assert workflow['state'] == 'disabled_manually'
    inventory = api('/actions/workflows/' + str(WORKFLOW) + '/runs?per_page=100')
    runs = inventory['workflow_runs']
    assert inventory['total_count'] == len(runs)
    assert runs and all(r['status'] == 'completed' for r in runs)
    assert runs[0]['id'] == OWNER and runs[0]['run_attempt'] == 1
    assert runs[0]['head_sha'] == HEAD
    assert all(r['updated_at'] <= runs[0]['updated_at'] for r in runs)
    return workflow


coordination(LIVE)
run = api('/actions/runs/' + str(OWNER))
identity = a.completed_attempt(run, (OWNER, 1), HEAD)
jobs = api('/actions/runs/' + str(OWNER) + '/attempts/1/jobs?per_page=100')
assert jobs['total_count'] == len(jobs['jobs']) == 1
job, = jobs['jobs']
assert (job['id'], job['run_id'], job['run_attempt'], job['head_sha']) == (143259549507, OWNER, 1, HEAD)
assert job['status'] == 'completed' and job['completed_at']
artifacts = api('/actions/runs/' + str(OWNER) + '/artifacts?per_page=100')['artifacts']
artifact, = [v for v in artifacts if v['id'] == ARTIFACT]
assert not artifact['expired']
assert artifact['name'] == 'fulbright-publisher-state-' + str(OWNER) + '-1'
assert artifact['workflow_run']['id'] == OWNER
assert artifact['digest'] == 'sha256:' + ZIP_SHA
incoming = a.download_publisher_artifact(identity, artifact)
a.validate_publisher_budget(incoming)
budget = a.merge_reviewed_maintenance_state(incoming)
budget['interval'] = max(budget['interval'], 12.2)
path = a.publisher_state_path()
with a.journal_acquire(path, initializing=True) as journal:
    a.save_budget(journal, budget)
a._PAGE_GAP = max(a._PAGE_GAP, budget['page_gap'])
initial_stat = os.lstat(path)
initial_identity = (initial_stat.st_dev, initial_stat.st_ino)

urls = ['https://www.fulbright.be/cookie-policy/', 'https://www.fulbright.be/grants-for-american-citizens/', 'https://www.fulbright.be/grants-for-american-citizens/eta/', 'https://www.fulbright.be/grants-for-american-citizens/inter-country/', 'https://www.fulbright.be/grants-for-american-citizens/scholars/', 'https://www.fulbright.be/grants-for-american-citizens/specialist-program/', 'https://www.fulbright.be/grants-for-american-citizens/students/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/fulbright-partner-awards/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/fulbright-partner-awards/harvard-boas-awards/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/graduate-studies-pre-doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/post-doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/teachers/', 'https://www.fulbright.be/privacy-policy/']
# Exact grant links extracted from the authenticated failed-native inventories.
# Keep the published canonical paths and the advertised ETA redirect entry.
discovered_frontier = ['https://www.fulbright.be/grants-for-american-citizens/eta', 'https://www.fulbright.be/grants-for-american-citizens/inter-country/', 'https://www.fulbright.be/grants-for-american-citizens/scholars/', 'https://www.fulbright.be/grants-for-american-citizens/specialist-program/', 'https://www.fulbright.be/grants-for-american-citizens/students/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/fulbright-partner-awards/harvard-boas-awards/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/graduate-studies-pre-doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/post-doctoral-research/', 'https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/teachers/']
urls.append(a.INCOMING + 'eta')
allowed = set(urls + [a.WEBSITE_URL + 'robots.txt'])
assert set(discovered_frontier) <= allowed
assert a.INCOMING + 'eta' in allowed and a.INCOMING + 'eta/' in allowed
assert a._REVIEWED_MAINTENANCE_SHA256 == 'c8d4908078614b0d9f88853f97737508b07e26903c101ee92d087851e4dda118'
capture = {'source_sha256': SOURCE_SHA, 'owner': OWNER, 'artifact': ARTIFACT,
           'input_state': incoming, 'restored_state': budget, 'requests': [], 'writes': [],
           'denied_before_opener': [], 'pages': {}}
original_open = a._OPENER.open
original_save = a.save_budget


class Response:
    def __init__(self, response, event):
        self.response, self.event = response, event

    def __getattr__(self, key):
        return getattr(self.response, key)

    def __enter__(self):
        self.response.__enter__()
        return self

    def read(self, *args):
        try:
            data = self.response.read(*args)
            self.event['segments'].append(base64.b64encode(data).decode())
            return data
        except BaseException as error:
            partial = getattr(error, 'partial', b'')
            if isinstance(partial, bytes) and partial:
                self.event['segments'].append(base64.b64encode(partial).decode())
            self.event['read_error'] = type(error).__name__
            raise

    def __exit__(self, *args):
        try:
            result = self.response.__exit__(*args)
            self.event['closed'] = True
            return result
        except BaseException as error:
            self.event['close_error'] = type(error).__name__
            raise
        finally:
            self.event['completed'] = time.time()


def observed_open(request, *args, **kwargs):
    url = request.full_url
    if urllib.parse.urlsplit(url).hostname not in {'www.fulbright.be', 'fulbright.be'}:
        return original_open(request, *args, **kwargs)
    if not LIVE or url not in allowed:
        capture['denied_before_opener'].append({'url': url, 'at': time.time()})
        raise AssertionError('Publisher URL is outside the reviewed native scope: ' + url)
    assert request.get_header('User-agent') == a._USER_AGENT
    if not capture['requests']:
        coordination(True)
    event = {'url': url, 'start': time.time(), 'segments': [], 'closed': False}
    capture['requests'].append(event)
    try:
        try:
            response = original_open(request, *args, **kwargs)
        except urllib.error.HTTPError as error:
            response = error
        event['status'] = response.status
        event['headers'] = dict(response.headers)
        return Response(response, event)
    except BaseException as error:
        event['open_error'] = type(error).__name__
        event['completed'] = time.time()
        raise


def observed_save(journal, value):
    event = {'requested': copy.deepcopy(value), 'at': time.time()}
    capture['writes'].append(event)
    try:
        result = original_save(journal, value)
        event['persisted'] = json.loads(os.pread(journal.fileno(), 65536, 0))
        return result
    except BaseException as error:
        event['error'] = type(error).__name__
        raise


a._OPENER.open = observed_open
a.save_budget = observed_save
failure = None
try:
    if LIVE:
        coordination(True)
        attempt = a.utc_now()
        stdout = io.StringIO()
        capture['original_test_outcome'] = 'not_completed'
        sys.modules['adapter'] = a
        sys.path.insert(0, str(SOURCE.parent))
        sys.argv = [str(TEST)]
        try:
            with contextlib.redirect_stdout(stdout):
                try:
                    runpy.run_path(str(TEST), run_name='__main__')
                except SystemExit as exit_status:
                    if exit_status.code not in (None, 0):
                        capture['original_test_outcome'] = 'failure'
                        raise RuntimeError('Original live test failed: ' + str(exit_status.code))
            capture['original_test_outcome'] = 'success'
        finally:
            capture['original_stdout'] = stdout.getvalue()
        records = json.loads(stdout.getvalue())
        a.validate_records(records)
        checked = a.utc_now()
        current = a.remove_expired_records(records, checked)
        assert records
        cases = {'raw': records, 'current': current, 'empty': []}
        for name, rows in cases.items():
            directory = Path('/dev/shm/belgium539/native') / name / a.SOURCE_ID
            directory.mkdir(parents=True)
            (directory / 'data.json').write_text(json.dumps(rows))
            (directory / 'metadata.json').write_text(json.dumps(a.metadata(attempt, {}, rows)))
        result = subprocess.run(['node', '.github/qa/belgium539-consumer.mjs', '--native'],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        capture['consumer_result'] = result.stdout
        capture['record_counts'] = {name: len(rows) for name, rows in cases.items()}
        print(result.stdout)
    else:
        print('No-publisher preflight passed actual owned decoder and research MAX handback.')
except BaseException as error:
    failure = error
    capture['error'] = {'type': type(error).__name__, 'message': a.safe_error(error)}
finally:
    terminal = None
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            info = os.fstat(descriptor)
            assert (info.st_dev, info.st_ino) == initial_identity
            assert stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            assert info.st_nlink == 1 and not info.st_mode & 0o077
            raw_terminal = os.read(descriptor, 65537)
            assert len(raw_terminal) <= 65536
            capture['terminal_bytes'] = base64.b64encode(raw_terminal).decode()
            capture['terminal_state'] = a.validate_publisher_budget(json.loads(raw_terminal))
            terminal = json.dumps(capture['terminal_state'], sort_keys=True, separators=(',', ':')).encode()
        finally:
            os.close(descriptor)
    except BaseException as error:
        capture['terminal_error'] = type(error).__name__
        failure = failure or error
    payload = json.dumps(capture, separators=(',', ':'), ensure_ascii=False).encode()
    encrypted = subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-aes-256-cbc',
        '-outform', 'DER', str(ROOT / '.github/qa/belgium539-reviewer.pem')],
        input=payload, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout
    (OUT / 'capture.cms').write_bytes(encrypted)
    if terminal is not None:
        (OUT / 'terminal-state.json').write_bytes(terminal)
    receipts = []
    for event in capture['requests']:
        body = b''.join(base64.b64decode(v) for v in event['segments'])
        receipts.append({k: v for k, v in event.items() if k not in {'segments', 'headers'}} |
                        {'body_sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)})
    result = {'source_sha256': SOURCE_SHA, 'owner': OWNER, 'artifact': ARTIFACT,
              'publisher_requests': len(receipts), 'receipts': receipts,
              'writes': len(capture['writes']), 'record_counts': capture.get('record_counts'),
              'original_test_outcome': capture.get('original_test_outcome'),
              'invalid_writes': sum(v.get('persisted') != v['requested'] for v in capture['writes']),
              'terminal_sha256': hashlib.sha256(terminal).hexdigest() if terminal is not None else None,
              'outcome': 'failure' if failure else 'success'}
    (OUT / 'receipts.json').write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
if failure:
    raise failure
if LIVE:
    assert capture['original_test_outcome'] == 'success'
    assert capture['record_counts']['raw'] > 0
    assert all(v['closed'] for v in capture['requests'])
    assert result['invalid_writes'] == 0
