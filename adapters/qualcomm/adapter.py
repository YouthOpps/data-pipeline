"""Qualcomm US early-career opportunities from the complete published career sitemap.

Explicit youth titles are checked against actual detail facts. Potential-only
registration pools, unrelated senior roles and non-US locations are excluded. Dated programme applications are identified explicitly.
Only minimal attributed facts and original summaries are published.
"""

import argparse
import base64
import contextlib
import copy
from datetime import datetime, timedelta, timezone
import email.utils
import html
import xml.etree.ElementTree as ET
import fcntl
import hashlib
from html.parser import HTMLParser
from urllib.parse import unquote, urlsplit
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

SOURCE_ID = "qualcomm"
SOURCE_URL = "https://careers.qualcomm.com/careers/sitemap_index.xml?domain=qualcomm.com"
WEBSITE_URL = "https://www.qualcomm.com/company/careers/internships-and-early-in-career-opportunities/americas"
HOST = "careers.qualcomm.com"
FAMILY = "youthopps-qualcomm-careers-publisher-v1"
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = "Qualcomm official early-career job listings"
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-qualcomm.yml"
ARTIFACT_NAME = "qualcomm-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
NATIVE_RUN_SECONDS = 6900
NATIVE_COLLECTION_SECONDS = 6300
PRODUCTION_RUN_SECONDS = 3000
PRODUCTION_COLLECTION_SECONDS = 2550
MAX_STATE_BYTES = 4 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = "5bf0c1629236bbb36945430d0cb477d7028c7ead935f91721ca33969c863a022"
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = "qa/qualcomm-native3-235-dec05"
NATIVE_WORKFLOW = ".github/workflows/qa-qualcomm-native3-235-dec05.yml"
NATIVE_HANDOFF = {'run_id': 47582002960,
 'workflow_id': 442476276,
 'head_sha': 'd9984cb7391d3aa2e8dce88f6efc99672308d2d9',
 'job_id': 145868343702,
 'artifact_id': 15959144512,
 'archive_sha256': 'f72bcd075f52a968b7823d3db3145c127c90cd0b31e0d561a323c187bfa2dcd7',
 'state_sha256': 'e849c5f5175b55653b6654db8730ca7e05ef045bd80f4126a0eac8f4a62f1fd9'}
FIRST_NATIVE_PREDECESSOR = {
    "run_id": 47577810305,
    "workflow_id": 442447415,
    "job_id": 145855078025,
    "head_sha": "0e625950ba474e585351d37e1fa0c733d21b8336",
    "artifact_id": 15957237153,
    "archive_sha256": "20451e50863e62b251cc23a2ccae7d919f37a4b31585eb4bac514d50d4e6af11",
    "state_sha256": "775bac745f66d0b9367fb8d629de585376dca3436deba60316427d6291f4b2ce",
}
NATIVE_PREDECESSOR = {
    "run_id": 47578961472,
    "workflow_id": 442454639,
    "job_id": 145858769463,
    "head_sha": "f825ef48a73be4e48f5541adaafa6a8bf53ea136",
    "artifact_id": 15958127139,
    "archive_sha256": "e655789e89dfb59859b598fd0e68880a293e35a09fe102645267fcdf87d6d17a",
    "state_sha256": "22e4fa638e850ce115d3735b94a6bb19564e2a58ed776ccaa1fe121d6ed31787",
}
BOOTSTRAP_EVIDENCE = "https://github.com/YouthOpps/data-pipeline/issues/235#issuecomment-7446675559"
RESEARCH_JOURNAL_SHA256 = "a988a69660eb159cc73868b0f49b7254a27967a4e3ecf56c8592e1f8a59d6fe1"
RESEARCH_OWNERS = [{'run_id': 44919791044,
  'workflow_id': 426077529,
  'job_id': 136893107715,
  'head_sha': 'a1ed001eb9dd3983324225a59d9c19c5abda458d',
  'ref': 'refs/heads/qa/qualcomm-inventory-discovery-235',
  'workflow': '.github/workflows/qa-qualcomm-inventory-discovery-235.yml',
  'conclusion': 'success',
  'archive_sha256': 'c60cfc4e8a00b79df56105ff7d5c09bce58f267a5dd3c9f855205eb2b5b8fa27'},
 {'run_id': 47565927303,
  'workflow_id': 442365319,
  'job_id': 145817535509,
  'head_sha': 'ded8065e09abf1e97a86ad052b548e478b956f6a',
  'ref': 'refs/heads/qa/qualcomm-americas-markdown-dec05',
  'workflow': '.github/workflows/qa-qualcomm-americas-markdown-dec05.yml',
  'conclusion': 'success',
  'archive_sha256': '2d666f1929a746d896c3db7b865b95489c9173a0a35fa34126af79aedb9b5015'},
 {'run_id': 47566932221,
  'workflow_id': 442372518,
  'job_id': 145820695131,
  'head_sha': '9ece6c132e7fa608c47859cbc84b2dec5a756950',
  'ref': 'refs/heads/qa/qualcomm-intern-search-dec05',
  'workflow': '.github/workflows/qa-qualcomm-intern-search-dec05.yml',
  'conclusion': 'success',
  'archive_sha256': 'ffb835470a1159aa7e7630ec0674443dc5c086648fcfef9a2e3bedd7d3a3267c'},
 {'run_id': 47567558317,
  'workflow_id': 442376988,
  'job_id': 145822671938,
  'head_sha': 'e83824d1d8111709d7d86121fc094a42e9ba550a',
  'ref': 'refs/heads/qa/qualcomm-careers-sitemap-dec05',
  'workflow': '.github/workflows/qa-qualcomm-careers-sitemap-dec05.yml',
  'conclusion': 'success',
  'archive_sha256': '0e714322b54927e6f089801fbe87d3368ef92093ae9738b9e4055b0abfcfd4a8'},
 {'run_id': 47568212023,
  'workflow_id': 442382127,
  'job_id': 145824751026,
  'head_sha': '6e179c49536d884d0ff5f3d969600d050ef0962b',
  'ref': 'refs/heads/qa/qualcomm-careers-children-dec05',
  'workflow': '.github/workflows/qa-qualcomm-careers-children-dec05.yml',
  'conclusion': 'success',
  'archive_sha256': '43a5d7590b358a3ea03b6b486aae3d69119ef94572c21f40ffbb3dd18cf7cea2'},
 {'run_id': 47568857505,
  'workflow_id': 442386786,
  'job_id': 145826784857,
  'head_sha': '7b71303647a834dc476ec54de820cff098127a3b',
  'ref': 'refs/heads/qa/qualcomm-careers-details-dec05',
  'workflow': '.github/workflows/qa-qualcomm-careers-details-dec05.yml',
  'conclusion': 'failure',
  'archive_sha256': '98813682beea1ec68e864b9a7d3f6adb8bed5e5fcda9c69b0caaa5c2ef2217e0'},
 {'run_id': 47575790254,
  'workflow_id': 442434425,
  'job_id': 145848682151,
  'head_sha': 'bf3a7082139ad292c1ad1ed72ca3f1b06bf35d39',
  'ref': 'refs/heads/qa/qualcomm-careers-details-r2-dec05',
  'workflow': '.github/workflows/qa-qualcomm-careers-details-r2-dec05.yml',
  'conclusion': 'failure',
  'archive_sha256': '770a8dd84926b48858e2af0c3acf3aad0b1ba47cf4079c0c559633f7a619ec2f'},
 {'run_id': 47576468117,
  'workflow_id': 442438956,
  'job_id': 145850794123,
  'head_sha': '35e01f9df4b32aa890a867d005a81d0c46556906',
  'ref': 'refs/heads/qa/qualcomm-careers-details-r3-dec05',
  'workflow': '.github/workflows/qa-qualcomm-careers-details-r3-dec05.yml',
  'conclusion': 'success',
  'archive_sha256': '4c2dd6bd75518a3f703b9b28e14a26b69a0266f29695d5824c842bd3834a0d10'}]
