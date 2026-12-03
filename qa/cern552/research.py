"""One reviewed two-request CERN inventory observation with original custody."""

import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path.cwd()
QA = ROOT / 'qa/cern552'
SCOPE_BYTES = (QA / 'scope.json').read_bytes()
SCOPE = json.loads(SCOPE_BYTES)
SOURCE = ROOT / 'adapters/cern-summer-studentships/adapter.py'
SOURCE_BYTES = SOURCE.read_bytes()
SPEC = importlib.util.spec_from_file_location('adapter', SOURCE)
A = importlib.util.module_from_spec(SPEC)
sys.modules['adapter'] = A
SPEC.loader.exec_module(A)


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    if isinstance(value, bytes):
        return {'base64': base64.b64encode(value).decode()}
    raise TypeError(type(value).__name__)


def normal_owner():
    workflow = A.workflow_definition()
    check(workflow['id'] == SCOPE['normal_workflow_id']
          and workflow['state'] == 'disabled_manually', 'Normal source not paused')
    rows = A.inventory(workflow['id'])
    check(len(rows) == SCOPE['normal_runs'], 'Normal chronology changed')
    completed = []
    for row in rows:
        A.verify_run(row, workflow['id'], row['id'], row['run_attempt'])
        check(row['status'] == 'completed', 'Another normal attempt exists')
        for attempt in range(1, row['run_attempt'] + 1):
            run, job = A.attempt_and_job(row, attempt, 'completed')
            completed.append((A.job_epoch(job['completed_at']), run))
    check(len({when for when, _ in completed}) == len(completed), 'Ambiguous completion order')
    owner = max(completed, key=lambda value: value[0])[1]
    check((owner['id'], owner['run_attempt'], owner['head_sha']) ==
          (SCOPE['prior_run'], 1, SCOPE['prior_head']), 'Latest owner changed')
    return owner


def bind():
    check(SCOPE['enabled'] is True, 'Research authority OFF')
    check(SCOPE['targets'] == [A.ROBOTS, A.ENTRY], 'Research request scope differs')
    check(datetime.now(timezone.utc) < datetime.fromisoformat(SCOPE['expires'].replace('Z', '+00:00')),
          'Research authority expired')
    check(not any(key in os.environ for key in
          ('DATA_SOURCE_TOKEN', 'WEBSITE_APP_ID', 'WEBSITE_APP_PRIVATE_KEY', 'WEBSITE_APP_INSTALLATION_ID')),
          'Publication authority forbidden')
    check(sha(SOURCE_BYTES) == SCOPE['source_sha256'] == A.source_sha(), 'Source changed')
    check(sha((QA / 'reviewer.pem').read_bytes()) == SCOPE['certificate_sha256'], 'Reviewer differs')
    head = os.environ.get('GITHUB_SHA', '')
    run_id = int(os.environ.get('GITHUB_RUN_ID', '0'))
    check(os.environ.get('GITHUB_ACTIONS') == 'true'
          and os.environ.get('GITHUB_REPOSITORY') == 'YouthOpps/data-pipeline'
          and os.environ.get('GITHUB_REF') == 'refs/heads/' + SCOPE['branch']
          and os.environ.get('GITHUB_RUN_ATTEMPT') == '1'
          and os.environ.get('GITHUB_EVENT_NAME') == 'push'
          and os.environ.get('GITHUB_JOB') == 'research'
          and os.environ.get('GITHUB_WORKFLOW_SHA') == head
          and os.environ.get('GITHUB_WORKFLOW_REF') ==
              'YouthOpps/data-pipeline/' + SCOPE['workflow'] + '@refs/heads/' + SCOPE['branch'],
          'Hosted identity differs')
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    check(event.get('created') is True and event.get('deleted') is False
          and event.get('before') == '0' * 40 and event.get('after') == head
          and event.get('ref') == 'refs/heads/' + SCOPE['branch']
          and event.get('repository', {}).get('full_name') == 'YouthOpps/data-pipeline'
          and event.get('sender', {}).get('id') == 12278069
          and event.get('sender', {}).get('type') == 'User',
          'One exact maintainer branch creation required')
    run = A.workflow_api(f'/actions/runs/{run_id}/attempts/1')
    expected = {'id': run_id, 'run_attempt': 1, 'head_sha': head,
                'head_branch': SCOPE['branch'], 'path': SCOPE['workflow'],
                'event': 'push', 'status': 'in_progress'}
    check(all(run.get(k) == v for k, v in expected.items()), 'Actual run differs')
    check(all((run.get(k, {}).get('id'), run.get(k, {}).get('type')) == (12278069, 'User')
              for k in ('actor', 'triggering_actor')), 'Run actor differs')
    check(all(run.get(k, {}).get('full_name') == 'YouthOpps/data-pipeline'
              for k in ('repository', 'head_repository')), 'Foreign repository')
    definition = A.workflow_api(f"/actions/workflows/{run['workflow_id']}")
    check(definition['path'] == SCOPE['workflow'] and definition['state'] == 'active', 'QA workflow differs')
    runs = A.workflow_api(f"/actions/workflows/{run['workflow_id']}/runs?per_page=2")
    check(runs['total_count'] == 1 and len(runs['workflow_runs']) == 1
          and runs['workflow_runs'][0]['id'] == run_id, 'Repeated research forbidden')
    jobs = A.workflow_api(f'/actions/runs/{run_id}/attempts/1/jobs?per_page=2')
    check(jobs['total_count'] == 1 and len(jobs['jobs']) == 1, 'Job cardinality differs')
    job = jobs['jobs'][0]
    check(all(job.get(k) == v for k, v in {'run_id': run_id, 'run_attempt': 1,
          'head_sha': head, 'head_branch': SCOPE['branch'], 'name': 'research', 'status': 'in_progress'}.items()),
          'Actual job differs')
    lines = [f'Approved CERN inventory research head {head}',
             f'CERN inventory research scope {sha(SCOPE_BYTES)}']
    grants = []
    comments = A.workflow_api('/issues/552/comments?per_page=100')
    check(len(comments) < 100, 'Approval inventory incomplete')
    for comment in comments:
        if all(line in comment.get('body', '').splitlines() for line in lines):
            check(comment.get('user', {}).get('id') == 12278069
                  and comment['created_at'] == comment['updated_at']
                  and comment['created_at'] < run['created_at'], 'Grant provenance differs')
            grants.append(comment['html_url'])
    check(len(grants) == 1, 'Unique exact grant required')
    check(A.source_at_revision(head) == A.source_sha(), 'Immutable source differs')
    owner = normal_owner()
    _, previous_job = A.attempt_and_job(owner, owner['run_attempt'], 'completed')
    check(A.job_epoch(previous_job['completed_at']) < A.job_epoch(job['started_at']),
          'Research chronology invalid')
    return run, owner, grants[0]


