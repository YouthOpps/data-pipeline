"""AMD US opportunities from complete publisher-filtered JSON inventories.

Student and new-graduate classifications, public application status and actual
job countries are validated. Only minimal attributed facts and original
summaries are published; full descriptions remain on the publisher site.
"""

import argparse
import base64
import contextlib
import copy
from datetime import datetime, timedelta, timezone
import email.utils
import html
import fcntl
import hashlib
from html.parser import HTMLParser
import io
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import signal
import socket
import ssl
import stat
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import uuid
import zipfile

SOURCE_ID = "amd"
SOURCE_URL = "https://careers.amd.com/students/"
WEBSITE_URL = SOURCE_URL
HOST = "careers.amd.com"
FAMILY = "youthopps-amd-careers-publisher-v1"
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = "AMD official early-career job listings"
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-amd.yml"
ARTIFACT_NAME = "amd-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
RUN_SECONDS = 3000
COLLECTION_SECONDS = 2550
MAX_STATE_BYTES = 2 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = "e9361864c8d2f7d5108e695db6e86f86d87e7c12e234a3d8a9bbb8abfb9ce4f2"
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = "qa/amd-native-233-dec05"
NATIVE_WORKFLOW = ".github/workflows/qa-amd-native-233-dec05.yml"
NATIVE_HANDOFF = {
    "run_id":
        47579650415,
    "workflow_id":
        442459269,
    "head_sha":
        "620f8c02a49c44813170cd15e4d0d54df99f62e5",
    "artifact_id":
        15957383425,
    "state_sha256":
        "2a3e04f8af3d4c8733707f14afe7c54b3eac9e44ae61d5d38e66e3d756c6400a"
}
BOOTSTRAP_EVIDENCE = "https://github.com/YouthOpps/data-pipeline/issues/233#issuecomment-7446729331"
RESEARCH_JOURNAL_SHA256 = "89b66b164b91589d2273d46ad4114aa3cf53db2d050e513aad723d2f6cdb5d43"
RESEARCH_OWNERS = [{
    'workflow_id':
        426077440,
    'run_id':
        44919779094,
    'job_id':
        136893073360,
    'head_sha':
        '469b58d11ec18a18c3a12184c1e46081f722552f',
    'ref':
        'refs/heads/qa/amd-inventory-discovery-233',
    'workflow':
        '.github/workflows/qa-amd-inventory-discovery-233.yml',
    'conclusion':
        'success',
    'job_name':
        'First contact amd233',
    'artifact_id':
        14713023434,
    'archive_sha256':
        'a607a4eb050d2a0f3fb3f64895e8c0c8671653e7772461bdaf455645851472f2'
}, {
    'workflow_id':
        431481439,
    'run_id':
        45803623927,
    'job_id':
        139852980183,
    'head_sha':
        'b114cd0a96c190e2f93dcc2995075424535058eb',
    'ref':
        'refs/heads/qa/amd-student-inventory-233',
    'workflow':
        '.github/workflows/qa-amd-student-inventory-233.yml',
    'conclusion':
        'failure',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15109000816,
    'archive_sha256':
        'add11f474ee4c4deb00b55e6bfb515387b9514186738de28405638ae67c0fc98'
}, {
    'workflow_id':
        431486019,
    'run_id':
        45804418485,
    'job_id':
        139855758115,
    'head_sha':
        '5d9b8d179dcf59cb649fa783b8a0e39182f02cfe',
    'ref':
        'refs/heads/qa/233-amd-student-redirect-settlement',
    'workflow':
        '.github/workflows/qa-amd-student-redirect-settlement.yml',
    'conclusion':
        'success',
    'job_name':
        'settle',
    'artifact_id':
        15107579523,
    'archive_sha256':
        '5c1f0fef57e94d941fdf10ef535d5204977d269fcf8401a72132f258a2cba266'
}, {
    'workflow_id':
        431488037,
    'run_id':
        45804743890,
    'job_id':
        139856888944,
    'head_sha':
        'db9eb05eac4b1610caf76c07f6bbdb5edbec6277',
    'ref':
        'refs/heads/qa/amd-canonical-student-233',
    'workflow':
        '.github/workflows/qa-amd-canonical-student-233.yml',
    'conclusion':
        'failure',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15109280236,
    'archive_sha256':
        '6f87f276f71dc1168f19b026502917d66b817d1221a93d30d4f6a8b3d9ea69e3'
}, {
    'workflow_id':
        431492450,
    'run_id':
        45805407788,
    'job_id':
        139859215743,
    'head_sha':
        'f69fdfdb4259d57dbe940a545a255d98be4549da',
    'ref':
        'refs/heads/qa/amd-reviewed-category-233',
    'workflow':
        '.github/workflows/qa-amd-reviewed-category-233.yml',
    'conclusion':
        'success',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15109117249,
    'archive_sha256':
        '20c796ac399ff8fe8fc0db6e7cb8f2a0f03f10d7de728347327a7716ca8c013e'
}, {
    'workflow_id':
        442362730,
    'run_id':
        47565606392,
    'job_id':
        145816552529,
    'head_sha':
        'e8a1aa112b58266a5dbb4843c70970e0e0387394',
    'ref':
        'refs/heads/qa/amd-search-script-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-search-script-233-dec05.yml',
    'conclusion':
        'success',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15951872182,
    'archive_sha256':
        '60fc00f64636ba0944ae87cc23697b6073936d823bccaefff04086d445ebbeb0'
}, {
    'workflow_id':
        442372124,
    'run_id':
        47566866741,
    'job_id':
        145820487308,
    'head_sha':
        '15fbf33dff64c1b53f00e21637251f1eb863a3bd',
    'ref':
        'refs/heads/qa/amd-search-bundle-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-search-bundle-233-dec05.yml',
    'conclusion':
        'failure',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15952292484,
    'archive_sha256':
        'a9abc3d0b7734a2f90f0467ee73aa3a38354b5be3f9d309ef2647e2c5eaa0925'
}, {
    'workflow_id':
        442378023,
    'run_id':
        47567710168,
    'job_id':
        145823152729,
    'head_sha':
        '51f27d0ff964bafc0d70570139ec3c63c50cd87d',
    'ref':
        'refs/heads/qa/amd-search-bundle-resume-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-search-bundle-resume-233-dec05.yml',
    'conclusion':
        'success',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15952946923,
    'archive_sha256':
        '54cd7d9068960fd2c3d160693e2959146a1739ad11de5bd099c85a68e71512d7'
}, {
    'workflow_id':
        442384824,
    'run_id':
        47568611648,
    'job_id':
        145826041271,
    'head_sha':
        '39abdb7940c1438aa6f6dcee8b46ea2f6986d3bc',
    'ref':
        'refs/heads/qa/amd-us-listing-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-us-listing-233-dec05.yml',
    'conclusion':
        'failure',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15952679513,
    'archive_sha256':
        'f295b1b2e4ffd2b2e8dd879f174955e146cb4be6283418c8b9e1300b94ccee80'
}, {
    'workflow_id':
        442410897,
    'run_id':
        47572386500,
    'job_id':
        145837941032,
    'head_sha':
        '9125ee61d75775c9f267d91a99d7112ac9c54f55',
    'ref':
        'refs/heads/qa/amd-listing-recovery-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-listing-recovery-233-dec05.yml',
    'conclusion':
        'failure',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15953998954,
    'archive_sha256':
        '6f655536a01370fd06f449bc61a4dba8156ce73e985f986bc753224b4c40c33a'
}, {
    'workflow_id':
        442439851,
    'run_id':
        47576635599,
    'job_id':
        145851326634,
    'head_sha':
        '2df030af0eebd40720d48f26864fc9ace95dfd7c',
    'ref':
        'refs/heads/qa/amd-listing-lease-233-dec05',
    'workflow':
        '.github/workflows/qa-amd-listing-lease-233-dec05.yml',
    'conclusion':
        'success',
    'job_name':
        'First contact amd233',
    'artifact_id':
        15956531211,
    'archive_sha256':
        'ccec86fba087c31509713e5d9470e235ae066113c465baf8d841fc62b97554a5'
}]
BOOTSTRAP_STATE = {
    'schema': 1,
    'family': 'youthopps-amd-careers-publisher-v1',
    'starts': [
        1795275262.7519517, 1795275264.3825264, 1795275279.9350955,
        1795275281.4722452, 1795689758.9230566, 1795689762.4493124,
        1795689781.818119, 1795689785.9054186, 1795690478.3453643,
        1795690486.100005, 1795690513.8573203, 1795690521.2885141,
        1796502617.9221582, 1796502626.0690324, 1796502654.5647063,
        1796502662.620759, 1796503393.111066, 1796503402.8383474,
        1796503947.2087557, 1796503960.6676626, 1796509503.1398008,
        1796509503.1421168, 1796509515.6649878, 1796509515.6672869,
        1796509546.0803313, 1796509546.0826652
    ],
    'completed': 1796509546.5074623,
    'inventory_completed': 1796509546.5074623,
    'interval': 12.2,
    'page_interval': 30,
    'not_before': 1796509558.7074623,
    'strikes': 0,
    'blocked': False,
    'pending': None,
    'unknown_history': True,
    'policies': {
        'careers.amd.com': [{
            'status':
                200,
            'sha256':
                '5ef08c756f69e936e0864e8dff8e7420603b5719ecff8ce4447551d861f84954',
            'rules':
                'User-agent: *\n'
                'Allow: /\n'
                'Sitemap: http://careers.amd.com/sitemap.xml\n'
                'crawl-delay: 5\n'
        }]
    },
    'generation': 0,
    'legacy_research': {
        'blocked':
            False,
        'completed':
            1796509546.5074623,
        'completed_logical_id':
            'cfd699f4358644a7898b618c80f369a1',
        'completed_physical_id':
            'db96220050fc460ea37f9eef884b5d22',
        'family':
            'youthopps-amd-careers-publisher-v1',
        'in_flight':
            False,
        'interval':
            12.2,
        'inventory_completed':
            1796509546.5074623,
        'legacy_policy_history_unknown':
            True,
        'legacy_rate_history_unknown':
            True,
        'logical_id':
            'cfd699f4358644a7898b618c80f369a1',
        'not_before':
            1796509558.7074623,
        'observed_at':
            1796509546.5074623,
        'outcome':
            'response_assessed',
        'page_interval':
            30,
        'physical_id':
            'db96220050fc460ea37f9eef884b5d22',
        'physical_pending':
            False,
        'physical_started':
            1796509546.0803313,
        'policy': {
            'body_sha256':
                '5ef08c756f69e936e0864e8dff8e7420603b5719ecff8ce4447551d861f84954',
            'legacy_allowed':
                True,
            'new_allowed':
                True,
            'status':
                200,
            'unavailable':
                False,
            'url':
                'https://careers.amd.com/robots.txt'
        },
        'rate_limit_strikes':
            0,
        'rate_limit_until':
            0,
        'rates': [],
        'schema':
            1,
        'starts': [
            1795275262.7519517, 1795275279.9350955, 1795689758.9230566,
            1795689762.4493124, 1795689781.818119, 1795689785.9054186,
            1795690478.3453643, 1795690513.8573203, 1796502617.9221582,
            1796502654.5647063, 1796503393.111066, 1796503947.2087557,
            1796509503.1398008, 1796509515.6649878, 1796509546.0803313
        ],
        'target':
            'https://careers.amd.com/api/jobs?page=1&tags1=Yes&internal=false'
    }
}

