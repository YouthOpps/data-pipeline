"""Capture the exact current Croatia archive card and its article privately."""

import base64
import contextlib
from datetime import datetime
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import Request
import zipfile
from urllib.parse import urlsplit


HERE = Path(__file__).resolve().parent
CHECKOUT = HERE.parents[1]
SOURCE = CHECKOUT / "adapters/hr-study-in-croatia/adapter.py"
SCOPE = HERE / "scope.json"
CERTIFICATE = HERE / "reviewer.pem"
REPOSITORY = "YouthOpps/data-pipeline"
BRANCH = "qa/croatia550-article-research"
WORKFLOW = ".github/workflows/qa-croatia550-article-research.yml"
ROBOTS = "https://www.studyincroatia.hr/robots.txt"
PREVIOUS_ASSESSMENT = "2026-12-03T18:00:00Z"
NEW_SIGNATURE = b"def scan_family_history(*, hosted_research=False):"
OLD_SIGNATURE = b"def scan_family_history():"
NEW_MODE = b'    hosted = os.environ.get("GITHUB_ACTIONS") == "true" and not hosted_research'
OLD_MODE = b'    hosted = os.environ.get("GITHUB_ACTIONS") == "true"'


def demand(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def seal(raw):
    completed = subprocess.run(
        ["openssl", "cms", "-encrypt", "-binary", "-outform", "DER", "-aes-256-gcm",
         "-recip", str(CERTIFICATE)],
        input=raw, capture_output=True, timeout=30, check=False,
    )
    demand(completed.returncode == 0 and completed.stdout, "Research encryption failed")
    return completed.stdout


def store(path, data):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)
    demand(path.read_bytes() == data, "Research evidence readback differs")


def owner(value, account):
    return (
        isinstance(value, dict) and type(value.get("id")) is int
        and value["id"] == account and value.get("type") == "User"
    )


