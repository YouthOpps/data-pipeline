"""Ford US open youth vacancies from its complete official intern-keyword inventory.

Explicit youth titles are checked against actual detail facts. Potential-only
registration pools, unrelated senior roles and non-US locations are excluded.
Only minimal attributed facts and original summaries are published.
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

SOURCE_ID = 'us-ford'
SOURCE_URL = 'https://www.careers.ford.com/en/search-jobs?k=intern'
WEBSITE_URL = 'https://www.careers.ford.com/en/students'
HOST = 'www.careers.ford.com'
FAMILY = 'youthopps-ford-careers-publisher-v1'
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = 'Ford official student and early-career job listings'
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-us-ford.yml"
ARTIFACT_NAME = "us-ford-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
RUN_SECONDS = 3300
COLLECTION_SECONDS = 2700
MAX_STATE_BYTES = 2 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = '6f0d13721f063b5ea7b4839de73316e666efe530c61b1de162ac614786fb9853'
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = 'qa/ford-native3-253-dec05'
NATIVE_WORKFLOW = '.github/workflows/qa-ford-native3-253-dec05.yml'
NATIVE_HANDOFF = {
    "run_id":
        47580526531,
    "workflow_id":
        442465656,
    "head_sha":
        "28327d45e4b2784378652eaa5dc65c2edfe88906",
    "job_id":
        145863684728,
    "artifact_id":
        15958473737,
    "archive_sha256":
        "96dee5b8bae7fbb91f78c11edc287dacddebfcdc1c6a4c0d3d7b63da7aee503b",
    "state_sha256":
        "724b37c1b5eab3de289065f0faaa4d5d5b23546596a8fdd9363efb4918a7b06a",
}
NATIVE_ANCESTORS = [{
    "run_id": 47578186118,
    "workflow_id": 442449651,
    "head_sha": "f884303a09fe51cf599800bb2fe616a51973c94d",
    "job_id": 145856311154,
    "conclusion": "failure",
    "ref": "refs/heads/qa/ford-native-253-dec05",
    "workflow": ".github/workflows/qa-ford-native-253-dec05.yml",
}]
CONTROL_OWNERS = [{
    'archive_sha256':
        'bc077140bbbb42c2896168977c0ef17fddc5eae3139ed6e0cef34eb6f796a364',
    'artifact_id':
        15957578778,
    'conclusion':
        'failure',
    'head_sha':
        'f0f80f344e0cab988281739b135ab2a9594059d2',
    'job_id':
        145859828254,
    'ref':
        'refs/heads/qa/ford-native2-253-dec05',
    'run_id':
        47579303263,
    'workflow':
        '.github/workflows/qa-ford-native2-253-dec05.yml',
    'workflow_id':
        442456885
}]
NATIVE_PREDECESSOR = {
    'archive_sha256':
        '6af017770ae9df0218e1700d0ad088cf5aaa96b23a3522d18f666fdf0e95c35d',
    'artifact_id':
        15956599250,
    'head_sha':
        'f884303a09fe51cf599800bb2fe616a51973c94d',
    'job_id':
        145856311154,
    'run_id':
        47578186118,
    'state_sha256':
        '6f83aa34867a0500a4bb766df1323a878547fd901959b850d4dedb6bc6b8a28a',
    'workflow_id':
        442449651
}
BOOTSTRAP_EVIDENCE = 'https://github.com/YouthOpps/ai-workspace/actions/runs/47575575245'
RESEARCH_JOURNAL_SHA256 = 'faca17fbd1c450d89aaa946ad8c5c8e3fb77eeebc7dd445c2c8a8340433b088c'
RESEARCH_OWNERS = [{
    'run_id':
        44921195252,
    'workflow_id':
        426088796,
    'job_id':
        136897382823,
    'head_sha':
        '85e66ee4bc28a05a03bf108a9e28ecdb109d8140',
    'ref':
        'refs/heads/qa/ford-inventory-discovery-253',
    'workflow':
        '.github/workflows/qa-ford-inventory-discovery-253.yml',
    'archive_sha256':
        'bda255f204f1ef3c8d8aa7bbc32d8de20b2beeecfc143db8e80e88219d70ff78',
    'artifact_id':
        14714150666,
    'conclusion':
        'failure'
}, {
    'run_id':
        44922374295,
    'workflow_id':
        426098756,
    'job_id':
        136900986394,
    'head_sha':
        '691e518a17cce2e7ee0ccbbf60756ca4e1a1beaa',
    'ref':
        'refs/heads/qa/253-ford-received-redirect-settlement',
    'workflow':
        '.github/workflows/qa-ford-received-redirect-settlement.yml',
    'archive_sha256':
        '4333a651f2bae64290b7affe03f5086752358359ac9e28d3969f80f477ecbf27',
    'artifact_id':
        14713808965,
    'conclusion':
        'success'
}, {
    'run_id':
        44922598396,
    'workflow_id':
        426100601,
    'job_id':
        136901670778,
    'head_sha':
        'ff8958bdf0b5e71d7072304fe8e1e6b1ca93b9c8',
    'ref':
        'refs/heads/qa/ford-canonical-students-253',
    'workflow':
        '.github/workflows/qa-ford-canonical-students-253.yml',
    'archive_sha256':
        'b8c43848ef6e2efaedfb363a2f6c88d17e88db6da7a3c146e44d12f4d9b826e0',
    'artifact_id':
        14714690608,
    'conclusion':
        'success'
}, {
    'run_id':
        47565515734,
    'workflow_id':
        442361945,
    'job_id':
        145816261246,
    'head_sha':
        'bffa5ec32b5a36261474a0f52871775d3d28b1c3',
    'ref':
        'refs/heads/qa/ford-jobs-discovery-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-jobs-discovery-253-dec05.yml',
    'archive_sha256':
        '44fa47c87b4749b6fd47e49c64bcede6ecf00e2c5ab8aa7366a70206acc533e0',
    'artifact_id':
        15951487991,
    'conclusion':
        'success'
}, {
    'run_id':
        47566363849,
    'workflow_id':
        442368547,
    'job_id':
        145818909470,
    'head_sha':
        '598ec9f7d530b38a051e4c6c41b1ddde935796e6',
    'ref':
        'refs/heads/qa/ford-us-intern-discovery-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-us-intern-discovery-253-dec05.yml',
    'archive_sha256':
        'f3495d1267d52659ce30068f0db6e9dd2463b377b732f24cf58f456d62c0afb6',
    'artifact_id':
        15951554205,
    'conclusion':
        'success'
}, {
    'run_id':
        47567442049,
    'workflow_id':
        442376211,
    'job_id':
        145822308456,
    'head_sha':
        '05fea8738a8462e228d45bd5b8404b9f38de67bf',
    'ref':
        'refs/heads/qa/ford-search-script-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-search-script-253-dec05.yml',
    'archive_sha256':
        '322fbb5af2c11e72f46da2e57ea37722d4c23503f0d3fb420cdc868b2c3087a3',
    'artifact_id':
        15952358232,
    'conclusion':
        'success'
}, {
    'run_id':
        47568701601,
    'workflow_id':
        442385515,
    'job_id':
        145826303756,
    'head_sha':
        '952ad5bd81acedb583d01a9771b4030132a5daeb',
    'ref':
        'refs/heads/qa/ford-pagination-detail-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-pagination-detail-253-dec05.yml',
    'archive_sha256':
        '34751b4cc1d3775e826e1997e25c031c3c50cc920755ee946b7b46d8599f52ff',
    'artifact_id':
        15952768483,
    'conclusion':
        'failure'
}, {
    'run_id':
        47571348634,
    'workflow_id':
        442403913,
    'job_id':
        145834685849,
    'head_sha':
        '5340e7079c0deda4a6ad8acf0798f85e8c3a4bb8',
    'ref':
        'refs/heads/qa/ford-admission-recovery-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-admission-recovery-253-dec05.yml',
    'archive_sha256':
        'ee2b2074911579f430dedda51f7edd8720c412619f0d8c7f3e79a8a1245b4163',
    'artifact_id':
        15953577949,
    'conclusion':
        'failure'
}, {
    'run_id':
        47574580365,
    'workflow_id':
        442426070,
    'job_id':
        145844866761,
    'head_sha':
        '30dd90f40df52e7af3ed49b4a8b9c690eb874283',
    'ref':
        'refs/heads/qa/ford-lease-proof-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-lease-proof-253-dec05.yml',
    'archive_sha256':
        'ab6a9a1ee14625135451347c4a977a02ee007266886b964d64f864fa06e9b7b9',
    'artifact_id':
        15955227703,
    'conclusion':
        'success'
}, {
    'run_id':
        47575575245,
    'workflow_id':
        442433131,
    'job_id':
        145847985089,
    'head_sha':
        '59f225997ce9a98ee86f3cab25233f364eefecff',
    'ref':
        'refs/heads/qa/ford-leased-inventory-253-dec05',
    'workflow':
        '.github/workflows/qa-ford-leased-inventory-253-dec05.yml',
    'archive_sha256':
        'ee2d28b22c7eca860bf13e31140afc10a82cd57dd62810523f04e2911bd6869e',
    'artifact_id':
        15956326949,
    'conclusion':
        'success'
}]
BOOTSTRAP_STATE = {
    'schema': 1,
    'family': 'youthopps-ford-careers-publisher-v1',
    'starts': [
        1795276223.8627632, 1795276225.6622725, 1795276241.6749616,
        1795276243.4677114, 1795277199.338101, 1795277227.2491438,
        1796502557.719913, 1796502595.5822272, 1796503084.7317123,
        1796503126.5057788, 1796503778.5864239, 1796503836.594455,
        1796508847.054894, 1796508847.0564747, 1796508859.4580388,
        1796508859.4600759, 1796508890.5368295, 1796508890.5384357
    ],
    'completed': 1796508890.7945344,
    'inventory_completed': 1796508890.7945344,
    'interval': 12.2,
    'page_interval': 30,
    'not_before': 1796508902.9945345,
    'strikes': 0,
    'blocked': False,
    'pending': None,
    'unknown_history': True,
    'policies': {
        'www.careers.ford.com': [{
            'status':
                200,
            'sha256':
                'ec23d75d4379fc1226f6ef6d925165e7438fb40261265b6be428f5a28c91ee03',
            'rules':
                'User-agent: *\r\n'
                'Disallow:/search-jobs/\r\n'
        }]
    },
    'generation': 0,
    'legacy_research': {
        'blocked':
            False,
        'completed':
            1796508890.7945344,
        'completed_logical_id':
            '328ac9c797f6467487f93c65b614b0e2',
        'completed_physical_id':
            'd6f9b304fd32446f9a4a4257d2aba68e',
        'family':
            'youthopps-ford-careers-publisher-v1',
        'in_flight':
            False,
        'interval':
            12.2,
        'inventory_completed':
            1796508890.7945344,
        'legacy_policy_history_unknown':
            True,
        'legacy_rate_history_unknown':
            True,
        'logical_id':
            '328ac9c797f6467487f93c65b614b0e2',
        'not_before':
            1796508902.9945345,
        'observed_at':
            1796508890.7945344,
        'outcome':
            'response_assessed',
        'page_interval':
            30,
        'physical_id':
            'd6f9b304fd32446f9a4a4257d2aba68e',
        'physical_pending':
            False,
        'physical_started':
            1796508890.5368295,
        'policy': {
            'body_sha256':
                'ec23d75d4379fc1226f6ef6d925165e7438fb40261265b6be428f5a28c91ee03',
            'legacy_allowed':
                True,
            'new_allowed':
                True,
            'status':
                200,
            'unavailable':
                False,
            'url':
                'https://www.careers.ford.com/robots.txt'
        },
        'rate_limit_strikes':
            0,
        'rate_limit_until':
            0,
        'rates': [],
        'schema':
            1,
        'starts': [
            1795276223.8627632, 1795276225.6622725, 1795276241.6749616,
            1795276243.4677114, 1795277199.338101, 1795277227.2491438,
            1796502557.719913, 1796502595.5822272, 1796503084.7317123,
            1796503126.5057788, 1796503778.5864239, 1796503836.594455,
            1796508847.054894, 1796508859.4580388, 1796508890.5368295
        ],
        'target':
            'https://www.careers.ford.com/en/job/long-beach/cae-engineer-early-career-program-advanced-ev/48560/102781971680'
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


def validate_state(value):
    keys = {
        "schema", "family", "starts", "completed", "inventory_completed",
        "interval", "page_interval", "not_before", "strikes", "blocked",
        "pending", "unknown_history", "policies", "generation",
        "legacy_research"
    }
    if (not isinstance(value, dict) or set(value) != keys or
            type(value["schema"]) is not int or value["schema"] != 1 or
            value["family"] != FAMILY or value["unknown_history"] is not True or
            type(value["blocked"]) is not bool or
            type(value["strikes"]) is not int or
            not 0 <= value["strikes"] <= 100 or
            type(value["generation"]) is not int or value["generation"] < 0):
        raise AdapterError("Untrusted Ford state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError("Original Ford research provenance changed",
                           "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported Ford state clock", "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained Ford pacing", "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending Ford owner", "access")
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
        raise AdapterError("Conflicting pending Ford owners", "access")
    result["pending"] = copy.deepcopy(pending[0]) if pending else None
    for host, policies in right["policies"].items():
        target = result["policies"].setdefault(host, [])
        for policy in policies:
            if policy not in target:
                target.append(copy.deepcopy(policy))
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
            raise AdapterError("Unsafe Ford state directory", "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError("Ford journal has a retained failure marker",
                               "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature Ford journal is missing", "access")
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
                raise AdapterError("Mature Ford journal is unavailable",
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
            raise AdapterError("Ford state exceeds safe byte bound", "access")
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
            raise AdapterError("Ford journal identity changed", "access")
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
                raise AdapterError("Ford journal ownership lock was lost",
                                   "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("Ford journal generation changed", "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("Ford journal failure is sticky", "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("Ford state capacity exceeded", "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short Ford state write")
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
                    os.write(marker, b"Unacknowledged Ford journal mutation\n")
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
    path = os.environ.get("FORD_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned Ford artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("Ford artifact identity changed", "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("FORD_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe Ford artifact directory", "access")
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


_CONTROL_DEADLINES = {}
_CONTROL_POLL = {}


def control_wait(key, auth, include_poll=True):
    """Honor server MAX and the admission budget at every sleep/open boundary."""
    while True:
        wall, mono = time.time(), time.monotonic()
        deadlines = [_CONTROL_DEADLINES.get(auth, (0, 0))]
        if include_poll:
            deadlines.append(_CONTROL_POLL.get(key, (0, 0)))
        delay = max([0] + [max(w - wall, m - mono) for w, m in deadlines])
        available = check_time()
        if not _FIRST_WIRE:
            available = min(available, (_END - RUN_SECONDS + 600) - mono)
        if available <= 0 or delay + 30 >= available:
            raise AdapterError(
                "GitHub polling exceeds bounded admission deadline", "access")
        if delay <= 0:
            return
        time.sleep(min(delay, 1))


def observe_control_headers(headers, key, auth):
    """MAX-merge actual server deadlines, bound to token and exact endpoint."""
    lowered = {k.lower(): v for k, v in headers.items()}
    wall, mono = time.time(), time.monotonic()
    if "retry-after" in lowered:
        until = retry_after(lowered["retry-after"], wall)
        old = _CONTROL_DEADLINES.get(auth, (0, 0))
        _CONTROL_DEADLINES[auth] = (max(old[0], until),
                                    max(old[1], mono + max(0, until - wall)))
    if "x-poll-interval" in lowered:
        value = lowered["x-poll-interval"].strip()
        if not re.fullmatch(r"[0-9]+", value):
            raise AdapterError("Unassessed GitHub polling interval", "access")
        delay = int(value)
        old = _CONTROL_POLL.get(key, (0, 0))
        _CONTROL_POLL[key] = (max(old[0],
                                  wall + delay), max(old[1], mono + delay))
    return "retry-after" in lowered


def github_response(path,
                    repository=REPOSITORY,
                    method="GET",
                    payload=None,
                    token=None,
                    limit=MAX_STATE_BYTES):
    credential = token if token is not None else os.environ.get("GITHUB_TOKEN")
    auth = hashlib.sha256((credential or "").encode()).hexdigest()
    key = (repository, path, auth, "application/vnd.github+json")
    for attempt in range(3):
        control_wait(key, auth, include_poll=method == "GET")
        status, headers, body = infrastructure(
            "https://api.github.com/repos/" + repository + path, method,
            payload, credential, limit)
        constrained = observe_control_headers(headers, key, auth)
        if (method == "GET" and status in {502, 503, 504} and
                not constrained and attempt < 2):
            time.sleep(attempt + 1)
            continue
        return status, headers, body
    raise AdapterError("GitHub transient read budget exhausted", "access")


def github(path,
           repository=REPOSITORY,
           method="GET",
           payload=None,
           token=None,
           missing=False):
    status, _, body = github_response(path, repository, method, payload, token)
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
        raise AdapterError("Untrusted Ford workflow identity", "access")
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
        raise AdapterError("Incomplete Ford job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted Ford source job", "access")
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
    for owner in RESEARCH_OWNERS + CONTROL_OWNERS + NATIVE_ANCESTORS:
        definition = github(f"/actions/workflows/{owner['workflow_id']}",
                            NATIVE_REPOSITORY)
        if (definition.get("state") != "disabled_manually" or
                definition.get("path") != owner["workflow"]):
            raise AdapterError("Ford research owner is not retired", "access")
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
            raise AdapterError("Ford predecessor run changed", "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed Ford predecessor attempt", "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved Ford predecessor jobs", "access")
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
            raise AdapterError("Ford predecessor job identity changed",
                               "access")

        if owner in CONTROL_OWNERS:
            evidence = github(
                f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                NATIVE_REPOSITORY)
            artifacts = evidence.get("artifacts")
            if (evidence.get("total_count") != 1 or
                    not isinstance(artifacts, list) or len(artifacts) != 1 or
                    artifacts[0].get("id") != owner["artifact_id"] or
                    artifacts[0].get("name") != "ford-native-evidence-1" or
                    artifacts[0].get("digest")
                    != "sha256:" + owner["archive_sha256"] or artifacts[0].get(
                        "workflow_run", {}).get("id") != owner["run_id"] or
                    artifacts[0].get("workflow_run",
                                     {}).get("head_sha") != owner["head_sha"]):
                raise AdapterError(
                    "Reviewed zero-access native evidence changed", "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError("Latest Ford research state is unavailable",
                           "access")
    artifact = artifacts[0]
    if (artifact.get("id") != owner["artifact_id"] or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Latest Ford research artifact ownership differs",
                           "access")
    status, headers, _ = github_response(
        f"/actions/artifacts/{artifact['id']}/zip",
        NATIVE_REPOSITORY,
        token=os.environ.get("GITHUB_TOKEN"),
        limit=4096)
    location = next((v for k, v in headers.items() if k.lower() == "location"),
                    "")
    parsed = urllib.parse.urlsplit(location)
    if (status != 302 or parsed.scheme != "https" or not parsed.hostname or
            parsed.username or parsed.password or parsed.port or
            not parsed.hostname.endswith(
                (".blob.core.windows.net", ".actions.githubusercontent.com"))):
        raise AdapterError("Unsafe Ford research artifact redirect", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("Ford research archive digest differs", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe Ford research archive", "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original Ford acknowledged state differs", "access")


def native_history():
    """Require a uniquely approved, genuine hosted native collection attempt."""
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            "DATA_SOURCE_TOKEN" in os.environ or
            os.environ.get("GITHUB_REPOSITORY") != NATIVE_REPOSITORY or
            os.environ.get("GITHUB_REF") != "refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or
            os.environ.get("GITHUB_JOB") != "collect" or
            os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise AdapterError("Ford native execution is not authorized", "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("Ford native identity is missing", "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("Ford native workflow environment differs", "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError(
            "Ford native requires an exact first branch creation", "access")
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
        raise AdapterError("Untrusted Ford native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing Ford native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("Ford native workflow is not active", "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved Ford native jobs", "access")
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
        raise AdapterError("Ford native job identity mismatch", "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("Ford native run is not the sole attempt", "access")
    wanted = {
        f"Approved Ford native run head {head}",
        "Approved Ford native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved Ford native predecessor state " +
        NATIVE_PREDECESSOR["state_sha256"]
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/253/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved Ford native grants", "access")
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
        raise AdapterError("Incomplete Ford grant inventory", "access")
    if len(grants) != 1:
        raise AdapterError("Exact independent Ford native approval missing",
                           "access")
    expected_research = {
        o["workflow_id"]
        for o in RESEARCH_OWNERS + CONTROL_OWNERS + NATIVE_ANCESTORS
    }
    for repository, expected_ids in (
        (NATIVE_REPOSITORY,
         expected_research | {workflow_id, NATIVE_PREDECESSOR["workflow_id"]}),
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
                raise AdapterError("Ford owner inventory changed", "access")
            total = count
            for item in rows:
                identifier = item.get("id")
                if type(identifier) is not int or identifier in ids:
                    raise AdapterError("Ambiguous Ford owner identity",
                                       "access")
                ids.add(identifier)
                if "ford" in (str(item.get("name", "")) +
                              str(item.get("path", ""))).lower():
                    source_ids.add(identifier)
            if len(rows) < 100:
                break
        if len(ids) != total or source_ids != expected_ids:
            raise AdapterError("Unreviewed Ford publisher owner exists",
                               "access")
    verify_research_owners()
    native_predecessor_state()
    return workflow_id, [], (run_id, 1, head)


def owned_native_state(handoff, branch, workflow, conclusion):
    """Restore one exact independently reviewed native owner, including failures."""
    if not isinstance(handoff, dict) or set(handoff) != {
            "run_id", "workflow_id", "head_sha", "job_id", "artifact_id",
            "archive_sha256", "state_sha256"
    }:
        raise AdapterError(
            "Ford native successor is not yet accepted for production",
            "access")
    verify_research_owners()
    run = github(f"/actions/runs/{handoff['run_id']}", NATIVE_REPOSITORY)
    if any(
            run.get(key) != value for key, value in {
                "id": handoff["run_id"],
                "workflow_id": handoff["workflow_id"],
                "head_sha": handoff["head_sha"],
                "head_branch": branch,
                "path": workflow,
                "run_attempt": 1,
                "status": "completed",
                "conclusion": conclusion
            }.items()):
        raise AdapterError("Accepted Ford native successor changed", "access")
    definition = github(f"/actions/workflows/{handoff['workflow_id']}",
                        NATIVE_REPOSITORY)
    runs = github(
        f"/actions/workflows/{handoff['workflow_id']}/runs?per_page=2",
        NATIVE_REPOSITORY)
    if (definition.get("state") != "disabled_manually" or
            definition.get("path") != workflow or
            runs.get("total_count") != 1 or
        [item.get("id") for item in runs.get("workflow_runs", [])
        ] != [handoff["run_id"]]):
        raise AdapterError("Ford native producer is not exclusively retired",
                           "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete Ford native successor job", "access")
    if any(
            jobs["jobs"][0].get(key) != value for key, value in {
                "id": handoff["job_id"],
                "run_id": handoff["run_id"],
                "head_sha": handoff["head_sha"],
                "head_branch": branch,
                "run_attempt": 1,
                "name": "collect",
                "status": "completed",
                "conclusion": conclusion
            }.items()):
        raise AdapterError("Ford native successor job identity changed",
                           "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError("Incomplete Ford native artifact inventory",
                           "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1 or selected[0].get(
            "digest") != "sha256:" + handoff["archive_sha256"]:
        raise AdapterError("Accepted Ford native state artifact missing",
                           "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError("Ford native successor state digest differs",
                           "access")
    return state


def native_predecessor_state():
    return owned_native_state(NATIVE_PREDECESSOR, "qa/ford-native-253-dec05",
                              ".github/workflows/qa-ford-native-253-dec05.yml",
                              "failure")


def native_handoff_state():
    """A failed native run supplies continuity, never production qualification."""
    return owned_native_state(NATIVE_HANDOFF, NATIVE_BRANCH, NATIVE_WORKFLOW,
                              "success")


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-us-ford.yml", missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError("Ford workflow definition is unavailable",
                               "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError("Ford workflow is not serialized for this mode",
                           "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted Ford identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted Ford execution", "access")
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
            raise AdapterError("Unstable Ford workflow inventory", "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate Ford workflow run", "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError("Current Ford source is not running",
                                       "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError("Another Ford attempt is active",
                                       "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact Ford attempt", "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete Ford workflow history", "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current Ford run is absent from history", "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous Ford job completion chronology", "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/us-ford/adapter.py",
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
        raise AdapterError("Untrusted owned Ford artifact", "access")
    status, headers, _ = github_response(
        f"/actions/artifacts/{artifact['id']}/zip",
        repository,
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
        raise AdapterError("Unsafe Ford artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("Ford artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe Ford artifact archive", "access")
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
        raise AdapterError("Ford artifact ownership mismatch", "access")
    return validate_state(envelope["state"])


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
            raise AdapterError("Incomplete Ford artifact inventory", "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest Ford state missing without a no-access proof", "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/us-ford?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published Ford source has lost its owned history", "access")
        if _PUBLISHING:
            incoming = native_handoff_state()
        else:
            verify_research_owners()
            incoming = native_predecessor_state()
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
            raise OSError("Ford artifact readback mismatch")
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
        raise AdapterError("Nested or failed Ford execution refused", "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    _END = time.monotonic() + RUN_SECONDS
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("Ford runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, RUN_SECONDS)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError("Ford retains unresolved source access",
                               "access")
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
    allowed = parsed.path == "/robots.txt" and not parsed.query if robots else False
    if not robots and parsed.path == "/en/search-jobs/results":
        pairs = urllib.parse.parse_qsl(parsed.query, keep_blank_values=True)
        values = dict(pairs)
        if len(pairs) == len(values) and re.fullmatch(
                r"[1-9][0-9]*", values.get("CurrentPage", "")):
            page = int(values["CurrentPage"])
            allowed = page >= 1 and url == inventory_url(page)
    elif not robots:
        canonical_job(url)
        allowed = True
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or
            parsed.fragment or not allowed):
        raise AdapterError("Outside reviewed Ford public routes", "access")
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained Ford access barrier", "access")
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
            raise AdapterError("Retained Ford delay exceeds collection budget",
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
        raise AdapterError("Ford robots provenance missing", "access")
    for policy in policies:
        if policy["status"] != 200:
            continue
        parser = urllib.robotparser.RobotFileParser("https://" + HOST +
                                                    "/robots.txt")
        parser.parse(policy["rules"].splitlines())
        if not parser.can_fetch("YouthOppsBot", url):
            _JOURNAL.state["blocked"] = True
            _JOURNAL.save()
            raise AdapterError("Ford robots refuses this public target",
                               "access")
        delay = parser.crawl_delay("YouthOppsBot")
        rate = parser.request_rate("YouthOppsBot")
        if delay is not None:
            _JOURNAL.state["interval"] = max(_JOURNAL.state["interval"], delay)
        if rate and rate.requests:
            _JOURNAL.state["interval"] = max(_JOURNAL.state["interval"],
                                             rate.seconds / rate.requests)


def fetch_source(url, inventory=False, robots=False):
    global _FAILED, _FIRST_WIRE, _LAST_COMPLETION, _LAST_INVENTORY_COMPLETION
    publisher_url(url, robots)
    if (_FAILED or _JOURNAL.fatal or _JOURNAL.state["pending"] is not None or
            _JOURNAL.state["blocked"]):
        raise AdapterError("Retained Ford access barrier", "access")
    if not robots and HOST not in _ROBOTS:
        fetch_source("https://" + HOST + "/robots.txt", robots=True)
    for redirect in range(4):
        publisher_url(url, robots)
        for attempt in range(3):
            if not robots:
                # A cached-policy decision is a durable transaction of its own;
                # it is not a physical request or a renewed rolling allowance.
                _JOURNAL.state["pending"] = {
                    "id": uuid.uuid4().hex,
                    "url": url,
                    "inventory": inventory,
                    "started": time.time()
                }
                _JOURNAL.save()
                robots_decision(url)
                _JOURNAL.save()
                _JOURNAL.state["pending"] = None
                _JOURNAL.save()
            pace(inventory)
            if not _FIRST_WIRE:
                if history() != _HISTORY:
                    raise AdapterError(
                        "Ford coordination changed before access", "access")
                _FIRST_WIRE = True
            state = _JOURNAL.state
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
            try:
                _JOURNAL.verify()
                if time.monotonic() < _QUIET_UNTIL:
                    raise AdapterError(
                        "Monotonic Ford startup floor has not passed", "access")
                try:
                    response = _OPENER.open(request,
                                            timeout=min(30, check_time()))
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
                            "Ford response exceeds safe byte bound", "fetch")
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
                                "Ford response framing is incomplete or conflicting",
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
                            "Ford returned ambiguous robots content", "access")
                    if refused or not robots and status in {401, 403}:
                        state["blocked"] = True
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
                    _JOURNAL.save()
                    assessed = True
                completed = time.time()
                _LAST_COMPLETION = time.monotonic()
                state["completed"] = max(state["completed"], completed)
                if inventory:
                    state["inventory_completed"] = max(
                        state["inventory_completed"], completed)
                    _LAST_INVENTORY_COMPLETION = _LAST_COMPLETION
                state["pending"] = None
                _JOURNAL.save()
                if status == 429 or refused or state["blocked"]:
                    raise AdapterError(
                        "Retained Ford publisher refusal or cooldown", "access")
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError("Ford returned HTTP " + str(status),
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
                    _JOURNAL.save()
                    if attempt < 2:
                        continue
                    raise AdapterError(
                        "Ford connection failed without a response",
                        "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError("Unassessed Ford transport failure retained",
                                   "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("Ford retries exhausted", "fetch")
    raise AdapterError("Ford redirect bound exceeded", "fetch")


def inventory_url(page):
    if type(page) is not int or page < 1:
        raise AdapterError("Unreviewed Ford inventory page")
    query = urllib.parse.urlencode({
        "CurrentPage": page,
        "RecordsPerPage": 15,
        "Keywords": "intern",
        "SearchResultsModuleName": "Section 6 - Search Results List",
        "SearchFiltersModuleName": "Section 6 - Search Filters",
    })
    return "https://" + HOST + "/en/search-jobs/results?" + query


def canonical_job(url):
    if not isinstance(url, str):
        raise AdapterError("Invalid Ford job URL")
    parsed = urllib.parse.urlsplit(url)
    match = re.fullmatch(r"/en/job/[^/]+/[^/]+/48560/([1-9][0-9]*)",
                         urllib.parse.unquote(parsed.path))
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or parsed.query or
            parsed.fragment or not match):
        raise AdapterError("Outside official Ford job identity")
    return match.group(1), urllib.parse.urlunsplit(
        ("https", HOST, parsed.path, "", ""))


def parse_inventory(text, requested):
    try:
        payload = json.loads(text)
    except (ValueError, TypeError) as error:
        raise AdapterError("Invalid Ford search JSON") from error
    if (not isinstance(payload, dict) or payload.get("hasJobs") is not True or
            payload.get("hasContent") is not False or
            not isinstance(payload.get("results"), str)):
        raise AdapterError("Ford search no longer exposes nonempty job results")
    root = Document(payload["results"]).root
    sections = list(
        root.nodes(lambda n: n.tag == "section" and n.attrs.get("id") ==
                   "search-results"))
    if len(sections) != 1:
        raise AdapterError("Ford search result section is ambiguous")
    section = sections[0]
    values = {}
    for key in ("current-page", "total-pages", "total-results",
                "records-per-page"):
        value = section.attrs.get("data-" + key, "")
        if not re.fullmatch(r"[1-9][0-9]*", value):
            raise AdapterError("Ford pagination field is missing or invalid")
        values[key] = int(value)
    total, pages = values["total-results"], values["total-pages"]
    if (section.attrs.get("data-keywords") != "intern" or
            values["current-page"] != requested or
            values["records-per-page"] != 15 or pages != (total + 14) // 15 or
            pages < 1 or requested > pages):
        raise AdapterError("Ford pagination semantics changed")
    cards = {}
    for node in section.nodes(lambda n: n.tag == "li" and has_class(
            n, "search-results-list__item")):
        links = list(
            node.nodes(lambda n: n.tag == "a" and has_class(
                n, "search-results-list__job-link")))
        if len(links) != 1:
            raise AdapterError("Ford card has ambiguous identity")
        link = links[0]
        native_id, url = canonical_job(
            urllib.parse.urljoin("https://" + HOST, link.attrs.get("href", "")))
        title = link.text()
        if (link.attrs.get("data-job-id") != native_id or not title or
                native_id in cards):
            raise AdapterError("Ford card native identity or title differs")
        cards[native_id] = {"id": native_id, "url": url, "title": title}
    expected = min(15, total - (requested - 1) * 15)
    if len(cards) != expected:
        raise AdapterError("Ford page has missing or duplicated records")
    return cards, total, pages


def collect_catalog():
    cards, total, pages = parse_inventory(
        fetch_source(inventory_url(1), inventory=True), 1)
    requested = [inventory_url(1)]
    for page in range(2, pages + 1):
        url = inventory_url(page)
        incoming, observed_total, observed_pages = parse_inventory(
            fetch_source(url, inventory=True), page)
        if observed_total != total or observed_pages != pages or set(
                cards) & set(incoming):
            raise AdapterError("Ford inventory moved during pagination")
        cards.update(incoming)
        requested.append(url)
    if len(cards) != total:
        raise AdapterError("Ford complete inventory count does not reconcile")
    # Every keyword result is inspected; titles alone never exclude details.
    comparison = tuple(
        sorted((key, row["url"], row["title"]) for key, row in cards.items()))
    return cards, comparison, tuple(requested)


def timestamp(value, field):
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise AdapterError("Unsupported Ford " + field)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise AdapterError("Invalid Ford calendar date") from error
        # A date-only deadline has no witnessed publication timezone. Keep its
        # original fact separately and do not invent an expiry instant.
        return value if field == "posting date" else None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            raise ValueError()
    except ValueError as error:
        raise AdapterError("Unsupported Ford " + field) from error
    return stamp.isoformat().replace("+00:00", "Z")


def parse_detail(text, card):
    root = Document(text).root
    jobs = []
    for node in root.nodes(lambda n: n.tag == "script" and n.attrs.get("type")
                           == "application/ld+json"):
        raw = "".join(c for c in node.children if isinstance(c, str))
        try:
            item = json.loads(raw)
        except (ValueError, TypeError) as error:
            raise AdapterError("Invalid Ford structured data") from error
        for candidate in item if isinstance(item, list) else [item]:
            if isinstance(candidate,
                          dict) and candidate.get("@type") == "JobPosting":
                jobs.append(candidate)
    if len(jobs) != 1:
        raise AdapterError("Ford detail lacks one exact JobPosting")
    job = jobs[0]
    if canonical_job(job.get("url", "")) != (card["id"], card["url"]):
        raise AdapterError("Ford structured URL differs from current inventory")
    title = job.get("title")
    if not isinstance(title, str) or " ".join(title.split()) != card["title"]:
        raise AdapterError("Ford detail title differs from current inventory")
    title = " ".join(title.split())
    locations = job.get("jobLocation")
    locations = locations if isinstance(locations, list) else [locations]
    unresolved_country = not locations
    us_locations = []
    for location in locations:
        address = location.get("address") if isinstance(location,
                                                        dict) else None
        country = address.get("addressCountry") if isinstance(address,
                                                              dict) else None
        if isinstance(country, dict):
            code = country.get("identifier")
            country = country.get("name")
            if not country and isinstance(code, str) and code.upper() in {"US", "USA"}:
                country = code
        if not isinstance(country, str) or not country.strip():
            unresolved_country = True
            continue
        if country.strip().casefold() not in {
                "united states", "united states of america", "us", "usa"
        }:
            continue
        parts = [address.get(k) for k in ("addressLocality", "addressRegion")]
        if any(v is not None and not isinstance(v, str) for v in parts):
            raise AdapterError("Ford locality is malformed")
        us_locations.append(", ".join([v for v in parts if v] +
                                      ["United States"]))
    if not unresolved_country and not us_locations:
        return None, "outside-united-states"
    organization = job.get("hiringOrganization")
    if (not isinstance(organization, dict) or
            not isinstance(organization.get("name"), str)):
        raise AdapterError("Ford structured employer is missing or malformed")
    employer = " ".join(organization["name"].split())
    if not employer or len(employer) > 300:
        raise AdapterError("Ford structured employer is empty or oversized")
    identifier = job.get("identifier")
    if (not isinstance(identifier, dict) or
            identifier.get("name") != "Job ID" or
            not re.fullmatch(r"[1-9][0-9]*", str(identifier.get("value", "")))):
        raise AdapterError("Ford application identifier is unassessed")
    application_id = str(identifier["value"])
    applies = list(
        root.nodes(lambda n: n.tag == "a" and n.attrs.get("data-selector-name")
                   == "job-apply-link"))
    if not applies:
        return None, "no-current-application-action"
    expected_apply = "https://apply.ford.com/en/sites/CX_1/job/" + application_id + "/apply/email"
    if any(
            n.attrs.get("data-job-id") != card["id"] or n.attrs.get(
                "data-job-organization-id") != "48560" or n.attrs.get("href") !=
            expected_apply or n.attrs.get("data-apply-url") != expected_apply
            for n in applies):
        raise AdapterError("Ford current application action identity differs")
    # Validate advertised application facts only. Never fetch application routes.
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        raise AdapterError("Ford qualification facts are missing")
    plain = Document(html.unescape(description)).root.text()
    if re.search(
            r"talent (?:pipeline|community|pool)|register (?:your )?interest",
            title, re.I):
        return None, "standing-talent-pool"
    if re.search(
            r"exact role may not be open|not (?:an |a )?(?:active|current) vacancy",
            plain, re.I):
        return None, "not-current-vacancy"
    explicit = bool(
        re.search(
            r"\b(?:intern(?:ship)?|co[ -]?op|early[ -]career|new grad(?:uate)?)\b",
            title, re.I))
    enrolled = bool(
        re.search(
            r"currently (?:pursuing|enrolled)|current(?:ly)? enrolled student",
            plain, re.I))
    role = bool(
        re.search(
            r"as an? intern|(?:this|the) internship|early career program|co[ -]?op (?:position|program)",
            plain, re.I))
    unrelated_title = re.search(
        r"\b(?:senior|principal|staff|director|chief|recruiter|recruiting)\b|"
        r"\bintern(?:ship)?\s+(?:program(?:me)?\s+)?manager\b", title, re.I)
    if unrelated_title:
        return None, "senior-or-internship-administration-role"
    if not explicit and not (enrolled and role):
        return None, "no-explicit-student-or-early-career-role"
    if unresolved_country:
        raise AdapterError(
            f"Ford country is unassessed for job {card['id']}, "
            f"{len(locations)} location entries")
    no_sponsorship = bool(
        re.search(
            r"visa sponsorship is not available|not offer visa sponsorship",
            plain, re.I))
    requires_authorization = bool(
        re.search(r"must be legally authorized to work in the United States",
                  plain, re.I))
    summary = "Ford advertises this student or early-career opportunity in the United States."
    if enrolled:
        summary += " The listing mentions current degree enrollment; check the stated requirements."
    if requires_authorization:
        summary += " US work authorization is required."
    if no_sponsorship:
        summary += " Visa sponsorship is explicitly unavailable."
    summary += " See the official listing for complete eligibility and application details."
    checked = utc_now()
    deadline_raw = job.get("validThrough")
    record = {
        "id":
            SOURCE_ID + "-" + card["id"],
        "source":
            SOURCE_ID,
        "source_url":
            SOURCE_URL,
        "title":
            title,
        "url":
            card["url"],
        "category":
            "internships" if re.search(r"\bintern(?:ship)?\b", title + " " +
                                       plain, re.I) else "training",
        "summary":
            summary,
        "status":
            "open",
        "deadline":
            timestamp(deadline_raw, "closing date"),
        "published_at":
            timestamp(job.get("datePosted"), "posting date"),
        "host_countries": ["US"],
        "eligible_countries": [],
        "location":
            "; ".join(sorted(set(us_locations))),
        "employer":
            employer,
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
        "source_documents": [SOURCE_URL, card["url"]],
    }
    if deadline_raw and record["deadline"] is None:
        record["deadline_raw"] = deadline_raw
    validate_records([record])
    return record, "included-us-student-vacancy"


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("Ford returned an empty or invalid catalogue",
                           "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                not isinstance(record.get("employer"), str) or
                not record["employer"].strip() or
                len(record["employer"]) > 300 or
                not re.fullmatch(r"us-ford-[1-9][0-9]*", record.get("id", ""))
                or record["id"].lower() in seen or
                canonical_job(record.get(
                    "url", ""))[0] != record["id"][len(SOURCE_ID) + 1:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or record.get("category")
                not in {"internships", "training", "other"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError("Invalid Ford record identity or facts",
                               "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid Ford country facts", "validate")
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
                    raise AdapterError("Invalid Ford posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError("Invalid Ford date field: " + field,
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


def collect():
    global _COLLECTION_END
    if not _PUBLISHING and "DATA_SOURCE_TOKEN" in os.environ:
        raise AdapterError("Native Ford test refuses publication credentials",
                           "access")
    if _END is None:
        with execution():
            return collect()
    _COLLECTION_END = min(_END - 240, time.monotonic() + COLLECTION_SECONDS)
    try:
        cards, inventory, partitions = collect_catalog()
        records = []
        excluded = {}
        for card in cards.values():
            record, reason = parse_detail(fetch_source(card["url"]), card)
            if record is None:
                excluded[reason] = excluded.get(reason, 0) + 1
            else:
                records.append(record)
        closing = collect_catalog()
        if (cards, inventory, partitions) != closing:
            raise AdapterError(
                "Ford complete advertised inventory changed during collection")
        print(json.dumps({
            "source": SOURCE_ID,
            "inventory_urls": len(inventory),
            "partitions": len(partitions),
            "candidate_details": len(cards),
            "included_us_vacancies": len(records),
            "excluded": excluded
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
            "Ford US early-career vacancies",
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
            f"Validated US youth records from complete intern-keyword inventory retain {len(records)} vacancies",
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
        result = github("/contents/datas/us-ford/" + name + "?ref=" + head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published Ford pair", "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/us-ford/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError("Newer Ford source pair exists; no overwrite",
                               "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update us-ford collection outcome",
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
            raise AdapterError("Ford atomic publication failed", "publish")
    raise AdapterError("Ford publication conflicts exceeded bound", "publish")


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
        raise AdapterError("Prior Ford metadata identity mismatch", "publish")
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
