"""Cisco US open youth vacancies from its complete advertised English sitemaps.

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
import xml.etree.ElementTree as ET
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

SOURCE_ID = "cisco"
SOURCE_URL = "https://careers.cisco.com/global/en/sitemap_index.xml"
WEBSITE_URL = "https://careers.cisco.com/global/en/entry-level-careers"
HOST = "careers.cisco.com"
FAMILY = "youthopps-cisco-careers-publisher-v1"
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = "Cisco official early-career job listings"
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-cisco.yml"
ARTIFACT_NAME = "cisco-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
RUN_SECONDS = 3300
COLLECTION_SECONDS = 2700
MAX_STATE_BYTES = 2 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = "7c72ef3d142fad91469fe4faec79dd94f749a10c47190c72536e1e630a7ac406"
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = "qa/cisco-native2-236-dec05"
NATIVE_WORKFLOW = ".github/workflows/qa-cisco-native2-236-dec05.yml"
NATIVE_HANDOFF = {
    "run_id":
        47573620165,
    "workflow_id":
        442419609,
    "head_sha":
        "c5fc63c5c0b6631832b8cf959b918173f02d2c4a",
    "job_id":
        145841846648,
    "artifact_id":
        15955956751,
    "archive_sha256":
        "570efd2ca71142f4cd8b7863ea9428fb9b43b0a3dfeda4692144189d289e0f1b",
    "state_sha256":
        "d86f8d714aec3e8a266440bb296936bd446d18a66ca590820c799303572bb611"
}
NATIVE_PREDECESSOR = {
    "run_id":
        47571868228,
    "workflow_id":
        442407393,
    "head_sha":
        "664f803f698fb4aeba7fe82f3838024d3a9558bb",
    "job_id":
        145836311956,
    "artifact_id":
        15954867121,
    "archive_sha256":
        "85d968ddd330cd7acab2d007fa2d85ee5f0b45bbc541257c1f4e684e93712aac",
    "state_sha256":
        "5e4dc6947617d5cf9f596f1c98f456c1f0be9f00383229849e9bf6cb47370666"
}
BOOTSTRAP_EVIDENCE = "https://github.com/YouthOpps/data-pipeline/issues/236#issuecomment-7445190508"
RESEARCH_JOURNAL_SHA256 = "eec861a8f3ff91ac80def5bb2a23c7e72a0165cf920d515344fa61b42871b508"
RESEARCH_OWNERS = [{
    'run_id':
        44919982567,
    'workflow_id':
        426078993,
    'job_id':
        136893688167,
    'head_sha':
        'de4a1e499a926a40874758b90861034c259f01bc',
    'ref':
        'refs/heads/qa/cisco-inventory-discovery-236',
    'workflow':
        '.github/workflows/qa-cisco-inventory-discovery-236.yml',
    'archive_sha256':
        '47e0ae7919e2c061301b0d417903e0531b75e823cf90ce30ecd574da643c8296'
}, {
    'run_id':
        47565815752,
    'workflow_id':
        442364420,
    'job_id':
        145817201703,
    'head_sha':
        'a629bdd70d79ecfc65a123d827610ddaf4e77a19',
    'ref':
        'refs/heads/qa/cisco-sitemap-discovery-236-dec05',
    'workflow':
        '.github/workflows/qa-cisco-sitemap-discovery-236-dec05.yml',
    'archive_sha256':
        '7113029c29703f9910fbcf41ea9ed7ee1139b58501add799146a474502b6662a'
}, {
    'run_id':
        47566939153,
    'workflow_id':
        442372556,
    'job_id':
        145820716386,
    'head_sha':
        'bda67a90c315b7d178777933237b66466bfb1b22',
    'ref':
        'refs/heads/qa/cisco-child-sitemaps-236-dec05',
    'workflow':
        '.github/workflows/qa-cisco-child-sitemaps-236-dec05.yml',
    'archive_sha256':
        '1a712cccd6060346041b186a7501b86caa1ff6e5d5bde78e21a4d0640df9710c'
}, {
    'run_id':
        47568029126,
    'workflow_id':
        442380507,
    'job_id':
        145824171097,
    'head_sha':
        '732096b080987288de3017accfe3283e0734612a',
    'ref':
        'refs/heads/qa/cisco-detail-schema-236-dec05',
    'workflow':
        '.github/workflows/qa-cisco-detail-schema-236-dec05.yml',
    'archive_sha256':
        'aee9800e763c7a871a07f6fe7a9df4fc7155861c2adcfabebb922c0a1e43d15f'
}]
BOOTSTRAP_STATE = {
    'schema': 1,
    'family': 'youthopps-cisco-careers-publisher-v1',
    'starts': [
        1795275391.578585, 1795275393.5385926, 1795275409.786824,
        1795275411.5441635, 1796502723.3591151, 1796502726.9992034,
        1796502746.6028666, 1796502750.3266945, 1796503436.3120124,
        1796503445.1297953, 1796503475.036687, 1796503484.2271423,
        1796503532.4962275, 1796503541.6148624, 1796503589.7095938,
        1796503598.785473, 1796504113.366194, 1796504119.6444554,
        1796504144.6527522, 1796504151.154035, 1796504176.2215688,
        1796504182.4153285
    ],
    'completed': 1796504182.6621168,
    'inventory_completed': 1796503599.1365285,
    'interval': 12.2,
    'page_interval': 30,
    'not_before': 1796504194.8621168,
    'strikes': 0,
    'blocked': False,
    'pending': None,
    'unknown_history': True,
    'policies': {
        'careers.cisco.com': [{
            'status':
                200,
            'sha256':
                'bca21fd3833f9888853966f597cb62f39cbd29823364d7113f1ba9f0423c193c',
            'rules':
                'User-agent: *\nDisallow: */phenomtrack.min.js\nDisallow: */socialAut\nDisallow: */iauth  \nDisallow: */chatbot\nDisallow: */jobcart\nDisallow: */apply\nDisallow: */applythankyou\nDisallow: */px-widgets\nDisallow: */lifeatphenom\nDisallow: */workingatphenom\nDisallow: */chatbot\nDisallow: */pxhomelead\nDisallow: */pxhomeapplicant\nDisallow: */pxhomequalifiedlead\nDisallow: */pxhomevisitor\nDisallow: */pxhomestranger\nDisallow: */glassdoor\n\nSitemap: https://careers.cisco.com/ca/fr/sitemap_index.xml\nSitemap: https://careers.cisco.com/global/en/sitemap_index.xml'
        }]
    },
    'generation': 0,
    'legacy_research': {
        'blocked':
            False,
        'completed':
            1796504182.6621168,
        'completed_logical_id':
            'cda4cb853c8242dd943334202837bbc5',
        'completed_physical_id':
            '655d25befb7f45b7ae2ad958cbee0b01',
        'family':
            'youthopps-cisco-careers-publisher-v1',
        'in_flight':
            False,
        'interval':
            12.2,
        'inventory_completed':
            1796503599.1365285,
        'legacy_policy_history_unknown':
            True,
        'legacy_rate_history_unknown':
            True,
        'logical_id':
            'cda4cb853c8242dd943334202837bbc5',
        'not_before':
            1796504194.8621168,
        'observed_at':
            1796504182.6621168,
        'outcome':
            'response_assessed',
        'page_interval':
            30,
        'physical_id':
            '655d25befb7f45b7ae2ad958cbee0b01',
        'physical_pending':
            False,
        'physical_started':
            1796504176.2215688,
        'policy': {
            'body_sha256':
                'bca21fd3833f9888853966f597cb62f39cbd29823364d7113f1ba9f0423c193c',
            'legacy_allowed':
                True,
            'new_allowed':
                True,
            'status':
                200,
            'unavailable':
                False,
            'url':
                'https://careers.cisco.com/robots.txt'
        },
        'rate_limit_strikes':
            0,
        'rate_limit_until':
            0,
        'rates': [],
        'schema':
            1,
        'starts': [
            1795275391.578585, 1795275409.786824, 1796502723.3591151,
            1796502746.6028666, 1796503436.3120124, 1796503475.036687,
            1796503532.4962275, 1796503589.7095938, 1796504113.366194,
            1796504144.6527522, 1796504176.2215688
        ],
        'target':
            'https://careers.cisco.com/global/en/job/CISCISGLOBAL2025375EXTERNALENGLOBAL/Hardware-Engineer-II-Co-op-United-States'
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
        raise AdapterError("Untrusted Cisco state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError("Original Cisco research provenance changed",
                           "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported Cisco state clock", "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained Cisco pacing", "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending Cisco owner", "access")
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
        raise AdapterError("Conflicting pending Cisco owners", "access")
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
            raise AdapterError("Unsafe Cisco state directory", "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError("Cisco journal has a retained failure marker",
                               "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature Cisco journal is missing", "access")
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
                raise AdapterError("Mature Cisco journal is unavailable",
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
            raise AdapterError("Cisco state exceeds safe byte bound", "access")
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
            raise AdapterError("Cisco journal identity changed", "access")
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
                raise AdapterError("Cisco journal ownership lock was lost",
                                   "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("Cisco journal generation changed", "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("Cisco journal failure is sticky", "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("Cisco state capacity exceeded", "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short Cisco state write")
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
                    os.write(marker, b"Unacknowledged Cisco journal mutation\n")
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
    path = os.environ.get("CISCO_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned Cisco artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("Cisco artifact identity changed", "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("CISCO_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe Cisco artifact directory", "access")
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
        raise AdapterError("Untrusted Cisco workflow identity", "access")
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
        raise AdapterError("Incomplete Cisco job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted Cisco source job", "access")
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
            raise AdapterError("Cisco research owner is not retired", "access")
        run = github(f"/actions/runs/{owner['run_id']}", NATIVE_REPOSITORY)
        expected = {
            "id": owner["run_id"],
            "workflow_id": owner["workflow_id"],
            "head_sha": owner["head_sha"],
            "head_branch": owner["ref"][11:],
            "run_attempt": 1,
            "path": owner["workflow"],
            "status": "completed",
            "conclusion": "success"
        }
        if any(run.get(k) != v for k, v in expected.items()):
            raise AdapterError("Cisco predecessor run changed", "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed Cisco predecessor attempt", "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved Cisco predecessor jobs", "access")
        job = jobs["jobs"][0]
        if any(
                job.get(k) != v for k, v in {
                    "id": owner["job_id"],
                    "run_id": owner["run_id"],
                    "run_attempt": 1,
                    "head_sha": owner["head_sha"],
                    "head_branch": owner["ref"][11:],
                    "status": "completed",
                    "conclusion": "success"
                }.items()):
            raise AdapterError("Cisco predecessor job identity changed",
                               "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError("Latest Cisco research state is unavailable",
                           "access")
    artifact = artifacts[0]
    if (artifact.get("id") != 15953087356 or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Latest Cisco research artifact ownership differs",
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
        raise AdapterError("Unsafe Cisco research artifact redirect", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("Cisco research archive digest differs", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe Cisco research archive", "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original Cisco acknowledged state differs",
                           "access")


def native_history():
    """Require a uniquely approved, genuine hosted native collection attempt."""
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            "DATA_SOURCE_TOKEN" in os.environ or
            os.environ.get("GITHUB_REPOSITORY") != NATIVE_REPOSITORY or
            os.environ.get("GITHUB_REF") != "refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or
            os.environ.get("GITHUB_JOB") != "collect" or
            os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise AdapterError("Cisco native execution is not authorized", "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("Cisco native identity is missing", "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("Cisco native workflow environment differs",
                           "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError(
            "Cisco native requires an exact first branch creation", "access")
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
        raise AdapterError("Untrusted Cisco native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing Cisco native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("Cisco native workflow is not active", "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved Cisco native jobs", "access")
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
        raise AdapterError("Cisco native job identity mismatch", "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("Cisco native run is not the sole attempt", "access")
    wanted = {
        f"Approved Cisco native run head {head}",
        "Approved Cisco native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved Cisco native predecessor state " +
        NATIVE_PREDECESSOR["state_sha256"]
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/236/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved Cisco native grants", "access")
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
        raise AdapterError("Incomplete Cisco grant inventory", "access")
    if len(grants) != 1:
        raise AdapterError("Exact independent Cisco native approval missing",
                           "access")
    expected_research = {o["workflow_id"] for o in RESEARCH_OWNERS}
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
                raise AdapterError("Cisco owner inventory changed", "access")
            total = count
            for item in rows:
                identifier = item.get("id")
                if type(identifier) is not int or identifier in ids:
                    raise AdapterError("Ambiguous Cisco owner identity",
                                       "access")
                ids.add(identifier)
                if "cisco" in (str(item.get("name", "")) +
                               str(item.get("path", ""))).lower():
                    source_ids.add(identifier)
            if len(rows) < 100:
                break
        if len(ids) != total or source_ids != expected_ids:
            raise AdapterError("Unreviewed Cisco publisher owner exists",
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
            "Cisco native successor is not yet accepted for production",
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
        raise AdapterError("Accepted Cisco native successor changed", "access")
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
        raise AdapterError("Cisco native producer is not exclusively retired",
                           "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete Cisco native successor job", "access")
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
        raise AdapterError("Cisco native successor job identity changed",
                           "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError("Incomplete Cisco native artifact inventory",
                           "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1 or selected[0].get(
            "digest") != "sha256:" + handoff["archive_sha256"]:
        raise AdapterError("Accepted Cisco native state artifact missing",
                           "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError("Cisco native successor state digest differs",
                           "access")
    return state


def native_predecessor_state():
    return owned_native_state(
        NATIVE_PREDECESSOR, "qa/cisco-native-236-dec05",
        ".github/workflows/qa-cisco-native-236-dec05.yml", "failure")


def native_handoff_state():
    """A failed native run supplies continuity, never production qualification."""
    return owned_native_state(NATIVE_HANDOFF, NATIVE_BRANCH, NATIVE_WORKFLOW,
                              "success")


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-cisco.yml", missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError("Cisco workflow definition is unavailable",
                               "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError("Cisco workflow is not serialized for this mode",
                           "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted Cisco identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted Cisco execution", "access")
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
            raise AdapterError("Unstable Cisco workflow inventory", "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate Cisco workflow run", "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError("Current Cisco source is not running",
                                       "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError("Another Cisco attempt is active",
                                       "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact Cisco attempt",
                                       "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete Cisco workflow history", "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current Cisco run is absent from history", "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous Cisco job completion chronology",
                           "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/cisco/adapter.py",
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
        raise AdapterError("Untrusted owned Cisco artifact", "access")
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
        raise AdapterError("Unsafe Cisco artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("Cisco artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe Cisco artifact archive", "access")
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
        raise AdapterError("Cisco artifact ownership mismatch", "access")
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
            raise AdapterError("Incomplete Cisco artifact inventory", "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest Cisco state missing without a no-access proof",
                "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/cisco?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published Cisco source has lost its owned history", "access")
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
            raise OSError("Cisco artifact readback mismatch")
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
        raise AdapterError("Nested or failed Cisco execution refused", "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    _END = time.monotonic() + RUN_SECONDS
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("Cisco runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, RUN_SECONDS)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError("Cisco retains unresolved source access",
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
    allowed = parsed.path == "/robots.txt" if robots else (
        parsed.path == "/global/en/sitemap_index.xml" or re.fullmatch(
            r"/global/en/sitemap[1-9][0-9]*\.xml", parsed.path) or re.fullmatch(
                r"/global/en/job/CISCISGLOBAL[1-9][0-9]*EXTERNALENGLOBAL/[^/]+",
                parsed.path))
    if (parsed.scheme != "https" or parsed.hostname != HOST or
            parsed.username or parsed.password or parsed.port or parsed.query or
            parsed.fragment or not allowed):
        raise AdapterError("Outside reviewed Cisco public routes", "access")
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained Cisco access barrier", "access")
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
            raise AdapterError("Retained Cisco delay exceeds collection budget",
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
        raise AdapterError("Cisco robots provenance missing", "access")
    for policy in policies:
        if policy["status"] != 200:
            continue
        parser = urllib.robotparser.RobotFileParser("https://" + HOST +
                                                    "/robots.txt")
        parser.parse(policy["rules"].splitlines())
        if not parser.can_fetch("YouthOppsBot", url):
            _JOURNAL.state["blocked"] = True
            _JOURNAL.save()
            raise AdapterError("Cisco robots refuses this public target",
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
        raise AdapterError("Retained Cisco access barrier", "access")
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
                        "Cisco coordination changed before access", "access")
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
                        "Monotonic Cisco startup floor has not passed",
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
                            "Cisco response exceeds safe byte bound", "fetch")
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
                                "Cisco response framing is incomplete or conflicting",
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
                            "Cisco returned ambiguous robots content", "access")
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
                state["pending"] = None
                _JOURNAL.save()
                if status == 429 or refused or state["blocked"]:
                    raise AdapterError(
                        "Retained Cisco publisher refusal or cooldown",
                        "access")
                if redirect_to:
                    url = redirect_to
                    break
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError("Cisco returned HTTP " + str(status),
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
                        "Cisco connection failed without a response",
                        "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError(
                    "Unassessed Cisco transport failure retained",
                    "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("Cisco retries exhausted", "fetch")
    raise AdapterError("Cisco redirect bound exceeded", "fetch")


def canonical_job(url):
    parsed = urllib.parse.urlsplit(url)
    match = re.fullmatch(
        r"/global/en/job/CISCISGLOBAL([1-9][0-9]*)EXTERNALENGLOBAL/([^/]+)",
        parsed.path,
    )
    if (parsed.scheme != "https" or parsed.hostname != HOST or not match or
            parsed.query or parsed.fragment or parsed.port or parsed.username or
            parsed.password):
        raise AdapterError("Unreviewed Cisco job identity")
    return match[1], url


def youth_title(value):
    return bool(
        re.search(
            r"(?:^|[^a-z])(?:intern(?:ship)?|graduate|new[ -]grad(?:uate)?|"
            r"apprentice(?:ship)?|co[ -]op)(?:[^a-z]|$)", value, re.I))


def is_youth_vacancy(title, category):
    """Require a youth role, not a role managing or recruiting youth programmes."""
    if re.search(
            r"\b(?:internship|apprenticeship)\s+(?:program(?:me)?\s+)?(?:manager|director|lead|recruiter|coordinator)\b",
            title, re.I):
        return False
    placement = re.search(
        r"\b(?:intern|internship|apprentice|apprenticeship|co[ -]op)\b", title,
        re.I)
    if placement:
        return category == "Internships, Apprenticeships, and Co-Ops"
    if re.search(
            r"\b(?:senior|staff|principal|lead|head|director|manager|recruiter)\b",
            title, re.I):
        return False
    return bool(re.search(r"\b(?:graduate|new[ -]grad(?:uate)?)\b", title,
                          re.I))


def sitemap_locations(text, expected):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as error:
        raise AdapterError("Invalid Cisco sitemap XML") from error
    namespace = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
    if root.tag != namespace + expected:
        raise AdapterError("Cisco sitemap type changed")
    child_tag = namespace + ("sitemap" if expected == "sitemapindex" else "url")
    locations = []
    for child in root:
        if child.tag != child_tag:
            raise AdapterError("Unexpected Cisco sitemap element")
        nodes = child.findall(namespace + "loc")
        if len(nodes) != 1 or not nodes[0].text:
            raise AdapterError("Missing or ambiguous Cisco sitemap location")
        locations.append(nodes[0].text.strip())
    if not locations or len(locations) != len(set(locations)):
        raise AdapterError("Empty or duplicate Cisco sitemap locations")
    return locations


def sitemap_job_frontier(inventory):
    """Identify the validated job URLs used to confirm an empty US result."""
    jobs = {}
    for url in inventory:
        if urllib.parse.urlsplit(url).path.startswith("/global/en/job/"):
            identifier, canonical = canonical_job(url)
            if identifier in jobs:
                raise AdapterError(
                    "Cisco sitemap has conflicting requisition URLs")
            jobs[identifier] = canonical
    return jobs


def collect_catalog():
    partitions = sitemap_locations(fetch_source(SOURCE_URL, inventory=True),
                                   "sitemapindex")
    all_urls = set()
    job_ids = set()
    candidates = {}
    for partition in partitions:
        if not re.fullmatch(
                r"https://careers\.cisco\.com/global/en/sitemap[1-9][0-9]*\.xml",
                partition):
            raise AdapterError("Unreviewed Cisco sitemap partition")
        for url in sitemap_locations(fetch_source(partition, inventory=True),
                                     "urlset"):
            parsed = urllib.parse.urlsplit(url)
            if (parsed.scheme != "https" or parsed.hostname != HOST or
                    parsed.username or parsed.password or parsed.port or
                    parsed.query or parsed.fragment or
                    not parsed.path.startswith("/global/en")):
                raise AdapterError("Foreign or ambiguous Cisco sitemap entry")
            if url in all_urls:
                # Each child is unique internally. Adjacent children may overlap.
                continue
            all_urls.add(url)
            if not parsed.path.startswith("/global/en/job/"):
                continue
            identifier, canonical = canonical_job(url)
            if identifier in job_ids:
                raise AdapterError("Conflicting Cisco native identities")
            job_ids.add(identifier)
            if not youth_title(
                    urllib.parse.unquote(parsed.path.rsplit("/", 1)[1])):
                continue
            candidates[identifier] = {"id": identifier, "url": canonical}
    if not candidates:
        if not _PUBLISHING:
            raise AdapterError(
                "Cisco advertised inventory contains no youth candidates")
        if not sitemap_job_frontier(all_urls):
            raise AdapterError(
                "Cisco sitemap has no identifiable requisitions")
    return candidates, tuple(sorted(all_urls)), tuple(partitions)


def timestamp(value, field):
    if value is None or value == "":
        return None
    if not isinstance(value, str):
        raise AdapterError("Unsupported Cisco " + field)
    if field == "posting date" and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
                                                value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError as error:
            raise AdapterError("Invalid Cisco posting calendar date") from error
        return value
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if stamp.utcoffset() is None:
            raise ValueError()
    except ValueError as error:
        raise AdapterError("Unsupported Cisco " + field) from error
    return stamp.isoformat().replace("+00:00", "Z")


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field")
        result[key] = value
    return result


def job_postings(document):
    """Inspect JSON-LD nodes and explicit graphs, never arbitrary subobjects."""
    nodes = document if isinstance(document, list) else [document]
    for node in nodes:
        if not isinstance(node, dict):
            raise AdapterError("Invalid Cisco structured node")
        types = node.get("@type", [])
        if isinstance(types, str):
            types = [types]
        if not isinstance(types, list) or not all(
                isinstance(value, str) for value in types):
            raise AdapterError("Invalid Cisco structured type")
        if any(value in {"JobPosting", "https://schema.org/JobPosting",
                         "http://schema.org/JobPosting"} for value in types):
            yield node
        if "@graph" in node:
            yield from job_postings(node["@graph"])


def application_detail(text):
    assignments = list(re.finditer(r"phApp\.ddo\s*=\s*", text))
    if len(assignments) != 1:
        return {}
    try:
        payload = json.JSONDecoder().raw_decode(text[assignments[0].end():])[0]
        detail = payload["jobDetail"]
    except (ValueError, KeyError, TypeError):
        return {}
    return detail if isinstance(detail, dict) else {}


def parse_detail(text, card):
    root = Document(text).root
    job = None
    fingerprint = None
    for node in root.nodes(lambda n: n.tag == "script"):
        mime = (node.attrs.get("type") or "").partition(";")[0].strip().lower()
        if mime != "application/ld+json":
            continue
        raw = "".join(c for c in node.children if isinstance(c, str))
        try:
            document = json.loads(raw, object_pairs_hook=unique_fields)
            for item in job_postings(document):
                encoded = json.dumps(item, sort_keys=True, allow_nan=False)
                if fingerprint is not None and encoded != fingerprint:
                    raise AdapterError("Conflicting Cisco JobPosting objects")
                job, fingerprint = item, encoded
        except (ValueError, TypeError) as error:
            raise AdapterError("Invalid Cisco structured data") from error
    if job is None:
        detail = application_detail(text)

        def metric(name):
            value = detail.get(name)
            if type(value) is int and 0 <= value <= 999999:
                return value
            return "unknown"

        closed = bool(re.search(
            r"\b(?:this|the) (?:job|position|vacancy) "
            r"(?:you are (?:trying to apply for|looking for) )?"
            r"(?:is no longer available|has been filled|is closed|"
            r"has expired)\b", root.text(), re.I))
        raise AdapterError(
            f"Cisco JobPosting missing for {card['id']}; "
            f"jobDetail status={metric('status')} hits={metric('hits')} "
            f"totalHits={metric('totalHits')} closed_message={closed}")
    identifier = job.get("identifier")
    if (not isinstance(identifier, dict) or identifier.get("name") != "Cisco" or
            str(identifier.get("value")) != card["id"]):
        raise AdapterError("Cisco job identifier differs from inventory")
    employer = job.get("hiringOrganization")
    if (not isinstance(employer, dict) or employer.get("name") != "Cisco" or
            canonical_job(employer.get("url", ""))[0] != card["id"]):
        raise AdapterError(
            "Cisco structured employer or detail identity changed")
    title = job.get("title")
    if not isinstance(title, str) or not youth_title(title):
        raise AdapterError("Cisco detail youth title differs from inventory")
    if not is_youth_vacancy(title, job.get("occupationalCategory")):
        return None, "title-signal-not-confirmed-youth-role"
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        raise AdapterError("Cisco eligibility description missing")
    plain = Document(html.unescape(description)).root.text()
    if re.search(
            r"potential job opportunities|exact role may not be open today|"
            r"(?:join|register for) (?:our |the )?talent (?:community|pool)",
            plain, re.I):
        return None, "potential-only-registration"
    detail = application_detail(text)
    try:
        current = detail["data"]["job"]
    except (KeyError, TypeError) as error:
        raise AdapterError(
            "Cisco current application state malformed") from error
    if (not isinstance(current, dict) or
            detail.get("status") != 200 or detail.get("hits") != 1 or
            detail.get("totalHits") != 1 or
            str(current.get("jobId")) != card["id"] or
            str(current.get("reqId")) != card["id"] or current.get("jobSeqNo")
            != "CISCISGLOBAL" + card["id"] + "EXTERNALENGLOBAL" or
            current.get("title") != title):
        raise AdapterError("Cisco current application identity differs")
    if current.get("postingStatus") == "CLOSED":
        return None, "not-open-current-application"
    if current.get("postingStatus") != "OPEN":
        raise AdapterError("Unassessed Cisco posting status")
    apply = urllib.parse.urlsplit(current.get("applyUrl", ""))
    if (apply.scheme != "https" or
            apply.hostname != "cisco.wd5.myworkdayjobs.com" or apply.username or
            apply.password or apply.port or apply.query or apply.fragment or
            not apply.path.startswith("/Cisco_Careers/job/") or
            not apply.path.endswith("_" + card["id"] + "/apply")):
        raise AdapterError(
            "Cisco application action missing or identity changed")
    # Inspect the advertised action only; no request is made to Workday.
    locations = job.get("jobLocation")
    locations = locations if isinstance(locations, list) else [locations]
    us_locations = []
    for location in locations:
        address = location.get("address") if isinstance(location,
                                                        dict) else None
        country = address.get("addressCountry") if isinstance(address,
                                                              dict) else None
        if isinstance(country, dict):
            country = country.get("name")
        if not isinstance(country, str) or not country.strip():
            raise AdapterError("Cisco job country is unassessed")
        if country not in {
                "United States of America", "United States", "US", "USA"
        }:
            continue
        parts = [address.get(k) for k in ("addressLocality", "addressRegion")]
        if any(v is not None and not isinstance(v, str) for v in parts):
            raise AdapterError("Cisco job locality is malformed")
        us_locations.append(", ".join([v for v in parts if v] +
                                      ["United States"]))
    if not us_locations:
        return None, "outside-united-states"
    checked = utc_now()
    deadline = timestamp(job.get("validThrough"), "closing date")
    posted = timestamp(job.get("datePosted"), "posting date")
    category = "internships" if re.search(r"\b(intern|internship|co[ -]op)\b",
                                          title, re.I) else "training"
    record = {
        "id": "cisco-" + card["id"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "title": title,
        "url": card["url"],
        "category": category,
        "summary": (
            "Cisco advertises this early-career vacancy in the United States. "
            "Check the original listing for degree, enrollment and work-authorization requirements."
        ),
        "status": "open",
        "deadline": deadline,
        "published_at": posted,
        "host_countries": ["US"],
        "eligible_countries": [],
        "location": "; ".join(sorted(set(us_locations))),
        "employer": "Cisco",
        "publisher_country": "US",
        "attribution": ATTRIBUTION,
        "created_at": checked,
        "updated_at": checked,
        "first_seen_at": checked,
        "last_seen_at": checked,
        "last_checked_at": checked,
        "source_documents": [SOURCE_URL, card["url"]],
    }
    validate_records([record])
    return record, "included-us-vacancy"


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("Cisco returned an empty or invalid catalogue",
                           "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                record.get("employer") != "Cisco" or
                not re.fullmatch(r"cisco-[1-9][0-9]*", record.get("id", "")) or
                record["id"].lower() in seen or
                canonical_job(record.get("url", ""))[0] != record["id"][6:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or record.get("category")
                not in {"internships", "training", "other"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError("Invalid Cisco record identity or facts",
                               "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid Cisco country facts", "validate")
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
                    raise AdapterError("Invalid Cisco posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError("Invalid Cisco date field: " + field,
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
        raise AdapterError("Native Cisco test refuses publication credentials",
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
        if _PUBLISHING and not records:
            opening_jobs = sitemap_job_frontier(inventory)
            closing_jobs = sitemap_job_frontier(closing[1])
            if (not opening_jobs or opening_jobs != closing_jobs or
                    partitions != closing[2]):
                raise AdapterError(
                    "An empty US result requires stable Cisco job sitemaps")
        if cards != closing[0]:
            raise AdapterError(
                "Cisco complete youth candidate inventory changed during collection"
            )
        print(json.dumps({
            "source": SOURCE_ID,
            "inventory_urls": len(inventory),
            "partitions": len(partitions),
            "closing_inventory_urls": len(closing[1]),
            "closing_partitions": len(closing[2]),
            "out_of_scope_added": len(set(closing[1]) - set(inventory)),
            "out_of_scope_removed": len(set(inventory) - set(closing[1])),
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
            "Cisco US early-career vacancies",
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
        result = github("/contents/datas/cisco/" + name + "?ref=" + head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published Cisco pair", "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/cisco/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError("Newer Cisco source pair exists; no overwrite",
                               "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update cisco collection outcome",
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
            raise AdapterError("Cisco atomic publication failed", "publish")
    raise AdapterError("Cisco publication conflicts exceeded bound", "publish")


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
        raise AdapterError("Prior Cisco metadata identity mismatch", "publish")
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