def authenticate(a, scope, head):
    demand(time.time() < scope["expires_at"], "Research authority expired")
    account = scope["maintainer_account"]
    ref = "refs/heads/" + BRANCH
    expected = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": REPOSITORY,
        "GITHUB_REF": ref, "GITHUB_WORKFLOW_REF": f"{REPOSITORY}/{WORKFLOW}@{ref}",
        "GITHUB_EVENT_NAME": "push", "GITHUB_RUN_ATTEMPT": "1", "GITHUB_JOB": "research",
        "GITHUB_ACTOR_ID": str(account), "GITHUB_SHA": head, "GITHUB_WORKFLOW_SHA": head,
    }
    demand(all(os.environ.get(k) == v for k, v in expected.items()), "Exact hosted identity differs")
    demand(re.fullmatch(r"[1-9][0-9]*", os.environ.get("GITHUB_RUN_ID", "")), "Invalid run ID")
    run = int(os.environ["GITHUB_RUN_ID"])
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    demand(
        event.get("created") is True and event.get("deleted") is False
        and event.get("forced") is False and event.get("ref") == ref
        and event.get("before") == "0" * 40 and event.get("after") == head
        and owner(event.get("sender"), account), "Expected first branch creation by maintainer",
    )
    issue = scope["issue"]
    approvals = a.workflow_api(f"/issues/{issue}/comments?since={PREVIOUS_ASSESSMENT}&per_page=100")
    demand(isinstance(approvals, list) and len(approvals) < 100, "Incomplete grant inventory")
    lines = {f"Approved Croatia news research head {head}",
             f"Croatia news research scope {sha256(canonical(scope)).hexdigest()}"}
    grants = [item for item in approvals if owner(item.get("user"), account)
              and isinstance(item.get("body"), str) and lines.issubset(item["body"].splitlines())]
    demand(len(grants) == 1, "Exact maintainer news research grant unavailable or ambiguous")
    grant = grants[0]
    created = grant.get("created_at")
    demand(
        type(grant.get("id")) is int and grant["id"] > 0
        and isinstance(created, str) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", created)
        and created > PREVIOUS_ASSESSMENT and grant.get("updated_at") == created
        and grant.get("issue_url") == f"https://api.github.com/repos/{REPOSITORY}/issues/{issue}"
        and grant.get("html_url") == f"https://github.com/{REPOSITORY}/issues/{issue}#issuecomment-{grant['id']}",
        "Exact unedited maintainer grant identity differs",
    )
    fields = {"id": run, "run_attempt": 1, "event": "push", "path": WORKFLOW,
              "head_sha": head, "head_branch": BRANCH}
    for retry in range(5):
        status = a.workflow_api(f"/actions/runs/{run}/attempts/1")
        workflow = status.get("workflow_id")
        demand(
            all(status.get(k) == v for k, v in fields.items())
            and status.get("repository", {}).get("full_name") == REPOSITORY
            and status.get("head_repository", {}).get("full_name") == REPOSITORY
            and owner(status.get("actor"), account) and owner(status.get("triggering_actor"), account)
            and type(workflow) is int and workflow > 0 and workflow != scope["publisher_workflow"],
            "Immutable hosted news research run identity differs",
        )
        if status.get("status") == "in_progress":
            break
        demand(status.get("status") in {"queued", "requested", "pending", "waiting"} and retry < 4,
               "Hosted news research run did not become active")
        time.sleep(2)
    definition = a.workflow_api(f"/actions/workflows/{workflow}")
    history = a.workflow_api(f"/actions/workflows/{workflow}/runs?per_page=100")
    jobs = a.workflow_api(f"/actions/runs/{run}/attempts/1/jobs?per_page=100")
    demand(
        definition.get("id") == workflow and definition.get("path") == WORKFLOW
        and definition.get("state") == "active"
        and isinstance(status.get("created_at"), str) and created <= status["created_at"]
        and history.get("total_count") == 1 and len(history.get("workflow_runs", [])) == 1
        and all(history["workflow_runs"][0].get(k) == v for k, v in fields.items()),
        "News research workflow has an unexpected grant chronology or another run",
    )
    demand(jobs.get("total_count") == 1 and len(jobs.get("jobs", [])) == 1,
           "Expected a single genuine hosted news research job")
    job = jobs["jobs"][0]
    expected_job = {"run_id": run, "run_attempt": 1, "name": "research",
                    "head_sha": head, "head_branch": BRANCH, "status": "in_progress"}
    demand(all(job.get(k) == v for k, v in expected_job.items())
           and type(job.get("id")) is int and job["id"] > 0, "Active news research job identity differs")
    return {"run_id": run, "run_attempt": 1, "workflow_id": workflow,
            "job_id": job["id"], "head": head, "grant": grant["id"], "ref": ref}


def verify_inventory(snapshot, scope):
    runs = snapshot.get("workflow_runs")
    count = scope["production_inventory_count"]
    demand(isinstance(runs, list) and snapshot.get("total_count") == count == len(runs),
           "Paused production inventory count changed")
    rows = sorted((run["id"], run["run_attempt"], run["head_sha"], run["workflow_id"],
                   run["status"]) for run in runs)
    demand(all(row[4] == "completed" for row in rows)
           and sha256(canonical(rows)).hexdigest() == scope["production_inventory_sha256"],
           "Exact paused production inventory changed")


def paused(a, scope):
    a.verify_local_workflow_pause()
    snapshot = a.workflow_api(f"/actions/workflows/{scope['publisher_workflow']}/runs?per_page=100&page=1")
    verify_inventory(snapshot, scope)




