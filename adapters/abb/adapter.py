"""ABB US Discovery calls from the complete advertised US sitemap frontier.

Every Discovery candidate is assessed; future-interest pools and non-US calls
are excluded. Publish only supported facts and original employer links.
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
from urllib.parse import quote, unquote, urlsplit, urlunsplit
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

SOURCE_ID = "abb"
SOURCE_URL = "https://careers.abb/us/en/sitemap_index.xml"
WEBSITE_URL = "https://careers.abb/us/en/abb-discovery"
HOST = "careers.abb"
FAMILY = "youthopps-abb-careers-publisher-v1"
USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
ATTRIBUTION = "ABB official early-career listings"
REPOSITORY = "YouthOpps/data-pipeline"
WORKFLOW_PATH = ".github/workflows/fetch-abb.yml"
ARTIFACT_NAME = "abb-pacing-state"
DATA_REPOSITORY = "YouthOpps/data-source"
NATIVE_RUN_SECONDS = 6900
NATIVE_COLLECTION_SECONDS = 6300
PRODUCTION_RUN_SECONDS = 3000
PRODUCTION_COLLECTION_SECONDS = 2550
MAX_STATE_BYTES = 4 * 1024 * 1024
MAX_BODY_BYTES = 8 * 1024 * 1024
WORKFLOW_SHA256 = "bac208f2b3afd5a372dba7afe1c37090810d6a25102e5368ef0c39bea000a3e6"
NATIVE_REPOSITORY = "YouthOpps/ai-workspace"
NATIVE_BRANCH = "qa/abb-native-259-dec06"
NATIVE_WORKFLOW = ".github/workflows/qa-abb-native-259-dec06.yml"
NATIVE_HANDOFF = {
    'run_id':
        47588328904,
    'workflow_id':
        442517436,
    'head_sha':
        'b33da58435b3ee40160980df78884e2436536e38',
    'job_id':
        145888529704,
    'artifact_id':
        15962041364,
    'archive_sha256':
        '748adf2592e00866f953174c995813a8e84df5f40c9b532fea131efa27a2ce92',
    'state_sha256':
        'fd515338ab04ffd75e14261626c2cae215064a72ff64db80ed5654d776e192ff'
}
BOOTSTRAP_EVIDENCE = 'https://github.com/YouthOpps/data-pipeline/issues/259#issuecomment-7448297787'
RESEARCH_JOURNAL_SHA256 = '42affefb145d1faa3144150510594a69fdde23d7e48023b5dd5d388789df23bf'
RESEARCH_OWNERS = [{
    'run_id':
        44921670145,
    'workflow_id':
        426092786,
    'job_id':
        136898845657,
    'head_sha':
        'd6abf1d7d6e865baa25ce5cf6e879e4f11b2fc62',
    'ref':
        'refs/heads/qa/abb-inventory-discovery-259',
    'workflow':
        '.github/workflows/qa-abb-inventory-discovery-259.yml',
    'conclusion':
        'success',
    'archive_sha256':
        '3ff66f038a26e9cee68a3ef49ef6eeefe03f7eed5d947c61784abc5d08723378',
    'artifact_id':
        14713134593
}, {
    'run_id':
        47584935456,
    'workflow_id':
        442495490,
    'job_id':
        145877648832,
    'head_sha':
        '04f36c3073c328ba3f614e7788bd7e14d49b7ac9',
    'ref':
        'refs/heads/qa/abb-us-sitemap-259-dec05',
    'workflow':
        '.github/workflows/qa-abb-us-sitemap-259-dec05.yml',
    'conclusion':
        'success',
    'archive_sha256':
        'edbd62b2408bdd160023861941b69c76eaf70c6df1b456f10bad432c4af15e86',
    'artifact_id':
        15959769879
}, {
    'run_id':
        47586081421,
    'workflow_id':
        442502623,
    'job_id':
        145881297112,
    'head_sha':
        '047700caf90957495b2649a0e253dcb0ec578889',
    'ref':
        'refs/heads/qa/abb-us-sitemap-children-259',
    'workflow':
        '.github/workflows/qa-abb-us-sitemap-children-259.yml',
    'conclusion':
        'success',
    'archive_sha256':
        '3eac3cf8051ad93796bc7e7f28aeb88b1393b05ddd68a3e91b563681e73c5301',
    'artifact_id':
        15960557803
}, {
    'run_id':
        47586770780,
    'workflow_id':
        442506734,
    'job_id':
        145883519430,
    'head_sha':
        '9d98f53c514fc66c4ad3d3ecbbd00ccf05d5129b',
    'ref':
        'refs/heads/qa/abb-us-discovery-details-259',
    'workflow':
        '.github/workflows/qa-abb-us-discovery-details-259.yml',
    'conclusion':
        'success',
    'archive_sha256':
        '66077d6f99f5c6fdcc16143f88cc24312d68e3360bef95c45e1a4289f8388bb4',
    'artifact_id':
        15960434357
}]
BOOTSTRAP_STATE = {
    'schema': 1,
    'family': 'youthopps-abb-careers-publisher-v1',
    'starts': [
        1795276551.3407028, 1795276553.212673, 1795276569.628599,
        1795276571.388921, 1796514964.7410958, 1796514964.7432723,
        1796514977.6100433, 1796514977.6127412, 1796515734.3128033,
        1796515734.315205, 1796515747.5249028, 1796515747.5270996,
        1796515778.7809913, 1796515778.7833104, 1796515809.9253924,
        1796515809.9276502, 1796515841.1192343, 1796515841.1213467,
        1796515872.1925879, 1796515872.1948106, 1796516198.1837053,
        1796516198.1865716, 1796516211.2957819, 1796516211.2986672,
        1796516242.3568916, 1796516242.3598638, 1796516273.756535,
        1796516273.7593803, 1796516304.9602256, 1796516304.9630406,
        1796516336.168022, 1796516336.1707573
    ],
    'completed': 1796516337.2290807,
    'inventory_completed': 1796516337.2290807,
    'interval': 12.2,
    'page_interval': 30,
    'not_before': 1796516349.4290807,
    'strikes': 0,
    'blocked': False,
    'pending': None,
    'unknown_history': True,
    'policies': {
        'careers.abb': [{
            'status':
                200,
            'sha256':
                '91a3ffc75ce1b3d34272dd001d1692a926ebf44909c24984d993bdea00223725',
            'rules':
                'User-agent: *\n'
                'Disallow: */phenomtrack.min.js\n'
                'Disallow: */socialAut\n'
                'Disallow: */iauth  \n'
                'Disallow: */chatbot\n'
                'Disallow: */jobcart\n'
                'Disallow: */apply\n'
                'Disallow: */applythankyou\n'
                'Disallow: */px-widgets\n'
                'Disallow: */lifeatphenom\n'
                'Disallow: */workingatphenom\n'
                'Disallow: */chatbot\n'
                'Disallow: */pxhomelead\n'
                'Disallow: */pxhomeapplicant\n'
                'Disallow: */pxhomequalifiedlead\n'
                'Disallow: */pxhomevisitor\n'
                'Disallow: */pxhomestranger\n'
                'Disallow: */glassdoor\n'
                '\n'
                'Sitemap: https://careers.abb/global/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/mea/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/finland/fi/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/china/zh/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/dach/de/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/canada/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/estonia/et/sitemap.xml\n'
                'Sitemap: https://careers.abb/sweden/se/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/es/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/it/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/poland/pl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/seanz/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/japan/ja/sitemap.xml\n'
                'Sitemap: https://careers.abb/benelux/nl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/us/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/czech/cs/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/pt/sitemap_index.xml'
        }, {
            'status':
                200,
            'sha256':
                '9d54d555ab182c60ff04f6a41357c58eff98237eea80f3b5e74796c0a08b1a7c',
            'rules':
                'User-agent: *\n'
                'Disallow: */phenomtrack.min.js\n'
                'Disallow: */socialAut\n'
                'Disallow: */iauth  \n'
                'Disallow: */chatbot\n'
                'Disallow: */jobcart\n'
                'Disallow: */apply\n'
                'Disallow: */applythankyou\n'
                'Disallow: */px-widgets\n'
                'Disallow: */lifeatphenom\n'
                'Disallow: */workingatphenom\n'
                'Disallow: */chatbot\n'
                'Disallow: */pxhomelead\n'
                'Disallow: */pxhomeapplicant\n'
                'Disallow: */pxhomequalifiedlead\n'
                'Disallow: */pxhomevisitor\n'
                'Disallow: */pxhomestranger\n'
                'Disallow: */glassdoor\n'
                '\n'
                'Sitemap: https://careers.abb/global/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/mea/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/finland/fi/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/china/zh/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/dach/de/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/es/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/canada/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/sweden/se/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/estonia/et/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/it/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/poland/pl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/czech/cs/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/benelux/nl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/us/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/seanz/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/japan/ja/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/pt/sitemap_index.xml'
        }, {
            'status':
                200,
            'sha256':
                '18e347b23355c340ab20924b2f75e06f92d005bea7a1dffb0085854fe18f7fc7',
            'rules':
                'User-agent: *\n'
                'Disallow: */phenomtrack.min.js\n'
                'Disallow: */socialAut\n'
                'Disallow: */iauth  \n'
                'Disallow: */chatbot\n'
                'Disallow: */jobcart\n'
                'Disallow: */apply\n'
                'Disallow: */applythankyou\n'
                'Disallow: */px-widgets\n'
                'Disallow: */lifeatphenom\n'
                'Disallow: */workingatphenom\n'
                'Disallow: */chatbot\n'
                'Disallow: */pxhomelead\n'
                'Disallow: */pxhomeapplicant\n'
                'Disallow: */pxhomequalifiedlead\n'
                'Disallow: */pxhomevisitor\n'
                'Disallow: */pxhomestranger\n'
                'Disallow: */glassdoor\n'
                '\n'
                'Sitemap: https://careers.abb/global/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/mea/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/finland/fi/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/china/zh/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/dach/de/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/canada/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/es/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/sweden/se/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/estonia/et/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/it/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/poland/pl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/czech/cs/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/us/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/benelux/nl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/seanz/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/japan/ja/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/pt/sitemap_index.xml'
        }, {
            'status':
                200,
            'sha256':
                'f491c55cb639ec5f9f9496e610b8f57a4f4f03aa4a8b1f96d5836cb1d2a247ac',
            'rules':
                'User-agent: *\n'
                'Disallow: */phenomtrack.min.js\n'
                'Disallow: */socialAut\n'
                'Disallow: */iauth  \n'
                'Disallow: */chatbot\n'
                'Disallow: */jobcart\n'
                'Disallow: */apply\n'
                'Disallow: */applythankyou\n'
                'Disallow: */px-widgets\n'
                'Disallow: */lifeatphenom\n'
                'Disallow: */workingatphenom\n'
                'Disallow: */chatbot\n'
                'Disallow: */pxhomelead\n'
                'Disallow: */pxhomeapplicant\n'
                'Disallow: */pxhomequalifiedlead\n'
                'Disallow: */pxhomevisitor\n'
                'Disallow: */pxhomestranger\n'
                'Disallow: */glassdoor\n'
                '\n'
                'Sitemap: https://careers.abb/mea/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/finland/fi/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/china/zh/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/dach/de/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/estonia/et/sitemap.xml\n'
                'Sitemap: https://careers.abb/global/es/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/canada/fr/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/sweden/se/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/poland/pl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/it/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/czech/cs/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/seanz/en/sitemap.xml\n'
                'Sitemap: https://careers.abb/japan/ja/sitemap.xml\n'
                'Sitemap: https://careers.abb/benelux/nl/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/us/en/sitemap_index.xml\n'
                'Sitemap: https://careers.abb/global/pt/sitemap_index.xml'
        }]
    },
    'generation': 0,
    'legacy_research': {
        'blocked':
            False,
        'completed':
            1796516337.2290807,
        'completed_logical_id':
            '63e227ae833a40f0bf0a43ba4d5c0934',
        'completed_physical_id':
            '4327153fa48540ddb8e6ad8deb88cfbf',
        'family':
            'youthopps-abb-careers-publisher-v1',
        'in_flight':
            False,
        'interval':
            12.2,
        'inventory_completed':
            1796516337.2290807,
        'legacy_policy_history_unknown':
            True,
        'legacy_rate_history_unknown':
            True,
        'logical_id':
            '63e227ae833a40f0bf0a43ba4d5c0934',
        'not_before':
            1796516349.4290807,
        'observed_at':
            1796516337.2290807,
        'outcome':
            'response_assessed',
        'page_interval':
            30,
        'physical_id':
            '4327153fa48540ddb8e6ad8deb88cfbf',
        'physical_pending':
            False,
        'physical_started':
            1796516336.168022,
        'policy': {
            'body_sha256':
                'f491c55cb639ec5f9f9496e610b8f57a4f4f03aa4a8b1f96d5836cb1d2a247ac',
            'legacy_allowed':
                True,
            'new_allowed':
                True,
            'status':
                200,
            'unavailable':
                False,
            'url':
                'https://careers.abb/robots.txt'
        },
        'rate_limit_strikes':
            0,
        'rate_limit_until':
            0,
        'rates': [],
        'schema':
            1,
        'starts': [
            1795276551.3407028, 1795276553.212673, 1795276569.628599,
            1795276571.388921, 1796514964.7410958, 1796514964.7432723,
            1796514977.6100433, 1796514977.6127412, 1796515734.3128033,
            1796515734.315205, 1796515747.5249028, 1796515747.5270996,
            1796515778.7809913, 1796515778.7833104, 1796515809.9253924,
            1796515809.9276502, 1796515841.1192343, 1796515841.1213467,
            1796515872.1925879, 1796515872.1948106, 1796516198.1837053,
            1796516211.2957819, 1796516242.3568916, 1796516273.756535,
            1796516304.9602256, 1796516336.168022
        ],
        'target':
            'https://careers.abb/us/en/job/JR00052655/Discovery-Program-R-D'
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
        raise AdapterError("Untrusted ABB state identity", "access")
    if value["legacy_research"] != BOOTSTRAP_STATE["legacy_research"]:
        raise AdapterError("Original ABB research provenance changed", "access")
    for key in ("completed", "inventory_completed", "interval", "page_interval",
                "not_before"):
        if not numeric(value[key]):
            raise AdapterError("Unsupported ABB state clock", "access")
    if (value["interval"] < 12.2 or value["page_interval"] < 30 or
            not isinstance(value["starts"], list) or
            any(not numeric(v) for v in value["starts"]) or
            value["starts"] != sorted(set(value["starts"]))):
        raise AdapterError("Invalid retained ABB pacing", "access")
    pending = value["pending"]
    if pending is not None and (
            not isinstance(pending, dict) or
            set(pending) != {"id", "url", "inventory", "started"} or
            not re.fullmatch(r"[0-9a-f]{32}", pending.get("id", "")) or
            type(pending.get("inventory")) is not bool or
            not numeric(pending.get("started")) or
            not isinstance(pending.get("url"), str)):
        raise AdapterError("Invalid pending ABB owner", "access")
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
        raise AdapterError("Conflicting pending ABB owners", "access")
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
            raise AdapterError("Unsafe ABB state directory", "access")
        self.parent_id = (info.st_dev, info.st_ino)
        try:
            os.stat("failed", dir_fd=self.parent, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise AdapterError("ABB journal has a retained failure marker",
                               "access")
        created = False
        try:
            self.fd = os.open("state.json",
                              os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                              dir_fd=self.parent)
        except FileNotFoundError:
            if not new_directory:
                raise AdapterError("Mature ABB journal is missing", "access")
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
                raise AdapterError("Mature ABB journal is unavailable",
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
            raise AdapterError("ABB state exceeds safe byte bound", "access")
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
            raise AdapterError("ABB journal identity changed", "access")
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
                raise AdapterError("ABB journal ownership lock was lost",
                                   "access")
        finally:
            os.close(probe)
        if check_bytes and self.ack is not None and self.read() != self.ack:
            raise AdapterError("ABB journal generation changed", "access")

    def save(self):
        try:
            if self.fatal:
                raise AdapterError("ABB journal failure is sticky", "access")
            validate_state(self.state)
            self.verify()
            self.state["generation"] += 1
            raw = json.dumps(self.state, sort_keys=True,
                             separators=(",", ":")).encode()
            if len(raw) > MAX_STATE_BYTES:
                raise AdapterError("ABB state capacity exceeded", "access")
            os.ftruncate(self.fd, 0)
            self.ack = b""
            self.verify()
            while len(self.ack) < len(raw):
                offset = len(self.ack)
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise OSError("Short ABB state write")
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
                    os.write(marker, b"Unacknowledged ABB journal mutation\n")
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
    path = os.environ.get("ABB_PACING_ARTIFACT_PATH", "")
    parent_info, info = os.fstat(parent), os.fstat(descriptor)
    if (not stat.S_ISDIR(parent_info.st_mode) or
            parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o022 or
            not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or
            info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise AdapterError("Unsafe pinned ABB artifact", "access")
    if linked:
        root = os.stat(os.path.dirname(path), follow_symlinks=False)
        entry = os.stat(os.path.basename(path),
                        dir_fd=parent,
                        follow_symlinks=False)
        if ((root.st_dev, root.st_ino)
                != (parent_info.st_dev, parent_info.st_ino) or
            (entry.st_dev, entry.st_ino) != (info.st_dev, info.st_ino)):
            raise AdapterError("ABB artifact identity changed", "access")


def export_target(create=False):
    global _EXPORT_PIN
    path = os.environ.get("ABB_PACING_ARTIFACT_PATH")
    if not path:
        return None
    if _EXPORT_PIN is not None:
        artifact_identity(*_EXPORT_PIN)
        return tuple(os.dup(fd) for fd in _EXPORT_PIN)
    root = os.environ.get("RUNNER_TEMP", "")
    if not os.path.isabs(root) or os.path.dirname(
            os.path.abspath(path)) != os.path.realpath(root):
        raise AdapterError("Unsafe ABB artifact directory", "access")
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
        raise AdapterError("Untrusted ABB workflow identity", "access")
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
        raise AdapterError("Incomplete ABB job inventory", "access")
    job = jobs[0]
    if (type(job.get("id")) is not int or
            job["id"] <= 0 or (job.get("run_id"), job.get("run_attempt"),
                               job.get("head_sha")) != identity or
            job.get("head_branch") != "main" or job.get("name") != "collect" or
            job.get("status") != ("in_progress" if current else "completed")):
        raise AdapterError("Untrusted ABB source job", "access")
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
            raise AdapterError("ABB research owner is not retired", "access")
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
            raise AdapterError("ABB predecessor run changed", "access")
        runs = github(
            f"/actions/workflows/{owner['workflow_id']}/runs?per_page=2",
            NATIVE_REPOSITORY)
        if runs.get("total_count") != 1 or [
                r.get("id") for r in runs.get("workflow_runs", [])
        ] != [owner["run_id"]]:
            raise AdapterError("Unreviewed ABB predecessor attempt", "access")
        jobs = github(
            f"/actions/runs/{owner['run_id']}/attempts/1/jobs?per_page=2",
            NATIVE_REPOSITORY)
        if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
            raise AdapterError("Unresolved ABB predecessor jobs", "access")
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
            raise AdapterError("ABB predecessor job identity changed", "access")


def verify_research_seed():
    """Decode the exact real latest owned ZIP before accepting the projection."""
    owner = RESEARCH_OWNERS[-1]
    result = github(f"/actions/runs/{owner['run_id']}/artifacts?per_page=2",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if result.get("total_count") != 1 or not isinstance(
            artifacts, list) or len(artifacts) != 1:
        raise AdapterError("Latest ABB research state is unavailable", "access")
    artifact = artifacts[0]
    if (artifact.get("id") != owner["artifact_id"] or
            artifact.get("expired") is not False or
            artifact.get("digest") != "sha256:" + owner["archive_sha256"] or
            artifact.get("workflow_run", {}).get("id") != owner["run_id"] or
            artifact.get("workflow_run",
                         {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Latest ABB research artifact ownership differs",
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
        raise AdapterError("Unsafe ABB research artifact redirect", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != owner["archive_sha256"]:
        raise AdapterError("ABB research archive digest differs", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if (len({item.filename for item in entries}) != len(entries) or
                any(item.file_size > MAX_STATE_BYTES or item.flag_bits &
                    1 or stat.S_ISLNK(item.external_attr >> 16)
                    for item in entries)):
            raise AdapterError("Unsafe ABB research archive", "access")
        state_raw = archive.read("acknowledged-state.json")
        outcome = json.loads(archive.read("result.json"))
    if (hashlib.sha256(state_raw).hexdigest() != RESEARCH_JOURNAL_SHA256 or
            json.loads(state_raw) != BOOTSTRAP_STATE["legacy_research"] or
            outcome.get("state_sha256") != RESEARCH_JOURNAL_SHA256 or
            outcome.get("pending") is not False or
            outcome.get("blocked") is not False or
            outcome.get("scope", {}).get("run_id") != owner["run_id"] or
            outcome.get("scope", {}).get("head_sha") != owner["head_sha"]):
        raise AdapterError("Original ABB acknowledged state differs", "access")


class InventoryChanged(AdapterError):
    """Retry only concurrent changes to the complete workflow listing."""


def verify_native_workflow_inventory(workflow_id):
    retired = {owner["workflow_id"] for owner in RESEARCH_OWNERS}
    for repository, expected in ((NATIVE_REPOSITORY, retired | {workflow_id}),
                                 (REPOSITORY, set())):
        seen, source_ids, total = set(), set(), None
        for page in range(1, 21):
            listing = github(f"/actions/workflows?per_page=100&page={page}",
                             repository)
            count, rows = listing.get("total_count"), listing.get("workflows")
            if type(count) is not int or count < 0 or not isinstance(
                    rows, list) or len(rows) > 100:
                raise AdapterError("Invalid ABB workflow inventory", "access")
            for row in rows:
                identifier = row.get("id")
                if type(identifier) is not int or identifier in seen:
                    raise AdapterError("Ambiguous workflow ID", "access")
                seen.add(identifier)
                if re.search(
                        r"\babb(?:[-_]|259\b|\b)",
                        str(row.get("name", "")) + " " +
                        str(row.get("path", "")), re.I):
                    if identifier not in expected:
                        raise AdapterError("Unreviewed ABB source owner",
                                           "access")
                    source_ids.add(identifier)
            if total is not None and count != total:
                raise InventoryChanged("Workflow count changed during scan",
                                       "access")
            total = count
            if len(rows) < 100:
                break
        else:
            raise AdapterError("Incomplete ABB owner pagination", "access")
        if len(seen) != total or source_ids != expected:
            raise AdapterError("Missing or incomplete ABB source ownership",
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
        raise AdapterError("ABB native execution is not authorized", "access")
    run_text, head = os.environ.get("GITHUB_RUN_ID",
                                    ""), os.environ.get("GITHUB_SHA", "")
    if not re.fullmatch(r"[1-9][0-9]*", run_text) or not re.fullmatch(
            r"[0-9a-f]{40}", head):
        raise AdapterError("ABB native identity is missing", "access")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head or
            os.environ.get("GITHUB_WORKFLOW_REF") != NATIVE_REPOSITORY + "/" +
            NATIVE_WORKFLOW + "@refs/heads/" + NATIVE_BRANCH or
            os.environ.get("GITHUB_ACTOR_ID") != "12278069"):
        raise AdapterError("ABB native workflow environment differs", "access")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    if (event.get("created") is not True or event.get("deleted") is not False or
            event.get("before") != "0" * 40 or event.get("after") != head or
            event.get("ref") != "refs/heads/" + NATIVE_BRANCH or
            event.get("repository", {}).get("full_name") != NATIVE_REPOSITORY or
            event.get("sender", {}).get("id") != 12278069 or
            event.get("sender", {}).get("type") != "User"):
        raise AdapterError("ABB native requires an exact first branch creation",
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
        raise AdapterError("Untrusted ABB native run", "access")
    workflow_id = run.get("workflow_id")
    if type(workflow_id) is not int:
        raise AdapterError("Missing ABB native workflow", "access")
    definition = github(f"/actions/workflows/{workflow_id}", NATIVE_REPOSITORY)
    if definition.get("path") != NATIVE_WORKFLOW or definition.get(
            "state") != "active":
        raise AdapterError("ABB native workflow is not active", "access")
    jobs = github(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=2",
                  NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Unresolved ABB native jobs", "access")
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
        raise AdapterError("ABB native job identity mismatch", "access")
    runs = github(f"/actions/workflows/{workflow_id}/runs?per_page=2",
                  NATIVE_REPOSITORY)
    if runs.get("total_count") != 1 or [
            r.get("id") for r in runs.get("workflow_runs", [])
    ] != [run_id]:
        raise AdapterError("ABB native run is not the sole attempt", "access")
    wanted = {
        f"Approved ABB native run head {head}",
        "Approved ABB native adapter SHA256 " +
        hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "Approved ABB research owner state " + RESEARCH_JOURNAL_SHA256
    }
    grants = []
    for page in range(1, 21):
        comments = github(f"/issues/259/comments?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise AdapterError("Unresolved ABB native grants", "access")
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
        raise AdapterError("Incomplete ABB grant inventory", "access")
    if len(grants) != 1:
        raise AdapterError("Exact independent ABB native approval missing",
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


def native_handoff_state():
    """Restore only the independently accepted genuine native successor."""
    handoff = NATIVE_HANDOFF
    if not isinstance(handoff, dict) or set(handoff) != {
            "run_id", "workflow_id", "head_sha", "job_id", "artifact_id",
            "archive_sha256", "state_sha256"
    }:
        raise AdapterError(
            "ABB native successor is not yet accepted for production", "access")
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
        raise AdapterError("Accepted ABB native successor changed", "access")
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
        raise AdapterError("ABB native producer is not exclusively retired",
                           "access")
    jobs = github(
        f"/actions/runs/{handoff['run_id']}/attempts/1/jobs?per_page=2",
        NATIVE_REPOSITORY)
    if jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1:
        raise AdapterError("Incomplete ABB native successor job", "access")
    if any(
            jobs["jobs"][0].get(key) != value for key, value in {
                "id": handoff["job_id"],
                "run_id": handoff["run_id"],
                "head_sha": handoff["head_sha"],
                "head_branch": NATIVE_BRANCH,
                "run_attempt": 1,
                "name": "collect",
                "status": "completed",
                "conclusion": "success"
            }.items()):
        raise AdapterError("ABB native successor job identity changed",
                           "access")
    result = github(f"/actions/runs/{handoff['run_id']}/artifacts?per_page=100",
                    NATIVE_REPOSITORY)
    artifacts = result.get("artifacts")
    if not isinstance(artifacts,
                      list) or result.get("total_count") != len(artifacts):
        raise AdapterError("Incomplete ABB native artifact inventory", "access")
    selected = [
        item for item in artifacts
        if item.get("id") == handoff["artifact_id"] and
        item.get("name") == ARTIFACT_NAME + "-1"
    ]
    if len(selected) != 1:
        raise AdapterError("Accepted ABB native state artifact missing",
                           "access")
    if selected[0].get("digest") != "sha256:" + handoff["archive_sha256"]:
        raise AdapterError("Accepted ABB native archive digest changed",
                           "access")
    state = download_state(
        {"identity": (handoff["run_id"], 1, handoff["head_sha"])}, selected[0],
        handoff["workflow_id"], NATIVE_REPOSITORY)
    digest = hashlib.sha256(
        json.dumps(state, sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()
    if digest != handoff["state_sha256"]:
        raise AdapterError("ABB native successor state digest differs",
                           "access")
    return state


def history():
    if not _PUBLISHING:
        return native_history()
    definition = github("/actions/workflows/fetch-abb.yml", missing=True)
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    if definition is None:
        if hosted or github("/contents/" + WORKFLOW_PATH + "?ref=main",
                            missing=True) is not None:
            raise AdapterError("ABB workflow definition is unavailable",
                               "access")
        return None, [], None
    if (type(definition.get("id")) is not int or definition["id"] <= 0 or
            definition.get("path") != WORKFLOW_PATH or definition.get("state")
            != ("active" if hosted else "disabled_manually")):
        raise AdapterError("ABB workflow is not serialized for this mode",
                           "access")
    current = None
    if hosted:
        try:
            current = (int(os.environ["GITHUB_RUN_ID"]),
                       int(os.environ["GITHUB_RUN_ATTEMPT"]),
                       os.environ["GITHUB_SHA"])
        except (KeyError, ValueError):
            raise AdapterError("Missing hosted ABB identity",
                               "access") from None
        if (os.environ.get("GITHUB_JOB") != "collect" or
                os.environ.get("GITHUB_REPOSITORY") != REPOSITORY or
                os.environ.get("GITHUB_REF") != "refs/heads/main" or
                os.environ.get("GITHUB_WORKFLOW_REF")
                != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
            raise AdapterError("Unexpected hosted ABB execution", "access")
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
            raise AdapterError("Unstable ABB workflow inventory", "access")
        total = count
        for run in runs:
            identity = run_identity(run, definition)
            if identity[0] in seen:
                raise AdapterError("Duplicate ABB workflow run", "access")
            seen.add(identity[0])
            if identity == current:
                if run.get("status") != "in_progress":
                    raise AdapterError("Current ABB source is not running",
                                       "access")
                job_identity(run, definition, True)
                found = True
                last = identity[1] - 1
            else:
                if run.get("status") != "completed":
                    raise AdapterError("Another ABB attempt is active",
                                       "access")
                last = identity[1]
            for attempt in range(1, last + 1):
                exact = github(
                    f"/actions/runs/{identity[0]}/attempts/{attempt}")
                if run_identity(exact, definition) != (
                        identity[0], attempt,
                        identity[2]) or exact.get("status") != "completed":
                    raise AdapterError("Untrusted exact ABB attempt", "access")
                rows.append(job_identity(exact, definition))
        if len(seen) == total:
            break
        if len(seen) > total or len(runs) != 100:
            raise AdapterError("Incomplete ABB workflow history", "access")
        page += 1
        check_time()
    if hosted and not found:
        raise AdapterError("Current ABB run is absent from history", "access")
    rows.sort(key=lambda row: row["end"], reverse=True)
    if any(a["end"] == b["end"] for a, b in zip(rows, rows[1:])):
        raise AdapterError("Ambiguous ABB job completion chronology", "access")
    return definition["id"], rows, current


def no_publisher_attempt(row):
    """Prove a same-code failure could not pass the monotonic startup floor."""
    if row["conclusion"] != "failure" or not 0 <= row["end"] - row["start"] < 58:
        return False
    head = row["identity"][2]
    for path, expected in (
        ("adapters/abb/adapter.py",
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
        raise AdapterError("Untrusted owned ABB artifact", "access")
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
        raise AdapterError("Unsafe ABB artifact redirect", "access")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise AdapterError("Literal artifact host refused", "access")
    status, _, raw = infrastructure(location, limit=MAX_STATE_BYTES)
    if status != 200 or hashlib.sha256(
            raw).hexdigest() != artifact["digest"][7:]:
        raise AdapterError("ABB artifact digest mismatch", "access")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries
              ) != 1 or entries[0].filename != "pacing-state.json" or entries[
                  0].file_size > MAX_STATE_BYTES or entries[
                      0].flag_bits & 1 or stat.S_ISLNK(
                          entries[0].external_attr >> 16):
            raise AdapterError("Unsafe ABB artifact archive", "access")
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
        raise AdapterError("ABB artifact ownership mismatch", "access")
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
            raise AdapterError("Incomplete ABB artifact inventory", "access")
        matches = [
            a for a in artifacts
            if a.get("name") == ARTIFACT_NAME + "-" + str(attempt)
        ]
        if len(matches) == 1:
            incoming = download_state(row, matches[0], workflow_id)
            break
        if artifacts or not no_publisher_attempt(row):
            raise AdapterError(
                "Newest ABB state missing without a no-access proof", "access")
        boundary = max(boundary, row["end"])
    else:
        if github("/contents/datas/abb?ref=main",
                  repository=DATA_REPOSITORY,
                  missing=True) is not None:
            raise AdapterError(
                "Published ABB source has lost its owned history", "access")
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
            raise OSError("ABB artifact readback mismatch")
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
        raise AdapterError("Nested or failed ABB execution refused", "access")
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    runtime = PRODUCTION_RUN_SECONDS if _PUBLISHING else NATIVE_RUN_SECONDS
    _END = time.monotonic() + runtime
    _FIRST_WIRE = False
    _ROBOTS.clear()
    previous = signal.getsignal(signal.SIGALRM)

    def alarm(_signum, _frame):
        raise DeadlineExceeded("ABB runtime expired")

    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, runtime)
    try:
        invalidate_export()
        incoming = restored_state()
        _JOURNAL = Journal(incoming)
        if _JOURNAL.state["pending"] is not None or _JOURNAL.state["blocked"]:
            raise AdapterError("ABB retains unresolved source access", "access")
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
        url == SOURCE_URL or PARTITION_PATH.fullmatch(parsed.path) or
        JOB_PATH.fullmatch(parsed.path))
    if (parsed.scheme != "https" or parsed.netloc != HOST or parsed.query or
            parsed.fragment or not allowed):
        raise AdapterError("Outside reviewed ABB public routes", "access")
    return url


def pace(inventory):
    state = _JOURNAL.state
    if state["blocked"] or state[
            "pending"] is not None or _FAILED or _JOURNAL.fatal:
        raise AdapterError("Retained ABB access barrier", "access")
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
            raise AdapterError("Retained ABB delay exceeds collection budget",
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
    if any(
            re.search(r'<(?:/?[a-zA-Z][\w:-]*(?=[\s/>])|[!?])', line)
            for line in significant):
        raise AdapterError(
            'Unrecognized robots HTML/XML response; no content follow')
    if any(significant) and not any(
            re.fullmatch(
                r'(?i)(?:user-agent|allow|disallow|sitemap|crawl-delay|request-rate)\s*:.*',
                line) for line in significant):
        raise AdapterError(
            'Unrecognized robots representation; no content follow')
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
        exact = [(max(len(a)
                      for a in g[0]
                      if a != '*' and token.startswith(a)), g)
                 for g in groups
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
                        match = re.fullmatch(r'([0-9]+)\s*/\s*([0-9]+)', value)
                        if not match:
                            raise AdapterError('Unassessed REP request rate')
                        count, period = (int(x) for x in match.groups())
                        if count < 1 or not 0 < period <= 253402300799:
                            raise AdapterError(
                                'Unrepresentable REP request rate')
                        state['interval'] = max(state['interval'],
                                                period / count)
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
                if re.search(
                        pattern,
                        normalize_octets(
                            urllib.parse.urlsplit(target).path + '?' +
                            urllib.parse.urlsplit(target).query)):
                    matches.append((len(prefix.replace('*',
                                                       '')), name == 'allow'))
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
        '%' + format(byte, '02X')
        for byte in char.encode('utf-8'))
                   for char in value)


def robots_decision(url):
    policies = _JOURNAL.state["policies"].get(HOST, [])
    if not policies:
        raise AdapterError("ABB robots provenance missing", "access")
    for policy in policies:
        new, legacy, _ = assess_robots(policy["rules"].encode(),
                                       policy["status"], url)
        if not new or not legacy:
            raise AdapterError("ABB robots refuses the reviewed URL", "access")


def fetch_source(url, inventory=False, robots=False):
    global _FAILED, _FIRST_WIRE, _LAST_COMPLETION, _LAST_INVENTORY_COMPLETION
    publisher_url(url, robots)
    if (_FAILED or _JOURNAL.fatal or _JOURNAL.state["pending"] is not None or
            _JOURNAL.state["blocked"]):
        raise AdapterError("Retained ABB access barrier", "access")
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
                    raise AdapterError("ABB coordination changed before access",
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
            redirect_to = None
            try:
                _JOURNAL.verify()
                if time.monotonic() < _QUIET_UNTIL:
                    raise AdapterError(
                        "Monotonic ABB startup floor has not passed", "access")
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
                            "ABB response exceeds safe byte bound", "fetch")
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
                                "ABB response framing is incomplete or conflicting",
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
                            "ABB returned ambiguous robots content", "access")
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
                        raise AdapterError(
                            "Unreviewed ABB redirect destination", "access")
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
                        "Retained ABB publisher refusal or cooldown", "access")
                if redirect_to:
                    url = redirect_to
                    break
                if robots and 400 <= status < 500:
                    return ""
                if status != 200:
                    raise AdapterError("ABB returned HTTP " + str(status),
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
                        "ABB connection failed without a response",
                        "fetch") from None
                _FAILED = True
                invalidate_export()
                raise AdapterError("Unassessed ABB transport failure retained",
                                   "access") from None
            except BaseException:
                if state[
                        "pending"] is not None or _JOURNAL.fatal or received and not assessed:
                    _FAILED = True
                    invalidate_export()
                raise
        else:
            raise AdapterError("ABB retries exhausted", "fetch")
    raise AdapterError("ABB redirect bound exceeded", "fetch")


SITEMAP_NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JOB_PATH = re.compile(r"/us/en/job/((?:JR)?[0-9]+)/([^/?#]+)")
PARTITION_PATH = re.compile(r"/us/en/sitemap[1-9][0-9]*\.xml")


def youth_title(value):
    return bool(
        re.search(r"\bdiscovery\b",
                  unquote(value).replace("_", " "), re.I))


def transport_url(url):
    route = urlsplit(url)
    if (route.scheme != "https" or route.netloc != HOST or route.query or
            route.fragment or not JOB_PATH.fullmatch(route.path) or
            re.search(r"%(?![0-9A-Fa-f]{2})", route.path)):
        raise AdapterError("Unexpected ABB Discovery requisition destination")
    return urlunsplit((route.scheme, route.netloc,
                       quote(route.path, safe="/%:@!$&'()*+,;=-._~"), "", ""))


def sitemap_partitions(document):
    root = ET.fromstring(document)
    if root.tag != SITEMAP_NAMESPACE + "sitemapindex":
        raise AdapterError("Unexpected ABB US sitemap index")
    paths = []
    for node in root:
        locs = node.findall(SITEMAP_NAMESPACE + "loc")
        if node.tag != SITEMAP_NAMESPACE + "sitemap" or len(
                locs) != 1 or not locs[0].text:
            raise AdapterError("Malformed ABB sitemap partition")
        url = locs[0].text.strip()
        route = urlsplit(url)
        if (route.scheme != "https" or route.netloc != HOST or route.query or
                route.fragment or not PARTITION_PATH.fullmatch(route.path) or
                url in paths):
            raise AdapterError("Unreviewed or duplicate ABB sitemap partition")
        paths.append(url)
    if not 1 <= len(paths) <= 20:
        raise AdapterError("ABB sitemap coverage exceeds reviewed bound")
    return paths


def sitemap_inventory(document):
    root = ET.fromstring(document)
    if root.tag != SITEMAP_NAMESPACE + "urlset":
        raise AdapterError("Unexpected ABB US sitemap format")
    candidates, urls, jobs = {}, set(), {}
    for entry in root:
        locs = entry.findall(SITEMAP_NAMESPACE + "loc")
        if entry.tag != SITEMAP_NAMESPACE + "url" or len(
                locs) != 1 or not locs[0].text:
            raise AdapterError("Malformed ABB sitemap entry")
        url = locs[0].text.strip()
        route = urlsplit(url)
        if (route.scheme != "https" or route.netloc != HOST or route.query or
                route.fragment or
            (route.path != "/us/en" and not route.path.startswith("/us/en/"))):
            raise AdapterError("Unreviewed ABB US sitemap destination")
        urls.add(url)
        if not route.path.startswith("/us/en/job/"):
            continue
        match = JOB_PATH.fullmatch(route.path)
        if not match:
            raise AdapterError("Unrecognized ABB requisition identity")
        address = transport_url(url)
        if match[1] in jobs and jobs[match[1]] != address:
            raise AdapterError("Conflicting ABB requisition URLs")
        jobs[match[1]] = address
        if youth_title(match[2]):
            candidates[match[1]] = {"id": match[1], "url": address}
    return candidates, urls, jobs


def canonical_job(url):
    address = transport_url(url)
    return JOB_PATH.fullmatch(urlsplit(address).path)[1], address


def collect_catalog():
    partitions = sitemap_partitions(fetch_source(SOURCE_URL, inventory=True))
    cards, inventory, jobs = {}, set(), {}
    for partition in partitions:
        selected, urls, current = sitemap_inventory(
            fetch_source(partition, inventory=True))
        for native_id, address in current.items():
            if native_id in jobs and jobs[native_id] != address:
                raise AdapterError(
                    "ABB partition requisition identity conflict")
            jobs[native_id] = address
        cards.update(selected)
        inventory.update(urls)
    if not jobs:
        raise AdapterError(
            "Complete ABB inventory has no identifiable requisitions")
    return cards, inventory, partitions


class PostingMarkup(HTMLParser):
    """Read the published canonical link, robots directives and JSON-LD without running scripts."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.parts = None
        self.postings = []
        self.canonicals = []
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "script" and values.get(
                "type", "").casefold() == "application/ld+json":
            self.parts = []
        elif tag == "link" and "canonical" in values.get("rel",
                                                         "").casefold().split():
            self.canonicals.append(values.get("href"))
        elif tag == "meta" and values.get("name", "").casefold() in {
                "robots", "youthoppsbot", "youthopps"
        }:
            directives = re.split("[,;\\s]+",
                                  values.get("content", "").casefold())
            self.noindex |= bool({"noindex", "none"}.intersection(directives))

    def handle_data(self, value):
        if self.parts is not None:
            self.parts.append(value)

    def handle_endtag(self, tag):
        if tag != "script" or self.parts is None:
            return
        value = json.loads("".join(self.parts))
        self.parts = None
        queue = list(value) if isinstance(value, list) else [value]
        while queue:
            node = queue.pop()
            if isinstance(node, dict):
                types = node.get("@type", [])
                if "JobPosting" in ([types]
                                    if isinstance(types, str) else types):
                    self.postings.append(node)
                if isinstance(node.get("@graph"), list):
                    queue.extend(node["@graph"])


