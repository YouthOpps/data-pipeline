"""Hosted Fulbright Poland #542 observer; OFF until the complete gate is reviewed.

This draft never rewrites a run identity, restores a synthetic journal, or
replaces source admission. Only the source's genuine hosted QA gate may admit
the original collection. Complete evidence remains encrypted after execution.
"""
import base64
import contextlib
import copy
from datetime import datetime
import hashlib
import importlib.machinery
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
import urllib.request

ENABLED = True  # Source authority remains OFF until the independent grant.
ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'adapters/pl-fulbright-poland/adapter.py'
TEST = SOURCE.with_name('test_adapter.py')
REPO = 'YouthOpps/data-pipeline'
REF = 'refs/heads/qa/poland542-native'
TEST_SHA = '78fcfd737d0d6687f2985aff3792475b4a2dbd7e89ad91d3be25d38456678e45'
WEBSITE_HEAD = 'd98d52a8cb6c7fdec402a3a042b2d28c585a7f29'
CAP = {'requests': [], 'persistence': [], 'original_test_outcome': 'not_started',
       'invalidations': [], 'observer_errors': [], 'original_stdout': '', 'original_stderr': ''}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def api(route):
    request = urllib.request.Request('https://api.github.com/repos/' + REPO + route,
        headers={'Accept': 'application/vnd.github+json',
                 'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN']})
    with urllib.request.urlopen(request, timeout=30) as response:
        assert response.status == 200
        return json.load(response)


def verify_context():
    assert ENABLED, 'Draft OFF: hosted admission and handback not yet approved'
    assert os.environ['GITHUB_ACTIONS'] == 'true'
    assert os.environ['GITHUB_REPOSITORY'] == REPO
    assert os.environ['GITHUB_REF'] == REF
    assert os.environ['GITHUB_EVENT_NAME'] == 'push'
    assert os.environ['GITHUB_RUN_ATTEMPT'] == '1'
    assert not os.environ.get('DATA_SOURCE_TOKEN')
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    assert event.get('created') is True and event.get('forced') is False
    assert event.get('deleted') is False
    assert digest(TEST.read_bytes()) == TEST_SHA
    owner = api('/actions/runs/' + os.environ['GITHUB_RUN_ID'])
    assert owner['head_sha'] == os.environ['GITHUB_SHA']
    assert owner['run_attempt'] == 1 and owner['event'] == 'push'
    assert owner['path'] == '.github/workflows/qa-poland542-native.yml'
    for path in ('adapters/pl-fulbright-poland/adapter.py',
                 'adapters/pl-fulbright-poland/test_adapter.py',
                 '.github/qa/poland542-native.py'):
        item = api('/contents/' + path + '?ref=' + owner['head_sha'])
        assert base64.b64decode(item['content']) == (ROOT / path).read_bytes()
    CAP['owner'] = {key: owner[key] for key in ('id', 'head_sha', 'run_attempt', 'path')}
    CAP['source_sha256'] = digest(SOURCE.read_bytes())


def consumer(a, records, stamp):
    metadata = a.metadata(stamp, {}, records)
    result = subprocess.run(['node', str(ROOT / '.github/qa/poland542-consumer.mjs')],
        input=json.dumps({'records': records, 'metadata': metadata}),
        capture_output=True, text=True, timeout=30, check=True)
    value = json.loads(result.stdout)
    assert value['ids'] == sorted(row['id'] for row in records)
    return value


