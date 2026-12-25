"""General Motors US vacancies from the complete featured Early Careers hub.

Every featured detail is checked for current application action, publisher youth
team and explicit US postal location. Only minimal attributed facts and original
summaries are published; this is not coverage of all GM vacancies.
"""

from dataclasses import dataclass, field
from urllib.parse import urlsplit
import argparse
import base64
import contextlib
import copy
from datetime import date, datetime, timedelta, timezone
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

SOURCE_ID = "general-motors"
SOURCE_URL = 'https://search-careers.gm.com/en/early-careers/'
WEBSITE_URL = 'https://search-careers.gm.com/en/early-careers/'
HOST = 'search-careers.gm.com'
FAMILY = 'youthopps-gm-careers-publisher-v1'
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = 'General Motors official featured early-career vacancies'
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-general-motors.yml"
ARTIFACT_NAME = "general-motors-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
RUN_SECONDS = 3300
COLLECTION_SECONDS = 2700
MAX_STATE_BYTES = 2 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = "ad2c39a97d03e2098d884ce33b734319395fc87d879d41ad029b389f9926f416"
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = "qa/gm-native-254-dec05"
NATIVE_WORKFLOW = ".github/workflows/qa-gm-native-254-dec05.yml"
NATIVE_HANDOFF = {
    'run_id':
        47581845609,
    'workflow_id':
        442475106,
    'head_sha':
        '69cf6e98877375d6cbeb298f1b90a72a20a0bba4',
    'job_id':
        145867844924,
    'artifact_id':
        15958144459,
    'archive_sha256':
        'd156010dd836319c1c826a4ae88279a8b2278d7ca404cb557b837dbb87af08af',
    'state_sha256':
        'bb44e07ced6a51bb0697603e122c213f802524ce601a63ae45e82f417677a042'
}
NATIVE_PREDECESSOR = None
BOOTSTRAP_EVIDENCE = 'https://github.com/YouthOpps/ai-workspace/actions/runs/47579135215'
RESEARCH_JOURNAL_SHA256 = 'f573ca2becbea959bb9636a200718a246b62217d000e624c6030f0e4cf93aa3b'
RESEARCH_OWNERS = [{
    'run_id':
        44921395475,
    'workflow_id':
        426090445,
    'job_id':
        136897992143,
    'head_sha':
        '55b11540bc617b3b58dc05532122bd97cb0d229e',
    'ref':
        'refs/heads/qa/gm-inventory-discovery-254',
    'workflow':
        '.github/workflows/qa-gm-inventory-discovery-254.yml',
    'archive_sha256':
        '0f374f794f8f73a0404df6ed32dd2a6dc0cdcb9c69494b033084b87d4d0d8f22',
    'artifact_id':
        14713554753,
    'conclusion':
        'success',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        44921966565,
    'workflow_id':
        426095264,
    'job_id':
        136899763225,
    'head_sha':
        '8cc2e39c30a61a723db6cd779873622ee6f9adfe',
    'ref':
        'refs/heads/qa/gm-specific-discovery-254',
    'workflow':
        '.github/workflows/qa-gm-specific-discovery-254.yml',
    'archive_sha256':
        '95fe062965bef229c39a46db14168b790b6139092af9541c5e3e4a28dd6ae532',
    'artifact_id':
        14713818663,
    'conclusion':
        'success',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        45803204708,
    'workflow_id':
        431478707,
    'job_id':
        139851505482,
    'head_sha':
        '6f6bca1855828779dd52cb671a2aea472e5d806a',
    'ref':
        'refs/heads/qa/gm-students-inventory-254',
    'workflow':
        '.github/workflows/qa-gm-students-inventory-254.yml',
    'archive_sha256':
        '6480efaa1e1376b9cb322e573f433e18f8c8d8f29817775cf012b18b41330c70',
    'artifact_id':
        15108427520,
    'conclusion':
        'success',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        45804977685,
    'workflow_id':
        431489305,
    'job_id':
        139857710828,
    'head_sha':
        '9a115d1262fe52ec3d50823e6aecebc436225a41',
    'ref':
        'refs/heads/qa/gm-complete-inventory-254',
    'workflow':
        '.github/workflows/qa-gm-complete-inventory-254.yml',
    'archive_sha256':
        '14a41a1929516d8915fa902d877eb9d26fb6864be73e25b5ef5225f4f53320e9',
    'artifact_id':
        15108639793,
    'conclusion':
        'failure',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        45806188770,
    'workflow_id':
        431497733,
    'job_id':
        139861965658,
    'head_sha':
        '889ba09080a1ad73f1076d90c225b7b70119e35a',
    'ref':
        'refs/heads/qa/gm-official-discovery-assets-254',
    'workflow':
        '.github/workflows/qa-gm-official-discovery-assets-254.yml',
    'archive_sha256':
        'ac41bd7a88b6058d8253f88fece90654944cc2709763ccd2bc131782b1556277',
    'artifact_id':
        15110246967,
    'conclusion':
        'success',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        47566056444,
    'workflow_id':
        442366131,
    'job_id':
        145817942934,
    'head_sha':
        '24b0ae1a2d52f5a216ca14d759b4f8cdbfc72fc2',
    'ref':
        'refs/heads/qa/gm-representative-details-20261205',
    'workflow':
        '.github/workflows/qa-gm-representative-details-20261205.yml',
    'archive_sha256':
        '34027347c698ae5fb758029ccb5eab6419895ca7b93257db3c42a28a6cd0862d',
    'artifact_id':
        15952141576,
    'conclusion':
        'success',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        47567433221,
    'workflow_id':
        442376142,
    'job_id':
        145822280835,
    'head_sha':
        'f0fb5af6f0d4c9b703281158e73946a10ffde112',
    'ref':
        'refs/heads/qa/gm-publisher-terms-20261205',
    'workflow':
        '.github/workflows/qa-gm-publisher-terms-20261205.yml',
    'archive_sha256':
        'f10706485dc4157f59d2926d560ffb82741900ad6c5ae6d2aa18f565ee9d14c3',
    'artifact_id':
        15953095857,
    'conclusion':
        'failure',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        47568377229,
    'workflow_id':
        442383251,
    'job_id':
        145825284767,
    'head_sha':
        '4d85da0c38d1c9b89150a237f8f45903a88f6d84',
    'ref':
        'refs/heads/qa/gm-publisher-terms-rep403-20261205',
    'workflow':
        '.github/workflows/qa-gm-publisher-terms-rep403-20261205.yml',
    'archive_sha256':
        '6637c70235a0df9d4bdf0167d9e949343afe84a4a703d9819faf3ff74d74ac59',
    'artifact_id':
        15952448780,
    'conclusion':
        'failure',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        47575804260,
    'workflow_id':
        442434495,
    'job_id':
        145848722977,
    'head_sha':
        '505d52290ac5316daddde6d35420d0bff5d1e260',
    'ref':
        'refs/heads/qa/gm-admission-recovery-20261205',
    'workflow':
        '.github/workflows/qa-gm-admission-recovery-20261205.yml',
    'archive_sha256':
        'ff640b58d41a29916900e58dbaaacacbd4184f928641c01e54248bb3b2899cf5',
    'artifact_id':
        15956003637,
    'conclusion':
        'failure',
    'job_name':
        'First contact gm254'
}, {
    'run_id':
        47579135215,
    'workflow_id':
        442455928,
    'job_id':
        145859302324,
    'head_sha':
        '9506b3a59fe6c2b5c7fe4a646349ea86e601a1f2',
    'ref':
        'refs/heads/qa/gm-retained-refusal-scope-dec05',
    'workflow':
        '.github/workflows/qa-gm-retained-refusal-scope-dec05.yml',
    'archive_sha256':
        'de092e3201cf417295b50c5f3d1973fb4ab5536a0443a25d88baef5500946d32',
    'artifact_id':
        15957801720,
    'conclusion':
        'failure',
    'job_name':
        'First contact gm254'
}]
BOOTSTRAP_STATE = {
    'schema': 1,
    'family': 'youthopps-gm-careers-publisher-v1',
    'starts': [
        1795276359.0277498, 1795276377.1289454, 1795276773.6263683,
        1795276796.4245398, 1795689598.1702485, 1795689626.706231,
        1795690304.9651694, 1795690336.581522, 1795690385.8566542,
        1795690797.3048017, 1795690840.5924826, 1795690901.3583212,
        1795690961.4320989, 1796502894.4914875, 1796502933.7138503,
        1796503788.5079353, 1796504402.1393774, 1796504482.600928,
        1796508994.539715, 1796509006.9157948, 1796511121.8304203,
        1796511121.8327358, 1796511134.2377372, 1796511134.2401254
    ],
    'completed': 1796511134.4057434,
    'inventory_completed': 1796511134.4057434,
    'interval': 12.2,
    'page_interval': 30,
    'not_before': 1796511146.6057434,
    'strikes': 0,
    'blocked': False,
    'pending': None,
    'unknown_history': True,
    'policies': {
        'search-careers.gm.com': [{
            'status':
                200,
            'sha256':
                '8b2b1c1a8123f06339d60015c1243444af0509f28f21ccf392fdd210852f1693',
            'rules':
                'User-agent: *\r\n'
                'Allow: /\r\n'
                '\r\n'
                'Sitemap: '
                'https://search-careers.gm.com/sitemap.xml\r\n'
        }]
    },
    'generation': 0,
    'legacy_research': {
        'blocked': False,
        'completed': 1796511134.4057434,
        'completed_logical_id': '8905a9c34a08411f973ffc851e99434d',
        'completed_physical_id': 'd84650ac19d24d15853c13a7b7b57bda',
        'family': 'youthopps-gm-careers-publisher-v1',
        'in_flight': False,
        'interval': 12.2,
        'inventory_completed': 1796511134.4057434,
        'legacy_policy_history_unknown': True,
        'legacy_rate_history_unknown': True,
        'logical_id': '8905a9c34a08411f973ffc851e99434d',
        'not_before': 1796511146.6057434,
        'observed_at': 1796511134.4057434,
        'outcome': 'response_assessed',
        'page_interval': 30,
        'physical_id': 'd84650ac19d24d15853c13a7b7b57bda',
        'physical_pending': False,
        'physical_started': 1796511134.2377372,
        'policy': {
            'body_sha256':
                '8b2b1c1a8123f06339d60015c1243444af0509f28f21ccf392fdd210852f1693',
            'legacy_allowed':
                True,
            'new_allowed':
                True,
            'status':
                200,
            'unavailable':
                False,
            'url':
                'https://search-careers.gm.com/robots.txt'
        },
        'rate_limit_strikes': 0,
        'rate_limit_until': 0,
        'rates': [],
        'retained_refusals': [{
            'admitted_origin':
                'https://search-careers.gm.com',
            'archive_sha256':
                'ff640b58d41a29916900e58dbaaacacbd4184f928641c01e54248bb3b2899cf5',
            'body_sha256':
                '8c296720173e68c30b3419db098c86fc8b5ef4f988174d49cdc79d09c4a5adcb',
            'denied_hosts': ['gm.com', 'www.gm.com'],
            'event':
                'gm-www-denial-47575804260',
            'job_id':
                145848722977,
            'migration':
                'gm-distinct-careers-scope-v1',
            'original_held_state': {
                'blocked': True,
                'completed': 1796508994.7117934,
                'completed_logical_id': '6bc3e742669c40fdb3ac93066a589b56',
                'completed_physical_id': 'a3e44a9a38e74a0ca36484a757f52d6a',
                'family': 'youthopps-gm-careers-publisher-v1',
                'in_flight': True,
                'interval': 12.2,
                'inventory_completed': 1796502942.8165898,
                'legacy_policy_history_unknown': True,
                'legacy_rate_history_unknown': True,
                'logical_id': 'ab57dff6e2c04567baa90c6afc9f5e29',
                'not_before': 1796509006.9117935,
                'observed_at': 1796509006.9157948,
                'outcome': 'reserved',
                'page_interval': 30,
                'physical_id': 'fa8a7eeb31614a2cb6c127483612b72b',
                'physical_pending': True,
                'physical_started': 1796509006.9157948,
                'policy': {
                    'body_sha256':
                        'd79b63be4ff2c6a243fa09dd96d32f5e211fdfffe43bd5d215a1d434916848b4',
                    'legacy_allowed':
                        True,
                    'new_allowed':
                        True,
                    'status':
                        403,
                    'unavailable':
                        True,
                    'url':
                        'https://www.gm.com/robots.txt'
                },
                'rate_limit_strikes': 0,
                'rate_limit_until': 0,
                'rates': [],
                'schema': 1,
                'starts': [
                    1795276359.0277498, 1795276377.1289454, 1795276773.6263683,
                    1795276796.4245398, 1795689598.1702485, 1795689626.706231,
                    1795690304.9651694, 1795690336.581522, 1795690385.8566542,
                    1795690797.3048017, 1795690840.5924826, 1795690901.3583212,
                    1795690961.4320989, 1796502894.4914875, 1796502933.7138503,
                    1796503788.5079353, 1796504402.1393774, 1796504482.600928,
                    1796508994.539715, 1796509006.9157948
                ],
                'target': 'https://www.gm.com/user-guidelines.html'
            },
            'original_state_sha256':
                '2dd7b5ce6d4e47572a9649533f1c7cede25c1840a029ff21dc7d27bd009daf95',
            'receipt': {
                'completion': 678.830321139,
                'error': 'Stop',
                'headers':
                    [['Server', 'AkamaiGHost'], ['Mime-Version', '1.0'],
                     ['Content-Type',
                      'text/html'], ['Content-Length', '392'],
                     ['Expires', 'Sat, 05 '
                      'Dec '
                      '2026 '
                      '22:16:46 '
                      'GMT'],
                     ['Cache-Control', 'max-age=0, '
                      'no-cache, '
                      'private'], ['Pragma', 'no-cache'],
                     ['Date', 'Sat, 05 '
                      'Dec '
                      '2026 '
                      '22:16:46 '
                      'GMT'], ['Connection', 'close'],
                     ['Akamai-GRN', '0.ce06d217.1796509006.6dd6dfff']],
                'request_headers': [[
                    'User-agent', 'YouthOppsBot/1.0 '
                    '(+https://youthopps.org/bot/)'
                ], ['Accept-encoding', 'identity']],
                'request_id': 'fa8a7eeb31614a2cb6c127483612b72b',
                'segments': [{
                    'base64':
                        'PEhUTUw+PEhFQUQ+CjxUSVRMRT5BY2Nlc3MgRGVuaWVkPC9USVRMRT4KPC9IRUFEPjxCT0RZPgo8SDE+QWNjZXNzIERlbmllZDwvSDE+CiAKWW91IGRvbid0IGhhdmUgcGVybWlzc2lvbiB0byBhY2Nlc3MgImh0dHAmIzU4OyYjNDc7JiM0Nzt3d3cmIzQ2O2dtJiM0Njtjb20mIzQ3O3VzZXImIzQ1O2d1aWRlbGluZXMmIzQ2O2h0bWwiIG9uIHRoaXMgc2VydmVyLjxQPgpSZWZlcmVuY2UmIzMyOyYjMzU7MTgmIzQ2O2NlMDZkMjE3JiM0NjsxNzk2NTA5MDA2JiM0Njs2ZGQ2ZGZmZgo8UD5odHRwcyYjNTg7JiM0NzsmIzQ3O2Vycm9ycyYjNDY7ZWRnZXN1aXRlJiM0NjtuZXQmIzQ3OzE4JiM0NjtjZTA2ZDIxNyYjNDY7MTc5NjUwOTAwNiYjNDY7NmRkNmRmZmY8L1A+CjwvQk9EWT4KPC9IVE1MPgo='
                }, {
                    'base64': ''
                }],
                'start': 678.756494286,
                'status': 403,
                'url': 'https://www.gm.com/user-guidelines.html',
                'wall_completion': 1796509006.9927104,
                'wall_start': 1796509006.9188833
            },
            'run_id':
                47575804260,
            'scope_evidence': {
                'detail_archive':
                    '95fe062965bef229c39a46db14168b790b6139092af9541c5e3e4a28dd6ae532',
                'hub_archive':
                    '0f374f794f8f73a0404df6ed32dd2a6dc0cdcb9c69494b033084b87d4d0d8f22',
                'privacy_archive':
                    '34027347c698ae5fb758029ccb5eab6419895ca7b93257db3c42a28a6cd0862d',
                'privacy_body':
                    '937ad0bda8e59d340580281b0176b8e29ace811e840fc3e29b42d523247897a0'
            },
            'source_head':
                '505d52290ac5316daddde6d35420d0bff5d1e260'
        }],
        'schema': 1,
        'starts': [
            1795276359.0277498, 1795276377.1289454, 1795276773.6263683,
            1795276796.4245398, 1795689598.1702485, 1795689626.706231,
            1795690304.9651694, 1795690336.581522, 1795690385.8566542,
            1795690797.3048017, 1795690840.5924826, 1795690901.3583212,
            1795690961.4320989, 1796502894.4914875, 1796502933.7138503,
            1796503788.5079353, 1796504402.1393774, 1796504482.600928,
            1796508994.539715, 1796509006.9157948, 1796511121.8304203,
            1796511134.2377372
        ],
        'target': 'https://search-careers.gm.com/en/early-careers/'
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
        raise AdapterError("Untrusted General Motors state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError(
            "Original General Motors research provenance changed", "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported General Motors state clock",
                               "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained General Motors pacing", "access")
    if not set(BOOTSTRAP_STATE["starts"]) <= set(value["starts"]):
        raise AdapterError("Original GM request history was weakened", "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before", "strikes"):
        if value[key] < BOOTSTRAP_STATE[key]:
            raise AdapterError("Original GM MAX constraint was weakened",
                               "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending General Motors owner", "access")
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
        raise AdapterError("Conflicting pending General Motors owners",
                           "access")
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
            raise AdapterError("Unsafe General Motors state directory",
                               "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError(
                "General Motors journal has a retained failure marker",
                "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature General Motors journal is missing",
                                   "access")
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
                raise AdapterError(
                    "Mature General Motors journal is unavailable",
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
            raise AdapterError("General Motors state exceeds safe byte bound",
                               "access")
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
            raise AdapterError("General Motors journal identity changed",
                               "access")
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
                raise AdapterError(
                    "General Motors journal ownership lock was lost", "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("General Motors journal generation changed",
                               "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("General Motors journal failure is sticky",
                                   "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("General Motors state capacity exceeded",
                                   "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short General Motors state write")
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
                    os.write(
                        marker,
                        b"Unacknowledged General Motors journal mutation\n")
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
    path = os.environ.get("GM_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned General Motors artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("General Motors artifact identity changed",
                               "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("GM_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe General Motors artifact directory", "access")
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
        raise AdapterError("Untrusted General Motors workflow identity",
                           "access")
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
        raise AdapterError("Incomplete General Motors job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted General Motors source job", "access")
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
            raise AdapterError("General Motors research owner is not retired",
                               "access")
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
            raise AdapterError("General Motors predecessor run changed",
                               "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed General Motors predecessor attempt",
                               "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved General Motors predecessor jobs",
                               "access")
        job = jobs["jobs"][0]
        if any(
                job.get(k) != v for k, v in {
                    "id": owner["job_id"],
                    "name": owner["job_name"],
                    "run_id": owner["run_id"],
                    "run_attempt": 1,
                    "head_sha": owner["head_sha"],
                    "head_branch": owner["ref"][11:],
                    "status": "completed",
                    "conclusion": owner["conclusion"]
                }.items()):
            raise AdapterError(
                "General Motors predecessor job identity changed", "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    if not RESEARCH_OWNERS or BOOTSTRAP_STATE is None:
        raise AdapterError("Actual GM scoped research handoff not yet bound",
                           "access")
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError(
            "Latest General Motors research state is unavailable", "access")
    artifact = artifacts[0]
    if (artifact.get("id") != owner["artifact_id"] or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError(
            "Latest General Motors research artifact ownership differs",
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
        raise AdapterError("Unsafe General Motors research artifact redirect",
                           "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("General Motors research archive digest differs",
                           "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe General Motors research archive",
                               "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original General Motors acknowledged state differs",
                           "access")


def native_history():
    """Require a uniquely approved, genuine hosted native collection attempt."""
    if not RESEARCH_OWNERS or BOOTSTRAP_STATE is None:
        raise AdapterError("Actual GM scoped research handoff not yet bound",
                           "access")
    if (os.environ.get("GITHUB_ACTIONS") != "true" or
            "DATA_SOURCE_TOKEN" in os.environ or
            os.environ.get("GITHUB_REPOSITORY") != NATIVE_REPOSITORY or
            os.environ.get("GITHUB_REF") != "refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_RUN_ATTEMPT") != "1" or
            os.environ.get("GITHUB_JOB") != "collect" or
            os.environ.get("GITHUB_EVENT_NAME") != "push"):
        raise AdapterError("General Motors native execution is not authorized",
                           "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("General Motors native identity is missing",
                           "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("General Motors native workflow environment differs",
                           "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError(
            "General Motors native requires an exact first branch creation",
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
        raise AdapterError("Untrusted General Motors native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing General Motors native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("General Motors native workflow is not active",
                           "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved General Motors native jobs", "access")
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
        raise AdapterError("General Motors native job identity mismatch",
                           "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("General Motors native run is not the sole attempt",
                           "access")
    wanted = {
        f"Approved General Motors native run head {head}",
        "Approved General Motors native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved General Motors native predecessor state " +
        RESEARCH_JOURNAL_SHA256
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/254/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved General Motors native grants",
                               "access")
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
        raise AdapterError("Incomplete General Motors grant inventory",
                           "access")
    if len(grants) != 1:
        raise AdapterError(
            "Exact independent General Motors native approval missing",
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
                raise AdapterError("General Motors owner inventory changed",
                                   "access")
            total = count
            for item in rows:
                identifier = item.get("id")
                if type(identifier) is not int or identifier in ids:
                    raise AdapterError(
                        "Ambiguous General Motors owner identity", "access")
                ids.add(identifier)
                if re.search(
                        r"(?:^|[^a-z])gm(?:[^a-z]|$)|general[-_ ]?motors",
                        str(item.get("name", "")) + str(item.get("path", "")),
                        re.I):
                    source_ids.add(identifier)
            if len(rows) < 100:
                break
        if len(ids) != total or source_ids != expected_ids:
            raise AdapterError(
                "Unreviewed General Motors publisher owner exists", "access")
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
            "General Motors native successor is not yet accepted for production",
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
        raise AdapterError("Accepted General Motors native successor changed",
                           "access")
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
        raise AdapterError(
            "General Motors native producer is not exclusively retired",
            "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete General Motors native successor job",
                           "access")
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
        raise AdapterError(
            "General Motors native successor job identity changed", "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError(
            "Incomplete General Motors native artifact inventory", "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1 or selected[0].get(
            "digest") != "sha256:" + handoff["archive_sha256"]:
        raise AdapterError(
            "Accepted General Motors native state artifact missing", "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError(
            "General Motors native successor state digest differs", "access")
    return state


def native_predecessor_state():
    verify_research_seed()
    return copy.deepcopy(BOOTSTRAP_STATE)


def native_handoff_state():
    """A failed native run supplies continuity, never production qualification."""
    return owned_native_state(NATIVE_HANDOFF, NATIVE_BRANCH, NATIVE_WORKFLOW,
                              "success")


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-general-motors.yml",
                        missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError(
                "General Motors workflow definition is unavailable", "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError(
            "General Motors workflow is not serialized for this mode", "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted General Motors identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted General Motors execution",
                               "access")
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
            raise AdapterError("Unstable General Motors workflow inventory",
                               "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate General Motors workflow run",
                                   "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError(
                        "Current General Motors source is not running",
                        "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError(
                        "Another General Motors attempt is active", "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact General Motors attempt",
                                       "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete General Motors workflow history",
                               "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current General Motors run is absent from history",
                           "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous General Motors job completion chronology",
                           "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/general-motors/adapter.py",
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
        raise AdapterError("Untrusted owned General Motors artifact", "access")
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
        raise AdapterError("Unsafe General Motors artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("General Motors artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe General Motors artifact archive",
                               "access")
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
        raise AdapterError("General Motors artifact ownership mismatch",
                           "access")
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
            raise AdapterError("Incomplete General Motors artifact inventory",
                               "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest General Motors state missing without a no-access proof",
                "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/general-motors?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published General Motors source has lost its owned history",
                "access")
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
            raise OSError("General Motors artifact readback mismatch")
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
        raise AdapterError("Nested or failed General Motors execution refused",
                           "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    _END = time.monotonic() + RUN_SECONDS
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("General Motors runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, RUN_SECONDS)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError(
                "General Motors retains unresolved source access", "access")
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
    allowed = parsed.path == '/robots.txt' if robots else (
        parsed.path == '/en/early-careers/' or JOB_PATH.fullmatch(parsed.path))
    if (parsed.scheme != 'https' or parsed.netloc != HOST or
            parsed.hostname in {'www.gm.com', 'gm.com'} or parsed.username or
            parsed.password or parsed.port or parsed.query or parsed.fragment or
            not allowed):
        raise AdapterError('Denied origin or outside reviewed GM careers scope',
                           'access')
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained General Motors access barrier", "access")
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
            raise AdapterError(
                "Retained General Motors delay exceeds collection budget",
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
        raise AdapterError("General Motors robots provenance missing", "access")
    for policy in policies:
        if policy["status"] != 200:
            continue
        parser = urllib.robotparser.RobotFileParser("https://" + HOST +
                                                    "/robots.txt")
        parser.parse(policy["rules"].splitlines())
        if not parser.can_fetch("YouthOppsBot", url):
            _JOURNAL.state["blocked"] = True
            _JOURNAL.save()
            raise AdapterError(
                "General Motors robots refuses this public target", "access")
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
        raise AdapterError("Retained General Motors access barrier", "access")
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
                        "General Motors coordination changed before access",
                        "access")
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
                        "Monotonic General Motors startup floor has not passed",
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
                            "General Motors response exceeds safe byte bound",
                            "fetch")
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
                                "General Motors response framing is incomplete or conflicting",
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
                            "General Motors returned ambiguous robots content",
                            "access")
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
                        "Retained General Motors publisher refusal or cooldown",
                        "access")
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError(
                        "General Motors returned HTTP " + str(status), "fetch")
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
                        "General Motors connection failed without a response",
                        "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError(
                    "Unassessed General Motors transport failure retained",
                    "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("General Motors retries exhausted", "fetch")
    raise AdapterError("General Motors redirect bound exceeded", "fetch")


NATIVE_ID = re.compile(r'jr-[0-9]+', re.IGNORECASE)

YOUTH_TEAM = 'Students & Recent Graduates'

FEATURED_URL = 'https://search-careers.gm.com/en/early-careers/'

FEATURED_ATTRIBUTION = 'General Motors official featured early-career vacancies'

VOID = {
    'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
    'param', 'source', 'track', 'wbr'
}


class InventoryError(ValueError):
    pass


@dataclass
class Card:
    identifier: str = ''
    href: str = ''
    team: list[str] = field(default_factory=list)
    title: list[str] = field(default_factory=list)
    team_markers: int = 0


class VisibleMarkup(HTMLParser):
    """Discard explicitly hidden subtrees before reading visible publisher facts."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.stack = []
        self.parts = []

    def hidden(self):
        return bool(self.stack and self.stack[-1][1])

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        style = re.sub(r"\s+", "", values.get("style") or "").lower()
        hidden = (self.hidden() or tag in {
            "template", "noscript"
        } or "hidden" in values or "inert" in values or (
            values.get("aria-hidden") or ""
        ).lower(
        ) == "true" or re.search(
            r"(?:^|;)(?:display:none|visibility:hidden|visibility:collapse)(?:!important)?(?:;|$)",
            style))
        if not hidden:
            self.parts.append(self.get_starttag_text())
        if tag not in VOID:
            self.stack.append((tag, bool(hidden)))

    def handle_startendtag(self, tag, attrs):
        depth = len(self.stack)
        self.handle_starttag(tag, attrs)
        del self.stack[depth:]

    def handle_endtag(self, tag):
        hidden = self.hidden()
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break
        if not hidden:
            self.parts.append("</" + tag + ">")

    def handle_data(self, value):
        if not self.hidden():
            self.parts.append(value)

    def handle_entityref(self, name):
        self.handle_data("&" + name + ";")

    def handle_charref(self, name):
        self.handle_data("&#" + name + ";")


def visible_markup(body):
    parser = VisibleMarkup()
    parser.feed(body.decode("utf-8"))
    parser.close()
    return "".join(parser.parts)


class InventoryParser(HTMLParser):
    """Bind a visible team and canonical link to the card's own native ID."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.cards = []
        self.current = None
        self.summary = []
        self.grid = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        role = None
        if tag == 'p' and 'job-count' in classes:
            role = 'summary'
        elif tag == 'div' and attrs.get('id') == 'js-job-search-results':
            if self.grid:
                raise InventoryError('Duplicate results container')
            self.grid = True
            role = 'results'
        elif self.has('results') and tag == 'div' and 'card-job' in classes:
            if self.current:
                raise InventoryError('Nested job card')
            self.current = Card()
            role = 'card'
        elif self.current:
            if 'js-job' in classes:
                identifier = attrs.get('data-id', '')
                if self.current.identifier or not NATIVE_ID.fullmatch(
                        identifier):
                    raise InventoryError('Invalid job card identity')
                self.current.identifier = identifier.upper()
            elif tag == 'li' and 'list-inline-item' in classes:
                role = 'metadata'
            elif tag == 'use' and (attrs.get('xlink:href') or attrs.get(
                    'href', '')).endswith('#briefcase'):
                self.current.team_markers += 1
                if self.current.team_markers != 1:
                    raise InventoryError(
                        'Conflicting team markers on a job card')
                for frame in reversed(self.tags):
                    if frame[1] == 'metadata':
                        frame[1] = 'team'
                        break
            elif tag == 'a' and 'stretched-link' in classes:
                if self.current.href:
                    raise InventoryError('Duplicate job card link')
                self.current.href = attrs.get('href', '')
                role = 'title'
        if tag not in VOID:
            self.tags.append([tag, role])

    def has(self, role):
        return any(frame[1] == role for frame in self.tags)

    def handle_endtag(self, tag):
        # The site uses HTML void elements and SVG. Unmatched closing tags
        # outside the search inventory do not define the result structure.
        for index in range(len(self.tags) - 1, -1, -1):
            if self.tags[index][0] == tag:
                removed = self.tags[index:]
                del self.tags[index:]
                if any(frame[1] == 'card' for frame in removed):
                    if self.current.team_markers != 1:
                        raise InventoryError('Missing job card team')
                    self.cards.append(self.current)
                    self.current = None
                return

    def handle_data(self, value):
        if self.has('summary'):
            self.summary.append(value)
        if self.current and self.has('team'):
            self.current.team.append(value)
        if self.current and self.has('title'):
            self.current.title.append(value)


def text(parts):
    return ' '.join(' '.join(parts).split())


class FeaturedParser(InventoryParser):
    """Read the publisher's whole visible latest early-career job section."""

    def __init__(self):
        super().__init__()
        self.headings = []
        self.all_jobs_links = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = (values.get('class') or '').split()
        if tag == 'section' and 'js-jobs-block' in classes:
            if self.grid or 'section-jobs' not in classes:
                raise InventoryError('Ambiguous featured-jobs section')
            self.grid = True
            self.tags.append([tag, 'results'])
            return
        if self.has('results'):
            if tag == 'h2' and 'intro-heading-heading' in classes:
                self.headings.append([])
                self.tags.append([tag, 'featured-heading'])
                return
            if tag == 'a':
                link = values.get('href', '')
                if link.startswith('/en/jobs/?'):
                    self.all_jobs_links.append(link)
                if 'next' in (values.get('rel') or '').split():
                    raise InventoryError('Unreviewed featured-jobs pagination')
            if tag == 'nav' and values.get('aria-label') == 'Pagination':
                raise InventoryError('Unreviewed featured-jobs pagination')
        super().handle_starttag(tag, attrs)

    def handle_data(self, value):
        if self.has('featured-heading'):
            self.headings[-1].append(value)
        super().handle_data(value)


def parse_featured_hub(body):
    """Return every featured card, without imposing a count or title filter."""
    parser = FeaturedParser()
    parser.feed(visible_markup(body))
    parser.close()
    if (not parser.grid or parser.current or parser.has("results") or
            not parser.cards or [text(parts) for parts in parser.headings]
            != ['Latest jobs for students and recent graduates'] or
            len(set(parser.all_jobs_links)) != 1):
        raise InventoryError(
            'Incomplete official featured early-career section')
    rows = {}
    for card in parser.cards:
        title, team = text(card.title), text(card.team)
        link = urlsplit(card.href)
        path = JOB_PATH.fullmatch(link.path)
        if (not path or link.query or link.fragment or
                link.scheme not in ('', 'https') or
                link.netloc not in ('', 'search-careers.gm.com') or
                card.identifier != path[1].upper() or card.identifier in rows or
                not title or not team):
            raise InventoryError('Invalid featured requisition identity')
        rows[card.identifier] = {
            'title': title,
            'team': team,
            'url': 'https://search-careers.gm.com' + link.path,
        }
    return rows


class DetailError(ValueError):
    pass


JOB_PATH = re.compile(r'/en/jobs/(jr-[0-9]+)/[^\W_]+(?:-[^\W_]+)*/',
                      re.IGNORECASE)

ENROLLMENT = re.compile(
    r'\b(currently (?:pursuing|enrolled)|must be (?:pursuing|enrolled))\b',
    re.I)

WORK_RIGHTS = re.compile(
    r'\b(?:visa sponsorship|immigration sponsorship|work authori[sz]ation|'
    r'authori[sz]ed to work|sponsor(?:ship)? (?:for a )?(?:work|employment) visa)\b',
    re.I)


def normalized(parts):
    return ' '.join(''.join(parts).split())


class DetailParser(HTMLParser):

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.canonical = []
        self.scripts = []
        self.detail_ids = []
        self.titles = []
        self.teams = []
        self.posting_dates = []
        self.meta = []
        self.statements = []
        self.apply = []

    def active(self, role):
        return any(role == frame[1] for frame in self.stack)

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        classes = (attrs.get('class') or '').split()
        role, parts = None, None
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').split():
            self.canonical.append(attrs.get('href'))
        if tag == 'div' and attrs.get('id') == 'js-job-detail':
            self.detail_ids.append((attrs.get('data-id') or '').upper())
            role = 'detail'
        elif tag == 'section' and 'hero-job' in classes:
            role = 'hero'
        elif self.active('hero') and tag == 'h1' and 'hero-heading' in classes:
            role, parts = 'title', []
            self.titles.append(parts)
        elif self.active(
                'hero') and tag == 'p' and 'hero-sub-heading' in classes:
            role, parts = 'team', []
            self.teams.append(parts)
        elif self.active('hero') and tag == 'ul' and 'job-meta' in classes:
            role = 'meta'
        elif self.active('meta') and tag == 'li':
            role, parts = 'meta_item', []
            self.meta.append(parts)
        elif self.active('meta_item') and tag == 'time':
            self.posting_dates.append(attrs.get('datetime'))
        elif self.active(
                'detail') and tag == 'article' and 'cms-content' in classes:
            role = 'article'
        elif self.active('article') and tag in ('p', 'li'):
            role, parts = 'statement', []
            self.statements.append(parts)
        elif self.active('detail') and tag == 'a' and attrs.get(
                'id') == 'js-apply-external':
            role, parts = 'apply', []
            self.apply.append((attrs.get('href'), parts))
        elif tag == 'script' and attrs.get('type') == 'application/ld+json':
            role, parts = 'schema', []
            self.scripts.append(parts)
        if tag == 'br':
            self.handle_data(' ')
        if tag not in VOID:
            self.stack.append((tag, role, parts))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                return

    def handle_data(self, value):
        for tag, role, parts in reversed(self.stack):
            if tag in ('style', 'script') and role != 'schema':
                return
            if parts is not None:
                parts.append(value)
                return


def job_schemas(value):
    if isinstance(value, list):
        for member in value:
            yield from job_schemas(member)
    elif isinstance(value, dict):
        types = value.get('@type', [])
        if types == 'JobPosting' or (isinstance(types, list) and
                                     'JobPosting' in types):
            yield value
        if '@graph' in value:
            yield from job_schemas(value['@graph'])


def gm_timestamp(value):
    if not isinstance(value, str):
        raise DetailError('Missing posting gm_timestamp')
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        date.fromisoformat(value)
    else:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise DetailError('Ambiguous local gm_timestamp')
    return value


def report_identity_mismatch(job, identifier, title, url):
    """Emit only fixed field labels after refusing a structured posting."""
    value = job.get('title')
    if not isinstance(value, str):
        title_status = 'invalid-type'
    elif value == title:
        title_status = 'match'
    elif normalized((value,)) == title:
        title_status = 'whitespace'
    else:
        title_status = 'different'
    flags = {
        'identifier_mismatch': job.get('identifier') != identifier,
        'title': title_status,
        'url_mismatch': job.get('url') != url,
        'mainEntityOfPage_mismatch': job.get('mainEntityOfPage') != url,
    }
    with contextlib.suppress(AttributeError, OSError, ValueError):
        sys.stderr.write('GM posting identity ' + json.dumps(flags) + '\n')


def detail_identity(body, url, identifier):
    """Return verified facts only. Missing eligibility and deadlines stay unknown."""
    ref = urlsplit(url)
    path = JOB_PATH.fullmatch(ref.path)
    if (not NATIVE_ID.fullmatch(identifier) or
            identifier != identifier.upper() or not path or
            path[1].upper() != identifier or ref.scheme != 'https' or
            ref.netloc != 'search-careers.gm.com' or ref.query or ref.fragment):
        raise DetailError('Unexpected source reference')
    page = DetailParser()
    page.feed(visible_markup(body))
    page.close()
    schemas = [
        job for chunk in page.scripts
        for job in job_schemas(json.loads(''.join(chunk)))
    ]
    if (page.canonical != [url] or page.detail_ids != [identifier] or
            len(schemas) != 1 or len(page.titles) != 1 or len(page.teams) > 1):
        raise DetailError('Missing unique visible title or team')
    title = normalized(page.titles[0])
    industry = schemas[0].get('industry')
    if (not isinstance(industry, list) or len(industry) != 1 or
            not isinstance(industry[0], str) or not industry[0].strip()):
        raise DetailError('Missing unique structured publisher team')
    team = normalized(page.teams[0]) if page.teams else industry[0].strip()
    if team != industry[0].strip():
        raise DetailError('Visible and structured publisher team disagree')
    if not title or not team:
        raise DetailError(
            'Visible identity or source team does not match inventory')
    job = schemas[0]
    if (job.get('identifier') != identifier or job.get('title') != title or
            job.get('url') != url or job.get('mainEntityOfPage') != url):
        report_identity_mismatch(job, identifier, title, url)
        raise DetailError('Structured posting identity mismatch')
    meta = [normalized(item) for item in page.meta]
    if meta.count('Job Requisition ' + identifier) != 1:
        raise DetailError('Visible requisition mismatch')
    posted = gm_timestamp(job.get('datePosted'))
    if page.posting_dates != [posted[:10]]:
        raise DetailError(
            'Visible posted date disagrees with structured posting')
    return page, job, title, team, posted


def youth_detail(page, job, title, url, identifier, posted):
    if len(page.apply) != 1 or normalized(page.apply[0][1]) != 'Apply Now':
        raise DetailError('Current application link is unverified')
    apply_url = page.apply[0][0] or ''
    validate_application_link(apply_url, identifier)
    facts = [normalized(item) for item in page.statements]
    deadline = gm_timestamp(
        job['validThrough']) if job.get('validThrough') else None
    return {
        'identifier':
            identifier,
        'title':
            title,
        'url':
            url,
        'apply_url':
            apply_url,
        'posted':
            posted,
        'deadline':
            deadline,
        'enrollment_evidence': [
            line for line in facts if ENROLLMENT.search(line)
        ],
        'work_authorization_evidence': [
            line for line in facts if WORK_RIGHTS.search(line)
        ]
    }


def us_locations(job):
    """Use explicit postal countries, never infer them from a city or title."""
    locations = job.get('jobLocation')
    if not isinstance(locations, list) or not locations:
        raise DetailError('Missing structured job locations')
    selected = []
    for location in locations:
        if not isinstance(location, dict) or location.get('@type') != 'Place':
            raise DetailError('Unreviewed job-location representation')
        addresses = location.get('address')
        if not isinstance(addresses, list) or not addresses:
            raise DetailError('Missing postal country evidence')
        for address in addresses:
            if (not isinstance(address, dict) or
                    address.get('@type') != 'PostalAddress' or
                    not isinstance(address.get('addressCountry'), str) or
                    not address['addressCountry'].strip()):
                raise DetailError('Unreviewed postal-country representation')
            if address['addressCountry'] not in ('United States of America',
                                                 'United States', 'US', 'USA'):
                continue
            components = []
            for field in ('addressLocality', 'addressRegion'):
                value = address.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise DetailError('Incomplete US posting location')
                components.append(value.strip())
            label = ', '.join(components)
            if label not in selected:
                selected.append(label)
    return selected


def aware_timestamp(value):
    """Keep dates without an evidenced timezone out of instant-based expiry."""
    gm_timestamp(value)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return None
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(
        timezone.utc).isoformat().replace('+00:00', 'Z')


def observe_featured_detail(body, card, identifier, checked):
    """Classify one actual featured detail and return only minimal US facts."""
    checked = aware_timestamp(checked)
    if checked is None:
        raise DetailError('An unambiguous observation clock is required')
    page, job, title, team, posted = detail_identity(body, card['url'],
                                                     identifier)
    if title != card['title'] or team != card['team']:
        raise DetailError('Featured card changed before detail verification')
    if team != YOUTH_TEAM:
        return {'included': False, 'reason': 'outside_publisher_youth_team'}
    locations = us_locations(job)
    if not locations:
        return {'included': False, 'reason': 'no_explicit_us_location'}
    organization = job.get('hiringOrganization')
    employer = organization.get('name') if isinstance(organization,
                                                      dict) else None
    if not isinstance(employer, str):
        raise DetailError('Missing structured US employer')
    employer = ' '.join(employer.split())
    if not employer or len(employer) > 300:
        raise DetailError('Invalid structured US employer')
    detail = youth_detail(page, job, title, card['url'], identifier, posted)
    deadline = aware_timestamp(
        detail['deadline']) if detail['deadline'] else None
    category = 'other'
    if re.search(r'\b(intern|internship|co-op|co op)\b', title, re.I):
        category = 'internships'
    elif re.search(r'\b(track|rotational|graduate programme?)\b', title, re.I):
        category = 'training'
    summary = (
        'A US opportunity featured by General Motors for students and recent '
        'graduates. Review the official vacancy for enrollment, work '
        'authorization and application requirements.')
    if detail['deadline'] and deadline is None:
        summary += (' The publisher gives a closing date of ' +
                    detail['deadline'] + ' without a verified timezone.')
    record = {
        'id':
            'general-motors-' + identifier.lower(),
        'source':
            'general-motors',
        'source_url':
            FEATURED_URL,
        'title':
            title,
        'url':
            card['url'],
        'category':
            category,
        'summary':
            summary,
        'status':
            'expired' if deadline and datetime.fromisoformat(
                deadline.replace('Z', '+00:00')) < datetime.fromisoformat(
                    checked.replace('Z', '+00:00')) else 'open',
        'deadline':
            deadline,
        'published_at':
            aware_timestamp(posted),
        'host_countries': ['US'],
        'eligible_countries': [],
        'location':
            '; '.join(locations),
        'employer':
            employer,
        'publisher_country':
            'US',
        'attribution':
            FEATURED_ATTRIBUTION,
        'source_documents': [FEATURED_URL, card['url']],
        'created_at':
            checked,
        'updated_at':
            checked,
        'first_seen_at':
            checked,
        'last_seen_at':
            checked,
        'last_checked_at':
            checked,
    }
    return {'included': True, 'record': record}


def validate_application_link(apply_url, identifier):
    apply_ref = urlsplit(apply_url)
    if (apply_ref.scheme != 'https' or
            apply_ref.netloc != 'generalmotors.wd5.myworkdayjobs.com' or
            not re.fullmatch(
                r'/Careers_GM/job/[^/?#]+/[^/?#]+_' + identifier + '/apply',
                apply_ref.path) or apply_ref.query or apply_ref.fragment):
        raise DetailError(
            'Application link does not identify this official requisition')


def canonical_job(url):
    publisher_url(url)
    match = JOB_PATH.fullmatch(urllib.parse.urlsplit(url).path)
    if match is None:
        raise AdapterError('Unverified GM native vacancy URL', 'validate')
    return match[1].lower(), url


def collect_catalog():
    parsed = parse_featured_hub(
        fetch_source(SOURCE_URL, inventory=True).encode('utf-8'))
    cards = {
        key.lower(): dict(row, id=key.lower()) for key, row in parsed.items()
    }
    return cards, tuple(sorted(
        row['url'] for row in cards.values())), (SOURCE_URL,)


def parse_detail(body, card):
    identifier = canonical_job(card['url'])[0].upper()
    observed = observe_featured_detail(body.encode('utf-8'), card, identifier,
                                       utc_now())
    return (observed['record'],
            None) if observed['included'] else (None, observed['reason'])


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError(
            "General Motors returned an empty or invalid catalogue", "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                not isinstance(record.get("employer"), str) or
                not record["employer"].strip() or
                len(record["employer"]) > 300 or not re.fullmatch(
                    r"general-motors-jr-[1-9][0-9]*", record.get("id", "")) or
                record["id"].lower() in seen or
                canonical_job(record.get(
                    "url", ""))[0] != record["id"][len(SOURCE_ID) + 1:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or record.get("category")
                not in {"internships", "training", "other"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError(
                "Invalid General Motors record identity or facts", "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid General Motors country facts",
                                   "validate")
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
                    raise AdapterError("Invalid General Motors posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError(
                    "Invalid General Motors date field: " + field,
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
    if not _PUBLISHING and 'DATA_SOURCE_TOKEN' in os.environ:
        raise AdapterError('Native GM test refuses publication credentials',
                           'access')
    if _END is None:
        with execution():
            return collect()
    _COLLECTION_END = min(_END - 240, time.monotonic() + COLLECTION_SECONDS)
    try:
        cards, inventory, partitions = collect_catalog()
        records, excluded = [], {}
        for identifier, card in sorted(cards.items()):
            record, reason = parse_detail(fetch_source(card['url']), card)
            if record is None:
                excluded[reason] = excluded.get(reason, 0) + 1
            else:
                records.append(record)
        if cards != collect_catalog()[0]:
            raise AdapterError(
                'Complete GM featured inventory changed during collection')
        print(json.dumps({
            'source': SOURCE_ID,
            'featured_details': len(cards),
            'included_us_vacancies': len(records),
            'excluded': excluded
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
            "General Motors US early-career vacancies",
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
        result = github("/contents/datas/general-motors/" + name + "?ref=" +
                        head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published General Motors pair",
                           "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/general-motors/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError(
                "Newer General Motors source pair exists; no overwrite",
                "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update general-motors collection outcome",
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
            raise AdapterError("General Motors atomic publication failed",
                               "publish")
    raise AdapterError("General Motors publication conflicts exceeded bound",
                       "publish")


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
        raise AdapterError("Prior General Motors metadata identity mismatch",
                           "publish")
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
