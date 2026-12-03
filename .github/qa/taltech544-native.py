"""OFF: exact original TalTech test observer; immutable bindings await review."""
import base64
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import time
import urllib.error
import urllib.parse

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'adapters/ee-taltech/adapter.py'
TEST = SOURCE.with_name('test_adapter.py')
SOURCE_SHA = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
TEST_SHA = '9507140f2842a9cc060ac8460633a970ecdf02b8114d8ac9eee5e88fd6d4a3b3'
LIVE = os.environ.get('GITHUB_REF') == 'refs/heads/qa/544-taltech-native-v1-live'
assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == SOURCE_SHA
assert hashlib.sha256(TEST.read_bytes()).hexdigest() == TEST_SHA
assert os.environ.get('GITHUB_ACTIONS') == 'true'
assert os.environ.get('GITHUB_REPOSITORY') == 'YouthOpps/data-pipeline'
assert os.environ.get('GITHUB_JOB') == 'native'
assert not os.environ.get('DATA_SOURCE_TOKEN')
assert os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
assert os.environ.get('GITHUB_EVENT_NAME') == 'push'
event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
assert event.get('created') is True and event.get('deleted') is False
assert event.get('forced') is False
spec = importlib.util.spec_from_file_location('adapter', SOURCE)
a = importlib.util.module_from_spec(spec)
spec.loader.exec_module(a)
assert a.SOURCE_ID == 'ee-taltech'
OUT = Path(os.environ['RUNNER_TEMP']) / 'taltech544-native-evidence'
OUT.mkdir(mode=0o700)
capture = {'adapter_sha256': SOURCE_SHA, 'test_sha256': TEST_SHA,
           'observer_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
           'identity': {k: os.environ[k] for k in ('GITHUB_REPOSITORY','GITHUB_REF',
             'GITHUB_SHA','GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT','GITHUB_JOB')},
           'requests': [], 'writes': [], 'original_test_outcome': 'not_started'}
allowed = {'https://taltech.ee/robots.txt', a.SOURCE_URL}
original_open = a._OPENER.open
original_write = a.write_budget
original_finish = a.journal_finish
original_execution = a.execution


def ram():
    return {name: copy.deepcopy(getattr(a, name)) for name in
            ('_LAST_KNOWN_STATE', '_STATE_TRUSTED', '_PUBLISHER_GATE_FAILED',
             '_GUARD_FATAL', '_SCANNED_INCOMING', '_RESTORED_LATEST')}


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
            self.event['ram_after_close'] = ram()


def observed_open(request, *args, **kwargs):
    url = request.full_url
    host = urllib.parse.urlsplit(url).hostname
    # GitHub metadata/archive transport remains original, not a source request.
    if host == 'api.github.com' or (host and host.endswith('.blob.core.windows.net')):
        return original_open(request, *args, **kwargs)
    if not LIVE or url not in allowed:
        raise AssertionError('Unreviewed outbound target: ' + url)
    assert request.get_header('User-agent') == a._USER_AGENT
    entry = {'url': url, 'start': time.time(), 'segments': [], 'closed': False,
             'inventory': bool(a._INVENTORY_ACTIVE), 'ram_before': ram()}
    capture['requests'].append(entry)
    try:
        try:
            response = original_open(request, *args, **kwargs)
        except urllib.error.HTTPError as error:
            response = error
        entry['status'] = response.status
        entry['headers'] = dict(response.headers)
        return Response(response, entry)
    except BaseException as error:
        entry['open_error'] = type(error).__name__
        entry['completed'] = time.time()
        raise


def observed_write(state):
    entry = {'requested': copy.deepcopy(state), 'at': time.time(), 'ram_before': ram()}
    capture['writes'].append(entry)
    try:
        result = original_write(state)
        raw = a.journal_read()
        entry['persisted_bytes'] = base64.b64encode(raw).decode()
        entry['persisted'] = json.loads(raw)
        return result
    except BaseException as error:
        entry['error'] = type(error).__name__
        raise
    finally:
        entry['ram_after'] = ram()


def observed_finish():
    # Capture under authentic held journal before original execution releases it.
    try:
        if (not a._RESTORED or not a._STATE_TRUSTED or a._GUARD_FATAL
                or a._PUBLISHER_GATE_FAILED or a._GUARD_FD is None
                or a._STATE_PARENT_FD is None or a._STATE_PATH is None):
            raise RuntimeError('Existing trusted terminal journal unavailable')
        # Verify existing descriptor before any lock acquisition; observation
        # cannot initialize a journal after failed startup or admission.
        a.journal_verify()
        with a.locked_budget():
            state = a.load_budget()
            raw = a.journal_read()
            assert json.loads(raw) == state
            capture['terminal_state'] = copy.deepcopy(state)
            capture['terminal_bytes'] = base64.b64encode(raw).decode()
    except BaseException as error:
        capture['terminal_error'] = type(error).__name__
    try:
        return original_finish()
    except BaseException as error:
        capture['finish_error'] = type(error).__name__
        raise
    finally:
        capture['terminal_ram'] = ram()


@contextlib.contextmanager
def observed_execution():
    with original_execution():
        try:
            yield
        finally:
            try:
                with a.phase('export', a.EXPORT_TIMEOUT):
                    a.export_family_artifact()
                artifact_path = Path(os.environ['TALTECH_PACING_ARTIFACT_PATH'])
                raw = artifact_path.read_bytes()
                capture['native_export_bytes'] = base64.b64encode(raw).decode()
                capture['native_export_sha256'] = hashlib.sha256(raw).hexdigest()
            except BaseException as error:
                capture['native_export_error'] = type(error).__name__
                raise


