"""Authorize a single independent, nonpublishing FRSE maintenance container."""
import hashlib
import io
import urllib.request
import zipfile
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "adapters/pl-frse"))
import adapter as a

REPOSITORY = "YouthOpps/data-pipeline"
PREFIX = ".github/workflows/frse-537-native.yml"
branch = os.environ["GITHUB_REF_NAME"]
live = branch == "qa/537-native-live"
assert branch in {"qa/537-native-preflight", "qa/537-native-live"}
assert os.environ["GITHUB_WORKFLOW_REF"] == f"{REPOSITORY}/{PREFIX}@refs/heads/{branch}"
assert os.environ["GITHUB_WORKFLOW_SHA"] == os.environ["GITHUB_SHA"]
assert not os.getenv("DATA_SOURCE_TOKEN")
assert os.environ["GITHUB_EVENT_NAME"] == "push"
owner = (46507050961, 1, a.SOURCE_ID)
owner_head = "109145d7a5e39a416d925ceeeff36b102ef2fd80"
candidate = "3509b7a00a2b8af40680e6e05b6a3dc506c94025"
for name in ("adapter.py", "test_adapter.py"):
    path = "adapters/pl-frse/" + name
    actual = (ROOT / path).read_bytes()
    assert actual == subprocess.check_output(["git", "show", f"{candidate}:{path}"])
    print(name, hashlib.sha256(actual).hexdigest())

run_id = int(os.environ["GITHUB_RUN_ID"])
attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
assert attempt == 1
with a.execution(), a.phase("preparation", 180):
    run = a.workflow_api(f"/actions/runs/{run_id}/attempts/{attempt}")
    assert run["path"] == PREFIX and run["head_branch"] == branch
    assert run["head_sha"] == os.environ["GITHUB_SHA"]
    assert run["repository"]["full_name"] == run["head_repository"]["full_name"] == REPOSITORY
    assert run["event"] == "push"
    jobs = a.workflow_api(f"/actions/runs/{run_id}/attempts/1/jobs")
    assert jobs["total_count"] == 1 and jobs["jobs"][0]["name"] == "verify"
    assert jobs["jobs"][0]["status"] == "in_progress"
    production = a.workflow_api("/actions/workflows/fetch-pl-frse.yml")
    assert production["id"] == a._LOCAL_WORKFLOW_ID
    if live:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        assert event["created"] is True and event["deleted"] is False
        assert event["before"] == "0"*40 and event["after"] == run["head_sha"]
        assert event["ref"] == "refs/heads/qa/537-native-live"
        assert run["created_at"].startswith("2026-12-01T")
        prior = a.workflow_api("/actions/runs?branch=qa%2F537-native-live"
                               "&event=push&per_page=100")
        assert prior["total_count"] == 1 and len(prior["workflow_runs"]) == 1
        assert prior["workflow_runs"][0]["id"] == run_id
        assert prior["workflow_runs"][0]["run_attempt"] == 1
        a.verify_local_workflow_pause(production)
    latest = a.workflow_api(f"/actions/workflows/{production['id']}/runs?per_page=1")
    assert latest["workflow_runs"][0]["id"] == owner[0]
    assert latest["workflow_runs"][0]["run_attempt"] == owner[1]
    assert latest["workflow_runs"][0]["status"] == "completed"
    metadata = a.workflow_api("/actions/artifacts/15422999068")
    assert metadata["expired"] is False
    assert metadata["workflow_run"]["id"] == owner[0]
    assert metadata["workflow_run"]["head_sha"] == owner_head
    digest = "sha256:b67e1cc513d1eabb62a6207467eade13447932307d28256ea374b21c3c8918e6"
    assert metadata["digest"] == digest
    a._ATTEMPT_HEADS[owner[:2]] = owner_head
    state = a.production_maintenance_state(a.download_inert_artifact(owner, 15422999068, digest))
    research = a.workflow_api("/actions/artifacts/15462536865")
    prior = a.workflow_api("/actions/runs/46597216854/attempts/1")
    assert prior["conclusion"] == "success" and prior["head_branch"] == "qa/537-research-live"
    assert research["workflow_run"]["id"] == prior["id"]
    assert research["workflow_run"]["head_sha"] == prior["head_sha"]
    assert research["digest"] == "sha256:052a57d54e231934b55c28b17379379cbac6257d615d73bdd0c93d0fda9e6c2b"
    assert research["expired"] is False
    payload = subprocess.check_output(["gh","api","repos/YouthOpps/data-pipeline/actions/artifacts/15462536865/zip"],
        env={**os.environ,"GH_TOKEN":os.environ["GITHUB_TOKEN"]})
    assert hashlib.sha256(payload).hexdigest() == research["digest"][7:]
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        terminal = json.loads(archive.read("terminal-state.json"))
        assert terminal == a._NEWS_QA_STATE
        receipts = json.loads(archive.read("receipts.json"))
        assert len(receipts["requests"]) == 4 and receipts["invalid_write_count"] == 0
    state = a.merge_budget(state, a.validate_budget(terminal))
    assert not state["in_flight"] and not state["blocked"]
    write = Path(os.environ["RUNNER_TEMP"]) / "frse-seed"
    write.mkdir(mode=0o700)
    (write / "state.json").write_text(json.dumps(state))
    (write / "state.json").chmod(0o600)
    (write / "collection.lock").touch(mode=0o600)
print("Formal candidate and authentic complete predecessor verified.")