def original_continuity(a, scope):
    download = a.download_inert_artifact
    api = a.workflow_api
    a.verified_artifact_transfer = False
    observed_jobs = {}
    chronology_fields = ("run_id", "run_attempt", "id", "head_sha", "head_branch",
                         "status", "conclusion", "started_at", "completed_at")

    def read_metadata(path):
        result = api(path)
        matched = re.fullmatch(r"/actions/runs/([0-9]+)/attempts/([0-9]+)/jobs\?per_page=100&page=1", path)
        if matched:
            demand(result.get("total_count") == 1 and len(result.get("jobs", [])) == 1,
                   "Exact production attempt must still own one terminal job")
            values = result["jobs"][0]
            observed_jobs[tuple(map(int, matched.groups()))] = tuple(values[k] for k in chronology_fields)
        return result

    def latest():
        observed_jobs.clear()
        found = a.scan_family_history(hosted_research=True)
        demand(found == tuple(scope["latest_owner"]), "Newest completed production owner changed")
        demand(
            len(a._ATTEMPT_HEADS) == scope["production_inventory_count"],
            "Original production history differs",
        )
        run, attempt, _ = found
        jobs = a.workflow_api(f"/actions/runs/{run}/attempts/{attempt}/jobs?per_page=100&page=1")
        demand(jobs.get("total_count") == 1 and len(jobs.get("jobs", [])) == 1
               and jobs["jobs"][0].get("id") == scope["latest_job"], "Newest owner job changed")
        demand(len(observed_jobs) == scope["production_inventory_count"]
               and sha256(canonical(sorted(observed_jobs.values()))).hexdigest()
               == scope["production_job_chronology_sha256"], "Exact production job chronology changed")
        return found

    def exact_download(identity, artifact, digest=None):
        demand(identity == tuple(scope["latest_owner"]) and artifact == scope["latest_artifact"]
               and digest == scope["latest_artifact_digest"], "Newest production archive changed")
        item = a.workflow_api(f"/actions/artifacts/{artifact}")
        demand(item.get("size_in_bytes") == scope["latest_artifact_bytes"]
               and item.get("workflow_run", {}).get("head_sha") == scope["latest_head"],
               "Newest production archive owner metadata changed")
        a.verified_artifact_transfer = True
        try:
            state = download(identity, artifact, digest)
        finally:
            a.verified_artifact_transfer = False
        demand(sha256(canonical(state)).hexdigest() == scope["latest_state_sha256"],
               "Exact production state changed")
        return merge_reviewed_research(a, scope, state)

    a.latest_family_run = latest
    a.download_inert_artifact = exact_download
    a.workflow_api = read_metadata



def authenticate_research_handoff(a, scope):
    """Bind the reviewed settled prefix; the original research remains failed."""
    held = scope["research_handoff"]
    run = a.workflow_api(f"/actions/runs/{held['run']}/attempts/1")
    demand(all(run.get(k) == v for k, v in {
        "id": held["run"], "run_attempt": 1, "head_sha": held["head"],
        "workflow_id": held["workflow"], "path": held["workflow_path"],
        "head_branch": held["branch"], "status": "completed", "conclusion": "failure",
    }.items())
           and run.get("repository", {}).get("full_name") == REPOSITORY
           and run.get("head_repository", {}).get("full_name") == REPOSITORY
           and owner(run.get("actor"), scope["maintainer_account"])
           and owner(run.get("triggering_actor"), scope["maintainer_account"]),
           "Failed research owner changed")
    current = a.workflow_api(f"/actions/runs/{held['run']}")
    demand(current.get("run_attempt") == 1, "Failed research was rerun")
    definition = a.workflow_api(f"/actions/workflows/{held['workflow']}")
    history = a.workflow_api(f"/actions/workflows/{held['workflow']}/runs?per_page=100")
    demand(definition.get("id") == held["workflow"]
           and definition.get("state") == "disabled_manually"
           and definition.get("path") == held["workflow_path"]
           and history.get("total_count") == len(history.get("workflow_runs", [])) == 1
           and history["workflow_runs"][0].get("id") == held["run"],
           "Earlier research is not retired or has another attempt")
    jobs = a.workflow_api(f"/actions/runs/{held['run']}/attempts/1/jobs?per_page=100")
    demand(jobs.get("total_count") == len(jobs.get("jobs", [])) == 1,
           "Failed research job inventory changed")
    job = jobs["jobs"][0]
    demand(all(job.get(k) == v for k, v in {
        "id": held["job"], "run_id": held["run"], "run_attempt": 1,
        "head_sha": held["head"], "head_branch": held["branch"],
        "name": "research", "status": "completed", "conclusion": "failure",
        "completed_at": held["job_completed"],
    }.items()), "Failed research job binding changed")
    archive = a.workflow_api(f"/actions/artifacts/{held['artifact']}")
    demand(archive.get("expired") is False
           and archive.get("id") == held["artifact"]
           and archive.get("size_in_bytes") == held["artifact_bytes"]
           and archive.get("digest") == held["artifact_digest"]
           and archive.get("workflow_run", {}).get("id") == held["run"]
           and archive.get("workflow_run", {}).get("head_sha") == held["head"],
           "Reviewed failed research archive changed")
    demand(sha256(canonical(held["state"])).hexdigest() == held["canonical_state_sha256"],
           "Reviewed research state changed")
    a.validate_budget(held["state"])
    demand(not held["state"]["blocked"]
           and scope["cached_rep"]["fetched_at"] < time.time() < scope["cached_rep"]["valid_until"]
           and scope["cached_rep"]["valid_until"] <= scope["cached_rep"]["fetched_at"] + 86400,
           "Reviewed research state or cached REP is not admissible")