a.execution = observed_execution
a._OPENER.open = observed_open
a.write_budget = observed_write
a.journal_finish = observed_finish
failure = None
stdout = io.StringIO()
try:
    # Workflow executes the exact actual consumer readiness before this step.
    # Preflight remains non-publisher: native-mode restoration needs a separately
    # reviewed source admission and cannot be emulated by changing GITHUB_ACTIONS.
    if not LIVE:
        raise RuntimeError('OFF: preflight source custody admission pending review')
    sys.modules['adapter'] = a
    sys.path.insert(0, str(SOURCE.parent))
    sys.argv = [str(TEST)]
    assert sys.modules['adapter'].__file__ == str(SOURCE)
    capture['original_test_outcome'] = 'not_completed'
    try:
        with contextlib.redirect_stdout(stdout):
            try:
                runpy.run_path(str(TEST), run_name='__main__')
            except SystemExit as result:
                if result.code not in (None, 0):
                    capture['original_test_outcome'] = 'failure'
                    raise RuntimeError('Original unittest failed')
        capture['original_test_outcome'] = 'success'
    finally:
        capture['original_stdout'] = stdout.getvalue()
    records = json.loads(stdout.getvalue())
    a.validate_records(records)
    checked = a.utc_now()
    current = a.remove_expired_records(records, checked)
    cases = {'raw': records, 'current': current, 'empty': []}
    for name, rows in cases.items():
        directory = Path('/dev/shm/taltech544/native') / name / a.SOURCE_ID
        directory.mkdir(parents=True)
        (directory/'data.json').write_text(json.dumps(rows))
        (directory/'metadata.json').write_text(json.dumps(a.metadata(checked, {}, rows)))
    result = subprocess.run(['node', '.github/qa/taltech544-consumer.mjs', '--native'],
                            capture_output=True, text=True, check=True)
    capture['consumer_result'] = result.stdout
    capture['record_counts'] = {name: len(rows) for name, rows in cases.items()}
    assert records
    assert capture['terminal_state']['blocked'] is False
    assert capture['terminal_state']['in_flight'] is False
    exported = json.loads(base64.b64decode(capture['native_export_bytes']))
    assert exported['schema'] == 1 and exported['source'] == a.SOURCE_ID
    assert exported['repository'] == 'YouthOpps/data-pipeline'
    assert exported['run_id'] == int(os.environ['GITHUB_RUN_ID'])
    assert exported['run_attempt'] == 1 and exported['head_sha'] == os.environ['GITHUB_SHA']
    assert exported['adapter_sha256'] == SOURCE_SHA
    assert exported['state'] == capture['terminal_state']
    assert exported['state_sha256'] == hashlib.sha256(json.dumps(
        exported['state'], sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    assert {entry['url'] for entry in capture['requests']} == allowed
    assert len(capture['requests']) == len(allowed)
    assert all(entry['closed'] and entry['status'] == 200 and entry['segments']
               for entry in capture['requests'])
    for previous, following in zip(capture['requests'], capture['requests'][1:]):
        assert following['start'] - previous['completed'] >= max(
            12.2, previous['ram_after_close']['_LAST_KNOWN_STATE']['interval'],
            following['ram_before']['_LAST_KNOWN_STATE']['interval'])
    inventory = [entry for entry in capture['requests']
                 if entry['inventory'] and not entry['url'].endswith('/robots.txt')]
    for previous, following in zip(inventory, inventory[1:]):
        assert following['start'] - previous['completed'] >= max(
            30, previous['ram_after_close']['_LAST_KNOWN_STATE']['page_gap'],
            following['ram_before']['_LAST_KNOWN_STATE']['page_gap'])
    for index, entry in enumerate(capture['requests']):
        assert sum(entry['start'] - prior['start'] < 60
                   for prior in capture['requests'][:index + 1]) <= 5
    assert not capture.get('terminal_error') and not capture.get('finish_error')
    assert not capture.get('native_export_error') and capture.get('native_export_bytes')
    assert not a._GUARD_FATAL and not a._PUBLISHER_GATE_FAILED
    assert all(e.get('persisted') == e['requested'] for e in capture['writes'])
except BaseException as error:
    failure = error
    capture['observer_error'] = {'type': type(error).__name__, 'message': a.safe_error(error)}
finally:
    capture['original_stdout'] = stdout.getvalue()
    payload = json.dumps(capture, separators=(',', ':'), ensure_ascii=False).encode()
    encrypted = subprocess.run(['openssl','cms','-encrypt','-binary','-aes-256-cbc',
        '-outform','DER',str(ROOT/'.github/qa/taltech544-reviewer.pem')],
        input=payload, capture_output=True, check=True).stdout
    (OUT/'capture.cms').write_bytes(encrypted)
    receipts = [{k: v for k, v in e.items() if k in
                 {'url','start','completed','closed','status','open_error','read_error','close_error'}} |
                {'bytes': sum(len(base64.b64decode(x)) for x in e['segments'])}
                for e in capture['requests']]
    report = {'identity': capture['identity'], 'source_sha256': SOURCE_SHA,
              'original_test_outcome': capture['original_test_outcome'],
              'outcome': 'failure' if failure else 'success', 'receipts': receipts,
              'writes': len(capture['writes']), 'record_counts': capture.get('record_counts'),
              'terminal_available': 'terminal_bytes' in capture,
              'terminal_sha256': hashlib.sha256(base64.b64decode(capture['terminal_bytes'])).hexdigest()
                 if 'terminal_bytes' in capture else None}
    (OUT/'receipts.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
if failure:
    raise failure
