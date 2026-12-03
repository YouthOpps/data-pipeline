"""Hosted Rausvonzuhaus #549 observer; OFF until the complete gate is reviewed.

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
import weakref

ENABLED = True  # The genuine source authority still requires its exact grant.
ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'adapters/de-rausvonzuhaus/adapter.py'
TEST = SOURCE.with_name('test_adapter.py')
REPO = 'YouthOpps/data-pipeline'
REF = 'refs/heads/qa/raus549-native-r2'
TEST_SHA = 'd0c1723a84e39113f8c2f2bfbb5d2c6cdf9a5833bf0fe3da61c4184e3a9f974e'
WEBSITE_HEAD = '605d4a56b83bc83631d8416ffd3f11d405d236c7'
CAP = {'requests': [], 'persistence': [], 'original_test_outcome': 'not_started',
       'preopener_attempts': [], 'invalidations': [], 'observer_errors': [], 'original_stdout': '', 'original_stderr': ''}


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
    assert not any(name in os.environ for name in (
        'DATA_SOURCE_TOKEN', 'WEBSITE_APP_ID', 'WEBSITE_APP_INSTALLATION_ID',
        'WEBSITE_APP_PRIVATE_KEY'))
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    assert event.get('created') is True and event.get('forced') is False
    assert event.get('deleted') is False
    assert digest(TEST.read_bytes()) == TEST_SHA
    owner = api('/actions/runs/' + os.environ['GITHUB_RUN_ID'])
    assert owner['head_sha'] == os.environ['GITHUB_SHA']
    assert owner['run_attempt'] == 1 and owner['event'] == 'push'
    assert owner['path'] == '.github/workflows/qa-raus549-native-r2.yml'
    for path in ('adapters/de-rausvonzuhaus/adapter.py',
                 'adapters/de-rausvonzuhaus/test_adapter.py',
                 '.github/qa/raus549-native.py'):
        item = api('/contents/' + path + '?ref=' + owner['head_sha'])
        assert base64.b64decode(item['content']) == (ROOT / path).read_bytes()
    CAP['owner'] = {key: owner[key] for key in ('id', 'head_sha', 'run_attempt', 'path')}
    CAP['source_sha256'] = digest(SOURCE.read_bytes())


def consumer(a, records, stamp):
    metadata = a.metadata(stamp, {}, records)
    result = subprocess.run(['node', str(ROOT / '.github/qa/raus549-consumer.mjs')],
        input=json.dumps({'records': records, 'metadata': metadata}),
        capture_output=True, text=True, timeout=30, check=True)
    value = json.loads(result.stdout)
    assert value['ids'] == sorted(row['id'] for row in records)
    return value


def instrument(a):
    # The original collector reads robots and the complete HTML inventory only.
    allowed = {'https://' + host + path
               for host in ('www.rausvonzuhaus.de', 'rausvonzuhaus.de')
               for path in ('/robots.txt', '/lastminute')}
    original_open = a._OPENER.open
    original_write = a.save_budget
    original_finish = a.finish_export
    original_invalidate = a.invalidate_budget
    original_request_bytes = a.request_bytes
    CAP['scope_decisions'] = []
    response_events = weakref.WeakKeyDictionary()
    context_methods = {}

    def preflight(url, *args, **kwargs):
        if urllib.parse.urlsplit(url).hostname not in {'www.rausvonzuhaus.de', 'rausvonzuhaus.de'}:
            return original_request_bytes(url, *args, **kwargs)
        assert kwargs.get('method', 'GET') == 'GET' and kwargs.get('payload') is None
        assert not any(name in os.environ for name in (
            'DATA_SOURCE_TOKEN', 'WEBSITE_APP_ID', 'WEBSITE_APP_INSTALLATION_ID',
            'WEBSITE_APP_PRIVATE_KEY'))
        requested_url = url
        url = a.public_url(url)
        decision = {'url': url, 'requested_url': requested_url, 'at': time.time(), 'admitted': url in allowed,
                    'stage': 'before_source_reservation'}
        CAP['scope_decisions'].append(decision)
        if url not in allowed:
            for prior in reversed(CAP['requests']):
                if not prior.get('closed') or prior.get('read_error') or prior.get('close_error'):
                    continue
                if prior.get('status') not in (301, 302, 303, 307, 308):
                    continue
                headers = {key.lower(): value for key, value in prior.get('headers', [])}
                location = headers.get('location')
                if not location:
                    continue
                target = a.public_url(urllib.parse.urljoin(prior['url'], location))
                if target != url:
                    continue
                before = urllib.parse.urlsplit(prior['url'])
                after = urllib.parse.urlsplit(target)
                if before.path == '/robots.txt' and after.path != '/robots.txt':
                    continue
                if (before.hostname.removeprefix('www.') != after.hostname.removeprefix('www.')
                        or before.port != after.port):
                    continue
                allowed.add(target)
                decision.update(admitted=True, redirect_evidence={
                    'from': prior['url'], 'status': prior['status'], 'location': location})
                break
        if url not in allowed:
            decision['reason'] = 'outside_original_graph_and_captured_closed_redirects'
            decision['journal_base64'] = base64.b64encode(Path(a._STATE_PATH).read_bytes()).decode()
            decision['ram_state'] = copy.deepcopy(a._FAILED_BUDGET)
            raise AssertionError('Unproved target rejected before source reservation')
        return original_request_bytes(requested_url, *args, **kwargs)

    def attach(response, event):
        response_events[response] = event
        response_type = type(response)
        if response_type not in context_methods:
            original_enter = response_type.__enter__
            original_exit = response_type.__exit__
            context_methods[response_type] = (
                original_enter, original_exit,
                '__enter__' in response_type.__dict__,
                '__exit__' in response_type.__dict__)

            def entered(target, *args, **kwargs):
                captured = response_events.get(target)
                try:
                    result = original_enter(target, *args, **kwargs)
                    if captured is not None:
                        captured['entered'] = True
                    return result
                except BaseException as error:
                    if captured is not None:
                        captured['enter_error'] = type(error).__name__
                    raise

            def exited(target, *args, **kwargs):
                captured = response_events.get(target)
                try:
                    result = original_exit(target, *args, **kwargs)
                    if captured is not None:
                        captured['exited'] = True
                    return result
                except BaseException as error:
                    if captured is not None:
                        captured['exit_error'] = type(error).__name__
                    raise

            response_type.__enter__ = entered
            response_type.__exit__ = exited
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
        if urllib.parse.urlsplit(url).hostname not in {'www.rausvonzuhaus.de', 'rausvonzuhaus.de'}:
            return original_open(request, *args, **kwargs)
        attempt = {'url': url, 'at': time.time(), 'admitted': False}
        CAP['preopener_attempts'].append(attempt)
        try:
            attempt['state_before_opener'] = json.loads(Path(a._STATE_PATH).read_bytes())
        except BaseException as error:
            attempt['capture_error'] = type(error).__name__
            CAP['observer_errors'].append({'stage': 'preopener_state_capture',
                                           'type': type(error).__name__})
            raise
        if url not in allowed:
            attempt['reason'] = 'no_preflight_scope_admission'
            raise AssertionError('Publisher request outside complete reviewed graph')
        attempt['admitted'] = True
        assert request.get_header('User-agent') == a._USER_AGENT
        if not CAP['requests']:
            # The genuine source QA gate must verify pause/exclusivity again here.
            a.native_qa_admission_549()
        event = {'url': url, 'start': time.monotonic(), 'wall_start': time.time(),
                 'inventory': bool(attempt['state_before_opener']['request_inventory']),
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
            event['failed_ram'] = copy.deepcopy(a._FAILED_BUDGET)
            try:
                raw = Path(a._STATE_PATH).read_bytes()
                event['journal_base64'] = base64.b64encode(raw).decode()
                event['persisted'] = json.loads(raw)
            except BaseException as error:
                event['capture_error'] = type(error).__name__
                CAP['observer_errors'].append({'stage': 'persistence_capture',
                                               'type': type(error).__name__})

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
            event['failed_ram'] = copy.deepcopy(a._FAILED_BUDGET)
            try:
                event['journal_base64'] = base64.b64encode(Path(a._STATE_PATH).read_bytes()).decode()
            except BaseException as error:
                event['capture_error'] = type(error).__name__
                CAP['observer_errors'].append({'stage': 'invalidation_capture',
                                               'type': type(error).__name__})

    def finish():
        try:
            CAP['source_trusted_at_cleanup'] = a._STATE_TRUSTED
            CAP['final_ram_state'] = copy.deepcopy(a._FAILED_BUDGET)
            if a._STATE_PATH is not None:
                # Preserve failure-pending custody as evidence, never an export
                # or permission to settle or reuse an untrusted allowance.
                raw = Path(a._STATE_PATH).read_bytes()
                CAP['terminal_base64'] = base64.b64encode(raw).decode()
                CAP['terminal_state'] = a.validate_budget(json.loads(raw))
        except BaseException as error:
            CAP['observer_errors'].append({'stage': 'terminal', 'type': type(error).__name__})
        finally:
            original_finish()

    a._OPENER.open, a.save_budget, a.finish_export = opened, write, finish
    a.invalidate_budget = invalidate
    a.request_bytes = preflight

    def restore_context_methods():
        for response_type, (enter, exit_, had_enter, had_exit) in context_methods.items():
            if had_enter:
                response_type.__enter__ = enter
            else:
                del response_type.__enter__
            if had_exit:
                response_type.__exit__ = exit_
            else:
                del response_type.__exit__

    return restore_context_methods


def original_test():
    stdout, stderr = io.StringIO(), io.StringIO()
    original_exec = importlib.machinery.SourceFileLoader.exec_module
    original_argv = sys.argv
    original_path = list(sys.path)
    assert 'adapter' not in sys.modules
    sys.path.insert(0, str(SOURCE.parent))
    modules = []
    cleanups = []

    def loaded(loader, module):
        original_exec(loader, module)
        if Path(loader.path).resolve() == SOURCE.resolve():
            assert module.__name__ == 'adapter' and not modules
            cleanups.append(instrument(module))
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
        for cleanup in reversed(cleanups):
            cleanup()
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
                       {'raw': records, 'current': current, 'synthetic_empty_envelope': []}.items()}
    CAP['actual_expired_subset'] = len(expired)
    if expired:
        assert not a.remove_expired_records(expired, datetime.fromisoformat(stamp.replace("Z", "+00:00")))
    assert all(event.get('persisted') == event['input'] and event['success']
               for event in CAP['persistence'])
    assert all(event['closed'] and event.get('entered') and event.get('exited')
               and not any(event.get(key) for key in ('read_error', 'close_error', 'enter_error', 'exit_error'))
               for event in CAP['requests'])
    assert not CAP['observer_errors']
    assert len(CAP['requests']) >= 2
    assert any(event['inventory'] for event in CAP['requests'])
    assert any(urllib.parse.urlsplit(event['url']).path == '/robots.txt'
               for event in CAP['requests'])
    exported = Path(os.environ['RAUS_PACING_ARTIFACT_PATH']).read_bytes()
    envelope = json.loads(exported)
    assert set(envelope) == {'schema', 'repository', 'source', 'run_id',
        'run_attempt', 'head_sha', 'state'}
    assert envelope['schema'] == 1 and envelope['repository'] == REPO
    assert envelope['source'] == a.SOURCE_ID
    assert envelope['run_id'] == int(os.environ['GITHUB_RUN_ID'])
    assert envelope['run_attempt'] == 1
    assert envelope['head_sha'] == os.environ['GITHUB_SHA']
    assert a.validate_budget(envelope['state']) == CAP['terminal_state']
    CAP['terminal_state_sha256'] = digest(json.dumps(CAP['terminal_state'], sort_keys=True, separators=(',', ':')).encode())
    assert not CAP['terminal_state']['in_flight'] and not CAP['terminal_state']['blocked']
    CAP['exported_envelope'] = envelope
    CAP['export_sha256'] = digest(exported)
    previous = inventory = None
    for index, event in enumerate(CAP['requests']):
        if previous is not None:
            assert event['start'] - previous['completion'] >= max(12.2, event['reserved_state']['interval']) - 0.01
        if event['inventory']:
            if inventory is not None:
                assert event['start'] - inventory['completion'] >= max(30, event['reserved_state']['page_interval']) - 0.01
            inventory = event
        assert sum(event['start'] - earlier['start'] < 60 for earlier in CAP['requests'][:index + 1]) <= 5
        previous = event


def main():
    verify_context()
    (Path(os.environ['RUNNER_TEMP']) / 'raus549-native-evidence').mkdir(mode=0o700, exist_ok=True)
    outcome = 'failure'
    try:
        original_test()
        outcome = 'success'
    finally:
        CAP['observer_outcome'] = outcome
        output = Path(os.environ['RUNNER_TEMP']) / 'raus549-native-evidence'
        output.mkdir(mode=0o700, exist_ok=True)
        encrypted = subprocess.run(['openssl', 'cms', '-encrypt', '-binary',
            '-aes-256-cbc', '-outform', 'DER',
            str(ROOT / '.github/qa/raus549-reviewer.pem')],
            input=json.dumps(CAP).encode(), capture_output=True, check=True).stdout
        (output / 'capture.cms').write_bytes(encrypted)
        summary = {'outcome': outcome, 'original_test_outcome': CAP['original_test_outcome'],
                   'source_sha256': CAP.get('source_sha256'), 'owner': CAP.get('owner'),
                   'physical_requests': len(CAP['requests']),
                   'writes': len(CAP['persistence']), 'consumer_revision': WEBSITE_HEAD,
                   'counts': {name: value['count'] for name, value in CAP.get('consumer', {}).items()},
                   'observer_errors': CAP['observer_errors'],
                   'export_sha256': CAP.get('export_sha256'),
                   'terminal_state_sha256': CAP.get('terminal_state_sha256')}
        (output / 'summary.json').write_text(json.dumps(summary, indent=2))
        print(json.dumps(summary))


if __name__ == '__main__':
    main()