def instrument(a):
    # Exact complete collection graph from the actual adapter: no detail pages.
    paths = {'robots.txt', 'stypendia-do-usa/', 'amerykanie-w-polsce/'} | {path + '/' for path in a._LOCAL_PATHS}
    allowed = {'https://' + host + '/' + path for host in a._PUBLISHER_HOSTS for path in paths}
    original_open = a._OPENER.open
    original_write = a.write_budget
    original_finish = a.close_collection_lock
    original_invalidate = a.invalidate_failed_journal
    original_page = a.page
    CAP['logical_pages'] = []

    def page(url):
        value = original_page(url)
        CAP['logical_pages'].append(url)
        return value

    a.page = page

    def attach(response, event):
        event['status'] = response.status
        event['headers'] = list(response.headers.items())
        read, close = response.read, response.close

        def captured_read(*args, **kwargs):
            try:
                part = read(*args, **kwargs)
                event['segments'].append(base64.b64encode(part).decode())
                return part
            except BaseException as error:
                partial = getattr(error, 'partial', b'')
                if isinstance(partial, bytes) and partial:
                    event['segments'].append(base64.b64encode(partial).decode())
                event['read_error'] = type(error).__name__
                raise

        def captured_close(*args, **kwargs):
            try:
                result = close(*args, **kwargs)
                event['closed'] = True
                return result
            except BaseException as error:
                event['close_error'] = type(error).__name__
                raise
            finally:
                event.setdefault('completion', time.monotonic())
                event.setdefault('wall_completion', time.time())

        response.read, response.close = captured_read, captured_close

    def opened(request, *args, **kwargs):
        url = request.full_url
        if urllib.parse.urlsplit(url).hostname not in a._PUBLISHER_HOSTS:
            return original_open(request, *args, **kwargs)
        assert url in allowed, 'Publisher request outside complete reviewed graph'
        assert request.get_header('User-agent') == a._USER_AGENT
        if not CAP['requests']:
            # The genuine source QA gate must verify pause/exclusivity again here.
            a.native_qa_admission()
        event = {'url': url, 'start': time.monotonic(), 'wall_start': time.time(),
                 'inventory': bool(a._INVENTORY_ACTIVE) and
                     urllib.parse.urlsplit(url).path != '/robots.txt',
                 'request_headers': list(request.header_items()),
                 'segments': [], 'closed': False,
                 'reserved_state': json.loads(Path(a._STATE_PATH).read_bytes())}
        CAP['requests'].append(event)
        try:
            response = original_open(request, *args, **kwargs)
        except urllib.error.HTTPError as error:
            attach(error, event)
            raise
        except BaseException as error:
            event.update(open_error=type(error).__name__, completion=time.monotonic(),
                         wall_completion=time.time())
            raise
        attach(response, event)
        return response

    def write(state):
        event = {'input': copy.deepcopy(state), 'at': time.time(), 'success': False}
        CAP['persistence'].append(event)
        try:
            result = original_write(state)
            event['success'] = True
            return result
        except BaseException as error:
            event['error'] = type(error).__name__
            raise
        finally:
            event['failed_ram'] = copy.deepcopy(a._LAST_KNOWN_STATE)
            with contextlib.suppress(BaseException):
                raw = Path(a._STATE_PATH).read_bytes()
                event['journal_base64'] = base64.b64encode(raw).decode()
                event['persisted'] = json.loads(raw)

    def invalidate():
        event = {'at': time.time(), 'success': False}
        CAP['invalidations'].append(event)
        try:
            result = original_invalidate()
            event['success'] = True
            return result
        except BaseException as error:
            event['error'] = type(error).__name__
            raise
        finally:
            event['failed_ram'] = copy.deepcopy(a._LAST_KNOWN_STATE)
            with contextlib.suppress(BaseException):
                event['journal_base64'] = base64.b64encode(Path(a._STATE_PATH).read_bytes()).decode()

    def finish():
        try:
            if a._STATE_TRUSTED:
                # The original source QA finalizer exports before this cleanup.
                raw = Path(a._STATE_PATH).read_bytes()
                CAP['terminal_base64'] = base64.b64encode(raw).decode()
                CAP['terminal_state'] = a.validate_budget(json.loads(raw))
        except BaseException as error:
            CAP['observer_errors'].append({'stage': 'terminal', 'type': type(error).__name__})
        finally:
            original_finish()

    a._OPENER.open, a.write_budget, a.close_collection_lock = opened, write, finish
    a.invalidate_failed_journal = invalidate