def merge_reviewed_research(a, scope, prior):
    authenticate_research_handoff(a, scope)
    held = scope["research_handoff"]["state"]
    merged = json.loads(canonical(prior))
    for key in ("observed_at", "not_before", "interval", "page_interval", "rate_failures"):
        merged[key] = max(merged[key], held[key])
    for key in ("blocked", "legacy_rate_history_unknown"):
        merged[key] = merged[key] or held[key]
    merged["starts"] = sorted(set(merged["starts"] + held["starts"]))
    return a.validate_budget(merged)


def install_cached_rep_and_route(a, scope):
    """Restore the complete parsed original REP and admit one reviewed URL."""
    import urllib.robotparser

    cached = scope["cached_rep"]
    demand(time.time() < cached["valid_until"], "Cached REP expired")
    policy = cached["parsed_policy"]
    # This exact parsed policy is bound to the retained original body digest;
    # it is a cache entry, not a newly retrieved response or invented robots rule.
    demand(policy == {"entries": [], "default_entry": {
        "useragents": ["*"], "rulelines": [{"path": "/", "allowance": True}],
        "delay": None, "req_rate": None}, "allow_all": False, "disallow_all": False},
        "Reviewed cached REP semantics differ")
    parser = urllib.robotparser.RobotFileParser(ROBOTS)
    entry = urllib.robotparser.Entry()
    entry.useragents = list(policy["default_entry"]["useragents"])
    entry.rulelines = [urllib.robotparser.RuleLine(row["path"], row["allowance"])
                       for row in policy["default_entry"]["rulelines"]]
    parser.default_entry = entry
    parser.last_checked = cached["fetched_at"]
    a._ROBOTS["https://www.studyincroatia.hr"] = parser
    route = scope["routes"][0]
    demand("reviewed-research-550" not in a.INPUTS, "Research route key already exists")
    a.INPUTS["reviewed-research-550"] = {"url": route}
    demand(a.public_url(route) == route and a.robots_directive(parser, "can_fetch", route),
           "Original public route or cached REP rejects the reviewed article")


def original_ack(a):
    before = a.journal_verify()
    raw = a.journal_read()
    after = a.journal_verify()
    demand(0 < len(raw) == after.st_size <= 16384
           and a.journal_version(before) == a.journal_version(after), "Journal generation changed")
    state = a.validate_budget(json.loads(raw))
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest(),
            "raw_base64": base64.b64encode(raw).decode(), "state": state,
            "generation": list(a.journal_version(after))}