def save(name, raw):
    directory = Path(os.environ['RUNNER_TEMP']) / 'cern552-evidence'
    directory.mkdir(mode=0o700, exist_ok=True)
    with (directory / name).open('xb') as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    run, owner, decision = bind()
    state = A.owned_pacing_state(owner, 'cern-summer-studentships-pacing-state-1', {
        'artifact_id': SCOPE['prior_artifact'], 'artifact_sha256': 'sha256:' + SCOPE['prior_zip_sha256']})
    check(not any(state[key] for key in ('blocked', 'in_flight', 'physical_pending')), 'Unresolved predecessor')
    A._ACTIVE_AUTHORITY = {'kind': 'reviewed-research', 'sha256': A.source_sha(),
                           'lineage': A.digest(A.canonical(state)), 'decision': decision}

    def before_request(current):
        actual, prior, grant = bind()
        check(actual['id'] == run['id'] and prior == owner and grant == decision, 'Authority changed')
        check(A.now() >= max(current['not_before'], current['rate_limit_until']), 'Publisher clock regressed')

    A.verify_before_request = before_request
    expected = A.create_hosted_namespace(state)
    terminal = None
    problem = None
    findings = None
    try:
        with A.Journal(expected) as journal:
            start = journal.read()
            journal.capture_claim = A.create_once(journal.directory, 'source-collection.claim', {
                'schema': 1, 'source_sha256': A.source_sha(),
                'initial_state_sha256': A.digest(journal.ack), 'decision': decision})
            start['not_before'] = max(start['not_before'], A.now() + 60)
            journal.save(start)
            try:
                bodies = {}
                for target in SCOPE['targets']:
                    bind()
                    bodies[target] = A.request(journal, target)
                page = A.read_page(bodies[A.ENTRY])
                findings = {'titles': page.titles, 'cards': page.cards}
                try:
                    parsed = A.parse_inventory(bodies[A.ENTRY])
                    findings['parsed'] = [vars(row) for row in parsed]
                except Exception as error:
                    findings['parse_error'] = str(error)
            finally:
                terminal = journal.read()
    except BaseException as error:
        problem = {'type': type(error).__name__, 'message': str(error)}
    finally:
        full = {'run': run, 'owner': owner, 'scope': SCOPE, 'audit': A.AUDIT,
                'terminal': terminal, 'problem': problem, 'findings': findings}
        raw = json.dumps(full, default=encode, ensure_ascii=False).encode()
        # Preserve the actual review-only journal even if evidence encryption fails.
        if terminal is not None:
            envelope = {'schema': 1, 'purpose': 'reviewed-cern552-research', 'repository': 'YouthOpps/data-pipeline',
                        'run_id': run['id'], 'run_attempt': 1, 'head_sha': run['head_sha'],
                        'adapter_sha256': A.source_sha(), 'scope_sha256': sha(SCOPE_BYTES),
                        'capture_plain_sha256': sha(raw),
                        'observation_error_type': None if problem is None else problem['type'],
                        'review_only': True,
                        'state': A.validate(terminal), 'state_sha256': A.digest(A.canonical(terminal))}
            save('terminal.json', A.canonical(envelope))
        encrypted = subprocess.run(['openssl', 'cms', '-encrypt', '-binary', '-outform', 'DER',
            '-aes-256-gcm', str(QA / 'reviewer.pem')], input=raw, capture_output=True, check=True).stdout
        save('capture.cms', encrypted)
        summary = {'run_id': run['id'], 'source_sha256': A.source_sha(), 'error_type': None if problem is None else problem['type'],
                   'responses': len(A.AUDIT['requests']), 'writes': len(A.AUDIT['persistence']),
                   'capture_sha256': sha(encrypted), 'terminal_available': terminal is not None}
        save('summary.json', json.dumps(summary, indent=2).encode())
        print(json.dumps(summary))
    if problem is not None:
        raise RuntimeError('Research failed; complete retained capture requires review')


if __name__ == '__main__':
    main()
