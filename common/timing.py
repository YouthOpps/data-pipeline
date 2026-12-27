"""Recover publisher timing independently of publication."""

from hashlib import sha256
from io import BytesIO
import json
import os
from time import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zipfile import ZipFile

API = 'https://api.github.com/repos/YouthOpps/data-pipeline/actions'


def github_request(path):
    request = Request(API + path)
    request.add_unredirected_header('Authorization', 'Bearer ' + os.environ['GITHUB_TOKEN'])
    return request


def api(path):
    with urlopen(github_request(path), timeout=30) as response:
        return json.load(response)


def restore(workflow, name):
    """Only accept a timing record produced by this repository's main workflow."""
    repository = int(os.environ['GITHUB_REPOSITORY_ID'])
    artifacts = api(f'/artifacts?name={name}')['artifacts']
    for artifact in sorted(artifacts, key=lambda row: (row['created_at'], row['id']), reverse=True):
        run = artifact.get('workflow_run') or {}
        if (artifact['expired'] or artifact['name'] != name
                or run.get('repository_id') != repository
                or run.get('head_repository_id') != repository
                or run.get('head_branch') != 'main'):
            continue
        details = api(f"/runs/{run['id']}")
        if (details['workflow_id'] != workflow
                or details['event'] not in ('push', 'schedule', 'workflow_dispatch')
                or details['head_sha'] != run['head_sha']):
            continue
        # GitHub requires authentication for the initial GET, even on a public repo.
        request = github_request(f"/artifacts/{artifact['id']}/zip")
        try:
            with urlopen(request, timeout=30) as response:
                archive = response.read(4097)
        except HTTPError as error:
            if error.code in (404, 410):
                continue
            raise
        if len(archive) > 4096 or artifact['digest'] != 'sha256:' + sha256(archive).hexdigest():
            raise ValueError('Invalid publisher timing archive')
        with ZipFile(BytesIO(archive)) as bundle:
            entry = bundle.getinfo('timing.json')
            if entry.file_size > 1024:
                raise ValueError('Invalid publisher timing record')
            return json.loads(bundle.read(entry))
    return {}


def apply(limiter, *sources):
    """Combine the strongest valid waits and still-active quotas."""
    now = time()
    for source in sources:
        retry = source.get('retry_at')
        if type(retry) in (float, int) and now < retry <= 253402300799:
            limiter.retry_at = max(limiter.retry_at, retry)
        strikes = source.get('strikes')
        if type(strikes) is int and strikes >= 0:
            limiter.strikes = max(limiter.strikes, strikes)
        for key in ("physical_gap", "inventory_gap", "inventory_at"):
            value = source.get(key)
            if type(value) in (float, int) and 0 < value < 253402300799:
                setattr(limiter, key, max(getattr(limiter, key, 0), value))
        gap = source.get('quota_interval')
        until = source.get('quota_until')
        if (type(gap) in (float, int) and 0 < gap <= 99999999999
                and type(until) in (float, int) and now < until < 253402300799):
            limiter.quota_interval = max(limiter.quota_interval or 0, gap)
            limiter.quota_until = max(limiter.quota_until, until)


def snapshot(limiter):
    return dict(retry_at=limiter.retry_at, strikes=limiter.strikes,
                physical_gap=getattr(limiter, "physical_gap", 12.2),
                inventory_gap=getattr(limiter, "inventory_gap", 30),
                inventory_at=getattr(limiter, "inventory_at", 0),
                quota_interval=limiter.quota_interval, quota_until=limiter.quota_until)