class Response:
    def __init__(self, original, row):
        self.original = original
        self.row = row
        self.status = original.status
        self.headers = original.headers
        row.update(status=self.status, headers=list(self.headers.raw_items()))

    def __enter__(self):
        self.original.__enter__()
        return self

    def __exit__(self, *error):
        self.close()

    def read(self, limit):
        try:
            body = self.original.read(limit)
            self.row["body_base64"] = base64.b64encode(body).decode()
            self.row["body_bytes"] = len(body)
            self.row["body_sha256"] = sha256(body).hexdigest()
            cl = self.headers.get_all("Content-Length", [])
            te = self.headers.get_all("Transfer-Encoding", [])
            probe = self.original.read(1)
            self.row["framing_probe_base64"] = base64.b64encode(probe).decode()
            demand(
                len(cl) <= 1 and len(te) <= 1 and not (cl and te)
                and (not te or te[0].strip().lower() == "chunked")
                and (not cl or re.fullmatch(r"[0-9]+", cl[0]) and int(cl[0]) == len(body))
                and len(body) < limit and probe == b"",
                "Incomplete or ambiguous publisher response framing",
            )
            self.row["framed"] = True
            return body
        except BaseException as error:
            self.row["read_failure"] = type(error).__name__
            partial = getattr(error, "partial", None)
            if isinstance(partial, bytes):
                self.row["partial_body_base64"] = base64.b64encode(partial).decode()
            raise

    def close(self):
        try:
            self.original.close()
            self.row["closed"] = True
        except BaseException as error:
            self.row["close_failure"] = type(error).__name__
            raise
        finally:
            self.row["closed_at"] = time.monotonic()
            self.row["closed_wall"] = time.time()


def instrument(a, scope, pins, wire, acknowledgements, persistence, identity, output):
    routes = scope["routes"]
    rep_assessed = True
    latest_inventory_completion = None
    opening = a._OPENER.open
    writing = a.journal_write
    attempting = a.publisher_attempt
    requesting = a.request_bytes
    checking_robots = a.check_robots
    inventory_request = False

    @contextlib.contextmanager
    def observed_attempt(publisher, inventory=False):
        nonlocal inventory_request
        prior = inventory_request
        inventory_request = publisher and inventory
        try:
            with attempting(publisher, inventory):
                yield
        finally:
            inventory_request = prior

    def observed_write(state):
        receipt = {"state_before": acknowledgements[-1]["state"] if acknowledgements else None,
                   "intended": json.loads(canonical(state)), "attempted_at": time.monotonic()}
        persistence.append(receipt)
        try:
            writing(state)
            ack = original_ack(a)
            demand(ack["state"] == state, "Persisted original journal contents differ")
            ack["acknowledged_at"] = time.monotonic()
            acknowledgements.append(ack)
            receipt["acknowledgement"] = ack
        except BaseException as error:
            receipt["failure_type"] = type(error).__name__
            raise

    def observed_open(request, *args, **kwargs):
        url = request.full_url
        parsed = urlsplit(url)
        host = parsed.hostname or ""
        if host != "studyincroatia.hr" and not host.endswith(".studyincroatia.hr"):
            action_api = host == "api.github.com" and parsed.path.startswith("/repos/" + REPOSITORY + "/")
            owned_transfer = (
                a.verified_artifact_transfer and host == scope["owned_transfer_host"]
                and request.get_header("Authorization") is None and request.get_header("Cookie") is None
            )
            demand(parsed.scheme == "https" and parsed.port is None and parsed.username is None
                   and parsed.password is None and request.get_method() == "GET"
                   and (action_api or owned_transfer), "Research infrastructure route differs")
            return opening(request, *args, **kwargs)
        demand(all(row.get("settlement_sha256") for row in wire),
               "Previous publisher request remains pending")
        demand(
            len(wire) < len(routes) and url == routes[len(wire)]
            and request.get_method() == "GET"
            and request.get_header("Authorization") is None
            and request.get_header("Cookie") is None
            and request.get_header("User-agent") == a._USER_AGENT
            and inventory_request is (url in scope["inventory_routes"])
            and (not wire or rep_assessed),
            "Publisher request is outside the exact news-classification scope",
        )
        paused(a, scope)
        authenticate_research_handoff(a, scope)
        pins()
        a.journal_before_wire()
        reserved = original_ack(a)
        demand(acknowledgements and acknowledgements[-1]["sha256"] == reserved["sha256"],
               "Actual publisher open lacks exact preceding durable reservation")
        try:
            pending = {
                "identity": identity(), "source": a.SOURCE_ID, "url": url,
                "sequence": len(wire) + 1, "reservation": reserved,
            }
            store(output / f"pending-{len(wire) + 1:02}.json", canonical(pending))
            a.journal_before_wire()
            pins()
            opened_at = time.monotonic()
            if wire:
                demand(
                    opened_at - wire[-1]["closed_at"] >= reserved["state"]["interval"],
                    "Actual publisher completion gap has not elapsed",
                )
            baseline = scope["research_handoff"]["state"]
            demand(
                reserved["state"]["interval"] >= baseline["interval"]
                and reserved["state"]["page_interval"] >= baseline["page_interval"]
                and reserved["state"]["rate_failures"] >= baseline["rate_failures"]
                and opened_at >= 0 and time.time() >= baseline["not_before"]
                and (not baseline["blocked"] and not reserved["state"]["blocked"])
                and (not baseline["legacy_rate_history_unknown"] or
                     reserved["state"]["legacy_rate_history_unknown"])
                and all(t in reserved["state"]["starts"] for t in baseline["starts"] if t > time.time() - 60),
                "News research reservation violates retained publisher ownership",
            )
            if inventory_request and latest_inventory_completion is not None:
                demand(opened_at - latest_inventory_completion >= reserved["state"]["page_interval"],
                       "Actual inventory page gap has not elapsed")
            row = {
                "url": url, "method": "GET", "user_agent": a._USER_AGENT,
                "reservation_sha256": reserved["sha256"],
                "opened_at": opened_at, "opened_wall": time.time(),
                "inventory_page": inventory_request,
            }
            wire.append(row)
        except BaseException:
            a.journal_failure()
            raise
        try:
            response = opening(request, *args, **kwargs)
            row["open_boundary"] = "response"
        except HTTPError as error:
            response = error
            row["open_boundary"] = "HTTPError"
        except BaseException as error:
            row["open_failure"] = type(error).__name__
            raise
        return Response(response, row)

    def observed_request(url, *args, **kwargs):
        nonlocal latest_inventory_completion
        result = requesting(url, *args, **kwargs)
        if kwargs.get("publisher") and not kwargs.get("robots"):
            settle_wire(a, wire, acknowledgements, output)
            if wire[-1]["inventory_page"]:
                latest_inventory_completion = wire[-1]["closed_at"]
        return result

    def observed_robots(url):
        pins()
        demand(time.time() < scope["cached_rep"]["valid_until"], "Cached REP expired")
        checking_robots(url)

    a.journal_write = observed_write
    a.publisher_attempt = observed_attempt
    a.request_bytes = observed_request
    a.check_robots = observed_robots
    a._OPENER.open = observed_open