_JOURNAL = None
_END = None
_COLLECTION_END = None
_QUIET_UNTIL = None
_LAST_COMPLETION = None
_LAST_INVENTORY_COMPLETION = None
_FIRST_WIRE = False
_HISTORY = None
_CURRENT_IDENTITY = None
_PUBLISHING = False
_FAILED = False
_ROBOTS = {}
_EXPORT_PIN = None


class AdapterError(Exception):

    def __init__(self, message, stage="parse"):
        super().__init__(message)
        self.stage = stage


class DeadlineExceeded(BaseException):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):

    def redirect_request(self, request, fp, code, message, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(NoRedirect)


def utc_now():
    return datetime.now(
        timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def safe_error(error):
    text = re.sub(r"https?://[^\s]+", "[source URL]", str(error))
    text = re.sub(r"(?i)(bearer|token|password|secret)\s*[:= ]\s*\S+",
                  r"\1 [redacted]", text)
    return " ".join(text.split())[:400]


def check_time():
    limit = min(v for v in (_END, _COLLECTION_END) if v is not None)
    if time.monotonic() >= limit:
        raise DeadlineExceeded("Nonrenewable runtime deadline reached")
    return limit - time.monotonic()


def numeric(value):
    return type(value) in (
        int, float) and math.isfinite(value) and 0 <= value <= 253402300799


# The sole reviewed AMD policy was re-fetched during run 50068204403.
_REVIEWED_POLICY = "5ef08c756f69e936e0864e8dff8e7420603b5719ecff8ce4447551d861f84954"
_MAX_UNREACHABLE_AGE = 7 * 86400


def reviewed_policy(state):
    policies = state["policies"].get(HOST, [])
    return (len(policies) == 1 and policies[0]["status"] == 200 and
            policies[0]["sha256"] == _REVIEWED_POLICY)


def validate_state(value):
    keys = {
        "schema", "family", "starts", "completed", "inventory_completed",
        "interval", "page_interval", "not_before", "strikes", "blocked",
        "pending", "unknown_history", "policies", "generation",
        "legacy_research"
    }
    if (not isinstance(value, dict) or set(value) - {"robots_checked"} != keys or
            type(value["schema"]) is not int or value["schema"] != 1 or
            value["family"] != FAMILY or value["unknown_history"] is not True or
            type(value["blocked"]) is not bool or
            type(value["strikes"]) is not int or
            not 0 <= value["strikes"] <= 100 or
            type(value["generation"]) is not int or value["generation"] < 0):
        raise AdapterError("Untrusted AMD state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError("Original AMD research provenance changed", "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported AMD state clock", "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained AMD pacing", "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending AMD owner", "access")
    if not isinstance(value["policies"], dict):
        raise AdapterError("Invalid retained robots history", "access")
    for host, policies in value["policies"].items():
        if host != HOST or not isinstance(policies, list):
            raise AdapterError("Untrusted robots origin", "access")
        for policy in policies:
            if (not isinstance(policy, dict) or
                    set(policy) != {"status", "sha256", "rules"} or
                    type(policy["status"]) is not int or
                    not isinstance(policy["rules"], str) or
                    not re.fullmatch(r"[0-9a-f]{64}", policy["sha256"]) or
                    hashlib.sha256(policy["rules"].encode()).hexdigest()
                    != policy["sha256"]):
                raise AdapterError("Untrusted robots bytes", "access")
    if "robots_checked" in value:
        checked = value["robots_checked"]
        if (not numeric(checked) or checked > value["completed"] or
                checked not in value["starts"] or not reviewed_policy(value)):
            raise AdapterError("Invalid AMD policy receipt", "access")
    return value


def merge_state(left, right):
    left, right = validate_state(left), validate_state(right)
    result = copy.deepcopy(left)
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before", "strikes", "generation"):
        result[key] = max(left[key], right[key])
    result["starts"] = sorted(set(left["starts"] + right["starts"]))
    result["blocked"] = left["blocked"] or right["blocked"]
    pending = [v["pending"] for v in (left, right) if v["pending"] is not None]
    if pending and any(p != pending[0] for p in pending):
        raise AdapterError("Conflicting pending AMD owners", "access")
    result["pending"] = copy.deepcopy(pending[0]) if pending else None
    for host, policies in right["policies"].items():
        target = result["policies"].setdefault(host, [])
        for policy in policies:
            if policy not in target:
                target.append(copy.deepcopy(policy))
    # A local timestamp alone cannot grant access after rehydration.
    if left.get("robots_checked") != right.get("robots_checked"):
        result.pop("robots_checked", None)
    if not reviewed_policy(result):
        result.pop("robots_checked", None)
    return validate_state(result)


class Journal:
    """One pinned private inode, held exclusively through the whole collection."""

    def __init__(self, incoming):
        self.fd = self.parent = None
        try:
            self.initialize(incoming)
        except BaseException:
            self.close()
            raise

    def initialize(self, incoming):
        self.fatal = False
        self.fd = self.parent = None
        self.ack = None
        self.path = os.path.join(tempfile.gettempdir(),
                                 FAMILY + "-" + str(os.getuid()))
        new_directory = False
        try:
            os.mkdir(self.path, 0o700)
            new_directory = True
        except FileExistsError:
            pass
        self.parent = os.open(self.path,
                              os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(self.parent)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise AdapterError("Unsafe AMD state directory", "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError("AMD journal has a retained failure marker",
                               "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature AMD journal is missing", "access")
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_CREAT | os.O_EXCL |
                              os.O_NOFOLLOW,
                              0o600,
                              dir_fd=self.parent)
            created = True
        self.identity = (os.fstat(self.fd).st_dev, os.fstat(self.fd).st_ino)
        fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.verify(False)
        raw = self.read()
        self.ack = raw
        if created:
            if raw:
                raise AdapterError("New journal was unexpectedly populated",
                                   "access")
            self.state = copy.deepcopy(validate_state(incoming))
        else:
            try:
                local = validate_state(json.loads(raw))
            except (ValueError, TypeError):
                raise AdapterError("Mature AMD journal is unavailable",
                                   "access") from None
            self.state = merge_state(local, incoming)
        self.save()
        os.fsync(self.parent)

    def read(self):
        parts, offset = [], 0
        while offset <= MAX_STATE_BYTES:
            part = os.pread(self.fd, min(65536, MAX_STATE_BYTES + 1 - offset),
                            offset)
            if not part:
                break
            parts.append(part)
            offset += len(part)
        if offset > MAX_STATE_BYTES:
            raise AdapterError("AMD state exceeds safe byte bound", "access")
        return b"".join(parts)

    def verify(self, check_bytes=True):
        parent = os.fstat(self.parent)
        linked_parent = os.stat(self.path, follow_symlinks=False)
        info = os.fstat(self.fd)
        linked = os.stat("state.json",
                         dir_fd=self.parent,
                         follow_symlinks=False)
        if ((parent.st_dev, parent.st_ino) != self.parent_id or
            (linked_parent.st_dev, linked_parent.st_ino) != self.parent_id or
                parent.st_uid != os.getuid() or
                stat.S_IMODE(parent.st_mode) != 0o700 or
            (info.st_dev, info.st_ino) != self.identity or
            (linked.st_dev, linked.st_ino) != self.identity or
                not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
                info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
            raise AdapterError("AMD journal identity changed", "access")
        probe = os.open("state.json",
                        os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                        dir_fd=self.parent)
        try:
            try:
                fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                pass
            else:
                fcntl.flock(probe, fcntl.LOCK_UN)
                raise AdapterError("AMD journal ownership lock was lost",
                                   "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("AMD journal generation changed", "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("AMD journal failure is sticky", "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("AMD state capacity exceeded", "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short AMD state write")
                self.ack += raw[offset:offset + count]
                self.verify()
            os.fsync(self.fd)
            self.verify()
        except BaseException:
            self.fatal = True
            # The original pinned inode is invalidated before any fallible
            # marker or workflow-output operation. Even a fully written but
            # unacknowledged settlement cannot become a fresh-process budget.
            try:
                info = os.fstat(self.fd)
                if ((info.st_dev, info.st_ino) == self.identity and
                        info.st_uid == os.getuid() and info.st_nlink == 1 and
                        stat.S_ISREG(info.st_mode) and
                        stat.S_IMODE(info.st_mode) == 0o600):
                    os.ftruncate(self.fd, 0)
                    os.fsync(self.fd)
            except BaseException:
                pass
            try:
                marker = os.open("failed",
                                 os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                                 os.O_NOFOLLOW,
                                 0o600,
                                 dir_fd=self.parent)
                try:
                    os.write(marker, b"Unacknowledged AMD journal mutation\n")
                    os.fsync(marker)
                finally:
                    os.close(marker)
                os.fsync(self.parent)
            except BaseException:
                pass
            invalidate_export()
            raise

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None
        if self.parent is not None:
            os.close(self.parent)
            self.parent = None


def output_ready(ready):
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        descriptor = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid(
            ) or info.st_nlink != 1:
                raise AdapterError("Unsafe workflow output", "access")
            os.write(descriptor,
                     ("pacing_ready=" + str(ready).lower() + "\n").encode())
        finally:
            os.close(descriptor)


def artifact_identity(parent, descriptor, linked=True):
    path = os.environ.get("AMD_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned AMD artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("AMD artifact identity changed", "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("AMD_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe AMD artifact directory", "access")
    parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    descriptor = None
    try:
        flags = os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK
        try:
            descriptor = os.open(os.path.basename(path), flags, dir_fd=parent)
        except FileNotFoundError:
            if not create:
                os.close(parent)
                return None
            descriptor = os.open(os.path.basename(path),
                                 flags | os.O_CREAT | os.O_EXCL,
                                 0o600,
                                 dir_fd=parent)
        artifact_identity(parent, descriptor)
        _EXPORT_PIN = (parent, descriptor)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    except BaseException:
        if descriptor is not None:
            os.close(descriptor)
        os.close(parent)
        raise


def invalidate_export():
    """Invalidate original owned bytes before fallible workflow signaling.

    A replaced path is never opened as a substitute for our already pinned inode.
    """
    target = tuple(
        os.dup(fd) for fd in _EXPORT_PIN) if _EXPORT_PIN else export_target()
    if target:
        parent, descriptor = target
        try:
            artifact_identity(parent, descriptor, linked=False)
            os.ftruncate(descriptor, 0)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
            os.close(parent)
    output_ready(False)


def infrastructure(url,
                   method="GET",
                   payload=None,
                   token=None,
                   limit=MAX_STATE_BYTES):
    """Bounded infrastructure transport; authentication never follows redirects."""
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json"
    }
    if token:
        headers["Authorization"] = "Bearer " + token
    body = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url,
                                     data=body,
                                     headers=headers,
                                     method=method)
    try:
        response = _OPENER.open(request, timeout=min(30, check_time()))
    except urllib.error.HTTPError as error:
        response = error
    with response:
        data = response.read(limit + 1)
        if len(data) > limit:
            raise AdapterError("Infrastructure response exceeds byte bound",
                               "access")
        return response.status, dict(response.headers.items()), data


def github(path,
           repository=REPOSITORY,
           method="GET",
           payload=None,
           token=None,
           missing=False):
    status, _, body = infrastructure(
        "https://api.github.com/repos/" + repository + path,
        method,
        payload,
        token if token is not None else os.environ.get("GITHUB_TOKEN"),
    )
    if missing and status == 404:
        return None
    if status not in {200, 201}:
        raise AdapterError("GitHub infrastructure returned HTTP " + str(status),
                           "access")
    try:
        return json.loads(body)
    except ValueError:
        raise AdapterError("Invalid GitHub JSON", "access") from None


def run_identity(run, definition):
    if (not isinstance(run, dict) or
            run.get("workflow_id") != definition["id"] or
            run.get("path") != WORKFLOW_PATH or
            run.get("head_branch") != "main" or
            run.get("repository", {}).get("full_name") != REPOSITORY or
            run.get("head_repository", {}).get("full_name") != REPOSITORY or
            type(run.get("id")) is not int or run["id"] <= 0 or
            type(run.get("run_attempt")) is not int or
            run["run_attempt"] <= 0 or
            not re.fullmatch(r"[0-9a-f]{40}", run.get("head_sha", ""))):
        raise AdapterError("Untrusted AMD workflow identity", "access")
    return run["id"], run["run_attempt"], run["head_sha"]


def parse_timestamp(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset(
    ) is None or not 0 <= parsed.timestamp() <= time.time() + 1:
        raise ValueError("Invalid timestamp")
    return parsed.timestamp()


def job_identity(run, definition, current=False):
    identity = run_identity(run, definition)
    result = github(
        f"/actions/runs/{identity[0]}/attempts/{identity[1]}/jobs?per_page=100")
    jobs = result.get("jobs")
    if type(result.get("total_count")
           ) is not int or result["total_count"] != 1 or not isinstance(
               jobs, list) or len(jobs) != 1:
        raise AdapterError("Incomplete AMD job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted AMD source job", "access")
    start = parse_timestamp(job["started_at"])
    end = None if current else parse_timestamp(job["completed_at"])
    if end is not None and end < start:
        raise AdapterError("Invalid job chronology", "access")
    return {
        "identity": identity,
        "start": start,
        "end": end,
        "job": job["id"],
        "conclusion": job.get("conclusion")
    }


def verify_research_owners():
    """Verify every retired actual research owner before the one native handoff."""
    for owner in RESEARCH_OWNERS:
        definition = github(f"/actions/workflows/{owner['workflow_id']}",
                            NATIVE_REPOSITORY)
        if (definition.get("state") != "disabled_manually" or
                definition.get("path") != owner["workflow"]):
            raise AdapterError("AMD research owner is not retired", "access")
        run = github(f"/actions/runs/{owner['run_id']}", NATIVE_REPOSITORY)
        expected = {
            "id": owner["run_id"],
            "workflow_id": owner["workflow_id"],
            "head_sha": owner["head_sha"],
            "head_branch": owner["ref"][11:],
            "run_attempt": 1,
            "path": owner["workflow"],
            "status": "completed",
            "conclusion": owner["conclusion"]
        }
        if any(run.get(k) != v for k, v in expected.items()):
            raise AdapterError("AMD predecessor run changed", "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed AMD predecessor attempt", "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved AMD predecessor jobs", "access")
        job = jobs["jobs"][0]
        if any(
                job.get(k) != v for k, v in {
                    "id": owner["job_id"],
                    "run_id": owner["run_id"],
                    "run_attempt": 1,
                    "head_sha": owner["head_sha"],
                    "head_branch": owner["ref"][11:],
                    "status": "completed",
                    "conclusion": owner["conclusion"]
                }.items()):
            raise AdapterError("AMD predecessor job identity changed", "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError("Latest AMD research state is unavailable", "access")
    artifact = artifacts[0]
    if (artifact.get("id") != 15956531211 or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Latest AMD research artifact ownership differs",
                           "access")
    status, headers, _ = infrastructure(
        f"https://api.github.com/repos/{NATIVE_REPOSITORY}/actions/artifacts/{artifact['id']}/zip",
        token=os.environ.get("GITHUB_TOKEN"),
        limit=4096)
    location = next((v for k, v in headers.items() if k.lower() == "location"),
                    "")
    parsed = urllib.parse.urlsplit(location)
    if (status != 302 or parsed.scheme != "https" or not parsed.hostname or
            parsed.username or parsed.password or parsed.port or
            not parsed.hostname.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com"))):
        raise AdapterError("Unsafe AMD research artifact redirect", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("AMD research archive digest differs", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe AMD research archive", "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original AMD acknowledged state differs", "access")


def native_history():
    """Require a uniquely approved, genuine hosted native collection attempt."""
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            "DATA_SOURCE_TOKEN" in os.environ or
            os.environ.get("GITHUB_REPOSITORY") != NATIVE_REPOSITORY or
            os.environ.get("GITHUB_REF") != "refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or
            os.environ.get("GITHUB_JOB") != "collect" or
            os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise AdapterError("AMD native execution is not authorized", "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("AMD native identity is missing", "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("AMD native workflow environment differs", "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError("AMD native requires an exact first branch creation",
                           "access")
    run_id = int(run_text)
    run = github(f"/actions/runs/{run_id}", NATIVE_REPOSITORY)
    expected = {
        "id": run_id,
        "run_attempt": 1,
        "head_sha": head,
        "head_branch": NATIVE_BRANCH,
        "status": "in_progress",
        "event": "push",
        "path": NATIVE_WORKFLOW
    }
    if (any(run.get(k) != v for k, v in expected.items()) or
            run.get("actor", {}).get("id") != 12278069 or
            run.get("triggering_actor", {}).get("id") != 12278069 or
            run.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            run.get("head_repository",
                    {}).get("full_name") != NATIVE_REPOSITORY):
        raise AdapterError("Untrusted AMD native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing AMD native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("AMD native workflow is not active", "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved AMD native jobs", "access")
    job = jobs["jobs"][0]
    if any(
            job.get(k) != v for k, v in {
                "run_id": run_id,
                "run_attempt": 1,
                "head_sha": head,
                "head_branch": NATIVE_BRANCH,
                "name": "collect",
                "status": "in_progress"
            }.items()):
        raise AdapterError("AMD native job identity mismatch", "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("AMD native run is not the sole attempt", "access")
    wanted = {
        f"Approved AMD native run head {head}",
        "Approved AMD native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved AMD research owner state " + RESEARCH_JOURNAL_SHA256
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/233/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved AMD native grants", "access")
        for comment in comments:
            if (comment.get("user", {}).get("id") == 12278069 and
                    comment.get("user", {}).get("type") == "User" and
                    comment.get("created_at") == comment.get("updated_at") and
                    comment.get("created_at", "z") < run["created_at"] and
                    wanted.issubset(set(comment.get("body", "").splitlines()))):
                grants.append(comment["id"])
        if len(comments) < 100:
            break
    else:
        raise AdapterError("Incomplete AMD grant inventory", "access")
    if len(grants) != 1:
        raise AdapterError("Exact independent AMD native approval missing",
                           "access")
    expected_research = {o["workflow_id"] for o in RESEARCH_OWNERS}
    for repository, expected_ids in ((NATIVE_REPOSITORY,
                                      expected_research | {workflow_id}),
                                     (REPOSITORY, set())):
        ids, source_ids, total = set(), set(), None
        for page in range(1, 101):
            inventory = github(f"/actions/workflows?per_page=100&page={page}",
                               repository)
            count, rows = inventory.get("total_count"), inventory.get(
                "workflows")
            if (type(count) is not int or count < 0 or
                    not isinstance(rows, list) or
                    total is not None and count != total):
                raise AdapterError("AMD owner inventory changed", "access")
            total = count
            for item in rows:
                identifier = item.get("id")
                if type(identifier) is not int or identifier in ids:
                    raise AdapterError("Ambiguous AMD owner identity", "access")
                ids.add(identifier)
                if "amd" in (str(item.get("name", "")) +
                             str(item.get("path", ""))).lower():
                    source_ids.add(identifier)
            if len(rows) < 100:
                break
        if len(ids) != total or source_ids != expected_ids:
            raise AdapterError("Unreviewed AMD publisher owner exists",
                               "access")
    verify_research_owners()
    return workflow_id, [], (run_id, 1, head)


def native_handoff_state():
    """Restore only the independently accepted genuine native successor."""
    handoff = NATIVE_HANDOFF
    if not isinstance(handoff, dict) or set(handoff) != {
            "run_id", "workflow_id", "head_sha", "artifact_id", "state_sha256"
    }:
        raise AdapterError(
            "AMD native successor is not yet accepted for production", "access")
    verify_research_owners()
    run = github(f"/actions/runs/{handoff['run_id']}", NATIVE_REPOSITORY)
    if any(
            run.get(key) != value for key, value in {
                "id": handoff["run_id"],
                "workflow_id": handoff["workflow_id"],
                "head_sha": handoff["head_sha"],
                "head_branch": NATIVE_BRANCH,
                "path": NATIVE_WORKFLOW,
                "run_attempt": 1,
                "status": "completed",
                "conclusion": "success"
            }.items()):
        raise AdapterError("Accepted AMD native successor changed", "access")
    definition = github(f"/actions/workflows/{handoff['workflow_id']}",
                        NATIVE_REPOSITORY)
    runs = github(
        f"/actions/workflows/{handoff['workflow_id']}/runs?per_page=2",
        NATIVE_REPOSITORY)
    if (definition.get("state") != "disabled_manually" or
            definition.get("path") != NATIVE_WORKFLOW or
            runs.get("total_count") != 1 or
        [item.get("id") for item in runs.get("workflow_runs", [])
        ] != [handoff["run_id"]]):
        raise AdapterError("AMD native producer is not exclusively retired",
                           "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete AMD native successor job", "access")
    if any(
            jobs["jobs"][0].get(key) != value for key, value in {
                "run_id": handoff["run_id"],
                "head_sha": handoff["head_sha"],
                "head_branch": NATIVE_BRANCH,
                "run_attempt": 1,
                "name": "collect",
                "status": "completed",
                "conclusion": "success"
            }.items()):
        raise AdapterError("AMD native successor job identity changed",
                           "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError("Incomplete AMD native artifact inventory", "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1:
        raise AdapterError("Accepted AMD native state artifact missing",
                           "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError("AMD native successor state digest differs",
                           "access")
    return state


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-amd.yml", missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError("AMD workflow definition is unavailable",
                               "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError("AMD workflow is not serialized for this mode",
                           "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted AMD identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted AMD execution", "access")
    rows, seen, total, found = [], set(), None, False
    page = 1
    while True:
        result = github(
            f"/actions/workflows/{definition['id']}/runs?per_page=100&page={page}"
        )
        runs = result.get("workflow_runs")
        count = result.get("total_count")
        if type(count) is not int or count < 0 or not isinstance(
                runs, list) or len(
                    runs) > 100 or total is not None and count != total:
            raise AdapterError("Unstable AMD workflow inventory", "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate AMD workflow run", "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError("Current AMD source is not running",
                                       "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError("Another AMD attempt is active",
                                       "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact AMD attempt", "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete AMD workflow history", "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current AMD run is absent from history", "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous AMD job completion chronology", "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/amd/adapter.py",
         hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),
        (WORKFLOW_PATH, WORKFLOW_SHA256),
    ):
        item = github("/contents/" + path + "?ref=" + head)
        if item.get("encoding") != "base64" or not isinstance(
                item.get("content"), str):
            return False
        actual = hashlib.sha256(base64.b64decode(item["content"])).hexdigest()
        if actual != expected:
            return False
    return True


def download_state(row, artifact, workflow_id, repository=REPOSITORY):
    identity = row["identity"]
    if (type(artifact.get("id")) is not int or artifact["id"] <= 0 or
            artifact.get("expired") is not False or
            artifact.get("workflow_run", {}).get("id") != identity[0] or
            artifact.get("workflow_run", {}).get("head_sha") != identity[2] or
            not re.fullmatch(r"sha256:[0-9a-f]{64}", artifact.get("digest",
                                                                  ""))):
        raise AdapterError("Untrusted owned AMD artifact", "access")
    status, headers, _ = infrastructure(
        f"https://api.github.com/repos/{repository}/actions/artifacts/{artifact['id']}/zip",
        token=os.environ.get("GITHUB_TOKEN"),
        limit=4096,
    )
    location = next((v for k, v in headers.items() if k.lower() == "location"),
                    "")
    parsed = urllib.parse.urlsplit(location)
    if (status != 302 or parsed.scheme != "https" or not parsed.hostname or
            parsed.username or parsed.password or parsed.port or
            not parsed.hostname.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com"))):
        raise AdapterError("Unsafe AMD artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("AMD artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe AMD artifact archive", "access")
        envelope = json.loads(archive.read(entries[0]))
    expected = {
        "schema", "repository", "source", "family", "workflow_id", "run_id",
        "run_attempt", "head_sha", "state"
    }
    if (not isinstance(envelope, dict) or set(envelope) != expected or
            type(envelope["schema"]) is not int or envelope["schema"] != 1 or
            any(
                type(envelope[k]) is not int
                for k in ("workflow_id", "run_id", "run_attempt")) or
            envelope["repository"] != repository or
            envelope["source"] != SOURCE_ID or envelope["family"] != FAMILY or
            envelope["workflow_id"] != workflow_id or
        (envelope["run_id"], envelope["run_attempt"],
         envelope["head_sha"]) != identity):
        raise AdapterError("AMD artifact ownership mismatch", "access")
    state = validate_state(envelope["state"])
    # The legacy format retained policy bytes but lacked an explicit clock.
    # Bind this migration only to the independently verified producer ZIP.
    if (repository == REPOSITORY and workflow_id == 442466764 and
            identity == (50504046656, 1, "753bbd47121121f767fb81532339c93cdc43e027") and
            artifact["id"] == 17316895358 and artifact["digest"] ==
            "sha256:20327af167e66f0e7254175d34ab58be5d9754072835d7a9f6fb24810dc83f51"
            and reviewed_policy(state)):
        start = parse_timestamp("2026-12-17T13:50:15Z")
        state["robots_checked"] = min(t for t in state["starts"] if t >= start)
    return validate_state(state)


def restored_state():
    global _HISTORY, _CURRENT_IDENTITY
    _HISTORY = history()
    workflow_id, rows, _CURRENT_IDENTITY = _HISTORY
    boundary = 0
    for row in rows:
        run_id, attempt, _ = row["identity"]
        result = github(f"/actions/runs/{run_id}/artifacts?per_page=100")
        artifacts = result.get("artifacts")
        if type(result.get("total_count")) is not int or not isinstance(
                artifacts, list) or result["total_count"] != len(artifacts):
            raise AdapterError("Incomplete AMD artifact inventory", "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest AMD state missing without a no-access proof", "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/amd?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published AMD source has lost its owned history", "access")
        if _PUBLISHING:
            incoming = native_handoff_state()
        else:
            verify_research_owners()
            verify_research_seed()
            incoming = copy.deepcopy(validate_state(BOOTSTRAP_STATE))
    incoming = copy.deepcopy(incoming)
    if boundary:
        incoming["not_before"] = max(
            incoming["not_before"],
            boundary + max(incoming["interval"], incoming["page_interval"]))
    return validate_state(incoming)


def export_state():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    invalidate_export()
    if _JOURNAL is None or _JOURNAL.fatal or _FAILED or _CURRENT_IDENTITY is None:
        return
    _JOURNAL.verify()
    identity = _CURRENT_IDENTITY
    envelope = {
        "schema": 1,
        "repository": REPOSITORY if _PUBLISHING else NATIVE_REPOSITORY,
        "source": SOURCE_ID,
        "family": FAMILY,
        "workflow_id": _HISTORY[0],
        "run_id": identity[0],
        "run_attempt": identity[1],
        "head_sha": identity[2],
        "state": validate_state(_JOURNAL.state)
    }
    raw = json.dumps(envelope, sort_keys=True).encode()
    parent, descriptor = export_target(True)
    try:
        os.ftruncate(descriptor, 0)
        offset = 0
        while offset < len(raw):
            artifact_identity(parent, descriptor)
            count = os.pwrite(descriptor, raw[offset:], offset)
            if count <= 0:
                raise OSError("Short artifact write")
            offset += count
        os.fsync(descriptor)
        os.fsync(parent)
        artifact_identity(parent, descriptor)
        _JOURNAL.verify()
        if os.pread(descriptor, len(raw) + 1, 0) != raw:
            raise OSError("AMD artifact readback mismatch")
    except BaseException:
        os.ftruncate(descriptor, 0)
        os.fsync(descriptor)
        raise
    finally:
        os.close(descriptor)
        os.close(parent)
    try:
        output_ready(True)
    except BaseException:
        invalidate_export()
        raise


@contextlib.contextmanager
def execution():
    global _JOURNAL, _END, _QUIET_UNTIL, _FIRST_WIRE, _COLLECTION_END, _EXPORT_PIN
    if _END is not None or _FAILED:
        raise AdapterError("Nested or failed AMD execution refused", "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    _END = time.monotonic() + RUN_SECONDS
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("AMD runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, RUN_SECONDS)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError("AMD retains unresolved source access", "access")
        _QUIET_UNTIL = time.monotonic() + 60
        yield
    finally:
        _COLLECTION_END = None
        try:
            export_state()
        finally:
            if _JOURNAL is not None:
                _JOURNAL.close()
            _JOURNAL = None
            if _EXPORT_PIN is not None:
                for descriptor in _EXPORT_PIN:
                    os.close(descriptor)
                _EXPORT_PIN = None
            _END = _QUIET_UNTIL = None
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)


def publisher_url(url, robots=False):
    parsed = urllib.parse.urlsplit(url)
    allowed = parsed.path == "/robots.txt" and not parsed.query if robots else (
        parsed.path == "/api/jobs" and re.fullmatch(
            r"page=[1-9][0-9]*&(?:categories=Student%20%2F%20Intern%20%2F%20Temp|tags1=Yes)&internal=false",
            parsed.query))
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or
            parsed.fragment or not allowed):
        raise AdapterError("Outside reviewed AMD public inventory routes",
                           "access")
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained AMD access barrier", "access")
    while True:
        check_time()
        wall = time.time()
        target = max(state["not_before"],
                     state["completed"] + state["interval"])
        if len(state["starts"]) >= 5:
            target = max(target, state["starts"][-5] + 60.001)
        wait = max(0, target - wall, _QUIET_UNTIL - time.monotonic())
        if _LAST_COMPLETION is not None:
            wait = max(wait,
                       _LAST_COMPLETION + state["interval"] - time.monotonic())
        if inventory:
            wait = max(
                wait,
                state["inventory_completed"] + state["page_interval"] - wall)
            if _LAST_INVENTORY_COMPLETION is not None:
                wait = max(
                    wait, _LAST_INVENTORY_COMPLETION + state["page_interval"] -
                    time.monotonic())
        if wait <= 0:
            return
        if wait + 30 >= check_time():
            raise AdapterError("Retained AMD delay exceeds collection budget",
                               "access")
        time.sleep(min(wait, 1))


def retry_after(value, now):
    if not value:
        return 0
    try:
        seconds = float(value)
        return now + seconds if numeric(seconds) else 0
    except ValueError:
        try:
            result = email.utils.parsedate_to_datetime(value)
            return max(
                0, result.timestamp()) if result.utcoffset() is not None else 0
        except (ValueError, TypeError, OverflowError):
            return 0


class Node:

    def __init__(self, tag, attrs=None):
        self.tag, self.attrs, self.children = tag, attrs or {}, []

    def nodes(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Node):
                result.extend(child.nodes(predicate))
        return result

    def text(self):
        if self.tag in {
                "script", "style", "template", "noscript"
        } or self.attrs.get(
                "aria-hidden") == "true" or "display:none" in self.attrs.get(
                    "style", "").replace(" ", ""):
            return ""
        return " ".join(" ".join(c.text() if isinstance(c, Node) else c
                                 for c in self.children).split())


class Document(HTMLParser):
    VOID = {
        "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"
    }

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs))
        self.stack[-1].children.append(node)
        if tag not in self.VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack[-1].tag == tag and tag not in self.VOID:
            self.stack.pop()

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def has_class(node, name):
    return name in node.attrs.get("class", "").split()


def visible_refusal(text):
    root = Document(text).root

    def strip(node):
        node.children = [
            c for c in node.children if not isinstance(c, Node) or
            c.tag not in {"nav", "header", "footer", "aside"}
        ]
        for child in node.children:
            if isinstance(child, Node):
                strip(child)

    strip(root)
    return bool(
        re.search(
            r"\b(access denied|verify (?:that )?you are human|unusual traffic|checking your browser|enable cookies to continue)\b",
            root.text(), re.I))


def robots_decision(url):
    policies = _JOURNAL.state["policies"].get(HOST, [])
    if not policies:
        raise AdapterError("AMD robots provenance missing", "access")
    for policy in policies:
        if policy["status"] != 200:
            continue
        parser = urllib.robotparser.RobotFileParser("https://" + HOST +
                                                    "/robots.txt")
        parser.parse(policy["rules"].splitlines())
        if not parser.can_fetch("YouthOppsBot", url):
            _JOURNAL.state["blocked"] = True
            _JOURNAL.save()
            raise AdapterError("AMD robots refuses this public target",
                               "access")
        delay = parser.crawl_delay("YouthOppsBot")
        rate = parser.request_rate("YouthOppsBot")
        if delay is not None:
            _JOURNAL.state["interval"] = max(_JOURNAL.state["interval"], delay)
        if rate and rate.requests:
            _JOURNAL.state["interval"] = max(_JOURNAL.state["interval"],
                                             rate.seconds / rate.requests)


def policy_available(state):
    """Reuse only a verified AMD policy during a bounded outage."""
    checked = state.get("robots_checked")
    return (_PUBLISHING and checked is not None and reviewed_policy(state)
            and not state["blocked"] and state["pending"] is None
            and not _FAILED and not _JOURNAL.fatal
            and state["completed"] <= time.time() < checked + _MAX_UNREACHABLE_AGE)


def check_policy_age(state):
    if _ROBOTS.get(HOST) == "cached" and not policy_available(state):
        raise AdapterError("AMD cached policy is no longer valid", "access")


def transport_reason(cause):
    """Expose only the failure category, never an exception or request headers."""
    if isinstance(cause, socket.gaierror):
        return "DNS resolution"
    if isinstance(cause, TimeoutError):
        return "timeout"
    if isinstance(cause, ConnectionResetError):
        return "connection reset"
    if isinstance(cause, ConnectionRefusedError):
        return "connection refused"
    return "network error"


def fetch_source(url, inventory=False, robots=False):
    global _FAILED, _FIRST_WIRE, _LAST_COMPLETION, _LAST_INVENTORY_COMPLETION
    publisher_url(url, robots)
    if (_FAILED or _JOURNAL.fatal or _JOURNAL.state["pending"] is not None or
            _JOURNAL.state["blocked"]):
        raise AdapterError("Retained AMD access barrier", "access")
    if not robots and HOST not in _ROBOTS:
        fetch_source("https://" + HOST + "/robots.txt", robots=True)
    for redirect in range(4):
        publisher_url(url, robots)
        for attempt in range(3):
            if not robots:
                check_policy_age(_JOURNAL.state)
                # A cached-policy decision is a durable transaction of its own;
                # it is not a physical request or a renewed rolling allowance.
                _JOURNAL.state["pending"] = {
                    "id": uuid.uuid4().hex,
                    "url": url,
                    "inventory": inventory,
                    "started": time.time()
                }
                _JOURNAL.save()
                if _ROBOTS.get(HOST) == "cached":
                    robots_decision(SOURCE_URL)
                robots_decision(url)
                _JOURNAL.save()
                _JOURNAL.state["pending"] = None
                _JOURNAL.save()
            pace(inventory)
            if not _FIRST_WIRE:
                if history() != _HISTORY:
                    raise AdapterError("AMD coordination changed before access",
                                       "access")
                _FIRST_WIRE = True
            state = _JOURNAL.state
            if not robots:
                check_policy_age(state)
            state["pending"] = {
                "id": uuid.uuid4().hex,
                "url": url,
                "inventory": inventory,
                "started": time.time()
            }
            state["starts"].append(state["pending"]["started"])
            state["starts"] = sorted(set(state["starts"]))
            _JOURNAL.save()
            request = urllib.request.Request(url,
                                             headers={
                                                 "User-Agent": USER_AGENT,
                                                 "Accept-Encoding": "identity"
                                             })
            assert request.get_header("User-agent") == USER_AGENT
            response = None
            received = False
            assessed = False
            redirect_to = None
            try:
                _JOURNAL.verify()
                if time.monotonic() < _QUIET_UNTIL:
                    raise AdapterError(
                        "Monotonic AMD startup floor has not passed", "access")
                try:
                    # Give a slow robots endpoint more time on the final attempt.
                    limit = 60 if robots and attempt == 2 else 30
                    response = _OPENER.open(request,
                                            timeout=min(limit, check_time()))
                except urllib.error.HTTPError as error:
                    response = error
                received = True
                with response:
                    status = response.status
                    challenge = any(
                        value.strip().casefold() == "challenge"
                        for value in response.headers.get_all("Cf-Mitigated", []))
                    if challenge:
                        state["blocked"] = True
                    now = time.time()
                    state["not_before"] = max(
                        state["not_before"],
                        retry_after(response.headers.get("Retry-After"), now))
                    if status == 429:
                        state["strikes"] += 1
                        state["interval"] *= 2
                        state["page_interval"] *= 2
                        state["not_before"] = max(
                            state["not_before"],
                            now + 1800 * 2**(state["strikes"] - 1))
                    _JOURNAL.save()
                    body = response.read(MAX_BODY_BYTES + 1)
                    if len(body) > MAX_BODY_BYTES:
                        raise AdapterError(
                            "AMD response exceeds safe byte bound", "fetch")
                    lengths = response.headers.get_all("Content-Length", [])
                    if lengths:
                        values = [
                            part.strip()
                            for value in lengths
                            for part in value.split(",")
                        ]
                        if (any(not re.fullmatch(r"[0-9]+", value)
                                for value in values) or len(set(values)) != 1 or
                                response.headers.get("Transfer-Encoding") or
                                int(values[0]) != len(body)):
                            raise AdapterError(
                                "AMD response framing is incomplete or conflicting",
                                "fetch")
                    encoding = "utf-8" if robots else response.headers.get_content_charset(
                    ) or "utf-8"
                    text = body.decode(encoding)
                    unavailable_rep = robots and 400 <= status < 500 and status != 429
                    refused = challenge or (not unavailable_rep and visible_refusal(text))
                    if robots and status == 200 and not challenge and (re.search(
                            r"<\s*(?:!doctype|html|head|body)\b", text,
                            re.I) or not re.search(
                                r"(?im)^\s*(?:user-agent|sitemap)\s*:", text)):
                        raise AdapterError(
                            "AMD returned ambiguous robots content", "access")
                    if refused or not robots and status in {401, 403}:
                        state["blocked"] = True
                    if robots:
                        state.pop("robots_checked", None)
                    if robots and status == 200 and not challenge:
                        policy = {
                            "status": status,
                            "sha256": hashlib.sha256(text.encode()).hexdigest(),
                            "rules": text
                        }
                        policies = state["policies"].setdefault(HOST, [])
                        if policy not in policies:
                            policies.append(policy)
                        # Persist all newly observed restrictions while pending.
                        robots_decision(SOURCE_URL)
                        _ROBOTS[HOST] = True
                    elif robots and 400 <= status < 500 and status != 429 and not challenge:
                        policy = {
                            "status": status,
                            "sha256": hashlib.sha256(body).hexdigest(),
                            "rules": text
                        }
                        if policy not in state["policies"].setdefault(HOST, []):
                            state["policies"][HOST].append(policy)
                        _ROBOTS[HOST] = True
                    if not challenge and status in {301, 302, 303, 307, 308}:
                        redirect_to = urllib.parse.urljoin(
                            url, response.headers.get("Location", ""))
                        publisher_url(redirect_to, robots)
                    _JOURNAL.save()
                    assessed = True
                completed = time.time()
                _LAST_COMPLETION = time.monotonic()
                state["completed"] = max(state["completed"], completed)
                if inventory:
                    state["inventory_completed"] = max(
                        state["inventory_completed"], completed)
                    _LAST_INVENTORY_COMPLETION = _LAST_COMPLETION
                if (robots and status == 200 and not refused and not redirect
                        and reviewed_policy(state) and not state["blocked"]
                        and not any(response.headers.get_all(k, []) for k in
                                    ("Cache-Control", "Pragma", "Expires", "Age", "Vary"))):
                    state["robots_checked"] = state["pending"]["started"]
                state["pending"] = None
                _JOURNAL.save()
                if status == 429 or refused or state["blocked"]:
                    raise AdapterError(
                        "Retained AMD publisher refusal or cooldown", "access")
                if redirect_to:
                    url = redirect_to
                    break
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError("AMD returned HTTP " + str(status),
                                       "fetch")
                return text
            except (urllib.error.URLError, OSError, TimeoutError) as error:
                cause = getattr(error, "reason", error)
                ordinary = not received and not isinstance(
                    cause, ssl.SSLError) and not _JOURNAL.fatal
                if ordinary:
                    completed = time.time()
                    _LAST_COMPLETION = time.monotonic()
                    state["completed"] = max(state["completed"], completed)
                    if inventory:
                        state["inventory_completed"] = max(
                            state["inventory_completed"], completed)
                        _LAST_INVENTORY_COMPLETION = _LAST_COMPLETION
                    state["pending"] = None
                    # Keep increasing transport backoff across the three attempts.
                    state["not_before"] = max(
                        state["not_before"], completed + 30 * (2 ** attempt))
                    _JOURNAL.save()
                    if attempt < 2:
                        continue
                    if (robots and not redirect and isinstance(cause, TimeoutError)
                            and policy_available(state)):
                        # Preserve the full final timeout backoff before content.
                        _ROBOTS[HOST] = "cached"
                        print("AMD robots timed out. Applying the verified "
                              "archived policy to each inventory URL.", file=sys.stderr)
                        return ""
                    endpoint = "robots" if robots else "jobs inventory"
                    raise AdapterError(
                        f"AMD {endpoint} unavailable after three attempts: "
                        + transport_reason(cause), "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError("Unassessed AMD transport failure retained",
                                   "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("AMD retries exhausted", "fetch")
    raise AdapterError("AMD redirect bound exceeded", "fetch")


def canonical_job(url):
    parsed = urllib.parse.urlsplit(url)
    match = re.fullmatch(r"/jobs/([1-9][0-9]*)", parsed.path)
    if (parsed.scheme != "https" or parsed.hostname != HOST or not match or
            parsed.query != "lang=en-us" or parsed.fragment or parsed.port or
            parsed.username or parsed.password):
        raise AdapterError("Unreviewed AMD canonical job identity")
    return match[1], url


def inventory_url(kind, page):
    if kind not in {"student", "graduate"} or type(page) is not int or page < 1:
        raise AdapterError("Invalid AMD inventory coordinate")
    selection = ("categories=Student%20%2F%20Intern%20%2F%20Temp"
                 if kind == "student" else "tags1=Yes")
    return f"https://{HOST}/api/jobs?page={page}&{selection}&internal=false"


def validate_inventory_job(row, kind):
    if not isinstance(row, dict) or set(row) != {"data"}:
        raise AdapterError("AMD inventory row shape changed")
    job = row["data"]
    if not isinstance(job, dict):
        raise AdapterError("Invalid AMD inventory job")
    identifier = job.get("req_id")
    canonical = job.get("meta_data", {}).get("canonical_url")
    if (not isinstance(identifier, str) or
            not re.fullmatch(r"[1-9][0-9]*", identifier) or
            job.get("slug") != identifier or job.get("client_code") != "amd" or
            canonical_job(canonical)[0] != identifier or
            job.get("language") != "en-us" or
            job.get("internal") is not False or
            job.get("searchable") is not True or
            job.get("applyable") is not True or job.get("meta_data", {}).get(
                "icims", {}).get("jps_is_public") is not True):
        raise AdapterError("AMD public application identity changed")
    if kind == "graduate" and job.get("tags1") != ["Yes"]:
        raise AdapterError(
            "AMD graduate filter returned another classification")
    if kind == "student" and {v.get("name") for v in job.get("categories", [])
                             } != {"Student / Intern / Temp"}:
        raise AdapterError("AMD student filter returned another classification")
    for key in ("title", "description", "country", "country_code"):
        if not isinstance(job.get(key), str) or not job[key].strip():
            raise AdapterError("AMD required vacancy facts missing: " + key)
    if not re.fullmatch(r"[A-Z]{2}", job["country_code"]):
        raise AdapterError("AMD country code is malformed")
    apply = urllib.parse.urlsplit(job.get("apply_url", ""))
    if (apply.scheme != "https" or apply.hostname not in {
            "careers-amd.icims.com", "globalcampus-amd.icims.com",
            "global-external-amd.icims.com", "canadacareers-amd.icims.com"
    } or apply.path != f"/jobs/{identifier}/login" or apply.query or
            apply.fragment or apply.port or apply.username or apply.password):
        raise AdapterError("AMD advertised application action changed")
    # The advertised application link is validated only; no ATS request occurs.
    return job


def collect_catalog():
    """Reconcile every page of both publisher-defined early-career inventories."""
    jobs, totals = {}, {}
    for kind in ("student", "graduate"):
        page, total, page_size = 1, None, None
        seen = set()
        while total is None or len(seen) < total:
            text = fetch_source(inventory_url(kind, page), inventory=True)
            try:
                document = json.loads(text)
            except (TypeError, ValueError) as error:
                raise AdapterError(
                    "AMD inventory is not complete JSON") from error
            if not isinstance(document, dict):
                raise AdapterError("AMD inventory is not an object")
            current = document.get("totalCount")
            limit = document.get("filter", {}).get("displayLimit")
            rows = document.get("jobs")
            if (type(current) is not int or current < 0 or
                    document.get("count") != current or
                    type(limit) is not int or limit <= 0 or
                    not isinstance(rows, list)):
                raise AdapterError("AMD pagination totals are unassessed")
            if total is None:
                total, page_size = current, limit
            if current != total or limit != page_size:
                raise AdapterError("AMD inventory changed during pagination")
            if len(rows) != min(page_size, total - len(seen)):
                raise AdapterError(
                    "AMD inventory page is incomplete or repeated")
            for row in rows:
                job = validate_inventory_job(row, kind)
                identifier = job["req_id"]
                if identifier in seen:
                    raise AdapterError(
                        "AMD duplicated an inventory page or job")
                seen.add(identifier)
                if identifier in jobs and jobs[identifier]["job"] != job:
                    raise AdapterError(
                        "AMD category overlap has inconsistent facts")
                if identifier not in jobs:
                    jobs[identifier] = {"job": job, "kinds": set()}
                jobs[identifier]["kinds"].add(kind)
            page += 1
        totals[kind] = total
    return jobs, totals


def posting_date(value):
    if not isinstance(value, str):
        raise AdapterError("AMD posting date is missing")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.utcoffset() is None:
            raise ValueError()
    except (ValueError, TypeError) as error:
        raise AdapterError("AMD posting date has no valid timezone") from error
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_inventory_record(item):
    job = item["job"]
    if job["country_code"] != "US":
        return None, "outside-united-states"
    if job["country"] != "United States":
        raise AdapterError("AMD US country facts contradict each other")
    if job.get("multipleLocations") is not False:
        raise AdapterError("AMD multiple-location semantics require assessment")
    plain = Document(html.unescape(job["description"])).root.text()
    if not plain.strip():
        raise AdapterError("AMD eligibility description is empty")
    if re.search(
            r"(?:join|register for) (?:our |the )?talent (?:community|pool)|not a current vacancy|future opportunities only",
            plain, re.I):
        return None, "potential-only-registration"
    checked = utc_now()
    places = [job.get("city"), job.get("state")]
    if any(v is not None and not isinstance(v, str) for v in places):
        raise AdapterError("AMD locality facts are malformed")
    record = {
        "id":
            "amd-" + job["req_id"],
        "source":
            SOURCE_ID,
        "source_url":
            SOURCE_URL,
        "title":
            job["title"],
        "url":
            job["meta_data"]["canonical_url"],
        "category":
            "internships" if "student" in item["kinds"] else "jobs",
        "summary":
            "AMD lists this US vacancy in its student/internship or new-graduate inventory. Check the original listing for qualifications and work-authorization requirements.",
        "status":
            "open",
        "deadline":
            None,
        "published_at":
            posting_date(job["posted_date"]),
        "host_countries": ["US"],
        "eligible_countries": [],
        "location":
            ", ".join([v for v in places if v] + ["United States"]),
        "employer":
            "AMD",
        "publisher_country":
            "US",
        "attribution":
            ATTRIBUTION,
        "created_at":
            checked,
        "updated_at":
            checked,
        "first_seen_at":
            checked,
        "last_seen_at":
            checked,
        "last_checked_at":
            checked,
        "source_documents": [SOURCE_URL, job["meta_data"]["canonical_url"]],
    }
    validate_records([record])
    return record, "included-us-early-career-vacancy"


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("AMD returned an empty or invalid catalogue",
                           "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                record.get("employer") != "AMD" or
                not re.fullmatch(r"amd-[1-9][0-9]*", record.get("id", "")) or
                record["id"].lower() in seen or
                canonical_job(record.get("url", ""))[0] != record["id"][4:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or
                record.get("category") not in {"internships", "jobs"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError("Invalid AMD record identity or facts",
                               "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid AMD country facts", "validate")
        for field in ("deadline", "published_at", "created_at", "updated_at",
                      "first_seen_at", "last_seen_at", "last_checked_at"):
            value = record.get(field)
            if value is None and field in {"deadline", "published_at"}:
                continue
            if field == "published_at" and isinstance(
                    value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
                                                 value):
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                except ValueError as error:
                    raise AdapterError("Invalid AMD posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError("Invalid AMD date field: " + field,
                                   "validate") from None


def remove_expired_records(records, checked):
    validate_records(records, allow_empty=_PUBLISHING)
    now = datetime.fromisoformat(checked.replace("Z", "+00:00"))
    if now.utcoffset() is None:
        raise AdapterError("Expiry clock requires timezone", "validate")
    current = [
        r for r in records if r["deadline"] is None or
        datetime.fromisoformat(r["deadline"].replace("Z", "+00:00")) >= now
    ]
    validate_records(current, allow_empty=True)
    return current


def admitted_snapshot(cards):
    """Reconcile US facts and eligibility without treating foreign churn as loss."""
    records, excluded, material = [], {}, {}
    temporal = {
        "created_at", "updated_at", "first_seen_at", "last_seen_at",
        "last_checked_at"
    }
    for item in cards.values():
        record, reason = parse_inventory_record(item)
        if record is None:
            excluded[reason] = excluded.get(reason, 0) + 1
            continue
        records.append(record)
        job = item["job"]
        material[record["id"]] = {
            "record": {
                key: value
                for key, value in record.items()
                if key not in temporal
            },
            "description":
                Document(html.unescape(job["description"])).root.text(),
            "qualifications":
                job.get("qualifications"),
            "responsibilities":
                job.get("responsibilities"),
            "application":
                job["apply_url"],
            "employment_type":
                job.get("employment_type"),
            "publisher_classification":
                sorted(item["kinds"]),
        }
    return records, excluded, material


def collect():
    global _COLLECTION_END
    if not _PUBLISHING and "DATA_SOURCE_TOKEN" in os.environ:
        raise AdapterError("Native AMD test refuses publication credentials",
                           "access")
    if _END is None:
        with execution():
            return collect()
    _COLLECTION_END = min(_END - 240, time.monotonic() + COLLECTION_SECONDS)
    try:
        cards, totals = collect_catalog()
        records, excluded, material = admitted_snapshot(cards)
        closing, closing_totals = collect_catalog()
        _, closing_excluded, closing_material = admitted_snapshot(closing)
        if _PUBLISHING and not records and (
                not cards or cards != closing or totals != closing_totals):
            raise AdapterError(
                "An empty US result requires a stable, nonempty source inventory")
        if material != closing_material:
            raise AdapterError(
                "AMD admitted US inventory or eligibility changed during collection"
            )
        print(json.dumps({
            "source": SOURCE_ID,
            "inventory_totals": totals,
            "closing_inventory_totals": closing_totals,
            "included_us_vacancies": len(records),
            "excluded": excluded,
            "closing_excluded": closing_excluded,
            "global_ids_added": len(set(closing) - set(cards)),
            "global_ids_removed": len(set(cards) - set(closing)),
        }),
              file=sys.stderr)
        validate_records(records, allow_empty=_PUBLISHING)
        return records
    finally:
        _COLLECTION_END = None


def metadata(attempt, previous, records, error=None):
    return {
        "source":
            SOURCE_ID,
        "display_name":
            "AMD US early-career vacancies",
        "source_url":
            SOURCE_URL,
        "website_url":
            WEBSITE_URL,
        "publisher_country":
            "US",
        "attribution":
            ATTRIBUTION,
        "status":
            "fail" if error else "success",
        "last_attempt_at":
            attempt,
        "last_success_at":
            previous.get("last_success_at") if error else attempt,
        "last_checked_at":
            previous.get("last_checked_at") if error else attempt,
        "record_count":
            len(records),
        "message":
            "Collection failed; last-good data preserved" if error else
            f"Validated complete US early-career inventory retains {len(records)} vacancies",
        "error":
            safe_error(error) if error else None,
        **({
            "failure_stage": getattr(error, "stage", "runtime")
        } if error else {})
    }


def read_snapshot(token):
    ref = github("/git/ref/heads/main", DATA_REPOSITORY, token=token)
    head = ref["object"]["sha"]
    commit = github("/git/commits/" + head, DATA_REPOSITORY, token=token)
    files = {}
    for name in ("data.json", "metadata.json"):
        result = github("/contents/datas/amd/" + name + "?ref=" + head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published AMD pair", "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/amd/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError("Newer AMD source pair exists; no overwrite",
                               "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update amd collection outcome",
                "tree": tree["sha"],
                "parents": [current["head"]]
            }, token)
        status, _, _ = infrastructure(
            "https://api.github.com/repos/" + DATA_REPOSITORY +
            "/git/refs/heads/main", "PATCH", {
                "sha": commit["sha"],
                "force": False
            }, token)
        if status == 200:
            return
        if status not in {409, 422}:
            raise AdapterError("AMD atomic publication failed", "publish")
    raise AdapterError("AMD publication conflicts exceeded bound", "publish")


def run(publishing):
    token = os.environ.get("DATA_SOURCE_TOKEN") if publishing else None
    if publishing and not token:
        raise AdapterError("Publication token missing", "publish")
    snapshot = read_snapshot(token) if publishing else None
    old = json.loads(
        snapshot["files"]["data.json"]
    ) if snapshot and snapshot["files"]["data.json"] is not None else []
    previous = json.loads(
        snapshot["files"]["metadata.json"]
    ) if snapshot and snapshot["files"]["metadata.json"] is not None else {}
    validate_records(old, allow_empty=True)
    if previous and previous.get("source") != SOURCE_ID:
        raise AdapterError("Prior AMD metadata identity mismatch", "publish")
    attempt = utc_now()
    try:
        records = remove_expired_records(collect(), utc_now())
        prior = {r["id"]: r for r in old}
        temporal = {
            "created_at", "first_seen_at", "updated_at", "last_seen_at",
            "last_checked_at"
        }
        for record in records:
            before = prior.get(record["id"], {})
            same = {
                k: v for k, v in record.items() if k not in temporal
            } == {
                k: v for k, v in before.items() if k not in temporal
            }
            record["created_at"] = before.get("created_at",
                                              record["created_at"])
            record["first_seen_at"] = before.get("first_seen_at",
                                                 record["first_seen_at"])
            if same:
                record["updated_at"] = before["updated_at"]
        records.sort(key=lambda r: r["id"])
        validate_records(records, allow_empty=True)
        outcome = metadata(attempt, previous, records)
    except Exception as error:
        outcome = metadata(attempt, previous, old, error)
        if publishing and snapshot["files"]["data.json"] is not None:
            publish(
                snapshot, {
                    "metadata.json":
                        json.dumps(outcome, ensure_ascii=False, indent=2) + "\n"
                }, token)
        print(json.dumps(outcome, ensure_ascii=False))
        return 1
    if publishing:
        publish(
            snapshot, {
                "data.json":
                    json.dumps(records, ensure_ascii=False, indent=2) + "\n",
                "metadata.json":
                    json.dumps(outcome, ensure_ascii=False, indent=2) + "\n"
            }, token)
    print(json.dumps(outcome, ensure_ascii=False))
    return 0


def main():
    global _PUBLISHING
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    _PUBLISHING = args.publish
    try:
        with execution():
            return run(args.publish)
    except (Exception, DeadlineExceeded) as error:
        print(
            json.dumps({
                "source": SOURCE_ID,
                "status": "fail",
                "error": safe_error(error),
                "message": "Run failed; durable outcome unconfirmed"
            }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