def parse_detail(document, card):
    parsed = PostingMarkup()
    parsed.feed(document)
    parsed.close()
    if parsed.noindex:
        return None, "publisher-noindex"
    if len(parsed.postings) != 1 or len(parsed.canonicals) != 1:
        raise AdapterError("Missing or ambiguous ABB canonical job posting")
    posting = parsed.postings[0]
    employer = posting.get("hiringOrganization")
    identifier = posting.get("identifier")
    if (canonical_job(parsed.canonicals[0]) != (card["id"], card["url"]) or
            not isinstance(identifier, dict) or
            identifier.get("value") != card["id"] or
            not isinstance(employer, dict) or employer.get("name") != "ABB"):
        raise AdapterError("ABB requisition or employer identity differs")
    if employer.get("url") and canonical_job(
            employer["url"]) != (card["id"], card["url"]):
        raise AdapterError(
            "ABB structured detail URL differs from its canonical requisition")
    title = posting.get("title")
    if not isinstance(title, str) or not title.strip():
        raise AdapterError("Missing ABB role title")
    if not youth_title(title):
        return None, "no-confirmed-youth-role"
    description = posting.get("description")
    if not isinstance(description, str) or not description.strip():
        raise AdapterError(
            "Incomplete ABB programme or application description")
    plain = " ".join(
        html.unescape(re.sub(r"<[^>]*>", " ",
                             html.unescape(description))).split())
    if re.search(
            r"(?:role|position) (?:is )?not currently open|express your interest.{0,100}future opportunities",
            plain, re.I):
        return None, "potential-only-registration"
    places = posting.get("jobLocation")
    places = places if isinstance(places, list) else [places]
    locations = set()
    for place in places:
        address = place.get("address") if isinstance(place, dict) else None
        if not isinstance(address, dict):
            raise AdapterError("Missing structured job location")
        country = address.get("addressCountry")
        if isinstance(country, dict):
            country = country.get("name")
        if not isinstance(country, str) or not country.strip():
            raise AdapterError("Missing structured workplace country")
        if country.casefold() in {
                "not location specific", "unknown", "not specified"
        }:
            raise AdapterError(
                "Current ABB Discovery call has no confirmed workplace country")
        if country.casefold() in {
                "united states of america", "united states", "usa", "us"
        }:
            parts = [
                address.get("addressLocality"),
                address.get("addressRegion"), "United States"
            ]
            locations.add(", ".join(str(part) for part in parts if part))
    if not locations:
        return None, "outside-us"
    description = posting.get("description")
    if not isinstance(description, str) or not description.strip():
        raise AdapterError("Incomplete ABB eligibility or role description")
    plain = " ".join(
        html.unescape(re.sub(r"<[^>]*>", " ",
                             html.unescape(description))).split())
    if re.search(r"^(?:talent (?:community|pool)|register your interest)\b",
                 title, re.I):
        return None, "talent-registration"
    category = "jobs"
    if re.search(r"\b(?:interns?(?:ships?)?|co[ -]?ops?)\b", title, re.I):
        category = "internships"
    elif re.search("apprentic|work[ -]based learning|conference|trainee", title,
                   re.I):
        category = "training"
    summary = "ABB lists this US Discovery graduate rotational opportunity."
    if re.search(r"must have valid U\.S\. work authorization", plain, re.I):
        summary += " Valid US work authorization is required."
    if re.search(r"must not require visa sponsorship \(including CPT or OPT\)",
                 plain, re.I):
        summary += " ABB excludes applicants needing its visa sponsorship, including CPT or OPT, now or in the future."
    graduation = re.search(
        r"expected graduation date between ([A-Za-z]+ 20[0-9]{2}) and ([A-Za-z]+ 20[0-9]{2})",
        plain, re.I)
    if graduation:
        summary += " Expected graduation: " + graduation[
            1] + " to " + graduation[2] + "."
    now = utc_now()
    published = datetime.fromisoformat(posting["datePosted"]).date().isoformat()
    status = "unknown"
    if posting.get("validThrough"):
        validity = datetime.fromisoformat(posting["validThrough"].replace(
            "Z", "+00:00"))
        if validity.utcoffset() is not None:
            ended = validity < datetime.fromisoformat(now.replace(
                "Z", "+00:00"))
        else:
            ended = validity.date() < datetime.fromisoformat(
                now.replace("Z", "+00:00")).date() - timedelta(days=1)
        if ended:
            return None, "publisher-validity-ended"
        summary += " The publisher lists validity through " + validity.date(
        ).isoformat() + "."
    rec = {
        "id": SOURCE_ID + "-" + card["id"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "title": title,
        "url": card["url"],
        "category": category,
        "summary": summary,
        "status": status,
        "deadline": None,
        "published_at": published,
        "host_countries": ["US"],
        "eligible_countries": [],
        "location": "; ".join(sorted(locations)),
        "employer": "ABB",
        "publisher_country": "US",
        "attribution": ATTRIBUTION,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "source_documents": [SOURCE_URL, card["url"]],
    }
    validate_records([rec])
    return rec, "current-job-posting"


def validate_records(records, allow_empty=False):
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("ABB returned an empty or invalid catalogue",
                           "validate")
    seen = set()
    for record in records:
        if (not isinstance(record, dict) or record.get("source") != SOURCE_ID or
                record.get("source_url") != SOURCE_URL or
                record.get("host_countries") != ["US"] or
                record.get("publisher_country") != "US" or
                record.get("employer") != "ABB" or
                not re.fullmatch(r"abb-(?:JR)?[0-9]+", record.get("id", "")) or
                record["id"].lower() in seen or
                canonical_job(record.get(
                    "url", ""))[0] != record["id"][len(SOURCE_ID) + 1:] or
                not isinstance(record.get("title"), str) or
                not record["title"].strip() or record.get("category")
                not in {"internships", "training", "jobs", "other"} or
                not isinstance(record.get("summary"), str) or
                len(record["summary"]) > 600 or
                record.get("status") not in {"open", "expired", "unknown"} or
                record.get("attribution") != ATTRIBUTION):
            raise AdapterError("Invalid ABB record identity or facts",
                               "validate")
        seen.add(record["id"].lower())
        for field in ("host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or len(values) != len(
                    set(values)) or any(not isinstance(v, str) or
                                        not re.fullmatch(r"[A-Z]{2}", v)
                                        for v in values):
                raise AdapterError("Invalid ABB country facts", "validate")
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
                    raise AdapterError("Invalid ABB posting date",
                                       "validate") from error
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.utcoffset() is None:
                    raise ValueError()
            except (TypeError, ValueError, AttributeError):
                raise AdapterError("Invalid ABB date field: " + field,
                                   "validate") from None


def remove_expired_records(records, checked):
    validate_records(records, allow_empty=True)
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
        raise AdapterError("Native ABB test refuses publication credentials",
                           "access")
    if _END is None:
        with execution():
            return collect()
    _COLLECTION_END = min(
        _END - 240,
        time.monotonic() + (PRODUCTION_COLLECTION_SECONDS
                            if _PUBLISHING else NATIVE_COLLECTION_SECONDS))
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
        if cards != closing[0] or partitions != closing[2]:
            raise AdapterError(
                "ABB complete youth candidate inventory changed during collection"
            )
        print(json.dumps({
            "source": SOURCE_ID,
            "inventory_urls": len(inventory),
            "candidate_details": len(cards),
            "included": len(records),
            "excluded": excluded
        }),
              file=sys.stderr)
        validate_records(records, allow_empty=True)
        return records
    finally:
        _COLLECTION_END = None


def metadata(attempt, previous, records, error=None):
    return {
        "source":
            SOURCE_ID,
        "display_name":
            "ABB US Discovery",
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
            f"Validated complete ABB US Discovery inventory retains {len(records)} opportunities",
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
        result = github("/contents/datas/abb/" + name + "?ref=" + head,
                        DATA_REPOSITORY,
                        token=token,
                        missing=True)
        files[name] = None if result is None else base64.b64decode(
            result["content"]).decode()
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError("Incomplete published ABB pair", "publish")
    return {"head": head, "tree": commit["tree"]["sha"], "files": files}


def publish(snapshot, files, token):
    entries = []
    for name, content in files.items():
        blob = github("/git/blobs", DATA_REPOSITORY, "POST", {
            "content": content,
            "encoding": "utf-8"
        }, token)
        entries.append({
            "path": "datas/abb/" + name,
            "mode": "100644",
            "type": "blob",
            "sha": blob["sha"]
        })
    for _ in range(3):
        current = read_snapshot(token)
        if current["files"] != snapshot["files"]:
            raise AdapterError("Newer ABB source pair exists; no overwrite",
                               "publish")
        tree = github("/git/trees", DATA_REPOSITORY, "POST", {
            "base_tree": current["tree"],
            "tree": entries
        }, token)
        commit = github(
            "/git/commits", DATA_REPOSITORY, "POST", {
                "message": "Update abb collection outcome",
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
            raise AdapterError("ABB atomic publication failed", "publish")
    raise AdapterError("ABB publication conflicts exceeded bound", "publish")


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
        raise AdapterError("Prior ABB metadata identity mismatch", "publish")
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