def settle_wire(a, wire, acknowledgements, output):
    row = wire[-1]
    rep = row["url"] == ROBOTS
    status = row.get("status")
    unavailable_rep = rep and type(status) is int and 400 <= status < 500 and status != 429
    demand(
        (status == 200 and row.get("framed") is True or unavailable_rep and "body_bytes" not in row)
        and row.get("closed") is True,
        "Publisher response is incomplete or outside the reviewed diagnostic scope",
    )
    row["rep_body_intentionally_unread"] = unavailable_rep
    preceding = [ack for ack in acknowledgements if ack["acknowledged_at"] <= row["opened_at"]]
    demand(preceding and preceding[-1]["sha256"] == row["reservation_sha256"],
           "Actual response does not match its preceding reservation")
    reserved = preceding[-1]["state"]
    demand(0 < len(reserved["starts"]) <= 5 and reserved["starts"][-1] <= row["opened_wall"],
           "Actual response reservation differs from the start limit")
    settled = acknowledgements[-1]
    completion_floor = row["closed_wall"] + max(reserved["interval"], settled["state"]["interval"], 12.2)
    demand(
        settled["acknowledged_at"] >= row["closed_at"]
        and settled["state"]["observed_at"] >= row["closed_wall"]
        and settled["state"]["not_before"] >= completion_floor
        and settled["state"]["starts"] == reserved["starts"],
        "Actual response closure lacks a matching journal acknowledgement",
    )
    if len(wire) > 1:
        gap = row["opened_at"] - wire[-2]["closed_at"]
        demand(gap >= reserved["interval"], "Actual physical pacing gap differs")
    try:
        with a.locked_budget():
            current = original_ack(a)
            demand(
                current["sha256"] == settled["sha256"]
                and current["generation"] == settled["generation"],
                "Current journal generation changed before settlement",
            )
        store(output / f"settled-{len(wire):02}.json", canonical({
            "url": row["url"], "closed_wall": row["closed_wall"],
            "opened_wall": row["opened_wall"], "status": status,
            "reservation_sha256": row["reservation_sha256"], "acknowledgement": settled,
        }))
        row["settlement_sha256"] = settled["sha256"]
    except BaseException:
        a.journal_failure()
        raise