def original_test():
    stdout, stderr = io.StringIO(), io.StringIO()
    original_exec = importlib.machinery.SourceFileLoader.exec_module
    original_argv = sys.argv
    original_path = list(sys.path)
    assert 'adapter' not in sys.modules
    sys.path.insert(0, str(SOURCE.parent))
    modules = []

    def loaded(loader, module):
        original_exec(loader, module)
        if Path(loader.path).resolve() == SOURCE.resolve():
            assert module.__name__ == 'adapter' and not modules
            instrument(module)
            modules.append(module)

    try:
        importlib.machinery.SourceFileLoader.exec_module = loaded
        sys.argv = [str(TEST)]
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            try:
                runpy.run_path(str(TEST), run_name='__main__')
            except SystemExit as result:
                if result.code not in (None, 0):
                    raise RuntimeError('Original test failed') from result
        assert len(modules) == 1
        CAP['original_test_outcome'] = 'success'
    except BaseException:
        CAP['original_test_outcome'] = 'failure'
        raise
    finally:
        importlib.machinery.SourceFileLoader.exec_module = original_exec
        sys.argv = original_argv
        sys.path[:] = original_path
        CAP['original_stdout'], CAP['original_stderr'] = stdout.getvalue(), stderr.getvalue()
    a = modules[0]
    records = json.loads(stdout.getvalue())
    a.validate_records(records)
    assert records
    stamp = a.utc_now()
    current = a.remove_expired_records(records, datetime.fromisoformat(stamp.replace("Z", "+00:00")))
    current_ids = {row['id'] for row in current}
    expired = [row for row in records if row['id'] not in current_ids]
    CAP['consumer'] = {name: consumer(a, rows, stamp) for name, rows in
                       {'raw': records, 'current': current, 'derived_empty': []}.items()}
    CAP['actual_expired_subset'] = len(expired)
    if expired:
        assert not a.remove_expired_records(expired, datetime.fromisoformat(stamp.replace("Z", "+00:00")))
    assert all(event.get('persisted') == event['input'] and event['success']
               for event in CAP['persistence'])
    assert all(event['closed'] for event in CAP['requests'])
    assert not CAP['observer_errors']
    expected_graph = [a.OUTGOING_URL, a.INCOMING_URL] + [a.WEBSITE_URL + path + '/' for path in sorted(a._LOCAL_PATHS)]
    assert CAP['logical_pages'] == expected_graph
    assert len(CAP['requests']) >= len(expected_graph) + 1
    assert set(expected_graph) <= {event['url'] for event in CAP['requests']}
    exported = Path(os.environ['PL_FULBRIGHT_PACING_ARTIFACT_PATH']).read_bytes()
    envelope = json.loads(exported)
    assert set(envelope) == {'schema', 'repository', 'source', 'run_id',
        'run_attempt', 'head_sha', 'adapter_sha256', 'state', 'state_sha256'}
    assert envelope['schema'] == 1 and envelope['repository'] == REPO
    assert envelope['source'] == a.SOURCE_ID
    assert envelope['run_id'] == int(os.environ['GITHUB_RUN_ID'])
    assert envelope['run_attempt'] == 1
    assert envelope['head_sha'] == os.environ['GITHUB_SHA']
    assert envelope['adapter_sha256'] == digest(SOURCE.read_bytes())
    assert a.validate_budget(envelope['state']) == CAP['terminal_state']
    assert envelope['state_sha256'] == digest(json.dumps(CAP['terminal_state'], sort_keys=True, separators=(',', ':')).encode())
    assert not CAP['terminal_state']['in_flight'] and not CAP['terminal_state']['blocked']
    CAP['exported_envelope'] = envelope
    CAP['export_sha256'] = digest(exported)
    previous = inventory = None
    for index, event in enumerate(CAP['requests']):
        if previous is not None:
            assert event['start'] - previous['completion'] >= max(12.2, event['reserved_state']['interval']) - 0.01
        if event['inventory']:
            if inventory is not None:
                assert event['start'] - inventory['completion'] >= max(30, event['reserved_state']['page_gap']) - 0.01
            inventory = event
        assert sum(event['start'] - earlier['start'] < 60 for earlier in CAP['requests'][:index + 1]) <= 5
        previous = event


def main():
    verify_context()
    (Path(os.environ['RUNNER_TEMP']) / 'poland542-native-evidence').mkdir(mode=0o700, exist_ok=True)
    outcome = 'failure'
    try:
        original_test()
        outcome = 'success'
    finally:
        CAP['observer_outcome'] = outcome
        output = Path(os.environ['RUNNER_TEMP']) / 'poland542-native-evidence'
        output.mkdir(mode=0o700, exist_ok=True)
        encrypted = subprocess.run(['openssl', 'cms', '-encrypt', '-binary',
            '-aes-256-cbc', '-outform', 'DER',
            str(ROOT / '.github/qa/poland542-reviewer.pem')],
            input=json.dumps(CAP).encode(), capture_output=True, check=True).stdout
        (output / 'capture.cms').write_bytes(encrypted)
        summary = {'outcome': outcome, 'original_test_outcome': CAP['original_test_outcome'],
                   'source_sha256': CAP.get('source_sha256'), 'owner': CAP.get('owner'),
                   'physical_requests': len(CAP['requests']),
                   'writes': len(CAP['persistence']), 'consumer_revision': WEBSITE_HEAD,
                   'counts': {name: value['count'] for name, value in CAP.get('consumer', {}).items()},
                   'observer_errors': CAP['observer_errors'],
                   'export_sha256': CAP.get('export_sha256'),
                   'terminal_state_sha256': CAP.get('exported_envelope', {}).get('state_sha256')}
        (output / 'summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary))


if __name__ == '__main__':
    main()