BOOTSTRAP_STATE = {'schema': 1,
 'family': 'youthopps-qualcomm-careers-publisher-v1',
 'starts': [1795275266.026566,
            1795275267.707648,
            1795275283.1874752,
            1795275284.8677893,
            1796502789.0989654,
            1796502792.9664278,
            1796502812.6120703,
            1796502816.4193034,
            1796503411.397603,
            1796503416.396861,
            1796503438.9388258,
            1796503443.829479,
            1796503832.3239355,
            1796503842.520384,
            1796503876.1479979,
            1796503886.2257566,
            1796504232.3032877,
            1796504239.6034367,
            1796504266.332162,
            1796504273.6658597,
            1796504318.9033163,
            1796504326.2298708,
            1796509396.051289,
            1796509396.0530038,
            1796509408.5366607,
            1796509408.53824,
            1796509438.7945962,
            1796509438.796364],
 'completed': 1796509439.0375686,
 'inventory_completed': 1796509439.0375686,
 'interval': 12.2,
 'page_interval': 30,
 'not_before': 1796509451.2375686,
 'strikes': 0,
 'blocked': False,
 'pending': None,
 'unknown_history': True,
 'policies': {'careers.qualcomm.com': [{'status': 200,
                                        'sha256': '0a24fa739f64c45eaeb4884ae8e7fc0653f94d0480ea1850c1a7822cfc0d9867',
                                        'rules': 'User-agent: *\n'
                                                 'Disallow: /\n'
                                                 'Allow: /$\n'
                                                 'Allow: /careers\n'
                                                 'Allow: /api/apply\n'
                                                 'Allow: /api/pcsx\n'
                                                 'Allow: /candidate/login\n'
                                                 'Allow: /login\n'
                                                 'Allow: /events/candidate\n'
                                                 'Allow: /events/open\n'
                                                 'Allow: /api/events\n'
                                                 'Allow: /careerhub/explore/jobs\n'
                                                 'Allow: /api/career_hub\n'
                                                 'Allow: /static/gen\n'
                                                 'Allow: /gen\n'
                                                 '\n'
                                                 'Sitemap: '
                                                 'https://careers.qualcomm.com/careers/sitemap_index.xml?domain=qualcomm.com\n'
                                                 '\n'}]},
 'generation': 0,
 'legacy_research': {'blocked': False,
                     'completed': 1796509439.0375686,
                     'completed_logical_id': '0d45e01ca6254f008f713af11dc8f4b2',
                     'completed_physical_id': '8650e208e6f54dd4a2a81585a25bd3d9',
                     'family': 'youthopps-qualcomm-careers-publisher-v1',
                     'in_flight': False,
                     'interval': 12.2,
                     'inventory_completed': 1796509439.0375686,
                     'legacy_policy_history_unknown': True,
                     'legacy_rate_history_unknown': True,
                     'logical_id': '0d45e01ca6254f008f713af11dc8f4b2',
                     'not_before': 1796509451.2375686,
                     'observed_at': 1796509439.0375686,
                     'outcome': 'response_assessed',
                     'page_interval': 30,
                     'physical_id': '8650e208e6f54dd4a2a81585a25bd3d9',
                     'physical_pending': False,
                     'physical_started': 1796509438.7945962,
                     'policy': {'body_sha256': '0a24fa739f64c45eaeb4884ae8e7fc0653f94d0480ea1850c1a7822cfc0d9867',
                                'legacy_allowed': True,
                                'new_allowed': True,
                                'status': 200,
                                'unavailable': False,
                                'url': 'https://careers.qualcomm.com/robots.txt'},
                     'rate_limit_strikes': 0,
                     'rate_limit_until': 0,
                     'rates': [],
                     'schema': 1,
                     'starts': [1795275266.026566,
                                1795275283.1874752,
                                1796502789.0989654,
                                1796502812.6120703,
                                1796503411.397603,
                                1796503438.9388258,
                                1796503832.3239355,
                                1796503876.1479979,
                                1796504232.3032877,
                                1796504266.332162,
                                1796504318.9033163,
                                1796509396.051289,
                                1796509408.5366607,
                                1796509438.7945962],
                     'target': 'https://careers.qualcomm.com/careers/job/446720740529-software-engineering-internship-summer-2027-san-diego-california-united-states-of-america?domain=qualcomm.com'}}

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
        raise AdapterError("Untrusted Qualcomm state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError("Original Qualcomm research provenance changed",
                           "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported Qualcomm state clock", "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained Qualcomm pacing", "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending Qualcomm owner", "access")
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
        raise AdapterError("Conflicting pending Qualcomm owners", "access")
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
            raise AdapterError("Unsafe Qualcomm state directory", "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError("Qualcomm journal has a retained failure marker",
                               "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature Qualcomm journal is missing", "access")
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
                raise AdapterError("Mature Qualcomm journal is unavailable",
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
            raise AdapterError("Qualcomm state exceeds safe byte bound", "access")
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
            raise AdapterError("Qualcomm journal identity changed", "access")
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
                raise AdapterError("Qualcomm journal ownership lock was lost",
                                   "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("Qualcomm journal generation changed", "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("Qualcomm journal failure is sticky", "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("Qualcomm state capacity exceeded", "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short Qualcomm state write")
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
                    os.write(marker, b"Unacknowledged Qualcomm journal mutation\n")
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
    path = os.environ.get("QUALCOMM_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned Qualcomm artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("Qualcomm artifact identity changed", "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("QUALCOMM_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe Qualcomm artifact directory", "access")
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
        raise AdapterError("Untrusted Qualcomm workflow identity", "access")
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
        raise AdapterError("Incomplete Qualcomm job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted Qualcomm source job", "access")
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
            raise AdapterError("Qualcomm research owner is not retired", "access")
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
            raise AdapterError("Qualcomm predecessor run changed", "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed Qualcomm predecessor attempt", "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved Qualcomm predecessor jobs", "access")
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
            raise AdapterError("Qualcomm predecessor job identity changed",
                               "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError("Latest Qualcomm research state is unavailable",
                           "access")
    artifact = artifacts[0]
    if (artifact.get("id") != 15956965178 or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Latest Qualcomm research artifact ownership differs",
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
        raise AdapterError("Unsafe Qualcomm research artifact redirect", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("Qualcomm research archive digest differs", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe Qualcomm research archive", "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original Qualcomm acknowledged state differs",
                           "access")


class InventoryChanged(AdapterError):
    """Retry only concurrent changes to the complete workflow listing."""


def verify_native_workflow_inventory(workflow_id):
    retired = {owner["workflow_id"] for owner in RESEARCH_OWNERS}
    for repository, expected in ((NATIVE_REPOSITORY, retired | {workflow_id, FIRST_NATIVE_PREDECESSOR["workflow_id"], NATIVE_PREDECESSOR["workflow_id"]}), (REPOSITORY, set())):
        seen, source_ids, total = set(), set(), None
        for page in range(1, 21):
            listing = github(f"/actions/workflows?per_page=100&page={page}", repository)
            count, rows = listing.get("total_count"), listing.get("workflows")
            if type(count) is not int or count < 0 or not isinstance(rows, list) or len(rows) > 100:
                raise AdapterError("Invalid Qualcomm workflow inventory", "access")
            for row in rows:
                identifier = row.get("id")
                if type(identifier) is not int or identifier in seen:
                    raise AdapterError("Ambiguous workflow ID", "access")
                seen.add(identifier)
                if "qualcomm" in (str(row.get("name", "")) + " " + str(row.get("path", ""))).lower():
                    if identifier not in expected:
                        raise AdapterError("Unreviewed Qualcomm source owner", "access")
                    source_ids.add(identifier)
            if total is not None and count != total:
                raise InventoryChanged("Workflow count changed during scan", "access")
            total = count
            if len(rows) < 100:
                break
        else:
            raise AdapterError("Incomplete Qualcomm owner pagination", "access")
        if len(seen) != total or source_ids != expected:
            raise AdapterError("Missing or incomplete Qualcomm source ownership", "access")


def native_history():
    """Require a uniquely approved, genuine hosted native collection attempt."""
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            "DATA_SOURCE_TOKEN" in os.environ or
            os.environ.get("GITHUB_REPOSITORY") != NATIVE_REPOSITORY or
            os.environ.get("GITHUB_REF") != "refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or
            os.environ.get("GITHUB_JOB") != "collect" or
            os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise AdapterError("Qualcomm native execution is not authorized", "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("Qualcomm native identity is missing", "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("Qualcomm native workflow environment differs",
                           "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError(
            "Qualcomm native requires an exact first branch creation", "access")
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
        raise AdapterError("Untrusted Qualcomm native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing Qualcomm native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("Qualcomm native workflow is not active", "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved Qualcomm native jobs", "access")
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
        raise AdapterError("Qualcomm native job identity mismatch", "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("Qualcomm native run is not the sole attempt", "access")
    wanted = {
        f"Approved Qualcomm native run head {head}",
        "Approved Qualcomm native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved Qualcomm native predecessor state " + NATIVE_PREDECESSOR["state_sha256"]
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/235/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved Qualcomm native grants", "access")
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
        raise AdapterError("Incomplete Qualcomm grant inventory", "access")
    if len(grants) != 1:
        raise AdapterError("Exact independent Qualcomm native approval missing",
                           "access")
    for attempt in range(3):
        try:
            verify_native_workflow_inventory(workflow_id)
            break
        except InventoryChanged:
            if attempt == 2:
                raise
            time.sleep(2)
    verify_research_owners()
    return workflow_id, [], (run_id, 1, head)


def owned_native_state(handoff, branch, workflow, conclusion):
    """Restore one exact independently reviewed native owner, including failures."""
    if not isinstance(handoff, dict) or set(handoff) != {
            "run_id", "workflow_id", "head_sha", "job_id", "artifact_id",
            "archive_sha256", "state_sha256"
    }:
        raise AdapterError(
            "Qualcomm native successor is not yet accepted for production",
            "access")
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
        raise AdapterError("Accepted Qualcomm native successor changed", "access")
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
        raise AdapterError("Qualcomm native producer is not exclusively retired",
                           "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete Qualcomm native successor job", "access")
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
        raise AdapterError("Qualcomm native successor job identity changed",
                           "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError("Incomplete Qualcomm native artifact inventory",
                           "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1 or selected[0].get(
            "digest") != "sha256:" + handoff["archive_sha256"]:
        raise AdapterError("Accepted Qualcomm native state artifact missing",
                           "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError("Qualcomm native successor state digest differs",
                           "access")
    return state


def native_predecessor_state():
    first = owned_native_state(
        FIRST_NATIVE_PREDECESSOR, "qa/qualcomm-native-235-dec05",
        ".github/workflows/qa-qualcomm-native-235-dec05.yml", "failure")
    latest = owned_native_state(
        NATIVE_PREDECESSOR, "qa/qualcomm-native2-235-dec05",
        ".github/workflows/qa-qualcomm-native2-235-dec05.yml", "failure")
    if not set(first["starts"]).issubset(latest["starts"]):
        raise AdapterError("Qualcomm native predecessor lost retained starts", "access")
    return latest


def native_handoff_state():
    """A failed native run supplies continuity, never production qualification."""
    verify_research_owners()
    return owned_native_state(NATIVE_HANDOFF, NATIVE_BRANCH, NATIVE_WORKFLOW,
                              "success")


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-qualcomm.yml", missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError("Qualcomm workflow definition is unavailable",
                               "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError("Qualcomm workflow is not serialized for this mode",
                           "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted Qualcomm identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted Qualcomm execution", "access")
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
            raise AdapterError("Unstable Qualcomm workflow inventory", "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate Qualcomm workflow run", "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError("Current Qualcomm source is not running",
                                       "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError("Another Qualcomm attempt is active",
                                       "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact Qualcomm attempt",
                                       "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete Qualcomm workflow history", "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current Qualcomm run is absent from history", "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous Qualcomm job completion chronology",
                           "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/qualcomm/adapter.py",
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
        raise AdapterError("Untrusted owned Qualcomm artifact", "access")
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
        raise AdapterError("Unsafe Qualcomm artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("Qualcomm artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe Qualcomm artifact archive", "access")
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
        raise AdapterError("Qualcomm artifact ownership mismatch", "access")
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
            raise AdapterError("Incomplete Qualcomm artifact inventory", "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest Qualcomm state missing without a no-access proof",
                "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/qualcomm?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published Qualcomm source has lost its owned history", "access")
        if _PUBLISHING:
            incoming = native_handoff_state()
        else:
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
            raise OSError("Qualcomm artifact readback mismatch")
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
        raise AdapterError("Nested or failed Qualcomm execution refused", "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    runtime = PRODUCTION_RUN_SECONDS if _PUBLISHING else NATIVE_RUN_SECONDS
    _END = time.monotonic() + runtime
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("Qualcomm runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, runtime)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError("Qualcomm retains unresolved source access",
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
    allowed = (parsed.path == "/robots.txt" and not parsed.query if robots else
               parsed.query == "domain=qualcomm.com" and (
                   parsed.path in {"/careers/sitemap_index.xml", "/careers/sitemap.xml"}
                   or JOB_PATH.fullmatch(parsed.path)))
    if parsed.scheme != "https" or parsed.netloc != HOST or parsed.fragment or not allowed:
        raise AdapterError("Outside reviewed Qualcomm public routes", "access")
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained Qualcomm access barrier", "access")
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
            raise AdapterError("Retained Qualcomm delay exceeds collection budget",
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


def assess_robots(body, status, target):
    if 400 <= status < 500 and status != 429:
        return True, True, True
    if status != 200:
        raise AdapterError('REP unreachable or redirected; no follow')
    text = body.decode('utf-8-sig', 'strict')
    significant = [line.split('#', 1)[0].strip() for line in text.splitlines()]
    if any(re.search(r'<(?:/?[a-zA-Z][\w:-]*(?=[\s/>])|[!?])', line)
           for line in significant):
        raise AdapterError('Unrecognized robots HTML/XML response; no content follow')
    if any(significant) and not any(re.fullmatch(
            r'(?i)(?:user-agent|allow|disallow|sitemap|crawl-delay|request-rate)\s*:.*',
            line) for line in significant):
        raise AdapterError('Unrecognized robots representation; no content follow')
    groups, agents, rules, directives = [], [], [], []
    saw_rule = False
    for line in significant:
        if not line or ':' not in line:
            continue
        name, value = (p.strip() for p in line.split(':', 1))
        name = name.casefold()
        if name == 'user-agent':
            if not re.fullmatch(r'[a-zA-Z_-]+|\*', value):
                raise AdapterError('Unassessed invalid REP product token')
            if saw_rule:
                groups.append((agents, rules, directives))
                agents, rules, directives, saw_rule = [], [], [], False
            agents.append(value.casefold())
        elif agents and name in ('allow', 'disallow'):
            saw_rule = True
            rules.append((name, value))
        elif agents and name in ('crawl-delay', 'request-rate'):
            directives.append((name, value))
    if agents:
        groups.append((agents, rules, directives))
    state = _JOURNAL.state
    unassessed = []
    permitted = []
    for token in ('youthoppsbot', 'youthopps'):
        exact = [(max(len(a) for a in g[0] if a != '*'
                      and token.startswith(a)), g) for g in groups
                 if any(a != '*' and token.startswith(a) for a in g[0])]
        if exact:
            longest = max(x[0] for x in exact)
            selected = [g for n, g in exact if n == longest]
        else:
            selected = [g for g in groups if '*' in g[0]]
        matches = []
        for _, group_rules, limits in selected:
            for name, value in limits:
                try:
                    if name == 'crawl-delay':
                        delay = float(value)
                        if not math.isfinite(delay) or delay < 0:
                            raise AdapterError('Unassessed REP delay')
                        state['interval'] = max(state['interval'], delay)
                    else:
                        match = re.fullmatch(
                            r'([0-9]+)\s*/\s*([0-9]+)', value)
                        if not match:
                            raise AdapterError('Unassessed REP request rate')
                        count, period = (int(x) for x in match.groups())
                        if count < 1 or not 0 < period <= 253402300799:
                            raise AdapterError('Unrepresentable REP request rate')
                        state['interval'] = max(
                            state['interval'], period / count)
                except (AdapterError, ValueError, OverflowError):
                    unassessed.append(name)
            for name, value in group_rules:
                if not value:
                    continue
                end = value.endswith('$')
                prefix = normalize_octets(value[:-1] if end else value)
                pattern = '^' + re.escape(prefix).replace(r'\*', '.*')
                if end:
                    pattern += '$'
                if re.search(pattern, normalize_octets(
                        urllib.parse.urlsplit(target).path + '?' + urllib.parse.urlsplit(target).query)):
                    matches.append((len(prefix.replace('*', '')),
                                    name == 'allow'))
        if matches:
            length = max(x[0] for x in matches)
            permitted.append(any(allow for n, allow in matches if n == length))
        else:
            permitted.append(True)
    if not all(permitted):
        state['blocked'] = True
    _JOURNAL.save()
    if unassessed:
        raise AdapterError('Unassessed REP directive; known limits retained')
    return permitted[0], permitted[1], False


def normalize_octets(value):
    """RFC9309 octet matching, without decoding reserved URL separators."""
    unreserved = ('abcdefghijklmnopqrstuvwxyz'
                  'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-._~')

    def percent(match):
        char = chr(int(match[1], 16))
        return char if char in unreserved else '%' + match[1].upper()

    value = re.sub(r'%([0-9a-fA-F]{2})', percent, value)
    return ''.join(char if ord(char) < 128 else ''.join(
        '%' + format(byte, '02X') for byte in char.encode('utf-8'))
                   for char in value)


def robots_decision(url):
    policies = _JOURNAL.state["policies"].get(HOST, [])
    if not policies:
        raise AdapterError("Qualcomm robots provenance missing", "access")
    for policy in policies:
        new, legacy, _ = assess_robots(policy["rules"].encode(), policy["status"], url)
        if not new or not legacy:
            raise AdapterError("Qualcomm robots refuses the reviewed URL", "access")


def fetch_source(url, inventory=False, robots=False):
    global _FAILED, _FIRST_WIRE, _LAST_COMPLETION, _LAST_INVENTORY_COMPLETION
    publisher_url(url, robots)
    if (_FAILED or _JOURNAL.fatal or _JOURNAL.state["pending"] is not None or
            _JOURNAL.state["blocked"]):
        raise AdapterError("Retained Qualcomm access barrier", "access")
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
                        "Qualcomm coordination changed before access", "access")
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
            redirect_to = None
            try:
                _JOURNAL.verify()
                if time.monotonic() < _QUIET_UNTIL:
                    raise AdapterError(
                        "Monotonic Qualcomm startup floor has not passed",
                        "access")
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
                            "Qualcomm response exceeds safe byte bound", "fetch")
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
                                "Qualcomm response framing is incomplete or conflicting",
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
                            "Qualcomm returned ambiguous robots content", "access")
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
                    if not challenge and status in {301, 302, 303, 307, 308}:
                        redirect_to = urllib.parse.urljoin(
                            url, response.headers.get("Location", ""))
                        raise AdapterError("Unreviewed Qualcomm redirect destination", "access")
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
                        "Retained Qualcomm publisher refusal or cooldown",
                        "access")
                if redirect_to:
                    url = redirect_to
                    break
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError("Qualcomm returned HTTP " + str(status),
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
                        "Qualcomm connection failed without a response",
                        "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError(
                    "Unassessed Qualcomm transport failure retained",
                    "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("Qualcomm retries exhausted", "fetch")
    raise AdapterError("Qualcomm redirect bound exceeded", "fetch")


CAREERS_HOST = "careers.qualcomm.com"
SITEMAP_NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JOB_PATH = re.compile(r"/careers/job/([0-9]+)-([^/]+)")
INTERNSHIP = re.compile(r"\b(?:interns?|internships?|co[- ]?op)\b", re.IGNORECASE)
GRADUATE = re.compile(r"\b(?:(?:recent|new|college|university)[ -]grad(?:uates?)?|early[ -]careers?|entry[ -]level|graduates?[ -](?:programme?|engineer|trainee)|apprentice(?:ships?)?|working[ -]students?)\b", re.I)


def youth_title(title):
    return bool(INTERNSHIP.search(title) or GRADUATE.search(title))


def youth_candidates(document):
    """Return all explicitly youth-labelled detail URLs before country validation."""
    root = ET.fromstring(document)
    if root.tag != SITEMAP_NAMESPACE + "urlset":
        raise AdapterError("Expected a complete URL sitemap")
    candidates = {}
    seen = set()
    for entry in root:
        locations = entry.findall(SITEMAP_NAMESPACE + "loc")
        if entry.tag != SITEMAP_NAMESPACE + "url" or len(locations) != 1:
            raise AdapterError("Malformed sitemap entry")
        full_url = (locations[0].text or "").strip()
        address = urlsplit(full_url)
        if (address.scheme, address.netloc, address.query, address.fragment) != (
            "https", CAREERS_HOST, "domain=qualcomm.com", ""
        ):
            raise AdapterError("Unexpected job sitemap destination")
        if address.path == "/careers":
            continue
        match = JOB_PATH.fullmatch(address.path)
        if not match or match[1] in seen:
            raise AdapterError("Unrecognized or duplicate job ID")
        seen.add(match[1])
        if youth_title(unquote(match[2]).replace("_", " ")):
            candidates[match[1]] = full_url
    if not seen:
        raise AdapterError("Job sitemap contains no identifiable jobs")
    return candidates


def job_sitemap(index_document):
    """Select the job partition while detecting changes to the complete published index."""
    index = ET.fromstring(index_document)
    if index.tag != SITEMAP_NAMESPACE + "sitemapindex":
        raise AdapterError("Expected a sitemap index")
    locations = []
    for element in index:
        locs = element.findall(SITEMAP_NAMESPACE + "loc")
        if element.tag != SITEMAP_NAMESPACE + "sitemap" or len(locs) != 1:
            raise AdapterError("Malformed sitemap index entry")
        locations.append((locs[0].text or "").strip())
    jobs = "https://careers.qualcomm.com/careers/sitemap.xml?domain=qualcomm.com"
    categories = "https://careers.qualcomm.com/careers/sitemap_cat.xml?domain=qualcomm.com"
    if sorted(locations) != sorted([jobs, categories]):
        raise AdapterError("The published sitemap partition inventory changed")
    return jobs

def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise AdapterError("Duplicate Qualcomm structured field")
        result[key] = value
    return result


class JobPostingMarkup(HTMLParser):
    """Read JSON-LD script elements without executing publisher code."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.fragments = None
        self.postings = []
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag == "meta" and (fields.get("name") or "").strip().casefold() in {
                "robots", "youthoppsbot", "youthopps"}:
            directives = re.split(r"[,\s]+", (fields.get("content") or "").casefold())
            if {"none", "noindex"}.intersection(directives):
                self.noindex = True
        mime = (fields.get("type") or "").partition(";")[0].strip().lower()
        if tag == "script" and mime == "application/ld+json":
            self.fragments = []

    def handle_data(self, data):
        if self.fragments is not None:
            self.fragments.append(data)

    def handle_endtag(self, tag):
        if tag != "script" or self.fragments is None:
            return
        value = json.loads("".join(self.fragments), object_pairs_hook=unique_fields)
        self.fragments = None
        queue = list(value) if isinstance(value, list) else [value]
        while queue:
            node = queue.pop()
            if not isinstance(node, dict):
                continue
            kinds = node.get("@type", [])
            if isinstance(kinds, str):
                kinds = [kinds]
            if not isinstance(kinds, list) or not all(isinstance(kind, str) for kind in kinds):
                raise AdapterError("Invalid Qualcomm structured type")
            if {"JobPosting", "https://schema.org/JobPosting",
                    "http://schema.org/JobPosting"}.intersection(kinds):
                if not self.postings or json.dumps(
                        self.postings[0], sort_keys=True, allow_nan=False) != json.dumps(
                            node, sort_keys=True, allow_nan=False):
                    self.postings.append(node)
            if "@graph" in node:
                graph = node["@graph"]
                if not isinstance(graph, (list, dict)):
                    raise AdapterError("Malformed Qualcomm JSON-LD graph")
                queue.extend(graph if isinstance(graph, list) else [graph])


def posting_countries(posting):
    """Read all explicit workplace country values from structured job locations."""
    locations = posting.get("jobLocation", [])
    if isinstance(locations, dict):
        locations = [locations]
    countries = set()
    empty_place = False
    for location in locations:
        address = location.get("address") if isinstance(location, dict) else None
        if not isinstance(address, dict):
            raise AdapterError("Missing job location address")
        country = address.get("addressCountry")
        if isinstance(country, dict):
            country = country.get("name")
        if country == "" and address == {
                "@type": "PostalAddress",
                "addressCountry": {"@type": "Country", "name": ""},
                "addressLocality": "", "addressRegion": ""}:
            empty_place = True
            continue
        if not isinstance(country, str) or not country.strip():
            raise AdapterError("Missing job location country")
        countries.add(country.strip())
    if not countries:
        raise AdapterError("Missing job locations")
    if empty_place:
        requirements = posting.get("applicantLocationRequirements")
        if (posting.get("jobLocationType") != "TELECOMMUTE"
                or not isinstance(requirements, list) or not requirements
                or any(not isinstance(rule, dict) or rule.get("@type") != "Country"
                       or not isinstance(rule.get("name"), str)
                       or not re.fullmatch(r"[A-Z]{2}", rule["name"])
                       for rule in requirements)
                or {rule["name"] for rule in requirements} != countries):
            raise AdapterError("Ambiguous workplace country in remote job")
    return countries


def detail_identity(url):
    """Match one exact path segment across UTF-8 URI and IRI representations."""
    native_id, _ = canonical_job(url)
    slug = JOB_PATH.fullmatch(urllib.parse.urlsplit(url).path)[2]
    if re.search(r"%(?![0-9A-Fa-f]{2})", slug):
        raise AdapterError("Malformed percent escape in Qualcomm job slug")
    # Only non-ASCII UTF-8 encoding can differ. Reserved ASCII delimiters,
    # other percent escapes, query parameters, and native IDs stay distinct.
    def decode_non_ascii(matched):
        raw = bytes.fromhex(matched[0].replace("%", ""))
        try:
            return raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as error:
            raise AdapterError("Invalid UTF-8 in Qualcomm job slug") from error

    normalized = re.sub(r"(?:%[89A-Fa-f][0-9A-Fa-f])+", decode_non_ascii, slug)
    return native_id, normalized


def classify_detail(native_id, original_url, document):
    """Classify a literal sitemap opportunity using publisher structured facts and intake terms."""
    parser = JobPostingMarkup()
    parser.feed(document.decode("utf-8") if isinstance(document, bytes) else document)
    parser.close()
    if parser.noindex:
        return None, "publisher-noindex"
    if len(parser.postings) != 1:
        raise AdapterError(
            f"Qualcomm job {native_id} has {len(parser.postings)} distinct posting entries")
    job = parser.postings[0]
    if (not isinstance(job.get("url"), str) or detail_identity(job["url"]) != detail_identity(original_url)
            or detail_identity(original_url)[0] != native_id):
        raise AdapterError("Detail and sitemap job identities differ")
    if job.get("hiringOrganization", {}).get("name") != "Qualcomm":
        raise AdapterError("Unexpected employer")
    countries = posting_countries(job)
    if not countries.intersection({"US", "USA", "United States", "United States of America"}):
        return None, "outside-us"
    title = job.get("title")
    if not isinstance(title, str) or not youth_title(title):
        return None, "no-confirmed-youth-role"
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        raise AdapterError("Missing role and application terms")
    plain = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", description)).split())
    interest = re.search(r"expressing interest|not a job posting for a specific project|talent (?:community|pool)|future opportunities", plain, re.I)
    program = bool(re.search(r"\b(?:spring|summer|fall|autumn|winter) 20\d\d\b", title, re.I)
                   and re.search(r"by applying here|from this application", plain, re.I)
                   and re.search(r"currently enrolled|must be available", plain, re.I))
    if interest and not program:
        return None, "potential-registration-only"
    kind = "program-application" if interest else "individual-opening"
    sponsorship = bool(re.search(r"not eligible for (?:Qualcomm )?immigration sponsorship", plain, re.I))
    citizenship = bool(re.search(r"U\.?S\.? citizenship required|must be (?:a )?U\.?S\.? citizen", title + " " + plain, re.I))
    return {"job": job, "kind": kind, "no_sponsorship": sponsorship, "us_citizenship_required": citizenship}, kind


def canonical_job(url):
    publisher_url(url)
    match = JOB_PATH.fullmatch(urllib.parse.urlsplit(url).path)
    if not match:
        raise AdapterError("Qualcomm job identity missing")
    return match[1], url


def collect_catalog():
    index = fetch_source(SOURCE_URL, inventory=True)
    job_partition = job_sitemap(index)
    body = fetch_source(job_partition, inventory=True)
    candidates = youth_candidates(body)
    if not _PUBLISHING and not candidates:
        raise AdapterError("The complete Qualcomm frontier has no youth candidates")
    inventory = {node.text.strip() for node in ET.fromstring(body).findall("./{*}url/{*}loc")}
    return {key: {"id": key, "url": url} for key, url in candidates.items()}, inventory, [job_partition]


def parse_detail(text, card):
    parsed, reason = classify_detail(card["id"], card["url"], text)
    if parsed is None:
        return None, reason
    job = parsed["job"]
    checked = utc_now()
    category = "internships" if INTERNSHIP.search(job["title"]) else "training" if "apprentice" in job["title"].lower() else "other"
    locations = job["jobLocation"] if isinstance(job["jobLocation"], list) else [job["jobLocation"]]
    addresses = []
    for loc in locations:
        address = loc["address"]
        country = address["addressCountry"]
        if isinstance(country, dict):
            country = country["name"]
        if country in {"US", "USA", "United States", "United States of America"}:
            values = [address.get("addressLocality"), address.get("addressRegion")]
            addresses.append(", ".join([v.removesuffix(",US") for v in values if v] + ["United States"]))
    published = datetime.fromisoformat(job["datePosted"]).date().isoformat()
    valid = datetime.fromisoformat(job["validThrough"]) if job.get("validThrough") else None
    summary = ("Qualcomm accepts applications for this dated US internship programme. Applications are considered for multiple projects."
               if reason == "program-application" else "Qualcomm lists this US early-career opportunity.")
    if parsed["no_sponsorship"]:
        summary += " Qualcomm says the potential role linked to this internship is ineligible for immigration sponsorship."
    if parsed["us_citizenship_required"]:
        summary += " The publisher requires US citizenship for this opportunity."
    if valid:
        summary += " Publisher listing validity: " + valid.date().isoformat() + "."
    rec = {
        "id": SOURCE_ID + "-" + card["id"], "source": SOURCE_ID, "source_url": SOURCE_URL,
        "title": job["title"], "url": card["url"], "category": category, "summary": summary,
        "status": "unknown", "deadline": None, "published_at": published, "host_countries": ["US"],
        "eligible_countries": ["US"] if parsed["us_citizenship_required"] else [],
        "location": "; ".join(sorted(set(addresses))), "employer": "Qualcomm", "publisher_country": "US",
        "attribution": ATTRIBUTION, "created_at": checked, "updated_at": checked, "first_seen_at": checked,
        "last_seen_at": checked, "last_checked_at": checked, "source_documents": [SOURCE_URL, card["url"]],
    }
    validate_records([rec])
    return rec, reason


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("Qualcomm returned an empty or invalid catalogue",
                           "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                record.get("employer") != "Qualcomm" or
                not re.fullmatch(r"qualcomm-[1-9][0-9]*", record.get("id", "")) or
                record["id"].lower() in seen or
                canonical_job(record.get("url", ""))[0] != record["id"][len(SOURCE_ID) + 1:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or record.get("category")
                not in {"internships", "training", "other"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError("Invalid Qualcomm record identity or facts",
                               "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid Qualcomm country facts", "validate")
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
                    raise AdapterError("Invalid Qualcomm posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError("Invalid Qualcomm date field: " + field,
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
        raise AdapterError("Native Qualcomm test refuses publication credentials",
                           "access")
    if _END is None:
        with execution():
            return collect()
    _COLLECTION_END = min(_END - 240, time.monotonic() + (PRODUCTION_COLLECTION_SECONDS if _PUBLISHING else NATIVE_COLLECTION_SECONDS))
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
        if cards != closing[0] or (not cards and partitions != closing[2]):
            raise AdapterError("Qualcomm complete youth candidate inventory changed during collection")
        print(json.dumps({"source": SOURCE_ID, "inventory_urls": len(inventory), "candidate_details": len(cards), "included": len(records),
                          "excluded": excluded}), file=sys.stderr)
        validate_records(records, allow_empty=_PUBLISHING)
        return records
    finally:
        _COLLECTION_END = None


def metadata(attempt, previous, records, error=None):
    return {
        "source":
            SOURCE_ID,
        "display_name":
            "Qualcomm US early-career programmes and vacancies",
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
        result = github("/contents/datas/qualcomm/" + name + "?ref=" + head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published Qualcomm pair", "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/qualcomm/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError("Newer Qualcomm source pair exists; no overwrite",
                               "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update qualcomm collection outcome",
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
            raise AdapterError("Qualcomm atomic publication failed", "publish")
    raise AdapterError("Qualcomm publication conflicts exceeded bound", "publish")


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
        raise AdapterError("Prior Qualcomm metadata identity mismatch", "publish")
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