def validate_ack(a, ack):
    raw = base64.b64decode(ack["raw_base64"], validate=True)
    demand(0 < len(raw) == ack["bytes"] <= 16384 and sha256(raw).hexdigest() == ack["sha256"],
           "Native journal receipt bytes differ")
    state = a.validate_budget(json.loads(raw))
    demand(state == ack["state"], "Native journal receipt state differs")
    return state






ACCESS_NOTICE = re.compile(
    r"\b(?:automated\s+(?:access|collection|extraction|requests?)|"
    r"(?:no|prohibit(?:ed|s)?|forbid(?:den|s)?)\s+(?:web\s+)?(?:scraping|crawling|harvesting)|"
    r"(?:scraping|crawling|harvesting)\s+(?:(?:is|are)\s+)?(?:prohibited|forbidden|restricted)|"
    r"permission\s+(?:is\s+)?required\s+to\s+(?:access|collect|extract|reuse)|"
    r"access\s+(?:requires\s+(?:prior\s+)?permission|is\s+(?:restricted|prohibited)))\b", re.I,
)
CALL_SIGNAL = re.compile(
    r"\b(?:applications? (?:(?:are|is) )?(?:now )?(?:open|close|due|accepted)|"
    r"(?:call|invitation) for (?:applications|proposals)|"
    r"accepting applications|application deadline|(?:apply|submit) (?:now|by|before)|"
    r"scholarships? (?:available|offered)\b|(?:admission|funding) opportunities)\b", re.I,
)
ARTICLE = re.compile(r"/news/[a-z0-9]+(?:-[a-z0-9]+)*/")
PAGE = re.compile(r"/news/\?page=([0-9]+)")
POLICY_LINKS = frozenset({
    "/about-us/content-disclaimer/", "/about-us/privacy-policy-statement/",
    "/about-us/cookie-statement/", "/about-us/accessibility-statement/",
})






def main():
    scope = json.loads(SCOPE.read_bytes())
    demand(
        scope.get("enabled") is True and scope.get("issue") == 550
        and scope.get("origin") == REPOSITORY and scope.get("branch") == BRANCH
        and scope.get("workflow") == WORKFLOW,
        "Croatia news-classification research remains OFF",
    )
    demand(not {"DATA_SOURCE_TOKEN", "STUDYINCROATIA_PACING_ARTIFACT_PATH"} & os.environ.keys()
           and not any(key.startswith("WEBSITE_APP_") for key in os.environ),
           "Remaining-news research requires isolated nonpublishing credentials")
    demand(sha256(CERTIFICATE.read_bytes()).hexdigest() == scope["reviewer_sha256"],
           "Reviewed news recipient differs")
    seal(b"Croatia news-classification CMS preflight")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=CHECKOUT, text=True).strip()
    demand(re.fullmatch(r"[0-9a-f]{40}", head) and head == os.environ.get("GITHUB_SHA"),
           "Exact hosted revision differs")
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", WORKFLOW,
                    "adapters/hr-study-in-croatia", "qa/croatia550-news"], cwd=CHECKOUT, check=True)
    source = SOURCE.read_bytes()
    demand(source.count(NEW_SIGNATURE) == source.count(NEW_MODE) == 1
           and sha256(source.replace(NEW_SIGNATURE, OLD_SIGNATURE).replace(NEW_MODE, OLD_MODE)).hexdigest()
           == scope["original_adapter_sha256"], "Reviewed production adapter literal reversal differs")
    protected = (SOURCE, SCOPE, CERTIFICATE, Path(__file__), CHECKOUT / WORKFLOW)
    hashes = {path: sha256(path.read_bytes()).hexdigest() for path in protected}

    def pins():
        demand(time.time() < min(scope["expires_at"], scope["cached_rep"]["valid_until"]), "Research authority or cached REP expired")
        demand(all(sha256(path.read_bytes()).hexdigest() == value for path, value in hashes.items()),
               "Reviewed code or evidence inputs changed")

    spec = importlib.util.spec_from_file_location("croatia_adapter", SOURCE)
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
    routes = scope["routes"]
    demand(routes == ["https://www.studyincroatia.hr/news/study-in-croatia-initiative-holds-its-first-national-meeting/"]
           and scope["inventory_routes"] == [], "Exact remaining article scope differs")
    original_continuity(a, scope)
    output = Path(os.environ["RUNNER_TEMP"]) / "croatia550-news"
    output.mkdir(mode=0o700)
    wire, acknowledgements, persistence = [], [], []
    assessments = {}
    diagnostics = io.StringIO()
    identity = post_state = failure = None
    acquired = False
    instrument(a, scope, pins, wire, acknowledgements, persistence, lambda: identity, output)
    try:
        with a.execution(), contextlib.redirect_stderr(diagnostics):
            try:
                with a.phase("prepublication", 900):
                    identity = authenticate(a, scope, head)
                    paused(a, scope)
                    authenticate_research_handoff(a, scope)
                    a.prepare_collection()
                    install_cached_rep_and_route(a, scope)
                    for url in routes:
                        fetch = a.fetch_inventory_page if url in scope["inventory_routes"] else None
                        _, _, body = fetch(a.fetch_public, url) if fetch else a.fetch_public(url)
                        a.news_document(body)
                        assessments[url] = {"public_news_document_validated": True}
                    demand([row["url"] for row in wire] == routes
                           and all(row.get("settlement_sha256") for row in wire),
                           "Actual news-classification input or settlement is incomplete")
                    acquired = True
            finally:
                if acknowledgements and not a._PUBLISHER_GATE_FAILED and not a._JOURNAL_FATAL:
                    with a.phase("export", 30), a.locked_budget():
                        current = original_ack(a)
                        demand(current["sha256"] == acknowledgements[-1]["sha256"]
                               and current["generation"] == acknowledgements[-1]["generation"],
                               "Final original journal custody differs")
                        post_state = current
    except BaseException as error:
        failure = type(error).__name__
        diagnostics.write(str(error))
    pending = {path.name[-7:] for path in output.glob("pending-*.json")}
    settled = {path.name[-7:] for path in output.glob("settled-*.json")}
    qualified = acquired and post_state is not None and failure is None and pending == settled
    capture = {
        "identity": identity, "wire": wire, "acknowledgements": acknowledgements,
        "persistence": persistence, "assessment": assessments,
        "diagnostics": diagnostics.getvalue(),
    }
    ciphertext = seal(canonical(capture))
    store(output / "capture.cms", ciphertext)
    evidence = {
        "identity": identity, "research_complete": qualified, "failure_type": failure,
        "physical_opens": len(wire), "capture_sha256": sha256(ciphertext).hexdigest(),
        "qualified_research_ack": post_state if qualified else None,
        "unqualified_latest_ack": acknowledgements[-1] if acknowledgements and not qualified else None,
        "unresolved_attempt": pending != settled,
    }
    store(output / "research-evidence.json", canonical(evidence))
    print(json.dumps({key: evidence[key] for key in ("identity", "research_complete", "failure_type",
                                                    "unresolved_attempt")}))
    return 0 if qualified else 1


if __name__ == "__main__":
    raise SystemExit(main())
