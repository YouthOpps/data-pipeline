"""Collect the reviewed finite Study in Croatia programme and call frontier."""

import argparse
import base64
import contextlib
import copy
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
from html.parser import HTMLParser
import io
import ipaddress
import json
import math
import os
import re
import signal
import ssl
import stat
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile

SOURCE_ID = "hr-study-in-croatia"
SOURCE_URL = "https://www.studyincroatia.hr/"
WEBSITE_URL = "https://www.studyincroatia.hr/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "HR"
PUBLISHER_TYPE = "national-education-agency"
ATTRIBUTION = (
    "Study in Croatia https://www.studyincroatia.hr/; "
    "Agency for Mobility and EU Programmes and the named programme administrators"
)

_GITHUB = "https://api.github.com/repos/YouthOpps/data-source"
_WORKFLOW_GITHUB = "https://api.github.com/repos/YouthOpps/data-pipeline"
_USER_AGENT = "YouthOppsBot/1.0 (+https://youthopps.org/bot/)"
CATEGORIES = {
    "scholarships", "grants", "internships", "jobs", "training", "fellowships"
}
FAMILY = "youthopps-studyincroatia-publisher-v1"
FAMILY_SOURCES = {"hr-study-in-croatia"}
_LOCAL_WORKFLOW_ID = 378390772
_LOCAL_START_VERIFIED = False
_ATTEMPT_HEADS = {}
_PUBLISHER_COMPLETED_MONOTONIC = None
_PUBLISHER_INTERVAL = 12.2
_PUBLISHER_GATE_FAILED = False
COLLECTION_TIMEOUT = 900
RUN_TIMEOUT = 1290
EXPORT_TIMEOUT = 30
_STATE_SCHEMA = 1
_ARTIFACT_NAME = "studyincroatia-pacing-state"
_PREVIOUS_PRODUCTION_OWNER = (44201367652, 1, 'hr-study-in-croatia')
_NATIVE_HANDOFF = {'actual_starts': [1794982792.9547126,
                   1794982806.9904978,
                   1794982821.3754811,
                   1794982835.5715797,
                   1794982849.655146,
                   1794982863.7084048,
                   1794982877.8186255,
                   1794982891.890781,
                   1794982905.9637806,
                   1794982920.0314083,
                   1794982934.2764037,
                   1794982948.4749296,
                   1794982962.558577,
                   1794982976.5367942,
                   1794982990.5260777,
                   1794983004.6348014,
                   1794983036.709344,
                   1794983068.6700513,
                   1794983100.519423,
                   1794983132.5039234,
                   1794983146.5699244],
 'approval_id': 6971142890,
 'approval_scope': '94f1ed78bdc085028b3ac34c350e6a19f92be7c31c47f1e1d4294f368523a77d',
 'archive_bytes': 1394987,
 'archive_digest': 'sha256:d54b2dd38f9ff853c14a5826e56e719253554276aaef1110b2e60fa5abcf1872',
 'artifact_id': 14404151603,
 'capture_digest': '6c1dda6b940dd6acde5287e7f1804b5e96c4dd260c230773c83da6c423a69245',
 'completed_at': '2026-11-18T06:25:52Z',
 'consumer_replay_digest': 'c3859a149566acb2c8835217b027cbaf5490a1e4a0ad500a64abe78e6d6bcbb0',
 'host': 'productionresultssa32.blob.core.windows.net',
 'identity': {'grant': 6970817986,
              'head': '305db5682ff25c2e99e8a845024d263c719ff074',
              'job_id': 134619198879,
              'ref': 'refs/heads/qa/croatia-archive-native',
              'run_attempt': 1,
              'run_id': 44250345680,
              'workflow_id': 422253370},
 'maintainer_id': 12278069,
 'native_stdout_digest': 'acfe1706bdc20c60e27330078b13627517b0e048644f8bcd358a92a60395f85e',
 'state': {'blocked': False,
           'family': 'youthopps-studyincroatia-publisher-v1',
           'interval': 12.2,
           'legacy_rate_history_unknown': True,
           'not_before': 1794983159.3076653,
           'observed_at': 1794983147.1076653,
           'page_interval': 30,
           'rate_failures': 0,
           'schema': 1,
           'starts': [1794983099.245646, 1794983131.1214647, 1794983145.2526531]},
 'state_digest': 'b40a3a35207c3697e6e5ddc1ecbed9920648af58653482d7249e7e92a6eaba90',
 'workflow': '.github/workflows/qa-croatia-archive-native.yml'}
_MEETING_START_VERIFIED = False
_MEETING_PREVIOUS_PRODUCTION_OWNER = (47174319568, 1, "hr-study-in-croatia")
_MEETING_NATIVE_HANDOFF = {'actual_starts': [1796327425.5717444,
                   1796327445.4848647,
                   1796327465.8342936,
                   1796327485.9283745,
                   1796327506.5024395,
                   1796327526.8436546,
                   1796327548.179876,
                   1796327568.6493263,
                   1796327589.5844653,
                   1796327610.0998516,
                   1796327630.1875808,
                   1796327650.6574156,
                   1796327671.0350769,
                   1796327691.698199,
                   1796327711.9159694,
                   1796327731.8732493,
                   1796327769.6285465,
                   1796327807.2329009,
                   1796327844.7766042,
                   1796327882.4695363,
                   1796327901.9479043,
                   1796327921.5670435],
 'approval_id': 7390716298,
 'approval_scope': '06976828b07921b2552bb67381669c56c163ee56b574e74f4e7c716801d2a551',
 'archive_bytes': 1444258,
 'archive_digest': 'sha256:8daf2e5689a4de79c86f4524438d703afccbbb6cd7587b4a24c4bb85250634bd',
 'artifact_id': 15768436490,
 'assessment_sha256': 'e7e042436495bc93cc83e46f7fd60c1d228d4072326351dab9e5cb83facc4176',
 'capture_digest': 'a4f9255d92784f65867514d8dba48ccc80c28d3fb3f4835fcc6d5ad7d79cc4cf',
 'completed_at': '2026-12-03T19:58:47Z',
 'consumer_revision': '605d4a56b83bc83631d8416ffd3f11d405d236c7',
 'host': 'productionresultssa18.blob.core.windows.net',
 'identity': {'grant': 7390242346,
              'head': 'a1fc86733a1cbfb4abf95654a35acdb3a87e6568',
              'job_id': 144548868011,
              'ref': 'refs/heads/qa/croatia550-native-recovery',
              'run_attempt': 1,
              'run_id': 47188989790,
              'workflow_id': 440062774},
 'maintainer_id': 12278069,
 'physical_opens': 22,
 'research_lineage_sha256': '9a9886dc1dad08eb7b011053fdada11071f5700f003e14afe712eb6e3c1bbed1',
 'research_owners': [{'ack_sha256': '79a6136cf757edaacce00f9db851289a67d7328af02e6bfef2594c307faa079f',
                      'artifact': 15762987042,
                      'artifact_bytes': 75203,
                      'artifact_digest': 'sha256:0aa78b8651f098b1bd2f889ba972ff675698408eea29b21aaca55b39f905a18b',
                      'branch': 'qa/croatia550-news-research',
                      'canonical_state_sha256': '26b132b2032e02d814b92daee36c480b024259f72ee669524e5352d00b8764c2',
                      'capture_sha256': '206ebe3df3edb19c95ac4feaca2ac499b040cbe93efe0b5eaf5251b2426cb923',
                      'conclusion': 'failure',
                      'expires_at': 1796411321.50379,
                      'head': '07d2d2d595589e084dd65f16560c8fc6db4861c8',
                      'job': 144521300701,
                      'job_completed': '2026-12-03T19:08:59Z',
                      'run': 47181382155,
                      'state': {'blocked': False,
                                'family': 'youthopps-studyincroatia-publisher-v1',
                                'interval': 12.2,
                                'legacy_rate_history_unknown': True,
                                'not_before': 1796324947.883625,
                                'observed_at': 1796324935.683625,
                                'page_interval': 30,
                                'rate_failures': 0,
                                'schema': 1,
                                'starts': [1796324919.8403945, 1796324933.7040854]},
                      'workflow': 440024482,
                      'workflow_path': '.github/workflows/qa-croatia550-news-research.yml'},
                     {'ack_sha256': '0109c5b6b9f614340a70424eed8d22ea4c188360e98bc8556d3c8c31a02a5f63',
                      'artifact': 15765358381,
                      'artifact_bytes': 70081,
                      'artifact_digest': 'sha256:030bd964c24ff767f845b68a13515bf59358750b313cd9b219b78a714b7b718b',
                      'branch': 'qa/croatia550-article-research',
                      'canonical_state_sha256': 'b68ec73fa24be827eb9bed6eac30754709f3277661c739922803f9f37eeb30c5',
                      'capture_sha256': '2e3fb3f5973f72359edf3d2eb23d8bc4a316e0b84fa9668ff067d7c0883177cf',
                      'conclusion': 'success',
                      'head': 'c414ec04a135cc5b1593502acaa28315641c720a',
                      'job': 144533082172,
                      'job_completed': '2026-12-03T19:26:27Z',
                      'run': 47184635576,
                      'state': {'blocked': False,
                                'family': 'youthopps-studyincroatia-publisher-v1',
                                'interval': 12.2,
                                'legacy_rate_history_unknown': True,
                                'not_before': 1796325994.133086,
                                'observed_at': 1796325981.933086,
                                'page_interval': 30,
                                'rate_failures': 0,
                                'schema': 1,
                                'starts': [1796325977.616843]},
                      'workflow': 440041166,
                      'workflow_path': '.github/workflows/qa-croatia550-article-research.yml'}],
 'state': {'blocked': False,
           'family': 'youthopps-studyincroatia-publisher-v1',
           'interval': 12.2,
           'legacy_rate_history_unknown': True,
           'not_before': 1796327934.779751,
           'observed_at': 1796327922.579751,
           'page_interval': 30,
           'rate_failures': 0,
           'schema': 1,
           'starts': [1796327875.4844398, 1796327895.41585, 1796327914.8663642]},
 'state_digest': 'b33d420bc2fad950dd566b82e236f46285d7f3ec713edd9e0ab98713fddd1433',
 'stdout_sha256': '0000f75fd1c63be025b0293bdbee134e86879c6e4bc71b2174ee27c8265bedf4',
 'workflow': '.github/workflows/qa-croatia550-native-recovery.yml'}
_STATE_PATH = _STATE_LOCK = None
_COLLECTION_LOCK_FD = None
_COLLECTION_STARTED = None
_RESTORED = _PUBLISHING = _STATE_TRUSTED = False
_ROBOTS = {}
_RUN_END = _PHASE_END = None
_PHASE_NAME = None


_PAGE_COMPLETED = None


def fetch_inventory_page(fetch, *args, **kwargs):
    """Mark real inventory requests; cached documents perform no transport."""
    return fetch(*args, inventory=True, **kwargs)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class PublisherHTML(HTMLParser):
    """Small structural parser retaining the publisher's content boundaries."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in (
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ):
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag=None, class_name=None):
    return [
        n
        for n in node.walk()
        if (tag is None or n.tag == tag)
        and (
            class_name is None
            or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


class AdapterError(Exception):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, file, code, message, headers, url):
        return None


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def safe_error(error):
    text = str(error)
    text = re.sub(
        r'https?://[^\s<>"\']+',
        lambda match: urllib.parse.urlunsplit(
            (
                urllib.parse.urlsplit(match[0]).scheme,
                urllib.parse.urlsplit(match[0]).hostname or "",
                urllib.parse.urlsplit(match[0]).path,
                "",
                "",
            )
        ),
        text,
    )
    text = re.sub(r"(?i)\b(?:bearer|basic)\s+\S+", "[redacted]", text)
    text = re.sub(
        r"(?i)\b(token|password|secret|api[_-]?key|authorization)\s*[:=]\s*\S+",
        r"\1=[redacted]",
        text,
    )
    return " ".join(text.split())[:500]


class PhaseExpired(BaseException):
    """A non-renewable whole-phase deadline, never an ordinary HTTP error."""


def check_deadline():
    if _PHASE_END is None or _RUN_END is None:
        raise AdapterError("Bounded execution context required", "access")
    if time.monotonic() >= min(_PHASE_END, _RUN_END):
        raise PhaseExpired()


def request_timeout(publisher=False):
    check_deadline()
    remaining = min(_PHASE_END, _RUN_END) - time.monotonic()
    if remaining <= 0:
        raise PhaseExpired()
    return min(60 if publisher else 15, remaining)


def alarm_expired(signum, frame):
    raise PhaseExpired()


def arm_alarm(deadline):
    """Keep the absolute alarm armed even outside named phases."""
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise PhaseExpired()
    signal.setitimer(signal.ITIMER_REAL, remaining)


@contextlib.contextmanager
def execution():
    global _RUN_END, _COLLECTION_LOCK_FD
    if _RUN_END is not None:
        raise AdapterError("Nested execution context refused", "access")
    previous = signal.getsignal(signal.SIGALRM)
    if signal.getitimer(signal.ITIMER_REAL) != (0.0, 0.0):
        raise AdapterError("Existing process alarm refused", "access")
    signal.signal(signal.SIGALRM, alarm_expired)
    _RUN_END = time.monotonic() + RUN_TIMEOUT
    arm_alarm(_RUN_END - EXPORT_TIMEOUT)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        _RUN_END = None
        journal_release()


@contextlib.contextmanager
def phase(name, seconds):
    global _PHASE_END, _PHASE_NAME
    if _PHASE_END is not None or _RUN_END is None:
        raise AdapterError("Invalid phase transition", "access")
    _PHASE_NAME = name
    limit = _RUN_END if name == "export" else _RUN_END - EXPORT_TIMEOUT
    _PHASE_END = min(time.monotonic() + seconds, limit)
    try:
        check_deadline()
        arm_alarm(_PHASE_END)
        yield
        check_deadline()
    finally:
        _PHASE_END = _PHASE_NAME = None
        arm_alarm(limit)


_OPENER = urllib.request.build_opener(NoRedirect)


def numeric(value):
    try:
        return (
            type(value) in (int, float) and math.isfinite(value) and value >= 0
        )
    except OverflowError:
        return False


def validate_budget(state):
    """Validate inert state without age-expiring a future publisher embargo."""
    if not isinstance(state, dict) or set(state) - {
        "interval",
        "page_interval",
        "rate_failures",
        "legacy_rate_history_unknown",
    } != {
        "schema",
        "family",
        "observed_at",
        "not_before",
        "starts",
        "blocked",
    }:
        raise AdapterError("Invalid publisher pacing state", "access")
    if (
        type(state["schema"]) is not int
        or state["schema"] != _STATE_SCHEMA
        or state["family"] != FAMILY
        or not numeric(state["observed_at"])
        or not numeric(state["not_before"])
        or type(state["blocked"]) is not bool
        or not numeric(state.get("interval", 6))
        or state.get("interval", 6) < 6
        or not isinstance(state["starts"], list)
        or len(state["starts"]) > 10
        or any(not numeric(t) for t in state["starts"])
        or state["starts"] != sorted(state["starts"])
        or len(set(state["starts"])) != len(state["starts"])
        or any(t > state["observed_at"] for t in state["starts"])
    ):
        raise AdapterError("Invalid publisher pacing history", "access")
    if (
        type(state.get("legacy_rate_history_unknown", True)) is not bool
        or type(state.get("rate_failures", 0)) is not int
        or not 0 <= state.get("rate_failures", 0) <= 100
        or not numeric(state.get("page_interval", 12))
        or state.get("page_interval", 12) < 12
    ):
        raise AdapterError("Invalid adaptive publisher limits", "access")
    if time.time() + 1 < state["observed_at"]:
        raise AdapterError("Publisher pacing clock moved backwards", "access")
    state.setdefault("legacy_rate_history_unknown", True)
    return state


def empty_budget(now):
    return {
        "schema": _STATE_SCHEMA,
        "family": FAMILY,
        "observed_at": now,
        "not_before": now,
        "starts": [],
        "blocked": False,
        "interval": 12.2,
        "page_interval": 30,
        "legacy_rate_history_unknown": True,
    }


def budget_file():
    global _STATE_PATH, _STATE_LOCK, _STATE_INITIALIZING
    if _STATE_PATH:
        return
    directory = os.path.join(
        tempfile.gettempdir(), FAMILY + "-" + str(os.getuid())
    )
    created = False
    try:
        os.mkdir(directory, 0o700)
        created = True
    except FileExistsError:
        pass
    info = os.stat(directory, follow_symlinks=False)
    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise AdapterError("Unsafe publisher state directory", "access")
    filename = "state.json"
    _STATE_PATH = os.path.join(directory, filename)
    _STATE_LOCK = os.path.join(directory, "state.lock")
    _STATE_INITIALIZING = created


def locked_budget():
    """Lock the retained original journal authority for a budget transaction."""
    return JournalLease()


def load_budget():
    try:
        raw = journal_read()
        if not raw and _JOURNAL_NEW and _JOURNAL_BOOTSTRAP_ALLOWED:
            return empty_budget(time.time())
        return validate_budget(json.loads(raw))
    except BaseException:
        journal_failure()
        raise


def save_budget(state):
    """Commit only through the retained, locked original RW descriptor."""
    journal_write(state)


def pace():
    """Serialize publisher starts under all retained physical constraints."""
    global _PUBLISHER_INTERVAL
    check_deadline()
    with locked_budget():
        state = load_budget()
        if state["blocked"]:
            raise AdapterError(
                ("Publisher backoff requires reviewed recovery"), ("access")
            )
        _PUBLISHER_INTERVAL = max(
            _PUBLISHER_INTERVAL, state.get("interval", 12.2), 12.2
        )
        state["interval"] = _PUBLISHER_INTERVAL
        if state.get("rate_failures", 0) >= 100:
            raise AdapterError("Rate-limit counter requires review", "access")
        now = time.time()
        starts = [t for t in state["starts"] if t > now - 60]
        target = max(now, state["not_before"])
        if _PUBLISHER_COMPLETED_MONOTONIC is not None:
            target = max(
                target,
                now
                + max(
                    0,
                    _PUBLISHER_COMPLETED_MONOTONIC
                    + _PUBLISHER_INTERVAL
                    - time.monotonic(),
                ),
            )
        if starts:
            target = max(target, starts[-1] + _PUBLISHER_INTERVAL)
        if len(starts) >= 5:
            target = max(target, starts[-5] + 60)
        if target + 120 > time.time() + (_PHASE_END - time.monotonic()):
            raise AdapterError(
                "Publisher backoff exceeds phase budget", "access"
            )
        if _COLLECTION_STARTED is not None and (
            target + 120 > _COLLECTION_STARTED + COLLECTION_TIMEOUT
        ):
            raise AdapterError(
                ("Publisher backoff exceeds collection budget"), ("access")
            )
        while True:
            check_deadline()
            wait = max(0, target - time.time())
            if _PUBLISHER_COMPLETED_MONOTONIC is not None:
                wait = max(
                    wait,
                    _PUBLISHER_COMPLETED_MONOTONIC
                    + _PUBLISHER_INTERVAL
                    - time.monotonic(),
                )
            if wait <= 0:
                break
            if wait + 120 > _PHASE_END - time.monotonic():
                raise AdapterError(
                    "Publisher backoff exceeds phase budget", "access"
                )
            if _COLLECTION_STARTED is not None and (
                time.time() + wait + 120
                > _COLLECTION_STARTED + COLLECTION_TIMEOUT
            ):
                raise AdapterError(
                    "Publisher backoff exceeds collection budget", "access"
                )
            time.sleep(wait)
        now = time.time()
        if now < target:
            raise AdapterError(
                ("Publisher pacing clock moved backwards"), ("access")
            )
        check_deadline()
        if (
            _PUBLISHER_COMPLETED_MONOTONIC is not None
            and time.monotonic()
            < _PUBLISHER_COMPLETED_MONOTONIC + _PUBLISHER_INTERVAL
        ):
            raise AdapterError(
                "Publisher physical completion gate not elapsed", "access"
            )
        state["starts"] = [t for t in starts if t > now - 60] + [now]
        state["observed_at"] = now
        state["not_before"] = max(
            state["not_before"], now + _PUBLISHER_INTERVAL
        )
        save_budget(state)


def record_retry_after(value):
    """Retain valid embargoes; unusable timing alone does not imply denial."""
    if value is None:
        return
    with locked_budget():
        state = load_budget()
        now = time.time()
        try:
            if re.fullmatch(r"[0-9]+", value.strip()):
                until = now + int(value)
            else:
                parsed = parsedate_to_datetime(value)
                if parsed.utcoffset() is None:
                    raise ValueError("Missing timezone")
                until = parsed.timestamp()
            if not numeric(until) or until <= now:
                raise ValueError("Invalid embargo")
            datetime.fromtimestamp(until, timezone.utc)
            state["not_before"] = max(state["not_before"], until)
        except Exception:
            pass
        state["observed_at"] = now
        save_budget(state)


def publisher_transport_error(error, url):
    """Describe a publisher transport failure without logging exception text."""
    cause = error.reason if isinstance(error, urllib.error.URLError) else error
    if isinstance(cause, ssl.SSLCertVerificationError):
        category = "TLS certificate verification failure"
    elif isinstance(cause, ssl.SSLError):
        category = "TLS handshake/read failure"
    elif isinstance(cause, TimeoutError):
        category = "Network timeout"
    elif isinstance(cause, ConnectionError):
        category = "Connection failure"
    else:
        category = "Network transport failure"
    parsed = urllib.parse.urlsplit(url)
    hop = urllib.parse.urlunsplit(
        (parsed.scheme, parsed.hostname or "", parsed.path, "", "")
    )
    return AdapterError(
        "Publisher transport failure at " + hop + " (" + category + ")",
        "fetch",
    )


def header_rate_limit_failure_guard(function):
    """Preserve a marked HTTP 429 error through failing cleanup."""
    def invoke(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except BaseException as error:
            current, seen = error, set()
            while current is not None and id(current) not in seen:
                seen.add(id(current))
                if getattr(current, "_header429_unassessed", False):
                    raise current
                current = current.__context__
            raise
    invoke.__name__ = function.__name__
    invoke.__doc__ = function.__doc__
    invoke.__wrapped__ = function
    return invoke


@header_rate_limit_failure_guard
def request_bytes(
    url,
    method="GET",
    headers=None,
    payload=None,
    publisher=False,
    byte_limit=30000000,
    robots=False,
    inventory=False,
):
    """Bound each response and keep purpose through physical redirects."""
    headers = {"User-Agent": _USER_AGENT, **(headers or {})}
    current = url
    for redirect in range(6):
        check_deadline()
        if publisher:
            public_url(current)
            parsed = urllib.parse.urlsplit(current)
            if (
                method != "GET"
                or payload is not None
                or (
                    robots
                    and (
                        parsed.path != "/robots.txt"
                        or parsed.query
                        or inventory
                    )
                )
            ):
                raise AdapterError(
                    "Invalid publisher request purpose", "access"
                )
            if inventory:
                wait_inventory_page()
            pace()
        request = urllib.request.Request(
            current, data=payload, headers=headers, method=method
        )
        with publisher_attempt(publisher, inventory):
            try:
                if publisher:
                    journal_before_wire()
                response = _OPENER.open(
                    request, timeout=request_timeout(publisher)
                )
            except urllib.error.HTTPError as error:
                response = error
            except (urllib.error.URLError, OSError) as error:
                if publisher:
                    raise publisher_transport_error(error, current) from None
                raise
            with (
                header_rate_limit_response(response)
                if publisher and response.status == 429
                else response
            ):
                status, response_headers = response.status, response.headers
                if publisher:
                    record_retry_after(response_headers.get("Retry-After"))
                    if status == 429:
                        retain_rate_limit()
                        stop_rate_limit(response, byte_limit=byte_limit)
                    if not robots and status in (401, 403, 451):
                        retain_publisher_hold()
                location = response_headers.get("Location")
                if publisher and robots and 400 <= status < 500:
                    # REP is unavailable, with no invented content refusal.
                    body = b""
                else:
                    limit = (
                        min(byte_limit, 65536)
                        if publisher and status in (301, 302, 303, 307, 308)
                        else byte_limit
                    )
                    declared = response_headers.get("Content-Length")
                    if declared and (
                        not declared.isdigit() or int(declared) > limit
                    ):
                        raise AdapterError(
                            "Oversized or invalid response length", "fetch"
                        )
                    try:
                        body = response.read(limit + 1)
                    except (urllib.error.URLError, OSError) as error:
                        if publisher:
                            raise publisher_transport_error(
                                error, current
                            ) from None
                        raise
                    if (
                        len(body) > limit
                        or declared
                        and len(body) != int(declared)
                    ):
                        raise AdapterError(
                            "Incomplete or oversized response", "fetch"
                        )
                    if (
                        response_headers.get("Content-Encoding", "identity")
                        != "identity"
                    ):
                        raise AdapterError(
                            "Unsupported response content encoding", "fetch"
                        )
                    if publisher:
                        reject_visible_challenge(
                            body, response_headers, status=status
                        )
                if publisher and not robots and status in (401, 403, 451):
                    refused = urllib.parse.urlsplit(current)
                    provenance = urllib.parse.urlunsplit(
                        (
                            refused.scheme,
                            refused.hostname or "",
                            refused.path,
                            "",
                            "",
                        )
                    )
                    raise AdapterError(
                        "Publisher refused access: HTTP "
                        + str(status)
                        + ": "
                        + provenance,
                        "access",
                        status,
                    )
        if status in (301, 302, 303, 307, 308):
            if not location or redirect == 5:
                raise AdapterError("Invalid redirect chain", "access")
            destination = urllib.parse.urljoin(current, location)
            old, new = urllib.parse.urlsplit(current), urllib.parse.urlsplit(
                destination
            )
            if publisher:
                public_url(destination)
                if (
                    old.scheme == "https"
                    and new.scheme != "https"
                    or robots
                    and (new.path != "/robots.txt" or new.query)
                ):
                    raise AdapterError(
                        "Invalid publisher redirect purpose", "access"
                    )
                if not robots:
                    check_robots(destination)
            else:
                if new.scheme != "https" or new.username or new.password:
                    raise AdapterError(
                        "Unsafe authenticated redirect", "publish"
                    )
                if new.netloc != old.netloc:
                    headers = {
                        key: value
                        for key, value in headers.items()
                        if key.lower() != "authorization"
                    }
                if urllib.parse.urlsplit(url).hostname == "api.github.com":
                    raise AdapterError(
                        "Unexpected GitHub API redirect", "publish"
                    )
            current = destination
            continue
        return status, response_headers, body
    raise AdapterError("Unresolved redirect", "access")


def robots_directive(parser, directive, url=None):
    """Retain native policy and every applicable product group's restriction."""
    import copy

    policies = [parser]
    for entry in parser.entries:
        if entry.applies_to(_USER_AGENT):
            policy = copy.copy(parser)
            policy.entries = [entry]
            policy.default_entry = None
            policies.append(policy)
    if directive == "can_fetch":
        return all(policy.can_fetch(_USER_AGENT, url) for policy in policies)
    values = [
        getattr(policy, directive)(_USER_AGENT) for policy in policies
    ]
    values = [value for value in values if value is not None]
    if not values:
        return None
    if directive == "crawl_delay":
        return max(values)
    if any(rate.requests <= 0 for rate in values):
        raise AdapterError("Invalid robots request rate", "access")
    return max(values, key=lambda rate: rate.seconds / rate.requests)


def check_robots(url):
    import urllib.robotparser

    parsed = urllib.parse.urlsplit(public_url(url))
    origin = parsed.scheme + "://" + parsed.netloc
    if parsed.path == "/robots.txt":
        return
    if origin not in _ROBOTS:
        status, _, body = request_bytes(
            origin + "/robots.txt", publisher=True, robots=True
        )
        if 400 <= status < 500 and status != 429:
            _ROBOTS[origin] = None
        elif status == 200:
            parser = urllib.robotparser.RobotFileParser()
            parser.parse(body.decode("utf-8", "strict").splitlines())
            _ROBOTS[origin] = parser
        else:
            raise AdapterError(
                ("Publisher robots policy unavailable"), ("access"), status
            )
    parser = _ROBOTS[origin]
    if parser is not None and not robots_directive(parser, "can_fetch", url):
        raise AdapterError("Publisher robots excludes required input", "access")
    if parser is not None:
        delay = robots_directive(parser, "crawl_delay")
        if delay and delay > 6:
            with locked_budget():
                state = load_budget()
                if state["starts"]:
                    state["interval"] = max(state.get("interval", 6), delay)
                    state[("not_before")] = max(
                        state[("not_before")], state[("starts")][-1] + delay
                    )
                    save_budget(state)
        rate = robots_directive(parser, "request_rate")
        if rate and rate.seconds / rate.requests > 6:
            raise AdapterError(
                ("Stricter publisher request-rate requires review"), ("access")
            )


def fetch_public(url, *, inventory=False):
    reviewed = public_url(url)
    check_robots(reviewed)
    for attempt in range(2):
        status, headers, body = request_bytes(
            reviewed, publisher=True, inventory=inventory
        )
        if status == 200:
            return status, headers, body
        if status == 503 and attempt == 0:
            with locked_budget():
                state = load_budget()
                now = time.time()
                state["not_before"] = max(state["not_before"], now + 30)
                state["observed_at"] = now
                save_budget(state)
            continue
        key = next(
            (key for key, info in INPUTS.items() if info["url"] == url),
            "unmapped-public-input",
        )
        parsed = urllib.parse.urlsplit(reviewed)
        provenance = parsed.scheme + "://" + parsed.netloc + parsed.path
        raise AdapterError(
            f"Required publisher input {key} returned HTTP {status}: "
            + provenance,
            "fetch",
            status,
        )


def workflow_api(path):
    """Read authenticated workflow metadata without publication permissions."""
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise AdapterError("Workflow state credentials missing", "access")
    try:
        status, _, body = request_bytes(
            _WORKFLOW_GITHUB
            + path
            + ("&" if "?" in path else "?")
            + "_fresh="
            + str(time.time_ns()),
            headers={
                "Authorization": "Bearer " + token,
                "Accept": "application/vnd.github+json",
                "Cache-Control": "no-cache",
            },
        )
        if status != 200:
            raise ValueError("Workflow API status")
        return json.loads(body)
    except Exception:
        raise AdapterError(
            ("Workflow pacing state unavailable"), ("access")
        ) from None


def current_run_identity():
    if (
        os.environ.get("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
    ):
        raise AdapterError("Unexpected workflow repository", "access")
    values = [
        os.environ.get(key, "")
        for key in (("GITHUB_RUN_ID"), ("GITHUB_RUN_ATTEMPT"))
    ]
    if any(not re.fullmatch(r"[1-9][0-9]*", value) for value in values):
        raise AdapterError("Invalid workflow run identity", "access")
    return tuple(map(int, values))


def family_source(run):
    path = run.get("path", "")
    for source in FAMILY_SOURCES:
        if path == ".github/workflows/fetch-" + source + ".yml":
            return source
    return None


def completed_identity(run, expected=None, revision=None):
    """Bind a completed attempt and its chronological publisher interval."""
    try:
        source = family_source(run)
        identity, attempt = run["id"], run["run_attempt"]
        if (
            not source
            or type(identity) is not int
            or identity <= 0
            or type(attempt) is not int
            or attempt <= 0
            or run["status"] != "completed"
            or run["repository"]["full_name"] != "YouthOpps/data-pipeline"
            or run[("head_repository")][("full_name")]
            != ("YouthOpps/data-pipeline")
            or run["head_branch"] != "main"
            or not re.fullmatch(r"[0-9a-f]{40}", run.get("head_sha", ""))
            or type(run.get("workflow_id")) is not int
            or run["workflow_id"] <= 0
            or revision is not None
            and (run["head_sha"], run["workflow_id"]) != revision
            or expected
            and (identity, attempt, source) != expected
        ):
            raise ValueError("Untrusted completed attempt")
        value = datetime.fromisoformat(
            run["run_started_at"].replace("Z", "+00:00")
        )
        if value.utcoffset() is None:
            raise ValueError("Missing attempt timezone")
        began = value.timestamp()
        finished = attempt_completion(identity, attempt, run["head_sha"])
        if not 0 <= began <= finished <= time.time() + 1:
            raise ValueError("Invalid attempt chronology")
        _ATTEMPT_HEADS[(identity, attempt)] = run["head_sha"]
        return finished, began, identity, attempt, source
    except Exception:
        raise AdapterError(
            ("Untrusted completed family attempt"), ("access")
        ) from None


class InventoryRace(AdapterError):
    """A changed advertised total permits a bounded fresh history scan."""


def latest_family_run():
    """Restart only count-drift races, without reusing partial candidates."""
    for attempt in range(3):
        try:
            return scan_family_history()
        except InventoryRace:
            if attempt == 2:
                raise AdapterError(
                    "Workflow inventory remained unstable", "access"
                ) from None


def scan_family_history():
    """Select newest completed chronology, including older-ID rerun attempts."""
    hosted = os.environ.get("GITHUB_ACTIONS") == "true"
    current_id, current_attempt = (
        current_run_identity() if hosted else (None, None)
    )
    definition = workflow_api("/actions/workflows/fetch-" + SOURCE_ID + ".yml")
    expected_path = ".github/workflows/fetch-" + SOURCE_ID + ".yml"
    if (
        type(definition.get("id")) is not int
        or definition["id"] <= 0
        or definition.get("path") != expected_path
    ):
        raise AdapterError("Untrusted family workflow definition", "access")
    if not hosted:
        verify_local_workflow_pause(definition)
    candidates = []
    current_seen = False
    total, scanned = None, 0
    seen_ids = set()
    for page in range(1, 101):
        route = "/actions/workflows/" + str(definition["id"]) + "/runs"
        result = workflow_api(route + f"?per_page=100&page={page}")
        count, runs = result.get("total_count"), result.get("workflow_runs")
        if (
            type(count) is not int
            or count < 0
            or not isinstance(runs, list)
            or len(runs) > 100
        ):
            raise AdapterError("Invalid workflow run inventory", "access")
        if total is None:
            total = count
        elif total != count:
            raise InventoryRace(
                ("Workflow inventory changed during restore"), ("access")
            )
        scanned += len(runs)
        for run in runs:
            if not isinstance(run, dict):
                raise AdapterError("Invalid workflow run entry", "access")
            run_id = run.get("id")
            if type(run_id) is not int or run_id <= 0 or run_id in seen_ids:
                raise AdapterError(
                    "Invalid or duplicate workflow run identity", "access"
                )
            seen_ids.add(run_id)
            source = family_source(run)
            if not source:
                if not hosted:
                    raise AdapterError(
                        "Unexpected local family source", "access"
                    )
                continue
            if (
                run.get(("repository"), {}).get(("full_name"))
                != ("YouthOpps/data-pipeline")
                or run.get("head_repository", {}).get("full_name")
                != ("YouthOpps/data-pipeline")
                or run.get(("head_branch")) != ("main")
            ):
                raise AdapterError(
                    ("Workflow repository or branch mismatch"), ("access")
                )
            if run.get("workflow_id") != definition["id"]:
                raise AdapterError(
                    "Family workflow identity mismatch", "access"
                )
            identity, attempt = run.get("id"), run.get("run_attempt")
            if (
                type(identity) is not int
                or identity <= 0
                or type(attempt) is not int
                or attempt <= 0
            ):
                raise AdapterError("Invalid family run identity", "access")
            if hosted and identity == current_id:
                current_seen = True
                if (
                    run.get("head_sha") != os.environ.get("GITHUB_SHA")
                    or not re.fullmatch(
                        r"[0-9a-f]{40}", run.get("head_sha", "")
                    )
                    or type(run.get("workflow_id")) is not int
                    or run["workflow_id"] <= 0
                    or run.get("path")
                    != ".github/workflows/fetch-" + SOURCE_ID + ".yml"
                ):
                    raise AdapterError(
                        "Current workflow binding mismatch", "access"
                    )
                if attempt != current_attempt:
                    raise AdapterError(
                        ("Current workflow attempt mismatch"), ("access")
                    )
                if current_attempt > 1:
                    prior = workflow_api(
                        (
                            f"/actions/runs/{identity}/attempts/"
                            f"{current_attempt - 1}"
                        )
                    )
                    candidates.append(
                        completed_identity(
                            prior,
                            (identity, current_attempt - 1, source),
                            (run.get("head_sha"), run.get("workflow_id")),
                        )
                    )
                continue
            if not hosted and run.get("status") != "completed":
                raise AdapterError(
                    "Local collection requires terminal family history",
                    "access",
                )
            if run.get(("status")) in (
                ("queued"),
                ("waiting"),
                ("pending"),
                ("requested"),
            ):
                if attempt > 1:
                    prior = workflow_api(
                        f"/actions/runs/{identity}/attempts/{attempt - 1}"
                    )
                    candidates.append(
                        completed_identity(
                            prior,
                            (identity, attempt - 1, source),
                            (run.get("head_sha"), run.get("workflow_id")),
                        )
                    )
                continue
            if run.get("status") != "completed":
                raise AdapterError("Another family run is active", "access")
            candidates.append(completed_identity(run))
        if scanned >= total:
            if scanned != total:
                raise AdapterError(
                    ("Workflow inventory count mismatch"), ("access")
                )
            if hosted and not current_seen:
                raise AdapterError(
                    "Current workflow missing from history", "access"
                )
            if not candidates:
                return None
            ordered = sorted(candidates)
            if len(ordered) > 1 and ordered[-1][0] == ordered[-2][0]:
                raise AdapterError(
                    ("Ambiguous family attempt chronology"), ("access")
                )
            return ordered[-1][2:]
        if len(runs) != 100:
            raise AdapterError("Incomplete workflow inventory", "access")
    raise AdapterError("Workflow inventory exceeds reviewed bound", "access")


def owned_archive_bytes(artifact_id, digest, *, byte_limit=32768, expected_host=None, exact_size=None):
    """Get an owned authenticated ZIP without forwarding GitHub credentials."""
    token = os.environ.get("GITHUB_TOKEN", "")
    url = _WORKFLOW_GITHUB + f"/actions/artifacts/{artifact_id}/zip"
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": "Bearer " + token,
            "User-Agent": _USER_AGENT,
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        response = _OPENER.open(request, timeout=request_timeout())
    except urllib.error.HTTPError as error:
        response = error
    with response:
        if response.status != 302:
            raise ValueError("Expected artifact redirect")
        destination = response.headers.get("Location", "")
        response.read(1001)
    parsed = urllib.parse.urlsplit(destination)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.port
    ):
        raise ValueError("Unsafe artifact URL")
    if "." not in parsed.hostname or parsed.hostname.endswith(
        ((".local"), (".internal"), (".localhost"))
    ):
        raise ValueError("Private artifact hostname")
    try:
        ipaddress.ip_address(parsed.hostname)
    except ValueError:
        pass
    else:
        raise ValueError("Literal artifact address")
    # Signed URL is never stored or included in exceptions; no auth header.
    if expected_host is None:
        status, _, body = request_bytes(destination, byte_limit=byte_limit)
    else:
        if parsed.hostname != expected_host:
            raise ValueError("Unexpected owned archive transfer origin")
        transfer = urllib.request.Request(destination, headers={"User-Agent": _USER_AGENT})
        with _OPENER.open(transfer, timeout=request_timeout()) as response:
            status = response.status
            if status != 200:
                raise ValueError("Unexpected owned archive transfer status")
            body = response.read(byte_limit + 1)
    if (
        status != 200 or len(body) > byte_limit
        or exact_size is not None and len(body) != exact_size
    ):
        raise ValueError("Invalid artifact response")
    if digest is not None:
        if (
            not isinstance(digest, str)
            or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
            or digest[7:] != hashlib.sha256(body).hexdigest()
        ):
            raise ValueError("Artifact digest mismatch")
    return body


def download_inert_artifact(identity, artifact_id, digest=None):
    """Verify the normal producer-owned pacing envelope."""
    try:
        body = owned_archive_bytes(artifact_id, digest)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            entries = archive.infolist()
            if len(entries) != 1 or entries[0].filename != "pacing-state.json":
                raise ValueError("Unexpected artifact members")
            entry = entries[0]
            if entry.file_size > 16384 or entry.flag_bits & 1:
                raise ValueError("Oversized or encrypted state")
            if entry.external_attr >> 16 & 0o170000 == 0o120000:
                raise ValueError("State symlink")
            raw = archive.read(entry)
        envelope = json.loads(raw)
        if not isinstance(envelope, dict) or set(envelope) != {
            "schema",
            "repository",
            "run_id",
            "run_attempt",
            "source",
            "state",
        }:
            raise ValueError("Invalid artifact envelope")
        run_id, attempt, source = identity
        if (
            type(envelope["schema"]) is not int
            or envelope["schema"] != 1
            or envelope["repository"] != "YouthOpps/data-pipeline"
            or type(envelope["run_id"]) is not int
            or type(envelope["run_attempt"]) is not int
            or envelope["run_id"] != run_id
            or envelope["run_attempt"] != attempt
            or envelope["source"] != source
        ):
            raise ValueError("Artifact ownership mismatch")
        return validate_budget(envelope["state"])
    except Exception:
        raise AdapterError(
            ("Invalid or unavailable family pacing artifact"), ("access")
        ) from None


def validate_native_grant():
    handoff = _NATIVE_HANDOFF
    scope = {key: value for key, value in handoff.items() if key not in {"approval_id", "approval_scope"}}
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest() != handoff["approval_scope"]:
        raise AdapterError("Reviewed native handoff scope differs", "access")
    comment_id = handoff["approval_id"]
    if type(comment_id) is not int or comment_id <= 0:
        raise AdapterError("Study in Croatia native handoff is OFF", "access")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
        or os.environ.get("GITHUB_WORKFLOW_REF") != (
            "YouthOpps/data-pipeline/.github/workflows/fetch-hr-study-in-croatia.yml@refs/heads/main"
        )
    ):
        raise AdapterError("Native handoff requires the exact hosted production source", "access")
    grant = workflow_api(f"/issues/comments/{comment_id}")
    statement = "Approved Croatia production handoff " + handoff["approval_scope"]
    if (
        grant.get("id") != comment_id
        or grant.get("user", {}).get("id") != handoff["maintainer_id"]
        or grant.get("user", {}).get("type") != "User"
        or grant.get("issue_url") != _WORKFLOW_GITHUB + "/issues/450"
        or grant.get("html_url") != f"https://github.com/YouthOpps/data-pipeline/issues/450#issuecomment-{comment_id}"
        or not isinstance(grant.get("created_at"), str)
        or grant["created_at"] <= handoff["completed_at"]
        or grant.get("updated_at") != grant["created_at"]
        or statement not in grant.get("body", "").splitlines()
    ):
        raise AdapterError("Exact immutable production handoff grant is unavailable", "access")
    return handoff


def verified_native_state():
    """Use the single retired native source-test owner for the first fresh producer."""
    handoff = validate_native_grant()
    identity = handoff["identity"]
    run_id, workflow_id = identity["run_id"], identity["workflow_id"]
    run = workflow_api(f"/actions/runs/{run_id}/attempts/1")
    definition = workflow_api(f"/actions/workflows/{workflow_id}")
    history = workflow_api(f"/actions/workflows/{workflow_id}/runs?per_page=100")
    jobs = workflow_api(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=100")
    expected = {
        "id": run_id, "workflow_id": workflow_id, "run_attempt": 1,
        "head_sha": identity["head"], "path": handoff["workflow"],
        "head_branch": identity["ref"].removeprefix("refs/heads/"),
        "status": "completed", "conclusion": "failure", "event": "push",
    }
    rows = history.get("workflow_runs", [])
    if (
        definition.get("id") != workflow_id or definition.get("path") != handoff["workflow"]
        or definition.get("state") != "disabled_manually"
        or history.get("total_count") != len(rows) or len(rows) != 1
        or any(item.get(key) != value for item in (run, rows[0]) for key, value in expected.items())
        or any(run.get(role, {}).get("id") != handoff["maintainer_id"] for role in ("actor", "triggering_actor"))
        or any(run.get(repo, {}).get("full_name") != "YouthOpps/data-pipeline"
               for repo in ("repository", "head_repository"))
    ):
        raise AdapterError("Exact retired native workflow lineage differs", "access")
    expected_job = {
        "id": identity["job_id"], "run_id": run_id, "run_attempt": 1, "head_sha": identity["head"],
        "status": "completed", "conclusion": "failure", "name": "native",
        "completed_at": handoff["completed_at"],
    }
    if (
        jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1
        or any(jobs["jobs"][0].get(key) != value for key, value in expected_job.items())
    ):
        raise AdapterError("Exact completed native job differs", "access")
    artifact = workflow_api(f"/actions/artifacts/{handoff['artifact_id']}")
    listing = workflow_api(f"/actions/runs/{run_id}/artifacts?per_page=100")
    expected_artifact = {
        "id": handoff["artifact_id"], "name": "croatia-archive-native-1", "expired": False,
        "size_in_bytes": handoff["archive_bytes"], "digest": handoff["archive_digest"],
    }
    owned = listing.get("artifacts", [])
    if (
        listing.get("total_count") != len(owned) or len(owned) != 1
        or any(item.get(key) != value for item in (artifact, owned[0])
               for key, value in expected_artifact.items())
        or artifact.get("workflow_run", {}).get("id") != run_id
        or artifact["workflow_run"].get("head_sha") != identity["head"]
    ):
        raise AdapterError("Exact native pacing archive ownership differs", "access")
    try:
        raw = owned_archive_bytes(
            artifact["id"], artifact["digest"], byte_limit=handoff["archive_bytes"],
            expected_host=handoff["host"], exact_size=handoff["archive_bytes"],
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            expected_members = {"native-evidence.json", "capture.cms"} | {
                f"{label}-{index:02}.json" for label in ("pending", "settled")
                for index in range(1, len(INPUTS) + 2)
            }
            if len(names) != len(expected_members) or set(names) != expected_members:
                raise ValueError("Unexpected native capture members")
            info = archive.getinfo("native-evidence.json")
            if info.file_size > 16384 or info.flag_bits & 1 or info.external_attr >> 16 & 0o170000 == 0o120000:
                raise ValueError("Unexpected native capture evidence entry")
            proof = json.loads(archive.read(info))
        if (
            proof["identity"] != identity or proof["native_complete"] is not False
            or proof["unresolved_attempt"] is not False or proof["failure_type"] != "RuntimeError"
            or proof["qualified_native_ack"] is not None
            or proof["physical_opens"] != len(INPUTS) + 1
            or proof["capture_sha256"] != handoff["capture_digest"]
        ):
            raise ValueError("Incomplete native capture")
        receipt = proof["unqualified_latest_ack"]
        raw_state = base64.b64decode(receipt["raw_base64"], validate=True)
        if (len(raw_state) != receipt["bytes"]
                or hashlib.sha256(raw_state).hexdigest() != receipt["sha256"]
                or receipt["sha256"] != handoff["state_digest"]):
            raise ValueError("Native journal receipt bytes differ")
        state = validate_budget(json.loads(raw_state))
        if state != receipt["state"] or state["blocked"] or state != handoff["state"]:
            raise ValueError("Native journal receipt differs")
        state["starts"] = sorted(set(state["starts"] + handoff["actual_starts"]))[-10:]
        return validate_budget(state)
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile):
        raise AdapterError("Invalid native pacing archive or state", "access") from None


def validate_meeting_native_grant():
    handoff = _MEETING_NATIVE_HANDOFF
    scope = {key: value for key, value in handoff.items() if key not in {"approval_id", "approval_scope"}}
    canonical = json.dumps(scope, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest() != handoff["approval_scope"]:
        raise AdapterError("Reviewed native handoff scope differs", "access")
    comment_id = handoff["approval_id"]
    if type(comment_id) is not int or comment_id <= 0:
        raise AdapterError("Study in Croatia native handoff is OFF", "access")
    if (
        os.environ.get("GITHUB_ACTIONS") != "true"
        or os.environ.get("GITHUB_REPOSITORY") != "YouthOpps/data-pipeline"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
        or os.environ.get("GITHUB_RUN_ATTEMPT") != "1"
        or os.environ.get("GITHUB_WORKFLOW_REF") != (
            "YouthOpps/data-pipeline/.github/workflows/fetch-hr-study-in-croatia.yml@refs/heads/main"
        )
    ):
        raise AdapterError("Native handoff requires the exact hosted production source", "access")
    grant = workflow_api(f"/issues/comments/{comment_id}")
    statement = "Approved Croatia meeting production handoff " + handoff["approval_scope"]
    if (
        grant.get("id") != comment_id
        or grant.get("user", {}).get("id") != handoff["maintainer_id"]
        or grant.get("user", {}).get("type") != "User"
        or grant.get("issue_url") != _WORKFLOW_GITHUB + "/issues/550"
        or grant.get("html_url") != f"https://github.com/YouthOpps/data-pipeline/issues/550#issuecomment-{comment_id}"
        or not isinstance(grant.get("created_at"), str)
        or grant["created_at"] <= handoff["completed_at"]
        or grant.get("updated_at") != grant["created_at"]
        or statement not in grant.get("body", "").splitlines()
    ):
        raise AdapterError("Exact immutable production handoff grant is unavailable", "access")
    verify_meeting_production_chronology(handoff, grant["created_at"])
    return handoff


def verify_meeting_production_chronology(handoff, granted_at):
    """Require the one normal producer to start after the accepted native job."""
    run_id, attempt = current_run_identity()
    run = workflow_api(f"/actions/runs/{run_id}/attempts/{attempt}")
    jobs = workflow_api(f"/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100")
    head = os.environ.get("GITHUB_SHA")
    if (
        run.get("id") != run_id or run.get("run_attempt") != 1
        or any(run.get(repo, {}).get("full_name") != "YouthOpps/data-pipeline"
               for repo in ("repository", "head_repository"))
        or run.get("workflow_id") != 378390772
        or run.get("path") != ".github/workflows/fetch-hr-study-in-croatia.yml"
        or run.get("head_branch") != "main" or run.get("head_sha") != head
        or run.get("status") != "in_progress"
        or not isinstance(run.get("created_at"), str)
        or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", run["created_at"])
        or run["created_at"] < max(handoff["completed_at"], granted_at)
        or jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1
    ):
        raise AdapterError("Production native handoff chronology differs", "access")
    job = jobs["jobs"][0]
    if (
        type(job.get("id")) is not int or job["id"] <= 0
        or type(job.get("runner_id")) is not int or job["runner_id"] <= 0
        or job.get("conclusion") is not None
        or job.get("run_id") != run_id or job.get("run_attempt") != 1
        or job.get("head_sha") != head or job.get("head_branch") != "main"
        or job.get("name") != "collect" or job.get("status") != "in_progress"
        or not isinstance(job.get("started_at"), str)
        or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", job["started_at"])
        or job["started_at"] < max(handoff["completed_at"], granted_at)
    ):
        raise AdapterError("Production job predates the accepted native owner", "access")


def verified_meeting_native_state():
    """Use the single retired native source-test owner for the first fresh producer."""
    handoff = validate_meeting_native_grant()
    verify_meeting_research_lineage(handoff)
    identity = handoff["identity"]
    run_id, workflow_id = identity["run_id"], identity["workflow_id"]
    run = workflow_api(f"/actions/runs/{run_id}/attempts/1")
    definition = workflow_api(f"/actions/workflows/{workflow_id}")
    history = workflow_api(f"/actions/workflows/{workflow_id}/runs?per_page=100")
    jobs = workflow_api(f"/actions/runs/{run_id}/attempts/1/jobs?per_page=100")
    expected = {
        "id": run_id, "workflow_id": workflow_id, "run_attempt": 1,
        "head_sha": identity["head"], "path": handoff["workflow"],
        "head_branch": identity["ref"].removeprefix("refs/heads/"),
        "status": "completed", "conclusion": "success", "event": "push",
    }
    rows = history.get("workflow_runs", [])
    if (
        definition.get("id") != workflow_id or definition.get("path") != handoff["workflow"]
        or definition.get("state") != "disabled_manually"
        or history.get("total_count") != len(rows) or len(rows) != 1
        or any(item.get(key) != value for item in (run, rows[0]) for key, value in expected.items())
        or any(run.get(role, {}).get("id") != handoff["maintainer_id"] for role in ("actor", "triggering_actor"))
        or any(run.get(repo, {}).get("full_name") != "YouthOpps/data-pipeline"
               for repo in ("repository", "head_repository"))
    ):
        raise AdapterError("Exact retired native workflow lineage differs", "access")
    expected_job = {
        "id": identity["job_id"], "run_id": run_id, "run_attempt": 1, "head_sha": identity["head"],
        "status": "completed", "conclusion": "success", "name": "native",
        "completed_at": handoff["completed_at"],
    }
    if (
        jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1
        or any(jobs["jobs"][0].get(key) != value for key, value in expected_job.items())
    ):
        raise AdapterError("Exact completed native job differs", "access")
    artifact = workflow_api(f"/actions/artifacts/{handoff['artifact_id']}")
    listing = workflow_api(f"/actions/runs/{run_id}/artifacts?per_page=100")
    expected_artifact = {
        "id": handoff["artifact_id"], "name": "croatia550-native-1", "expired": False,
        "size_in_bytes": handoff["archive_bytes"], "digest": handoff["archive_digest"],
    }
    owned = listing.get("artifacts", [])
    if (
        listing.get("total_count") != len(owned) or len(owned) != 1
        or any(item.get(key) != value for item in (artifact, owned[0])
               for key, value in expected_artifact.items())
        or artifact.get("workflow_run", {}).get("id") != run_id
        or artifact["workflow_run"].get("head_sha") != identity["head"]
    ):
        raise AdapterError("Exact native pacing archive ownership differs", "access")
    try:
        raw = owned_archive_bytes(
            artifact["id"], artifact["digest"], byte_limit=handoff["archive_bytes"],
            expected_host=handoff["host"], exact_size=handoff["archive_bytes"],
        )
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            names = archive.namelist()
            expected_members = {"native-evidence.json", "capture.cms"} | {
                f"{label}-{index:02}.json" for label in ("pending", "settled")
                for index in range(1, handoff["physical_opens"] + 1)
            }
            if len(names) != len(expected_members) or set(names) != expected_members:
                raise ValueError("Unexpected native capture members")
            info = archive.getinfo("native-evidence.json")
            if info.file_size > 16384 or info.flag_bits & 1 or info.external_attr >> 16 & 0o170000 == 0o120000:
                raise ValueError("Unexpected native capture evidence entry")
            proof = json.loads(archive.read(info))
        if (
            proof["identity"] != identity or proof["native_complete"] is not True
            or proof["unresolved_attempt"] is not False or proof["failure_type"] is not None
            or proof["unqualified_latest_ack"] is not None
            or proof["physical_opens"] != handoff["physical_opens"]
            or proof["original_test_success"] is not True
            or proof["research_lineage_sha256"] != handoff["research_lineage_sha256"]
            or proof["assessment_sha256"] != handoff["assessment_sha256"]
            or proof["stdout_sha256"] != handoff["stdout_sha256"]
            or proof["consumer_revision"] != handoff["consumer_revision"]
            or proof["raw_count"] != 12 or proof["filtered_count"] != 9
            or proof["capture_sha256"] != handoff["capture_digest"]
        ):
            raise ValueError("Incomplete native capture")
        receipt = proof["qualified_native_ack"]
        raw_state = base64.b64decode(receipt["raw_base64"], validate=True)
        if (len(raw_state) != receipt["bytes"]
                or hashlib.sha256(raw_state).hexdigest() != receipt["sha256"]
                or receipt["sha256"] != handoff["state_digest"]):
            raise ValueError("Native journal receipt bytes differ")
        state = validate_budget(json.loads(raw_state))
        if state != receipt["state"] or state["blocked"] or state != handoff["state"]:
            raise ValueError("Native journal receipt differs")
        state["starts"] = sorted(set(state["starts"] + handoff["actual_starts"]))[-10:]
        return validate_budget(state)
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile):
        raise AdapterError("Invalid native pacing archive or state", "access") from None



def verify_meeting_research_lineage(handoff):
    """Keep both finite research owners retired after their native handback."""
    owners = handoff["research_owners"]
    canonical = json.dumps(owners, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    if hashlib.sha256(canonical).hexdigest() != handoff["research_lineage_sha256"]:
        raise AdapterError("Meeting research lineage differs", "access")
    for held in owners:
        run = workflow_api(f"/actions/runs/{held['run']}")
        definition = workflow_api(f"/actions/workflows/{held['workflow']}")
        history = workflow_api(f"/actions/workflows/{held['workflow']}/runs?per_page=100")
        jobs = workflow_api(f"/actions/runs/{held['run']}/attempts/1/jobs?per_page=100")
        expected = {
            "id": held["run"], "run_attempt": 1, "head_sha": held["head"],
            "workflow_id": held["workflow"], "path": held["workflow_path"],
            "head_branch": held["branch"], "status": "completed",
            "conclusion": held["conclusion"],
        }
        rows = history.get("workflow_runs", [])
        if (
            definition.get("id") != held["workflow"]
            or definition.get("state") != "disabled_manually"
            or definition.get("path") != held["workflow_path"]
            or history.get("total_count") != 1 or len(rows) != 1
            or any(item.get(key) != value for item in (run, rows[0])
                   for key, value in expected.items())
            or any(run.get(role, {}).get("id") != handoff["maintainer_id"]
                   for role in ("actor", "triggering_actor"))
            or any(run.get(repo, {}).get("full_name") != "YouthOpps/data-pipeline"
                   for repo in ("repository", "head_repository"))
            or jobs.get("total_count") != 1 or len(jobs.get("jobs", [])) != 1
        ):
            raise AdapterError("Meeting research owner changed or resumed", "access")
        job = jobs["jobs"][0]
        expected_job = {
            "id": held["job"], "run_id": held["run"], "run_attempt": 1,
            "head_sha": held["head"], "head_branch": held["branch"],
            "name": "research", "status": "completed",
            "conclusion": held["conclusion"], "completed_at": held["job_completed"],
        }
        if any(job.get(key) != value for key, value in expected_job.items()):
            raise AdapterError("Meeting research terminal job changed", "access")

def verify_retired_meeting_executions():
    """Fence retired diagnostics on every collector startup without old artifacts."""
    handoff = _MEETING_NATIVE_HANDOFF
    verify_meeting_research_lineage(handoff)
    identity = handoff["identity"]
    run_id, workflow_id = identity["run_id"], identity["workflow_id"]
    definition = workflow_api(f"/actions/workflows/{workflow_id}")
    run = workflow_api(f"/actions/runs/{run_id}")
    history = workflow_api(f"/actions/workflows/{workflow_id}/runs?per_page=100")
    rows = history.get("workflow_runs", [])
    expected = {
        "id": run_id, "run_attempt": 1, "head_sha": identity["head"],
        "workflow_id": workflow_id, "path": handoff["workflow"],
        "head_branch": identity["ref"].removeprefix("refs/heads/"),
        "status": "completed", "conclusion": "success",
    }
    if (
        definition.get("id") != workflow_id
        or definition.get("state") != "disabled_manually"
        or definition.get("path") != handoff["workflow"]
        or history.get("total_count") != 1 or len(rows) != 1
        or any(item.get(key) != value for item in (run, rows[0])
               for key, value in expected.items())
    ):
        raise AdapterError("Meeting native diagnostic changed or resumed", "access")


def restore_family_artifact():
    global _JOURNAL_BOOTSTRAP_ALLOWED
    global _RESTORED, _STATE_TRUSTED
    if _RESTORED:
        return
    latest = latest_family_run()
    if latest is None:
        raise AdapterError("Mature family history is missing", "access")
    run_id, attempt, source = latest
    expected = _ARTIFACT_NAME + "-" + str(attempt)
    result = workflow_api(f"/actions/runs/{run_id}/artifacts?per_page=100")
    artifacts = result.get("artifacts")
    if (
        not isinstance(artifacts, list)
        or result.get("total_count") != len(artifacts)
        or len(artifacts) > 100
    ):
        raise AdapterError("Incomplete family artifact inventory", "access")
    matches = [a for a in artifacts if a.get("name") == expected]
    if len(matches) != 1 or matches[0].get("expired") is not False:
        raise AdapterError(
            "Newest family pacing artifact missing or expired", "access"
        )
    artifact = matches[0]
    if (
        type(artifact.get("id")) is not int
        or artifact["id"] <= 0
        or artifact.get("workflow_run", {}).get("id") != run_id
        or (
            artifact.get("workflow_run", {}).get("head_sha")
            != _ATTEMPT_HEADS.get((run_id, attempt))
        )
        or ((run_id, attempt) not in _ATTEMPT_HEADS)
        or (
            not re.fullmatch(
                "sha256:[0-9a-f]{64}", artifact.get("digest") or ""
            )
        )
        or (not numeric(artifact.get("size_in_bytes")))
        or (artifact["size_in_bytes"] > 32768)
    ):
        raise AdapterError("Invalid family artifact binding", "access")
    incoming = download_inert_artifact(
        latest, artifact["id"], artifact.get("digest")
    )
    if latest == _PREVIOUS_PRODUCTION_OWNER:
        native = verified_native_state()
        for key in ("not_before", "interval", "page_interval", "rate_failures"):
            incoming[key] = max(incoming[key], native[key])
        for key in ("blocked", "legacy_rate_history_unknown"):
            incoming[key] = incoming[key] or native[key]
        incoming["starts"] = sorted(set(incoming["starts"] + native["starts"]))[-10:]
    if latest == _MEETING_PREVIOUS_PRODUCTION_OWNER:
        native = verified_meeting_native_state()
        for key in ("not_before", "interval", "page_interval", "rate_failures"):
            incoming[key] = max(incoming[key], native[key])
        for key in ("blocked", "legacy_rate_history_unknown"):
            incoming[key] = incoming[key] or native[key]
        incoming["starts"] = sorted(set(incoming["starts"] + native["starts"]))[-10:]
    _JOURNAL_BOOTSTRAP_ALLOWED = (
        _STATE_INITIALIZING
        and not _JOURNAL_SAVE_ATTEMPTED
        and os.environ.get("GITHUB_ACTIONS") == "true"
    )
    with locked_budget():
        local = load_budget()
        now = time.time()
        combined = empty_budget(now)
        combined["not_before"] = max(
            local["not_before"], incoming["not_before"], now + 60
        )
        combined["blocked"] = local["blocked"] or incoming["blocked"]
        combined["interval"] = max(
            local.get("interval", 6), incoming.get("interval", 6), 12.2
        )
        combined["legacy_rate_history_unknown"] = local.get(
            "legacy_rate_history_unknown", True
        ) or incoming.get("legacy_rate_history_unknown", True)
        combined["page_interval"] = max(
            local.get("page_interval", 12),
            incoming.get("page_interval", 12),
            30,
        )
        combined["rate_failures"] = max(
            local.get("rate_failures", 0), incoming.get("rate_failures", 0)
        )
        combined["starts"] = sorted(set(local["starts"] + incoming["starts"]))[
            -10:
        ]
        save_budget(combined)
    _RESTORED, _STATE_TRUSTED = (True, True)


def reject_failed_completion_export(path):
    """Invalidate an owned stale artifact after lost completion persistence."""
    configured = os.environ.get("RUNNER_TEMP", "")
    if not configured or not os.path.isabs(configured):
        raise AdapterError(
            "Explicit runner temporary directory required", "access"
        )
    root = os.path.realpath(configured)
    if os.path.dirname(os.path.abspath(path)) != root:
        raise AdapterError("Unsafe pacing artifact path", "access")
    name = os.path.basename(path)
    parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        directory = os.fstat(parent)
        if (
            directory.st_uid != os.getuid()
            or not stat.S_ISDIR(directory.st_mode)
            or directory.st_mode & 0o022
            or directory.st_mode & 0o700 != 0o700
        ):
            raise AdapterError(
                "Unsafe pacing artifact directory owner", "access"
            )
        existing = None
        try:
            existing = os.open(name, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent)
        except FileNotFoundError:
            pass
        if existing is not None:
            try:
                info = os.fstat(existing)
                if (
                    info.st_uid != os.getuid()
                    or not stat.S_ISREG(info.st_mode)
                    or info.st_mode & 0o077
                    or info.st_nlink != 1
                ):
                    raise AdapterError(
                        "Unsafe existing pacing artifact owner", "access"
                    )
                current = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if (current.st_dev, current.st_ino) != (
                    info.st_dev,
                    info.st_ino,
                ):
                    raise AdapterError(
                        "Pacing artifact identity changed", "access"
                    )
                # Invalidate before unlink: an unlink failure cannot leave a
                # valid stale envelope on a writable, owned artifact inode.
                os.ftruncate(existing, 0)
                os.fsync(existing)
                os.unlink(name, dir_fd=parent)
                os.fsync(parent)
            finally:
                os.close(existing)
        raise AdapterError(
            "Publisher completion gate cannot be exported", "access"
        )
    finally:
        os.close(parent)


def export_family_artifact():
    """Export the unchanged owned envelope under retained journal authority."""
    path = os.environ.get("STUDYINCROATIA_PACING_ARTIFACT_PATH")
    if not path:
        return
    if not _STATE_TRUSTED or _PUBLISHER_GATE_FAILED or _JOURNAL_FATAL:
        journal_invalidate_export()
        return

    def payload():
        run_id, attempt = current_run_identity()
        with locked_budget():
            state = load_budget()
        envelope = {
            "schema": 1,
            "repository": "YouthOpps/data-pipeline",
            "run_id": run_id,
            "run_attempt": attempt,
            "source": SOURCE_ID,
            "state": state,
        }
        return envelope

    journal_export_envelope(
        path,
        payload,
        atomic=False,
        signal=False,
    )


def prepare_collection():
    global _COLLECTION_STARTED, _STATE_TRUSTED, _COLLECTION_LOCK_FD
    global _PAGE_COMPLETED, _PUBLISHER_INTERVAL, _LOCAL_START_VERIFIED
    global _MEETING_START_VERIFIED
    if _JOURNAL_FATAL or _PUBLISHER_GATE_FAILED:
        raise AdapterError("Publisher journal gate is sticky", "access")
    _LOCAL_START_VERIFIED = False
    _MEETING_START_VERIFIED = False
    _COLLECTION_STARTED = time.time()
    budget_file()
    if _COLLECTION_LOCK_FD is None:
        path = os.path.join(os.path.dirname(_STATE_PATH), "collection.lock")
        descriptor = journal_lifecycle_open(path, _STATE_INITIALIZING)
        try:
            journal_descriptor(descriptor, _JOURNAL_ACQUIRED_IDS[descriptor])
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            journal_bind_collection(
                descriptor, _JOURNAL_ACQUIRED_IDS[descriptor]
            )
        except BaseException as error:
            journal_failure()
            with contextlib.suppress(BaseException):
                journal_close_acquired(
                    descriptor, _JOURNAL_ACQUIRED_IDS.get(descriptor)
                )
            if isinstance(error, OSError):
                raise AdapterError(
                    "Another local family collector is active", "access"
                ) from None
            raise
        _COLLECTION_LOCK_FD = descriptor
    restore_family_artifact()
    with locked_budget():
        state = load_budget()
        state["interval"] = max(state.get("interval", 6), 12.2)
        state["page_interval"] = max(state.get("page_interval", 12), 30)
        _PUBLISHER_INTERVAL = max(_PUBLISHER_INTERVAL, state["interval"])
        state["not_before"] = max(state["not_before"], time.time() + 60)
        state["observed_at"] = time.time()
        save_budget(state)
    _PAGE_COMPLETED = time.monotonic()
    _STATE_TRUSTED = True


def wait_inventory_page():
    """Keep every physical inventory hop after the previous completion."""
    with locked_budget():
        interval = max(load_budget().get("page_interval", 30), 30)
    if _PAGE_COMPLETED is not None:
        while True:
            check_deadline()
            wait = _PAGE_COMPLETED + interval - time.monotonic()
            if wait <= 0:
                break
            if wait + 120 > _PHASE_END - time.monotonic():
                raise AdapterError(
                    "Inventory spacing exceeds phase budget", "access"
                )
            time.sleep(wait)


@contextlib.contextmanager
def publisher_attempt(publisher, inventory=False):
    """Retain completion gates around each actual publisher transport."""
    global _PUBLISHER_COMPLETED_MONOTONIC, _PUBLISHER_GATE_FAILED
    global _PAGE_COMPLETED, _LOCAL_START_VERIFIED, _MEETING_START_VERIFIED
    if not publisher:
        yield
        return
    if _COLLECTION_LOCK_FD is None or _PUBLISHER_GATE_FAILED:
        raise AdapterError(
            "Exclusive healthy publisher collector required", "access"
        )
    check_deadline()
    if os.environ.get("GITHUB_ACTIONS") != "true" and not _LOCAL_START_VERIFIED:
        verify_local_workflow_pause()
        _LOCAL_START_VERIFIED = True
    if not _MEETING_START_VERIFIED:
        verify_retired_meeting_executions()
        _MEETING_START_VERIFIED = True
    if (
        _PUBLISHER_COMPLETED_MONOTONIC is not None
        and time.monotonic()
        < _PUBLISHER_COMPLETED_MONOTONIC + _PUBLISHER_INTERVAL
    ):
        raise AdapterError(
            "Publisher physical completion gate not elapsed", "access"
        )
    try:
        yield
    finally:
        primary = sys.exc_info()[1]
        if not _JOURNAL_FATAL:
            try:
                completed = time.monotonic()
                _PUBLISHER_COMPLETED_MONOTONIC = completed
                if inventory:
                    _PAGE_COMPLETED = completed
                _PUBLISHER_GATE_FAILED = True
                with locked_budget():
                    state = load_budget()
                    now = time.time()
                    state["not_before"] = max(
                        state["not_before"],
                        now
                        + max(
                            _PUBLISHER_INTERVAL,
                            state.get("interval", 12.2),
                            12.2,
                        ),
                    )
                    state["observed_at"] = now
                    save_budget(state)
                _PUBLISHER_GATE_FAILED = False
            except BaseException:
                journal_failure()
                if primary is None:
                    raise
        elif primary is None:
            raise AdapterError("Publisher journal gate is sticky", "access")


def retain_rate_limit():
    """Persist a recoverable restriction before consuming a 429 body."""
    with locked_budget():
        state = load_budget()
        count = state.get("rate_failures", 0) + 1
        interval = max(state.get("interval", 6) * 2, 12.2)
        page_interval = max(state.get("page_interval", 12) * 2, 30)
        now = time.time()
        if count > 100 or not numeric(interval) or not numeric(page_interval):
            raise AdapterError("Rate-limit state exceeds safe range", "access")
        state["rate_failures"] = count
        state["interval"] = interval
        state["page_interval"] = page_interval
        state["not_before"] = max(
            state["not_before"],
            now + 1800 * 2 ** (count - 1),
            now + interval,
            now + page_interval,
        )
        state["observed_at"] = now
        save_budget(state)

class RateLimitText(HTMLParser):
    """Read visible primary refusals, excluding unrelated ancillary notices."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.parts, self.stack, self.head_title_parts = [], [], []
        self.head_seen = self.head_allowed = False
        self.title_depth = None
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        # HTML block starts close a paragraph in button scope, including its
        # inline descendants. Keep suppression inherited from outer elements.
        if tag in {
            "address",
            "article",
            "aside",
            "blockquote",
            "center",
            "details",
            "dialog",
            "dir",
            "div",
            "dl",
            "fieldset",
            "figcaption",
            "figure",
            "footer",
            "header",
            "hgroup",
            "main",
            "menu",
            "nav",
            "ol",
            "p",
            "search",
            "section",
            "summary",
            "ul",
            "h1",
            "h2",
            "h3",
            "h4",
            "h5",
            "h6",
            "pre",
            "listing",
            "hr",
        }:
            for index in range(len(self.stack) - 1, -1, -1):
                ancestor = self.stack[index][0]
                if ancestor == "p":
                    del self.stack[index:]
                    break
                if ancestor in {
                    "applet",
                    "button",
                    "caption",
                    "html",
                    "marquee",
                    "object",
                    "table",
                    "td",
                    "template",
                    "th",
                }:
                    break
        values = {}
        for name, value in attrs:
            values.setdefault(name, value)
        style = re.sub(
            r"/\*.*?\*/", "", values.get("style") or "", flags=re.S
        ).lower()
        declarations, priorities = {}, {}
        for declaration in style.split(";"):
            name, separator, value = declaration.partition(":")
            if separator:
                name = name.strip()
                important = bool(re.search(r"!\s*important\s*$", value))
                if priorities.get(name) and not important:
                    continue
                declarations[name] = re.sub(
                    r"\s*!\s*important\s*$", "", value
                ).strip()
                priorities[name] = important
        explicit_suppressed = (
            "hidden" in values
            or (values.get("aria-hidden") or "").strip().lower() == "true"
            or declarations.get("display") == "none"
            or declarations.get("visibility") == "hidden"
        )
        if (
            tag == "head"
            and not self.head_seen
            and all(
                name == "html" and not suppressed and not visibility
                for name, suppressed, visibility in self.stack
            )
        ):
            self.head_seen = True
            self.head_allowed = not explicit_suppressed
        if (
            tag == "title"
            and self.head_allowed
            and self.stack
            and self.stack[-1][0] == "head"
            and not explicit_suppressed
        ):
            self.title_depth = len(self.stack) + 1
        suppressed = (
            tag
            in {
                "head",
                "title",
                "script",
                "style",
                "template",
                "noscript",
                "footer",
                "nav",
                "aside",
            }
            or "hidden" in values
            or (values.get("aria-hidden") or "").strip().lower() == "true"
            or declarations.get("display") == "none"
        )
        inherited = self.stack[-1][1] if self.stack else False
        visibility = self.stack[-1][2] if self.stack else False
        if declarations.get("visibility") == "hidden":
            visibility = True
        elif declarations.get("visibility") == "visible":
            visibility = False
        if tag not in {
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        }:
            self.stack.append((tag, inherited or suppressed, visibility))

    def handle_endtag(self, tag):
        if tag == "title":
            self.title_depth = None
        if tag == "head":
            self.head_allowed = False
        for position in range(len(self.stack) - 1, -1, -1):
            if self.stack[position][0] == tag:
                del self.stack[position:]
                break

    def handle_data(self, value):
        if (
            self.title_depth is not None
            and len(self.stack) == self.title_depth
            and self.stack[-1][0] == "title"
        ):
            self.head_title_parts.append(value)
        if not self.stack or not any(self.stack[-1][1:]):
            self.parts.append(value)

def visible_access_challenge(body, challenge_only=False):
    """Recognize primary HTML refusals, not arbitrary JS/JSON/PDF strings."""
    document = body.decode("utf-8-sig", "replace")
    if not document.lstrip().startswith("<"):
        return False

    class RefusalText(RateLimitText):
        """Retain already-visible headlines as independent refusal evidence."""

        def __init__(self, value):
            self.headlines = []
            self.heading = None
            super().__init__(value)

        def handle_starttag(self, tag, attrs):
            super().handle_starttag(tag, attrs)
            if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
                self.headlines.append([])
                self.heading = (tag, len(self.headlines) - 1)

        def handle_endtag(self, tag):
            super().handle_endtag(tag)
            if self.heading is not None and self.heading[0] == tag:
                self.heading = None

        def handle_data(self, value):
            before = len(self.parts)
            super().handle_data(value)
            if self.heading is not None and len(self.parts) > before:
                self.headlines[self.heading[1]].append(value)

    parser = RefusalText(document)

    # This support instruction describes a possible error, not a refusal.
    # Remove only its own mention; adjacent denials and real HEAD titles stay.
    def without_instruction(parts):
        text = " ".join(" ".join(parts).lower().split())
        return re.sub(
            r"\bif you see access denied\s*,?\s*"
            r"(?:please\s+)?contact support\b",
            " ",
            text,
        )

    units = [parser.parts, parser.head_title_parts] + parser.headlines
    text = " ".join(without_instruction(parts) for parts in units)
    phrases = (
        "verify you are human",
        "verify that you are human",
        "human verification",
        "confirm you are human",
        "confirm that you are human",
        "confirm you are a human",
        "confirm that you are a human",
        "complete a captcha",
        "complete the captcha",
        "enable javascript and cookies to continue",
        "checking your browser",
    )
    if not challenge_only:
        phrases += (
            "access denied",
            "permission denied",
            "request rejected",
            "request denied",
            "request blocked",
            "unusual traffic",
        )
    explicit_title = without_instruction(parser.head_title_parts)
    return any(phrase in text for phrase in phrases) or bool(
        re.search(
            r"just a moment|attention required|access denied|captcha",
            explicit_title,
        )
    )

def retain_publisher_hold():
    """Retain a genuine content refusal without clearing timed restrictions."""
    with locked_budget():
        state = load_budget()
        state["blocked"] = True
        state["observed_at"] = time.time()
        save_budget(state)

def reject_visible_challenge(
    body, headers, *, challenge_only=False, status=None
):
    """Inspect actual HTML, including obvious markup with a wrong MIME."""
    prefix = body[:512].decode("utf-8", "replace")
    obvious_html = re.match(
        r"^[\s\ufeff]*(?:<!doctype\s+html\b|"
        r"<(?:html|head|title|body|main|article|section|div|p|form|h[1-6])"
        r"(?:\s|>))",
        prefix,
        re.I,
    )
    if (
        "html" not in headers.get("Content-Type", "").lower()
        and not obvious_html
    ):
        return
    if visible_access_challenge(body, challenge_only=challenge_only):
        retain_publisher_hold()
        raise AdapterError(
            "Visible publisher challenge or denial", "access", status
        )

def stop_rate_limit(response, *, byte_limit=65536):
    """Stop without reading the received rate-limit body."""
    try:
        raise HeaderRateLimitStop(
            "Publisher stopped: HTTP 429", "access", 429
        )
    finally:
        with locked_budget():
            state = load_budget()
            now = time.time()
            state["not_before"] = max(
                state["not_before"],
                now + state.get("interval", 6),
                now + state.get("page_interval", 12),
            )
            state["observed_at"] = now
            save_budget(state)

def verify_local_workflow_pause(definition=None):
    """Require maintainer coordination before local publisher access."""
    if definition is None:
        definition = workflow_api(
            "/actions/workflows/fetch-" + SOURCE_ID + ".yml"
        )
    if (
        not isinstance(definition, dict)
        or type(definition.get("id")) is not int
        or definition["id"] != _LOCAL_WORKFLOW_ID
        or definition.get("path")
        != ".github/workflows/fetch-" + SOURCE_ID + ".yml"
        or definition.get("state") != "disabled_manually"
    ):
        raise AdapterError(
            "Local collection requires its exact manually paused workflow",
            "access",
        )

def attempt_completion(identity, attempt, head):
    """Use actual exact-attempt job completion, never mutable run updated_at."""
    total, jobs_seen = None, set()
    finished = []
    for page in range(1, 101):
        result = workflow_api(
            f"/actions/runs/{identity}/attempts/{attempt}/jobs"
            f"?per_page=100&page={page}"
        )
        count, jobs = result.get("total_count"), result.get("jobs")
        if (
            type(count) is not int
            or count <= 0
            or not isinstance(jobs, list)
            or len(jobs) > 100
            or total is not None
            and total != count
        ):
            raise ValueError("Incomplete exact-attempt job inventory")
        total = count
        for job in jobs:
            if (
                not isinstance(job, dict)
                or type(job.get("id")) is not int
                or job["id"] <= 0
                or job["id"] in jobs_seen
                or type(job.get("run_id")) is not int
                or job["run_id"] != identity
                or type(job.get("run_attempt")) is not int
                or job["run_attempt"] != attempt
                or job.get("head_sha") != head
                or job.get("head_branch") != "main"
                or job.get("status") != "completed"
            ):
                raise ValueError("Untrusted exact-attempt job")
            jobs_seen.add(job["id"])
            value = datetime.fromisoformat(
                job["completed_at"].replace("Z", "+00:00")
            )
            if value.utcoffset() is None:
                raise ValueError("Missing job completion timezone")
            finished.append(value.timestamp())
        if len(jobs_seen) == total:
            return max(finished)
        if len(jobs_seen) > total or len(jobs) != 100:
            raise ValueError("Truncated exact-attempt job inventory")
    raise ValueError("Exact-attempt job inventory exceeds bound")

def document_root(text, complete=True):
    if complete and not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I
    ):
        raise AdapterError("Incomplete public HTML", "parse")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|"
        r"checking your browser|verify you are human",
        title,
    ):
        raise AdapterError("Publisher access challenge", "access")
    return root


def make_record(
    title,
    url,
    categories,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    now = utc_now()
    return {
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": LANGUAGE,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }


def validate_records(records, *, allow_empty=False):
    """Validate all real records against the source and consumer contracts."""
    if not isinstance(records, list) or (not records and not allow_empty):
        raise AdapterError(
            "Empty or invalid opportunity collection", "validate"
        )
    ids = set()
    for record in records:
        if (
            not isinstance(record, dict)
            or record.get("source") != SOURCE_ID
            or record.get("source_url") != SOURCE_URL
        ):
            raise AdapterError("Record source identity mismatch", "validate")
        for field in (
            "id",
            "title",
            "url",
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
        ):
            if (
                not isinstance(record.get(field), str)
                or not record[field].strip()
            ):
                raise AdapterError(
                    "Missing record field: " + field, "validate"
                )
        if record["id"] in ids:
            raise AdapterError("Duplicate opportunity identifier", "validate")
        ids.add(record["id"])
        url = urllib.parse.urlsplit(record["url"])
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.password
        ):
            raise AdapterError("Unsafe opportunity URL", "validate")
        for field in (
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
            "published_at",
            "deadline",
        ):
            value = record.get(field)
            if field not in record:
                raise AdapterError(
                    "Missing record field: " + field, "validate"
                )
            if value is not None:
                try:
                    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                        if field != "deadline":
                            raise ValueError()
                        datetime.strptime(value, "%Y-%m-%d")
                    elif (
                        datetime.fromisoformat(
                            value.replace("Z", "+00:00")
                        ).tzinfo
                        is None
                    ):
                        raise ValueError()
                except (ValueError, TypeError, AttributeError):
                    raise AdapterError(
                        "Invalid record timestamp: " + field, "validate"
                    )
        for field in ("tags", "host_countries", "eligible_countries"):
            values = record.get(field)
            if not isinstance(values, list) or any(
                not isinstance(value, str) for value in values
            ):
                raise AdapterError("Invalid record list: " + field, "validate")
            if field != "tags" and any(
                not re.fullmatch("[A-Z]{2}", value) for value in values
            ):
                raise AdapterError("Invalid country code", "validate")
        categories = record.get("categories")
        if (
            not isinstance(categories, list)
            or not categories
            or any(value not in CATEGORIES for value in categories)
            or len(set(categories)) != len(categories)
            or record.get("category") != categories[0]
        ):
            raise AdapterError("Invalid opportunity categories", "validate")
        if record.get("kind") not in (
            "opportunity",
            "programme-overview",
            "institutional-grant",
            "unknown",
        ) or record.get("status") not in ("open", "expired", "unknown"):
            raise AdapterError(
                "Invalid opportunity kind or status", "validate"
            )
        summary = record.get("summary")
        if not isinstance(summary, str) or re.search("<[^>]+>", summary):
            raise AdapterError("Invalid plain summary", "validate")
        length = len(summary.encode("utf-16-le")) // 2
        if length > 600:
            raise AdapterError("Invalid plain summary", "validate")
        for field in ("location", "language", "publisher_country"):
            if (
                field not in record
                or record[field] is not None
                and not isinstance(record[field], str)
            ):
                raise AdapterError(
                    "Invalid record field: " + field, "validate"
                )
        if "summary_language" in record and (
            not isinstance(record["summary_language"], str)
            or not re.fullmatch(
                r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*",
                record["summary_language"],
            )
        ):
            raise AdapterError("Invalid summary language", "validate")
        classification = record.get("classification")
        if (
            not isinstance(classification, dict)
            or not isinstance(classification.get("method"), str)
            or classification.get("status") not in ("classified", "unknown")
            or not isinstance(classification.get("evidence"), list)
            or any(
                not isinstance(value, str)
                for value in classification["evidence"]
            )
        ):
            raise AdapterError("Invalid classification evidence", "validate")


def github(method, path, payload=None, missing_ok=False):
    check_deadline()
    token = os.environ.get("DATA_SOURCE_TOKEN", "")
    if not token:
        raise AdapterError("Publication credentials missing", "publish")
    headers = {
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }
    if payload is not None:
        headers["Content-Type"] = "application/json"
    try:
        status, _, body = request_bytes(
            _GITHUB + path,
            method=method,
            headers=headers,
            payload=(
                json.dumps(payload).encode() if payload is not None else None
            ),
        )
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise AdapterError(
            "GitHub connection failed; outcome unconfirmed", "publish"
        ) from error
    if status == 404 and missing_ok:
        return None
    if status not in (200, 201):
        raise AdapterError(
            f"GitHub publication HTTP {status}", "publish", status
        )
    return json.loads(body)


def read_snapshot():
    head = github("GET", "/git/ref/heads/main")["object"]["sha"]
    tree = github("GET", "/git/commits/" + head)["tree"]["sha"]
    files = {}
    for name in ("data.json", "metadata.json"):
        file = github(
            "GET",
            f"/contents/datas/{SOURCE_ID}/{name}?ref={head}",
            missing_ok=True,
        )
        if file is not None and file.get("encoding") == "none":
            sha = file.get("sha", "")
            if not re.fullmatch(r"[0-9a-f]{40}", sha):
                raise AdapterError("Invalid existing blob identity", "publish")
            file = github("GET", "/git/blobs/" + sha)
            if file.get("sha") != sha:
                raise AdapterError(
                    "Existing blob identity mismatch", "publish"
                )
        if file is not None and file.get("encoding") != "base64":
            raise AdapterError(
                "Unsupported existing source file encoding", "publish"
            )
        files[name] = (
            None
            if file is None
            else base64.b64decode(file["content"]).decode("utf-8")
        )
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError(
            "Incomplete remote source snapshot; no files changed", "publish"
        )
    return {"head": head, "tree": tree, "files": files}


def publish_files(snapshot, files):
    expected = snapshot["files"].copy()
    desired = {**expected, **files}
    for attempt in range(3):
        check_deadline()
        candidate = None
        try:
            tree = github(
                "POST",
                "/git/trees",
                {
                    "base_tree": snapshot["tree"],
                    "tree": [
                        {
                            "path": f"datas/{SOURCE_ID}/{name}",
                            "mode": "100644",
                            "type": "blob",
                            "content": text,
                        }
                        for name, text in files.items()
                    ],
                },
            )["sha"]
            candidate = github(
                "POST",
                "/git/commits",
                {
                    "message": f"Update {SOURCE_ID} collection outcome",
                    "tree": tree,
                    "parents": [snapshot["head"]],
                },
            )["sha"]
            github(
                "PATCH",
                "/git/refs/heads/main",
                {"sha": candidate, "force": False},
            )
            return
        except AdapterError:
            latest = read_snapshot()
            if candidate and (
                latest["head"] == candidate or latest["files"] == desired
            ):
                return
            if latest["files"] != expected:
                raise AdapterError(
                    "Source changed concurrently; "
                    "newer remote data was not overwritten",
                    "publish",
                )
            snapshot = latest
            if attempt == 2:
                raise AdapterError(
                    "Publication failed; "
                    "durable remote outcome could not be updated",
                    "publish",
                )


def public_url(value):
    parsed = urllib.parse.urlsplit(value)
    clean = urllib.parse.urlunsplit(parsed._replace(fragment=""))
    allowed = {info["url"] for info in INPUTS.values()} | {
        "https://www.studyincroatia.hr/robots.txt"
    } | _NEWS_EDITORIAL_URLS
    if (
        clean not in allowed
        or parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.port
    ):
        raise AdapterError("Unreviewed public source route", "access")
    return clean


def institutional_about(root, links):
    """Validate the portal identity separately from programme content."""
    main = one(nodes(root, "main"), "portal identity main")
    footer = one(nodes(root, "footer"), "portal identity footer")
    heading = one(nodes(main, "h1"), "portal identity heading").text().casefold()
    text = main.text()
    authority = re.search(
        r"\bagency for mobility and (?:european (?:union )?|eu )programmes\b", text, re.I
    )
    canonical = [url for tag, rel, url in links if tag == "link" and rel == "canonical"]
    about = INPUTS["about"]["url"]
    current_path = urllib.parse.urlsplit(about).path
    self_link = (current_path, "about us") in home_anchors(root)
    if canonical:
        identity = len(canonical) == 1 and canonical[0] in {
            about, about.rstrip("/"), current_path, current_path.rstrip("/"),
        }
        if self_link and canonical in (["/about-us-39/"], [SOURCE_URL + "about-us-39/"]):
            identity = True
    else:
        # read_input admits only this exact URL and rejects redirects.
        identity = self_link
    reviewed = {path for path, _ in HOME_ANCHORS}
    external = set()
    roles = set()
    for tag, rel, href in links:
        if tag == "link":
            if rel == "preconnect":
                resource = urllib.parse.urlsplit(href)
                if (resource.scheme == "https" and resource.netloc
                        and not resource.username and not resource.password
                        and resource.path in {"", "/"} and not resource.query
                        and not resource.fragment):
                    continue
            if rel not in HOME_HEAD_LINK_ROLES and not (
                rel == "alternate" and href == INPUTS["about"]["url"]
            ):
                roles.add(rel if re.fullmatch(r"[a-z -]{1,48}", rel) else "unknown")
            continue
        route = href[len(SOURCE_URL) - 1:] if href.startswith(SOURCE_URL) else href
        # References identify the agency and are never requested.
        target = urllib.parse.urlsplit(href)
        if (target.scheme == "https" and target.netloc == "www.ampeu.hr"
                and re.fullmatch(r"/(?:en/?)?", target.path)
                and not target.query and not target.fragment):
            continue
        if (target.scheme == "mailto" and not target.netloc and not target.query
                and not target.fragment
                and re.fullmatch(r"[a-z0-9_.+-]+@[a-z0-9.-]+\.hr", target.path, re.I)):
            continue
        if route not in reviewed:
            external.add(route)
    if (
        len(links) != 57 or not identity
        or heading != "about us" or not authority or "study in croatia" not in text.casefold()
        or not HOME_POLICY_ANCHORS <= home_anchors(footer)
        or any(nodes(root, tag) for tag in ("base", "form", "area", "object", "embed", "iframe"))
        or NEWS_ACCESS_NOTICE.search(root.text()) or HOME_MATERIAL_COPY.search(text)
        or NEWS_CALL_SIGNAL.search(text) or re.search(r"\b20[0-9]{2}\b", root.text())
        or external or roles
    ):
        print("Portal identity checks:", json.dumps({
            "authority": bool(authority), "heading": heading == "about us",
            "canonical": canonical == [INPUTS["about"]["url"]],
            "canonical_count": len(canonical),
            "canonical_origins": [urllib.parse.urlsplit(url).hostname
                                  for url in canonical[:2]],
            "contact_domains": sorted({
                urllib.parse.urlsplit(url).path.split("@")[-1].lower()
                for url in external if url.startswith("mailto:")
                and re.fullmatch(r"[a-z0-9.-]{1,70}",
                                 urllib.parse.urlsplit(url).path.split("@")[-1], re.I)
                and "@" in urllib.parse.urlsplit(url).path
            }),
            "self_link": self_link,
            "canonical_routes": [urllib.parse.urlsplit(url).path
                                 for url in canonical[:2]
                                 if re.fullmatch(r"/[a-z0-9/-]{0,88}",
                                                 urllib.parse.urlsplit(url).path)],
            "resource_schemes": sorted({
                urllib.parse.urlsplit(url).scheme[:12]
                for tag, rel, url in links if tag == "link" and rel == "preconnect"
            }),
            "other_schemes": sorted({
                urllib.parse.urlsplit(url).scheme[:12] for url in external
            }),
            "agency_paths": sorted({
                urllib.parse.urlsplit(url).path for url in external
                if url.startswith("https://www.ampeu.hr/")
                and re.fullmatch(r"/[a-z0-9/-]{0,88}", urllib.parse.urlsplit(url).path)
            }),
            "policy": HOME_POLICY_ANCHORS <= home_anchors(footer),
            "unreviewed_routes": len(external),
            "resource_roles": sorted(roles)[:8],
            "other_hosts": sorted({
                (urllib.parse.urlsplit(href).hostname or "unknown")[:80]
                for href in external if href.startswith("https://")
            })[:8],
            "other_paths": sorted({
                path for path in external if re.fullmatch(r"/[a-z0-9/-]{1,88}", path)
            })[:8],
            "portal": "study in croatia" in text.casefold(),
            "interactive": any(nodes(root, tag) for tag in (
                "base", "form", "area", "object", "embed", "iframe"
            )),
            "material": bool(HOME_MATERIAL_COPY.search(text) or NEWS_CALL_SIGNAL.search(text)),
        }), file=sys.stderr)
        return False
    return True


def about_fingerprint(text, links, root=None):
    """Allow equivalent typography only against the existing full-page review."""
    expected = INPUTS["about"]["sha256"]
    formatted = unicodedata.normalize("NFC", text).replace("\u00ad", "")
    formatted = re.sub(r" (?=[,.;:!?](?:\s|$))", "", formatted)
    for candidate in (text, formatted):
        facts = json.dumps({"text": candidate, "links": links},
                           ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(facts.encode()).hexdigest()
        if digest == expected:
            return digest
    if root is not None and institutional_about(root, links):
        return (INPUTS["about"]["url"], "institutional-identity")
    print("Croatia identity page review:", json.dumps({
        "text_length": len(text),
        "links": len(links),
        "years": sorted(set(re.findall(r"\b20[0-9]{2}\b", text)))[:8],
        "call_signal": bool(re.search(
            r"\b(?:apply now|application deadline|call for applications)\b", text, re.I
        )),
    }), file=sys.stderr)
    raise AdapterError("Reviewed source facts/frontier changed: about", "parse")


def equivalent_article_digest(text, links, key):
    """Reconstruct only equivalent self links and optional resource hints."""
    def digest(entries):
        facts = json.dumps({"text": text, "links": sorted(entries)},
                           ensure_ascii=False, separators=(",", ":"))
        return hashlib.sha256(facts.encode()).hexdigest()

    original = digest(links)
    expected = INPUTS[key]["sha256"]
    if original == expected:
        return original
    self_url = INPUTS[key]["url"]
    path = urllib.parse.urlsplit(self_url).path
    short = "/" + path.rstrip("/").rsplit("/", 1)[-1] + "/"
    aliases = {self_url, path, short, SOURCE_URL.rstrip("/") + short}
    aliases |= {url.rstrip("/") for url in aliases}
    canonical = [url for tag, rel, url in links if tag == "link" and rel == "canonical"]
    if len(canonical) != 1 or canonical[0] not in aliases:
        return original
    hints = set()
    for tag, rel, url in links:
        if tag != "link" or rel != "preconnect":
            continue
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme == "https" and parsed.netloc and not parsed.username
                and not parsed.password and parsed.path in {"", "/"}
                and not parsed.query and not parsed.fragment):
            hints.add((tag, rel, url))
    fixed = set(links) - {("link", "canonical", canonical[0])}
    for remaining in (fixed, fixed - hints):
        for alias in aliases:
            if digest(remaining | {("link", "canonical", alias)}) == expected:
                return expected
    return original


def html_fingerprint(body, key=None):
    """Guard all material prose and literal links, excluding reviewed chrome."""
    root = document_root(body.decode("utf-8", "strict"))
    # Retain literal destinations even inside the reviewed trivia sidebar.
    links = sorted({
        (node.tag, node.attrs.get("rel", ""), node.attrs["href"])
        for tag in ("a", "link") for node in nodes(root, tag)
        if node.attrs.get("href")
    })
    sidebars = nodes(root, "div", "DidYouKnowCnt")
    expected = SIDEBAR_COUNTS[key]
    if len(sidebars) != expected or any(
        node.attrs != {"class": "DidYouKnowCnt"} for node in sidebars
    ):
        raise AdapterError("Changed reviewed sidebar structure: " + key, "parse")
    for node in sidebars:
        if any(node in list(main.walk()) for main in root.walk()
               if main.attrs.get("id") == "main"):
            raise AdapterError("Trivia sidebar moved into material content", "parse")
        children = [child for child in node.children if isinstance(child, Node)]
        classes = ("DidYouKnowNaslov", "DidYouKnowSlika", "DidYouKnowTekst")
        if (len(children) != 3
                or any(child.tag != "div" or child.attrs != {"class": value}
                       for child, value in zip(children, classes))
                or children[0].text() != "Did You Know"):
            raise AdapterError("Changed reviewed trivia sidebar shape", "parse")
        node.children = ["reviewed-nonmaterial-random-sidebar"]
    dates = nodes(root, "div", "NewsOsobnaDatum")
    if key in NEWS_LEAF_KEYS:
        if len(dates) != 1 or dates[0].attrs != {"class": "NewsOsobnaDatum"}:
            raise AdapterError("Changed news display-date structure: " + key, "parse")
        node = dates[0]
        if len(node.children) != 1 or not isinstance(node.children[0], str):
            raise AdapterError("Changed plain news display date: " + key, "parse")
        try:
            datetime.strptime(node.text(), "%d %B %Y")
        except ValueError:
            raise AdapterError("Invalid news display date: " + key, "parse") from None
        node.children = ["reviewed-dynamic-news-display-date"]
    elif dates:
        raise AdapterError("Unexpected news display date: " + key, "parse")
    if key == "about":
        return about_fingerprint(root.text(), links, root)
    return equivalent_article_digest(root.text(), links, key)


def home_anchors(node):
    """Return the labelled destinations without desktop/mobile duplication."""
    return frozenset(
        (
            link.attrs["href"][len(SOURCE_URL) - 1:]
            if link.attrs["href"].startswith(SOURCE_URL) else link.attrs["href"],
            link.text().casefold(),
        )
        for link in nodes(node, "a") if link.attrs.get("href")
    )


def home_unlinked_text(node, promotional):
    if node in promotional or node.tag in {"a", "script", "style"}:
        return ""
    parts = [
        home_unlinked_text(child, promotional) if isinstance(child, Node) else child
        for child in node.children
    ]
    return " ".join(" ".join(parts).split())


def home_children(node):
    """Separate visual elements from unexpected free text in a media widget."""
    if any(isinstance(child, str) and child.strip() for child in node.children):
        raise AdapterError("Changed Study in Croatia homepage promotional structure", "parse")
    return [child for child in node.children if isinstance(child, Node)]


def home_promotional_copy(main):
    """Identify the reviewed introduction and paired YouTube captions."""
    intro = one(nodes(main, "div", "NaslovnaUvodCnt"), "homepage introduction")
    lead = one(nodes(intro, "div", "NaslovnaLead"), "homepage lead")
    video = one(nodes(main, "div", "NaslovnaVideoSekcijaCnt"), "homepage video section")
    if intro not in home_children(main) or video not in home_children(main):
        raise AdapterError("Changed Study in Croatia homepage promotional placement", "parse")
    paragraphs = home_children(lead)
    cards = home_children(video)
    if not paragraphs or not cards:
        raise AdapterError("Missing Study in Croatia homepage promotional content", "parse")
    allowed = set(paragraphs)
    frames = set()
    for card in cards:
        children = home_children(card)
        if (
            card.tag != "div" or card.attrs.get("class") != "NaslovnaVideoCnt"
            or len(children) != 2
            or [child.attrs.get("class") for child in children] != ["NaslovnaVideo", "NaslovnaVideoTekst"]
            or any(child.tag != "div" for child in children)
        ):
            raise AdapterError("Changed Study in Croatia homepage video card", "parse")
        frame = one(home_children(children[0]), "homepage video frame")
        caption = one(home_children(children[1]), "homepage video caption")
        if (
            frame.tag != "iframe" or frame.text()
            or not re.fullmatch(r"https://www\.youtube\.com/embed/[A-Za-z0-9_-]{11}",
                                frame.attrs.get("src", ""))
            or " ".join(frame.attrs.get("title", "").split()) != caption.text()
        ):
            raise AdapterError("Changed Study in Croatia homepage video embed", "parse")
        frames.add(frame)
        allowed.add(caption)
    if any(
        node.tag != "p" or not node.text() or HOME_MATERIAL_COPY.search(node.text())
        or any(child.tag not in {"p", "em", "strong", "span"} for child in node.walk())
        for node in allowed
    ):
        raise AdapterError("Changed Study in Croatia homepage access or opportunity text", "parse")
    return allowed, frames


def homepage_resource(node):
    """Preconnect is an inert origin hint. Do not follow it."""
    role = node.attrs.get("rel")
    if role != "preconnect":
        return role in HOME_HEAD_LINK_ROLES
    target = urllib.parse.urlsplit(node.attrs.get("href", ""))
    return bool(target.scheme == "https" and target.hostname
                and target.username is None and target.password is None
                and target.path in {"", "/"} and not target.query and not target.fragment)


def reviewed_home_routes(frontier):
    """Keep labelled navigation exact and recognize only inert footer links."""
    agency = "https://en.ampeu.hr/"
    ministry = "https://mzo.gov.hr/en"
    aliases = {
        "https://www.ampeu.hr/": agency,
        "https://www.ampeu.hr/en": agency,
        "https://www.ampeu.hr/en/": agency,
        "https://mzom.gov.hr/en": ministry,
        "https://mzo.gov.hr/en/": ministry,
        "https://www.instagram.com/studyincroatia/":
            "https://www.instagram.com/studyincroatia/?hl=hr",
        "https://www.facebook.com/study.in.croatia":
            "https://www.facebook.com/study.in.croatia/",
    }
    return frozenset((aliases.get(url, url) if not label else url, label)
                     for url, label in frontier)


def home_frontier(body):
    """Review the landing routes and policy links without pinning asset builds."""
    root = document_root(body.decode("utf-8", "strict"))
    head = one(nodes(root, "head"), "homepage head")
    content = one(nodes(root, "body"), "homepage body")
    main = one(nodes(content, "main"), "homepage main")
    footer = one(nodes(content, "footer"), "homepage footer")
    head_links = set(nodes(head, "link"))
    canonical = [link.attrs.get("href") for link in head_links
                 if link.attrs.get("rel") == "canonical"]
    if (
        canonical != [SOURCE_URL]
        or one(nodes(head, "title"), "homepage title").text() != "Study in Croatia"
        or main.attrs.get("id") != "main"
        or one(nodes(main, "h1"), "homepage heading").text() != "Study in Croatia"
        or any(nodes(root, tag) for tag in ("base", "form", "area", "object", "embed"))
        or set(nodes(root, "link")) != head_links
        or any(not homepage_resource(link) for link in head_links)
        or set(nodes(root, "a")) != set(nodes(content, "a"))
        or any(not link.attrs.get("href") for link in nodes(content, "a"))
        or nodes(root, "div", "DidYouKnowCnt") or nodes(root, "div", "NewsOsobnaDatum")
    ):
        raise AdapterError("Changed Study in Croatia homepage identity or link structure", "parse")
    if home_anchors(main) != HOME_MAIN_ANCHORS or not HOME_POLICY_ANCHORS <= home_anchors(footer):
        raise AdapterError("Changed Study in Croatia homepage entry points or policy links", "parse")
    promotional, frames = home_promotional_copy(main)
    frontier = reviewed_home_routes(home_anchors(root))
    notices = home_unlinked_text(content, promotional)
    complete_frames = set(nodes(root, "iframe")) == frames
    if (
        not complete_frames or notices != "Study in Croatia"
        or frontier != HOME_ANCHORS
    ):
        added = frontier - HOME_ANCHORS
        print("Croatia landing page review:", json.dumps({
            "frames": complete_frames, "notice_length": len(notices),
            "unexpected_notice": notices != "Study in Croatia",
            "material": bool(HOME_MATERIAL_COPY.search(notices)),
            "removed": sorted(path for path, _ in HOME_ANCHORS - frontier)[:8],
            "added_count": len(added),
            "labelled": sum(bool(label) for _, label in added),
            "new_paths": sorted(path for path, _ in added
                                if re.fullmatch(r"/[a-z0-9/-]{0,80}", path))[:8],
            "new_hosts": sorted(set(
                parsed.hostname for path, _ in added
                if (parsed := urllib.parse.urlsplit(path)).scheme == "https"
                and re.fullmatch(r"[a-z0-9.-]{1,80}", parsed.hostname or "")
            ))[:8],
        }), file=sys.stderr)
        raise AdapterError("Changed Study in Croatia homepage notices or reviewed frontier", "parse")
    return frontier


def news_document(body):
    root = document_root(body.decode("utf-8", "strict"))
    footer = one(nodes(root, "footer"), "news policy footer")
    routes = {link.attrs.get("href") for link in nodes(footer, "a")}
    labels = [link.text() for link in nodes(footer, "a") if link.attrs.get("href") not in NEWS_POLICY_LINKS]
    if (
        not NEWS_POLICY_LINKS <= routes or NEWS_ACCESS_NOTICE.search(root.text())
        or any(re.search(
            r"\b(?:terms of (?:use|service)|terms and conditions|access policy|data reuse|copyright policy)\b",
            name, re.I,
        ) for name in labels)
    ):
        raise AdapterError("News access notice or policy route requires renewed review", "access")
    return root


def news_inventory(body, key, *, static_only=False):
    """Return a verified archive page with each current card classified."""
    root = news_document(body)
    url = INPUTS[key]["url"]
    main = one(nodes(root, "main"), "news main")
    title = one(nodes(main, "h1"), "news heading")
    listing = one(nodes(main, "div", "NewsSadrzajCnt"), "news listing")
    pager = one(nodes(listing, "div", "paginacijaCnt"), "news pagination")
    if title.text() != "News & Events" or listing.attrs.get("id") != "main":
        raise AdapterError("Unrecognized news listing structure", "parse")
    navigation = nodes(pager, "a")
    numbered = [link for link in navigation if link.text().isdigit()]
    pages = []
    active = []
    for link in numbered:
        target = NEWS_PAGE_PATH.fullmatch(link.attrs.get("href", ""))
        if target is None or int(link.text()) != int(target[1]) + 1:
            raise AdapterError("Archive page number or target differs", "parse")
        number = int(target[1])
        pages.append(number)
        if "active" in link.attrs.get("class", "").split():
            active.append(number)
    current = int(urllib.parse.urlsplit(url).query.removeprefix("page=") or "0")
    if pages != list(range(len(NEWS_INVENTORY))) or active != [current]:
        raise AdapterError("Archive pagination or default route requires review", "parse")
    previous = f"/news/?page={current - 1}" if current else "#"
    following = f"/news/?page={current + 1}" if current + 1 < len(pages) else "#"
    if (
        len(navigation) != len(numbered) + 2
        or navigation[1:-1] != numbered
        or navigation[0].attrs.get("href") != previous
        or navigation[-1].attrs.get("href") != following
    ):
        raise AdapterError("Archive pagination boundaries require review", "parse")
    known = {urllib.parse.urlsplit(INPUTS[key]["url"]).path for key in NEWS_LEAF_KEYS}
    rows = []
    for card in nodes(listing, "a"):
        if card in navigation:
            continue
        route = card.attrs.get("href", "")
        if NEWS_ARTICLE_PATH.fullmatch(route) is None:
            raise AdapterError("Unreviewed news card link shape", "parse")
        values = [
            one(nodes(card, "div", cls), f"news card {cls}").text()
            for cls in ("NewsLinkNaslov", "NewsLinkDatum", "NewsLinkTekst")
        ]
        headline, displayed_date, synopsis = values
        if not headline or not synopsis:
            raise AdapterError("Incomplete news card", "parse")
        try:
            date = datetime.strptime(displayed_date, "%d %B %Y").date().isoformat()
        except ValueError:
            raise AdapterError("Invalid news publication date", "parse") from None
        if route not in known:
            if NEWS_CALL_SIGNAL.search(f"{headline} {synopsis}"):
                raise AdapterError("Unreviewed news article: " + route, "parse")
            if not NEWS_EDITORIAL.search(headline):
                if not NEWS_INSTITUTIONAL_MEETING.fullmatch(headline):
                    raise AdapterError("Unreviewed news article: " + route, "parse")
                if static_only:
                    raise AdapterError("Meeting review deferred after changed input", "parse")
                verify_institutional_meeting(route, headline)
        rows.append((route, date))
    if not rows:
        raise AdapterError("Empty news archive page", "parse")
    return tuple(rows)


def verify_institutional_meeting(route, headline):
    """Exclude a meeting recap only after checking its complete material body."""
    if (NEWS_ARTICLE_PATH.fullmatch(route) is None
            or not NEWS_INSTITUTIONAL_MEETING.fullmatch(headline)):
        raise AdapterError("Unreviewed institutional news route", "parse")
    url = SOURCE_URL.rstrip("/") + route
    if url in _NEWS_EDITORIAL_URLS:
        raise AdapterError("Institutional news retrieval reentered", "access")
    _NEWS_EDITORIAL_URLS.add(url)
    try:
        _, _, body = fetch_public(url)
    finally:
        _NEWS_EDITORIAL_URLS.discard(url)
    root = news_document(body)
    main = one(nodes(root, "main"), "institutional news main")
    article = one(nodes(main, "div", "NewsOsobnaSadrzaj"), "institutional article")
    title = one(nodes(article, "h2"), "institutional article title")
    date = one(nodes(article, "div", "NewsOsobnaDatum"), "institutional article date")
    content = one(nodes(article, "div", "CmsTekst"), "institutional article content")
    try:
        datetime.strptime(date.text(), "%d %B %Y")
    except ValueError:
        raise AdapterError("Invalid institutional article date", "parse") from None
    material = content.text()
    if (
        article.attrs.get("id") != "main"
        or title.text() != headline
        or date.attrs != {"class": "NewsOsobnaDatum"}
        or len(date.children) != 1 or not isinstance(date.children[0], str)
        or not re.search(r"\bnational meeting\b.*?\bwas held on\b", material, re.I)
        or not re.search(r"\brepresentatives of [1-9][0-9]* higher education institutions\b",
                         material, re.I)
        or NEWS_MEETING_CALL_SIGNAL.search(material)
        or any(nodes(content, tag) for tag in
               ("a", "form", "input", "button", "iframe", "object", "embed", "video"))
        or any(NEWS_MEETING_CALL_SIGNAL.search(image.attrs.get("alt", ""))
               for image in nodes(content, "img"))
    ):
        raise AdapterError("Institutional news is not a complete reviewed recap: " + route,
                           "parse")


def validate_news_inventory(pages):
    """Require complete, non-overlapping and chronological archive pages."""
    if any(not pages[key] for key in NEWS_INVENTORY):
        raise AdapterError("Incomplete nonempty news archive", "parse")
    rows = [row for key in NEWS_INVENTORY for row in pages[key]]
    routes = {route for route, _ in rows}
    dates = [date for _, date in rows]
    if len(routes) != len(rows) or dates != sorted(dates, reverse=True):
        raise AdapterError("News archive duplication or chronology differs", "parse")


POLICY_PAGES = ("cookies", "disclaimer", "privacy")

POLICY_RISK = re.compile(
    r"\b(?:robots?|bots?|crawlers?|crawl(?:ing)?|spiders?|scrap(?:e|ers?|ing)|"
    r"automated (?:means|tools?|use|systems?|processes?)|machine.readable|"
    r"harvest(?:ing)?|data mining|text mining|bulk (?:use|access|downloads?)|"
    r"republication|redistribut\w*|reproduc\w*|copying|re[- ]?use|"
    r"resale|commercial (?:use|purposes?)|(?:extract|download|copy) (?:any|the) content|"
    r"terms (?:of (?:use|service)|and conditions)|prior written (?:consent|permission)|"
    r"prohibited|forbidden|may not (?:access|copy|use|collect)|"
    r"access (?:denied|blocked)|licen[cs]ing|database rights?)\b", re.I
)


def policy_identity(body, key, digest):
    """Check policy purpose, route identity and material restrictions independently."""
    root = news_document(body)
    main = one(nodes(root, "main"), "policy main")
    footer = one(nodes(root, "footer"), "policy footer")
    portal = one(nodes(root, "title"), "policy title").text().casefold()
    heading = " ".join(node.text() for node in nodes(main, "h1")).casefold()
    text = main.text().casefold()
    expected = INPUTS[key]["url"]
    path = urllib.parse.urlsplit(expected).path
    short = "/" + path.rstrip("/").rsplit("/", 1)[-1] + "/"
    canonical = [node.attrs.get("href") for node in nodes(root, "link")
                 if node.attrs.get("rel") == "canonical"]
    aliases = {expected, path, short, SOURCE_URL.rstrip("/") + short}
    aliases |= {url.rstrip("/") for url in aliases}
    denied = sorted(set(match[0].lower() for match in POLICY_RISK.finditer(root.text())))
    errors = re.compile(r"\b(?:404|page not found|page (?:does not|doesn.t) exist)\b")
    missing_notice = (
        key == "disclaimer"
        and digest == "f9ada4419de6d2960835aba82353f496d926229d63e68e7eddb28f3363395b76"
        and "not found" in text and "disclaimer" not in text
        and len(text) <= 500 and public_hosts(main) == ["www.studyincroatia.hr"]
        and len(HOME_ANCHORS & home_anchors(root)) == 52
    )
    if key == "disclaimer":
        # A real disclaimer replacing the observed missing page requires review.
        subject = bool(
            (missing_notice or (
                errors.search(heading + " " + portal)
                and errors.search(text) and len(text) <= 1000
            ))
            and not re.search(r"\b(?:disclaims?|liability|copyright|rights reserved)\b", text)
        )
    elif key == "cookies":
        subject = ("cookie" in heading and text.count("cookie") >= 5
                   and "browser" in text and len(text) >= 500)
    elif key == "privacy":
        subject = ("privacy" in heading and "personal data" in text
                   and "processing" in text and len(text) >= 500)
    else:
        raise AdapterError("Unexpected policy role", "parse")
    # A title may identify the policy itself rather than the parent site.
    # Require portal navigation as well as a matching role in that case.
    role_title = {
        "cookies": "cookie" in portal,
        "privacy": "privacy" in portal,
        "disclaimer": missing_notice or bool(errors.search(portal)) or "disclaimer" in portal,
    }[key]
    verified_links = HOME_ANCHORS & home_anchors(root)
    checks = {
        "subject": subject,
        "portal": "study in croatia" in portal or (role_title and len(verified_links) >= 20),
        "canonical": len(canonical) == 1 and canonical[0] in aliases,
        "footer": HOME_POLICY_ANCHORS <= home_anchors(footer),
        "static": not any(nodes(root, tag) for tag in (
            "base", "form", "area", "object", "embed", "iframe"
        )),
        "no_calls": not NEWS_CALL_SIGNAL.search(text),
        "no_restrictions": not denied,
    }
    print("Croatia policy checks:", json.dumps({
        "key": key, "digest": digest, "checks": checks,
        "markers": denied[:12], "main_length": len(text),
        "canonical_count": len(canonical),
        "explicit_404": bool(errors.search(heading + " " + portal)),
        "policy_title": role_title, "known_navigation": len(verified_links),
        "title_404": bool(errors.search(portal)), "text_404": bool(errors.search(text)),
        "topics": [term for term in (
            "personal data", "cookies", "browser", "data protection", "processing",
            "privacy", "404", "not found", "disclaimer", "accessibility"
        ) if term in text],
        "link_hosts": public_hosts(main),
    }), file=sys.stderr)
    if not all(checks.values()):
        raise AdapterError("Review Croatia policy evidence: " + key, "access")
    return expected, "verified-policy"


def public_hosts(main):
    """Report hostname identifiers only, never email, paths or query values."""
    hosts = set()
    for link in nodes(main, "a"):
        target = urllib.parse.urlsplit(link.attrs.get("href", ""))
        if target.scheme in {"http", "https"} and re.fullmatch(
            r"[a-z0-9.-]{1,80}", target.hostname or ""
        ):
            hosts.add(target.hostname)
    return sorted(hosts)[:20]


def article_evidence(root, main, key):
    """Summarize the known programme fields without printing publisher prose."""
    for node in nodes(root, "div", "NewsOsobnaDatum"):
        node.children = []
    for node in nodes(root, "div", "DidYouKnowCnt"):
        node.children = []
    text = main.text().casefold()
    lexical = re.sub(r"[\W_]+", " ", text)
    terms = (
        "accredited", "public", "teachers", "research", "foreign", "july", "august",
        "october", "september", "before", "mobility", "bilateral", "summer", "tuition",
        "north macedonia", "citizens", "domestic", "advanced", "erasmus", "ceepus",
        "freemover", "network", "traineeship", "semester", "agreement", "living abroad",
        "full time", "monthly", "months", "electronic", "paper", "beginner", "rijeka",
        "online", "heritage", "mathematics", "second", "passport", "motivation", "cv",
        "b2", "interview", "payment", "dentistry", "dental", "entrance", "biology",
        "physics", "chemistry", "enrolment", "application", "deadline", "extension",
        "postponed", "cancelled", "reopened", "amended", "withdrawn", "expired",
    )
    return {
        "dates": sorted(set(re.findall(
            r"\b[0-3]?\d(?:st|nd|rd|th)?\.? (?:january|february|march|april|may|june|"
            r"july|august|september|october|november|december)(?:,? 20\d\d)?\b", text
        )))[:24],
        "terms": [term for term in terms if " " + term + " " in " " + lexical + " "],
        "quantities": [value for value in ("24", "35", "40", "120", "175", "2000")
                       if re.search(r"\b" + value + r"\b", text)],
        "known_titles": [
            re.sub(r"[\W_]+", " ", row["title"].casefold()).strip() in lexical
            for row in PROFILES if row["url"] == INPUTS[key]["url"]
        ],
        "link_hosts": public_hosts(main),
    }


class ChangedArticle(AdapterError):
    """Only an already assessed, non-policy article has changed."""


def report_article_change(body, key, digest):
    """Emit structural facts only. Never accept a digest observed in this run."""
    root = news_document(body)
    main = one(nodes(root, "main"), "changed article main")
    text = main.text()
    print("Changed Croatia article:", json.dumps({
        "evidence": article_evidence(root, main, key),
        "key": key,
        "digest": digest,
        "article_length": len(text),
        "years": sorted(set(re.findall(r"\b20[0-9]{2}\b", text)))[:12],
        "call_signal": bool(NEWS_CALL_SIGNAL.search(text)),
        "main_links": len(nodes(main, "a")),
        "link_roles": sorted({
            role for link in nodes(root, "link")
            if re.fullmatch(r"[a-z -]{1,48}", role := link.attrs.get("rel", ""))
        })[:16],
        "canonical_match": [
            node.attrs.get("href") for node in nodes(root, "link")
            if node.attrs.get("rel") == "canonical"
        ] == [INPUTS[key]["url"]],
    }), file=sys.stderr)


def read_input(key, *, static_only=False):
    info = INPUTS[key]
    try:
        status, headers, body = (
            fetch_inventory_page(fetch_public, info["url"])
            if key in NEWS_INVENTORY
            else fetch_public(info["url"])
        )
    except AdapterError as error:
        raise AdapterError(
            "Required publisher input " + key + ": " + safe_error(error),
            error.stage,
            error.status,
        ) from None
    if key == "home":
        return home_frontier(body)
    if key in NEWS_INVENTORY:
        return news_inventory(body, key, static_only=static_only)
    if info["format"] == "html":
        digest = html_fingerprint(body, key)
    else:
        if info["format"] == "pdf" and not body.startswith(b"%PDF-"):
            raise AdapterError("Invalid material document: " + key, "parse")
        digest = hashlib.sha256(body).hexdigest()
    if key == "about" and digest == (info["url"], "institutional-identity"):
        return digest
    if digest != info["sha256"]:
        if key in POLICY_PAGES:
            return policy_identity(body, key, digest)
        if info["format"] == "html":
            report_article_change(body, key, digest)
            if key not in POLICY_PAGES and key != "about":
                raise ChangedArticle("Changed Croatia article: " + key, "parse")
        raise AdapterError(
            "Reviewed source facts/frontier changed: " + key, "parse"
        )
    return digest


def read_pages():
    """Check policy first and reconcile the existing routes at most once."""
    required = ("about", *POLICY_PAGES, "home")
    pages = {key: read_input(key) for key in required}
    changed = []
    for key in INPUTS:
        if key in required:
            continue
        try:
            pages[key] = read_input(key, static_only=bool(changed))
        except ChangedArticle:
            changed.append(key)
    if changed:
        raise AdapterError("Changed Croatia articles: " + ", ".join(changed), "parse")
    return pages


def parse_inventory(pages):
    if (
        set(pages) != set(INPUTS) or pages["home"] != HOME_ANCHORS
        or any(pages[key] != info["sha256"] for key, info in INPUTS.items()
               if "sha256" in info and key != "about" and key not in POLICY_PAGES)
        or any(pages[key] not in (
            INPUTS[key]["sha256"], (INPUTS[key]["url"], "verified-policy")
        ) for key in POLICY_PAGES)
        or pages["about"] not in (INPUTS["about"]["sha256"],
                                  (INPUTS["about"]["url"], "institutional-identity"))
    ):
        raise AdapterError("Incomplete reviewed programme frontier", "parse")
    validate_news_inventory(pages)
    records = []
    now = datetime.now(timezone.utc)
    for profile in PROFILES:
        record = make_record(
            profile["title"],
            profile["url"],
            [profile["category"]],
            kind=profile["kind"],
            host_countries=profile["hosts"],
            evidence=[ATTRIBUTION, profile["proof"]],
        )
        record["id"] = hashlib.sha256(
            (SOURCE_ID + "|" + profile["key"]).encode()
        ).hexdigest()[:24]
        record["summary"] = profile["summary"]
        record["summary_language"] = "en"
        record["deadline"] = profile["deadline"]
        record["language"] = profile.get("language", LANGUAGE)
        record["eligible_countries"] = profile.get("eligible_countries", [])
        deadline = profile["deadline"]
        if deadline is not None:
            record["status"] = (
                "expired"
                if now.date().isoformat() > deadline
                else "open" if now.date().isoformat() < deadline else "unknown"
            )
        records.append(record)
    validate_records(records)
    if len(records) != 12:
        raise AdapterError(
            "Incomplete reviewed identity partition", "validate"
        )
    return records


def collect():
    if _PHASE_END is not None:
        check_deadline()
        return parse_inventory(read_pages())
    with execution():
        with phase("prepublication", 900):
            prepare_collection()
            return parse_inventory(read_pages())


def metadata(attempt, previous, records, error=None, checked_at=None):
    outcome = {
        "display_name": "Agency for Mobility and EU Programmes",
        "source": SOURCE_ID,
        "name": "Study in Croatia — bounded scholarships and training programmes",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "attribution": ATTRIBUTION,
        "status": "fail" if error else "success",
        "last_attempt_at": attempt,
        "last_success_at": (
            previous.get("last_success_at") if error else attempt
        ),
        "last_checked_at": (
            previous.get("last_checked_at") if error else checked_at
        ),
        "record_count": len(records),
        "message": (
            "Collection failed; last-good data preserved"
            if error
            else (
                f"Validated refresh retains {len(records)} reviewed "
                "Study in Croatia opportunities"
            )
        ),
        "error": safe_error(error) if error else None,
    }
    if error:
        outcome["failure_stage"] = getattr(error, "stage", "parse")
    return outcome


def validate_prior_metadata(previous, records):
    """Accept failure writes only after the complete owned last-good pair."""
    if (
        not isinstance(previous, dict)
        or previous.get("source") != SOURCE_ID
        or previous.get("source_url") != SOURCE_URL
        or previous.get("website_url") != WEBSITE_URL
        or not isinstance(previous.get("message"), str)
        or previous.get("status") not in {"success", "fail"}
        or type(previous.get("record_count")) is not int
        or previous["record_count"] != len(records)
        or previous.get("language") != LANGUAGE
        or previous.get("publisher_country") != PUBLISHER_COUNTRY
        or (previous.get("status") == "success" and previous.get("error") is not None)
        or (previous.get("status") == "fail" and (
            not isinstance(previous.get("error"), str)
            or not previous["error"].strip()
            or not isinstance(previous.get("failure_stage"), str)
            or not previous["failure_stage"].strip()
        ))
    ):
        raise AdapterError(
            "Invalid previous source metadata contract", "publish"
        )
    timestamps = {}
    try:
        for field in ("last_attempt_at", "last_success_at", "last_checked_at"):
            value = previous.get(field)
            if not isinstance(value, str):
                raise ValueError()
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                raise ValueError()
            timestamps[field] = parsed
        if timestamps["last_success_at"] > timestamps["last_checked_at"]:
            raise ValueError()
        if previous["status"] == "success":
            if timestamps["last_attempt_at"] != timestamps["last_success_at"]:
                raise ValueError()
        elif timestamps["last_attempt_at"] < timestamps["last_checked_at"]:
            raise ValueError()
        for record in records:
            parsed = datetime.fromisoformat(
                record["last_checked_at"].replace("Z", "+00:00")
            )
            if parsed.tzinfo is None or parsed != timestamps["last_checked_at"]:
                raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise AdapterError(
            "Invalid previous metadata timestamps", "publish"
        ) from None



def phase_error(name):
    return AdapterError(
        "Whole " + name + " phase deadline exceeded",
        "publish" if name == "publication" else "access",
    )


def serialize(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + "\n"


def remove_expired_records(records, checked_at):
    """Filter verified deadlines after validating the complete fresh inventory.

    Unzoned closing dates use UTC-12 as a conservative world-wide boundary;
    no publisher timezone is inferred. Explicit offsets retain their instant.
    """
    validate_records(records)
    checked = datetime.fromisoformat(checked_at.replace("Z", "+00:00"))
    if checked.tzinfo is None:
        raise AdapterError(
            "Cleanup requires an aware check timestamp", "validate"
        )
    retained = []
    for record in records:
        deadline = record.get("deadline")
        expired = False
        if deadline and re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
            closing = datetime.fromisoformat(deadline).date()
            latest_date = checked.astimezone(
                timezone(timedelta(hours=-12))
            ).date()
            expired = latest_date > closing
        elif deadline:
            closing = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
            if closing.tzinfo is not None:
                expired = checked > closing
        if not expired:
            retained.append(record)
    validate_records(retained, allow_empty=True)
    return retained


def fresh_records(records, old, attempt, checked):
    prior = {record["id"]: record for record in old}
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        before = prior.get(record["id"], {})
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])
    validate_records(records)


def run_body(publishing):
    attempt = utc_now()
    snapshot = None
    old, previous, records, desired = [], {}, [], None
    failure = None
    try:
        with phase("prepublication", 900):
            # Restore publisher custody before reading the data-source snapshot.
            prepare_collection()
            if publishing:
                candidate = read_snapshot()
                if candidate["files"]["data.json"] is not None:
                    candidate_records = json.loads(
                        candidate["files"]["data.json"]
                    )
                    candidate_metadata = json.loads(
                        candidate["files"]["metadata.json"]
                    )
                    validate_records(candidate_records, allow_empty=True)
                    validate_prior_metadata(
                        candidate_metadata, candidate_records
                    )
                    old, previous = candidate_records, candidate_metadata
                snapshot = candidate
            records = collect()
            checked = utc_now()
            fresh_records(records, old, attempt, checked)
            records = remove_expired_records(records, checked)
            outcome = metadata(attempt, previous, records, checked_at=checked)
            desired = {
                "data.json": serialize(records),
                "metadata.json": serialize(outcome),
            }
    except PhaseExpired:
        failure = phase_error("prepublication")
    except Exception as error:
        failure = error
    if failure is None and publishing:
        try:
            with phase("publication", 180):
                publish_files(snapshot, desired)
        except PhaseExpired:
            failure = phase_error("publication")
        except Exception as error:
            failure = error
    if failure is not None:
        outcome = metadata(attempt, previous, old, failure)
        if publishing:
            try:
                with phase("failure", 180):
                    if snapshot is None:
                        raise AdapterError(
                            "No validated previous source pair", "publish"
                        )
                    latest = read_snapshot()
                    if desired is not None and latest["files"] == desired:
                        outcome = json.loads(desired["metadata.json"])
                        failure = None
                    elif (
                        snapshot["files"]["data.json"] is not None
                        and latest["files"] == snapshot["files"]
                    ):
                        publish_files(
                            latest,
                            {
                                "metadata.json": serialize(outcome),
                            },
                        )
                    else:
                        raise AdapterError(
                            "No safe unchanged last-good pair", "publish"
                        )
            except (Exception, PhaseExpired):
                outcome["message"] = (
                    "Run failed; durable outcome unconfirmed. "
                    "No newer source pair was overwritten."
                )
        elif not old:
            outcome["message"] = "Collection failed; no publication attempted"
    arm_alarm(_RUN_END - EXPORT_TIMEOUT)
    print(json.dumps(outcome, ensure_ascii=False))
    return 1 if failure is not None else 0


def run_lifecycle(publishing):
    result = None
    try:
        result = run_body(publishing)
    except PhaseExpired:
        result = 1
    finally:
        try:
            with phase("export", EXPORT_TIMEOUT):
                export_family_artifact()
        except (Exception, PhaseExpired):
            try:
                arm_alarm(_RUN_END)
                print(
                    "Timing artifact export failed; next run fail closed",
                    file=sys.stderr,
                )
            except (Exception, PhaseExpired):
                pass
            if result == 0:
                result = 1
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    try:
        with execution():
            return run_lifecycle(args.publish)
    except PhaseExpired:
        return 1


NEWS_LEAF_KEYS = {'bilateral-2023',
 'bilateral-2024',
 'biomedical',
 'cooperation-macedonia',
 'dental',
 'medical'}
SIDEBAR_COUNTS = {'about': 1,
 'bilateral-2023': 0,
 'bilateral-2024': 0,
 'biomedical': 0,
 'cookies': 1,
 'cooperation-macedonia': 0,
 'dental': 0,
 'disclaimer': 1,
 'exchange': 1,
 'faq': 1,
 'funding': 1,
 'learning': 1,
 'medical': 0,
 'news': 0,
 'news-page1': 0,
 'news-page2': 0,
 'news-page3': 0,
 'news-page4': 0,
 'privacy': 1}
HOME_HEAD_LINK_ROLES = frozenset({
    "apple-touch-icon", "canonical", "dns-prefetch", "icon", "manifest",
    "mask-icon", "stylesheet", "stylesheet preload prefetch",
})
HOME_MAIN_ANCHORS = frozenset({
    ("/study-in-croatia/study-in-croatia-at-a-glance/", "find out more"),
    ("/study-in-croatia/study-programmes-in-english/", "study programmes"),
    ("/news/", "news & events"),
    ("/faq/", "faq"),
    ("/videos/", "view all videos"),
})
HOME_POLICY_ANCHORS = frozenset({
    ("/about-us/content-disclaimer/", "content disclaimer"),
    ("/about-us/privacy-policy-statement/", "privacy policy statement"),
    ("/about-us/cookie-statement/", "cookie statement"),
    ("/about-us/accessibility-statement/", "accessibility statement"),
})
HOME_ANCHORS = HOME_MAIN_ANCHORS | HOME_POLICY_ANCHORS | frozenset({
    ("#", ""),
    ("#", "a+ increase text"),
    ("#", "a- decrease text"),
    ("#", "a= default text size"),
    ("#", "about us"),
    ("#", "black text"),
    ("#", "cookie settings"),
    ("#", "default colors"),
    ("#", "default font"),
    ("#", "font for dyslexia"),
    ("#", "live and work in croatia"),
    ("#", "study in croatia"),
    ("#", "white text"),
    ("#", "why croatia"),
    ("#main", "skip to main content"),
    ("/", ""),
    ("/about-us/about-us-39/", "about us"),
    ("/about-us/brochures/", "brochures"),
    ("/live-and-work-in-croatia/accommodation-and-meals/", "accommodation and meals"),
    ("/live-and-work-in-croatia/finance-and-living-costs/", "finance and living costs"),
    ("/live-and-work-in-croatia/health-insurance/", "health insurance"),
    ("/live-and-work-in-croatia/learning-croatian/", "learning croatian"),
    ("/live-and-work-in-croatia/student-work/", "student work"),
    ("/live-and-work-in-croatia/things-to-do-in-croatia/", "things to do in croatia"),
    ("/live-and-work-in-croatia/visa-and-residence-permit/", "live and work in croatia"),
    ("/live-and-work-in-croatia/visa-and-residence-permit/", "visa and residence permit"),
    ("/study-in-croatia/exchange-programmes/", "exchange programmes"),
    ("/study-in-croatia/higher-education-system/", "higher education system"),
    ("/study-in-croatia/how-to-apply/", "how to apply"),
    ("/study-in-croatia/international-students-stories/", "international students' stories"),
    ("/study-in-croatia/recognition-of-previous-education/", "recognition of previous education"),
    ("/study-in-croatia/study-in-croatia-at-a-glance/", "study in croatia"),
    ("/study-in-croatia/study-in-croatia-at-a-glance/", "study in croatia at a glance"),
    ("/study-in-croatia/study-programmes-in-english/", "study programmes in english"),
    ("/study-in-croatia/study-programmes-in-other-foreign-languages/", "study programmes in other foreign languages"),
    ("/study-in-croatia/tuition-fees-and-scholarships/", "tuition fees and scholarships"),
    ("/study-in-croatia/what-to-study/", "what to study"),
    ("/why-croatia/croatia-welcomes-you/", "croatia welcomes you!"),
    ("/why-croatia/croatia-welcomes-you/", "why croatia"),
    ("/why-croatia/natural-beauty-and-climate/", "natural beauty and climate"),
    ("/why-croatia/quality-of-higher-education/", "quality of higher education"),
    ("/why-croatia/travel-opportunities/", "travel opportunities"),
    ("https://en.ampeu.hr/", ""),
    ("https://mzo.gov.hr/en", ""),
    ("https://www.facebook.com/study.in.croatia/", ""),
    ("https://www.instagram.com/studyincroatia/?hl=hr", ""),
})
HOME_MATERIAL_COPY = re.compile(
    r"\b(?:automated|automatic|automatically|automation|crawl(?:er|ers|ing)?|"
    r"scrap(?:e|er|ers|ing)|extract(?:ion|ing)?|data collection|reus(?:e|ed|ing)|"
    r"robots?\.txt|permissions?|licen[cs](?:e|es|ed|ing)|copyright|copying|reproduction|consent|"
    r"prohibit(?:ed|s|ion)?|restrict(?:ed|ion|ions)?|forbid(?:den|s)?|"
    r"terms\s+(?:of\s+(?:use|service)|and\s+conditions)|access (?:denied|blocked)|"
    r"all rights reserved|(?:shall|must) not|not (?:permitted|allowed)|"
    r"eligible|eligibility|ineligible|qualif(?:y|ies|ied|ications?)|citizenship|residency|"
    r"applicants?|deadlines?|admission (?:criteria|requirements)|(?:tuition|application) fees?|"
    r"scholarships? (?:available|offered|for)|"
    r"(?:call for|accepting) applications|apply (?:by|now|before|for)|"
    r"applications? (?:are |will be )?(?:open|close|due|accepted)|"
    r"(?:may|can) only (?:apply|access)|(?:must|required to) (?:apply|enrol|register|obtain|be|provide)"
    r")\b",
    re.IGNORECASE,
)
NEWS_ACCESS_NOTICE = re.compile(
    r"\b(?:automated\s+(?:access|collection|extraction|requests?)|"
    r"(?:no|prohibit(?:ed|s)?|forbid(?:den|s)?)\s+(?:web\s+)?(?:scraping|crawling|harvesting)|"
    r"(?:scraping|crawling|harvesting)\s+(?:(?:is|are)\s+)?(?:prohibited|forbidden|restricted)|"
    r"permission\s+(?:is\s+)?required\s+to\s+(?:access|collect|extract|reuse)|"
    r"access\s+(?:requires\s+(?:prior\s+)?permission|is\s+(?:restricted|prohibited)))\b", re.I,
)
NEWS_CALL_SIGNAL = re.compile(
    r"\b(?:applications? (?:(?:are|is) )?(?:now )?(?:open|close|due|accepted)|"
    r"(?:call|invitation) for (?:applications|proposals)|"
    r"accepting applications|application deadline|(?:apply|submit) (?:now|by|before)|"
    r"scholarships? (?:available|offered)\b|(?:admission|funding) opportunities)\b", re.I,
)
NEWS_ARTICLE_PATH = re.compile(r"/news/[a-z0-9]+(?:-[a-z0-9]+)*/")
NEWS_PAGE_PATH = re.compile(r"/news/\?page=([0-9]+)")
NEWS_POLICY_LINKS = frozenset({
    "/about-us/content-disclaimer/", "/about-us/privacy-policy-statement/",
    "/about-us/cookie-statement/", "/about-us/accessibility-statement/",
})

# Only an archive-proven meeting candidate may temporarily enter this set.
_NEWS_EDITORIAL_URLS = set()
NEWS_INSTITUTIONAL_MEETING = re.compile(
    r"Study in Croatia Initiative (?:holds|held) (?:its )?"
    r"(?:[a-z0-9-]+ )?national meeting", re.I,
)
NEWS_MEETING_CALL_SIGNAL = re.compile(
    r"\b(?:applications?|apply|register|registrations?|deadline|"
    r"(?:call|invitation) for|scholarships?|grants?|funding|fellowships?|"
    r"internships?|admissions?|enrolments?|enrollments?|submit|awards?|stipends?|"
    r"recruitment|summer schools?|courses?|participation fee|entry fee|open to)\b", re.I,
)

NEWS_INVENTORY = ("news", "news-page1", "news-page2", "news-page3", "news-page4")
# Recognize the archive's reviewed editorial formats without pinning its headlines.
NEWS_EDITORIAL = re.compile(
    r"^(?:Croatia promotes its higher education in\b|international students['’] stories:\s|"
    r"meet Croatian higher ed institutions near you\b|Croatian higher education at .*\bEAIE\b|"
    r"international researcher shares (?:his|her|their) experience\b|"
    r"see the final list of Croatian institutions exhibiting at\b|"
    r"Croatia to participate in EAIE\b|international students in Croatia: .*analysis reveals\b|"
    r"study opportunities in Croatia presented at the Erasmus Generation Meeting\b|"
    r"free LearnCro app for learning Croatian launched\b|"
    r"this [A-Za-z]+ Study in Croatia is coming to the Erasmus Generation Meeting\b|"
    r"Study in Croatia (?:(?:is exhibiting )?at|Initiative at) .*"
    r"\b(?:APAIE|NAFSA|Informativa|EAIE)\b|"
    r"prolongation of stay for international students$)",
    re.I,
)

INPUTS = {'about': {'url': 'https://www.studyincroatia.hr/about-us/about-us-39/',
           'format': 'html',
           'sha256': 'fe41cc3fb79d8f15ad0e49be5730116a75d1a182d4211a1b20bd1f3218e0b0da'},
 'bilateral-2023': {'url': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2023-2024/',
                    'format': 'html',
                    'sha256': 'cd9e868f9a21906aa3b529588a1ecd260331808717a3a2d7536e0eb122148546'},
 'bilateral-2024': {'url': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2024-2025/',
                    'format': 'html',
                    'sha256': '1d81ea32dc3f463167b7d9fd97bbc583ff68df25ad2d5fee09ba6742c4fa27e8'},
 'biomedical': {'url': 'https://www.studyincroatia.hr/news/applications-for-the-international-graduate-biomedical-mathematics-study-programme-in-english-now-open/',
                'format': 'html',
                'sha256': '7c3ad9ada8ef0c063ab27bbdddfc6edb0cc3f19b239b81816131577df4b06767'},
 'cookies': {'url': 'https://www.studyincroatia.hr/about-us/cookie-statement/',
             'format': 'html',
             'sha256': 'e29ab9a047a40f4051a1f8006b1b41c1abcb0d2c87f13c06398f8eb66ff12d58'},
 'cooperation-macedonia': {'url': 'https://www.studyincroatia.hr/news/cooperation-programme-between-croatia-and-north-macedonia/',
                           'format': 'html',
                           'sha256': 'f655f863f8efb37d4fff7d62eb050e6c97ea0e693791e9cd796e6285ceeca3e8'},
 'dental': {'url': 'https://www.studyincroatia.hr/news/entrance-exam-applications-for-the-dental-study-programme-in-english-now-open/',
            'format': 'html',
            'sha256': '59410b2ea8b304525f8ed66fa19685f4ef91c8e5e904fe381ccdfe0ca0a7a36b'},
 'disclaimer': {'url': 'https://www.studyincroatia.hr/about-us/content-disclaimer/',
                'format': 'html',
                'sha256': '8c4ee86a588117054604fff9e515866581a0c62d4281556e5ec1e7cd32fbfc60'},
 'exchange': {'url': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/',
              'format': 'html',
              'sha256': '8252530f4909bfe2974e0a8ef1fad134b3b76fd4cf1cb63dfc6addfb442bb860'},
 'faq': {'url': 'https://www.studyincroatia.hr/faq/',
         'format': 'html',
         'sha256': 'd1de8c6a59282e581aa6a1d7d78562101d5fd26a73a8634862d6be377ff72ca2'},
 'funding': {'url': 'https://www.studyincroatia.hr/study-in-croatia/tuition-fees-and-scholarships/',
             'format': 'html',
             'sha256': '5526628839e0e35ef7d1fd433361192d868e54fc235b47eae8e69f35e73e612f'},
 'home': {'url': SOURCE_URL, 'format': 'html'},
 'learning': {'url': 'https://www.studyincroatia.hr/live-and-work-in-croatia/learning-croatian/',
              'format': 'html',
              'sha256': '44e073a7e8ee3d0e8ec63af64f7050158096ed9e2d7846e8f832e775e47c6c9a'},
 'medical': {'url': 'https://www.studyincroatia.hr/news/university-of-zagreb-school-of-medicine-opens-applications-for-medical-studies-in-english/',
             'format': 'html',
             'sha256': 'cdd3143a50f9e30d9eef7c9b26518afacc38fd641e7a5ec3affd8843d6dd43a4'},
 'news-page1': {'url': 'https://www.studyincroatia.hr/news/?page=1',
                'format': 'html'},
 'news-page2': {'url': 'https://www.studyincroatia.hr/news/?page=2',
                'format': 'html'},
 'news-page3': {'url': 'https://www.studyincroatia.hr/news/?page=3',
                'format': 'html'},
 'news-page4': {'url': 'https://www.studyincroatia.hr/news/?page=4',
                'format': 'html'},
 'news': {'url': 'https://www.studyincroatia.hr/news/',
          'format': 'html'},
 'privacy': {'url': 'https://www.studyincroatia.hr/about-us/privacy-policy-statement/',
             'format': 'html',
             'sha256': 'e98d25caa2dcbf64b58bbcde9dbde23eb1bab93806522b36903a66e8349a82e7'}}
PROFILES = [{'key': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/|Erasmus-incoming-standing',
  'title': 'ERASMUS+',
  'url': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/',
  'kind': 'programme-overview',
  'category': 'scholarships',
  'hosts': ['HR'],
  'summary': 'Incoming Erasmus+ study or traineeship mobility for students '
             'enrolled at a higher education institution abroad. Study stays '
             'last one or two semesters in Croatia; virtual and blended '
             'mobility are also supported. A signed sending/receiving '
             'institutional agreement is required. Check the home Erasmus '
             'coordinator or international office for an eligible agreement. '
             'Grant amounts, application closing and other selection '
             'conditions are not provided.',
  'deadline': None,
  'proof': 'Own reviewed exchange programme/call; '},
 {'key': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/|CEEPUS-incoming-standing',
  'title': 'CEEPUS',
  'url': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/',
  'kind': 'programme-overview',
  'category': 'scholarships',
  'hosts': ['HR'],
  'summary': 'Student exchange scholarships through CEEPUS networks or '
             'freemover mobility when a home/host university is outside a '
             'network. Networks require at least three universities in three '
             'countries. Participating countries: Albania, Austria, Bosnia '
             'and Herzegovina, Bulgaria, Croatia, North Macedonia, Moldova, '
             'Montenegro, Poland, Kosovo, Romania, Serbia, Slovakia, '
             'Slovenia, Czechia and Hungary. The source limits applicants to '
             'students from these countries; a passport rule is not '
             'specified. Amount and closing are not provided.',
  'deadline': None,
  'proof': 'Own reviewed exchange programme/call; '},
 {'key': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/|bilateral-incoming-standing',
  'title': 'BILATERAL SCHOLARSHIPS',
  'url': 'https://www.studyincroatia.hr/study-in-croatia/exchange-programmes/',
  'kind': 'programme-overview',
  'category': 'scholarships',
  'hosts': ['HR'],
  'summary': 'Standing Croatian Government bilateral scholarship framework '
             'for incoming students, teachers and researchers undertaking '
             'study or research in Croatia. Scholarship numbers and types '
             'vary by the bilateral agreement with each country. This '
             'overview does not specify a current application round, grant '
             'amount, exact country eligibility or closing date. Check the '
             'administering Agency for Mobility and EU Programmes for the '
             'applicable call.',
  'deadline': None,
  'proof': 'Own reviewed exchange programme/call; '},
 {'key': 'https://www.studyincroatia.hr/study-in-croatia/tuition-fees-and-scholarships/|diaspora-scholarships-2025-26',
  'title': 'SCHOLARSHIPS TO UNIVERSITY STUDENTS WHO ARE CROATIANS LIVING '
           'ABROAD',
  'url': 'https://www.studyincroatia.hr/study-in-croatia/tuition-fees-and-scholarships/',
  'kind': 'programme-overview',
  'category': 'scholarships',
  'hosts': ['HR', 'BA', 'ME', 'XK', 'MK', 'RS'],
  'summary': '2025/26 scholarship overview for Croatians living abroad who '
             'study full-time at public higher education institutions in '
             'Croatia, Bosnia and Herzegovina, Montenegro, Kosovo, North '
             'Macedonia or Serbia. EUR175 per month for ten months, once for '
             'one academic year. The 2,000 places are programme capacity. '
             'Applications require electronic documentation and a paper '
             'application with mandatory documents. Croatian '
             'heritage/residence abroad is stated; passport eligibility, the '
             'closing and further selection conditions require the official '
             'call.',
  'deadline': None,
  'proof': 'Own reviewed funding programme/call; Keep deadline null; '
           'academic-year2025/26 programme overview, not invented2026/27 '
           'call. Allocations300HR/1500BA/30ME/5XK/15MK/150RS; '
           'within300HR:200BAresident/60minority/40diaspora. No '
           'country-capacity clones; special enrolment quota later on same '
           'page is NOT a scholarship.'},
 {'key': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2024-2025/|bilateral-2024-25',
  'title': 'Scholarships of the Republic of Croatia - Call for Applications '
           'for the academic year 2024/2025',
  'url': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2024-2025/',
  'kind': 'opportunity',
  'category': 'scholarships',
  'hosts': ['HR'],
  'summary': 'Historical 2024/25 bilateral call for foreign higher-education '
             'students, teachers and research fellows to study, teach or '
             'research in any field at an accredited public Croatian '
             'higher-education or research institution agreed in advance. '
             'Mobilities run 1 October 2024–30 September 2025, excluding July '
             'and August. Applications through the Agency system were '
             'required before 5 April 2024; no time or timezone is stated. '
             'Grant amounts and further eligibility are not supplied in this '
             'notice.',
  'deadline': None,
  'proof': 'Own reviewed bilateral-2024 programme/call; Literal '
           'before5April2024 is preserved in summary. Keep deadlineNULL '
           'because exact exclusive/inclusive cutoff and clock are not '
           'established; website treats date-only deadlines inclusive through '
           'UTCendofday, which would overstate this wording. No shift '
           'toApril4 or inventedclock. Own more-information link points '
           'external2023/24 article; do not borrow mismatched-edition '
           'conditions.'},
 {'key': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2023-2024/|bilateral-2023-24',
  'title': 'Scholarships of the Republic of Croatia - Call for Applications '
           'for the academic year 2023/2024',
  'url': 'https://www.studyincroatia.hr/news/scholarships-of-the-republic-of-croatia-call-for-applications-for-the-academic-year-2023-2024/',
  'kind': 'opportunity',
  'category': 'scholarships',
  'hosts': ['HR'],
  'summary': 'Historical 2023/24 scholarship call for foreign '
             'higher-education students, teachers and research fellows '
             'undertaking study, teaching or research in any field at an '
             'accredited public Croatian higher-education or research '
             'institution agreed in advance. Mobility period: 1 October '
             '2023–30 September 2024, excluding July and August. Application '
             'deadline was 31 March 2023, with no time or timezone stated. '
             'Grant amounts and additional eligibility conditions are not '
             'supplied in this notice.',
  'deadline': '2023-03-31',
  'proof': 'Own reviewed bilateral-2023 programme/call; '},
 {'key': 'https://www.studyincroatia.hr/news/cooperation-programme-between-croatia-and-north-macedonia/|cooperation-hr-mk-2024-28',
  'title': 'Cooperation Programme between Croatia and North Macedonia',
  'url': 'https://www.studyincroatia.hr/news/cooperation-programme-between-croatia-and-north-macedonia/',
  'kind': 'programme-overview',
  'category': 'scholarships',
  'hosts': ['HR', 'MK'],
  'summary': 'Education cooperation valid 29 September 2024–31 December 2028. '
             'North Macedonian citizens enrolling in a full degree in Croatia '
             'receive the same tuition-fee conditions as domestic students; '
             'this does not guarantee zero tuition. The programme also '
             'exchanges up to 24 advanced-study scholarships annually plus '
             'summer language-course scholarships. Awards, application dates '
             'and detailed scholarship eligibility are not stated. The North '
             'Macedonian nationality condition concerns the tuition measure, '
             'not every exchange award.',
  'deadline': None,
  'proof': 'Own reviewed cooperation-macedonia programme/call; '},
 {'key': 'https://www.studyincroatia.hr/news/applications-for-the-international-graduate-biomedical-mathematics-study-programme-in-english-now-open/|biomedmath-2026-27-second-round',
  'title': 'Applications for the International Graduate Biomedical '
           'Mathematics Study Programme in English Now Open!',
  'url': 'https://www.studyincroatia.hr/news/applications-for-the-international-graduate-biomedical-mathematics-study-programme-in-english-now-open/',
  'kind': 'opportunity',
  'category': 'training',
  'hosts': ['HR'],
  'summary': 'Second 2026/27 application round for Zagreb Faculty of '
             'Science’s English-taught Biomedical Mathematics Master’s closed '
             '30 June 2026. Requires signed application, passport pages, '
             'secondary diploma, Bachelor’s degree if available, transcripts, '
             'CV and motivation letter in English, plus proof of EUR35 '
             'application-fee payment. Non-native English speakers need at '
             'least B2 proficiency. Selected candidates have an English '
             'online interview focused mainly on mathematics background. '
             'Tuition and full academic eligibility are not stated.',
  'deadline': '2026-06-30',
  'proof': 'Own reviewed biomedical programme/call; '},
 {'key': 'https://www.studyincroatia.hr/news/entrance-exam-applications-for-the-dental-study-programme-in-english-now-open/|dental-2026-27-exam-windows',
  'title': 'Entrance Exam Applications for the Dental Study Programme in '
           'English Now Open',
  'url': 'https://www.studyincroatia.hr/news/entrance-exam-applications-for-the-dental-study-programme-in-english-now-open/',
  'kind': 'opportunity',
  'category': 'training',
  'hosts': ['HR'],
  'summary': 'Zagreb Dental Medicine’s English-taught programme, 2026/27 '
             'entrance-exam notice. Applications and payment proof were due '
             '19 April for the in-person Zagreb exam on 25 April, or 26 April '
             'for the online exam on 12 May for distant-country candidates. '
             'These announced 2026 windows have passed; no later round is '
             'established. Exam format and syllabus follow Zagreb Medicine. '
             'Payment amount, tuition and full admissions requirements are '
             'not stated. Two mode-specific closings are retained without a '
             'single programme-wide deadline.',
  'deadline': None,
  'proof': 'Own reviewed dental programme/call; 2026 comes from actual2026/27 '
           'intake and original3April2026 indexed publication, not '
           'executionyear. Single identity: physical/online exams are two '
           'routes of samecall, not duplicated calls. deadlineNULL/unknown; '
           'summarypreservesboth actualclosings/examdates.'},
 {'key': 'https://www.studyincroatia.hr/news/university-of-zagreb-school-of-medicine-opens-applications-for-medical-studies-in-english/|medicine-2026-27-online-exam',
  'title': 'University of Zagreb School of Medicine Opens Applications for '
           'Medical Studies in English',
  'url': 'https://www.studyincroatia.hr/news/university-of-zagreb-school-of-medicine-opens-applications-for-medical-studies-in-english/',
  'kind': 'opportunity',
  'category': 'training',
  'hosts': ['HR'],
  'summary': '2026/27 call for international applicants to enter Zagreb '
             'Medicine’s first year of integrated undergraduate and graduate '
             'studies taught in English. Applications for the 12 May 2026 '
             'online entrance exam closed 26 April 2026. The exam covers '
             'high-school biology, physics and chemistry, with 120 questions: '
             '40 per subject. The notice does not establish later exam '
             'rounds, tuition, application fees or the full admissions '
             'conditions; consult the institution’s requirements.',
  'deadline': '2026-04-26',
  'proof': 'Own reviewed medical programme/call; '},
 {'key': 'https://www.studyincroatia.hr/live-and-work-in-croatia/learning-croatian/|croatian-beginner-elearning-standing',
  'title': 'e-learning course of the Croatian language',
  'url': 'https://www.studyincroatia.hr/live-and-work-in-croatia/learning-croatian/',
  'kind': 'programme-overview',
  'category': 'training',
  'hosts': [],
  'summary': 'Beginner Croatian e-learning course offered jointly by the '
             'University of Zagreb, Croatian Heritage Foundation and '
             'University Computing Centre. Intended for people with no '
             'previous Croatian or only very basic knowledge. This is an '
             'online learning programme; the source does not provide a '
             'current enrolment round, price, teaching duration, certificate '
             'conditions or application closing. Follow the linked university '
             'course information for current terms.',
  'deadline': None,
  'proof': 'Own reviewed learning programme/call; '},
 {'key': 'https://www.studyincroatia.hr/live-and-work-in-croatia/learning-croatian/|rijeka-croatian-school-standing',
  'title': 'School of Croatian Language, Culture and Civilisation',
  'url': 'https://www.studyincroatia.hr/live-and-work-in-croatia/learning-croatian/',
  'kind': 'programme-overview',
  'category': 'training',
  'hosts': ['HR'],
  'summary': 'Croatian language, culture and civilisation school associated '
             'with the Rijeka School of Croatian Studies at the University of '
             'Rijeka’s Faculty of Humanities and Social Sciences. The school '
             'takes place at the end of June or beginning of July; no '
             'year-specific edition or application closing is given. Fees, '
             'entry requirements, teaching duration, exact venue and current '
             'enrolment availability are not specified; check the school’s '
             'information.',
  'deadline': None,
  'proof': 'Own reviewed learning programme/call; PhysicalCroatiacountry '
           'fromschool contextRijekaUniversity/Croatia, exactvenueunknown; '
           'programmeperiodNOTclosing.'}]

_STATE_INITIALIZING = False
_JOURNAL_FD = None
_JOURNAL_ID = None
_JOURNAL_VERSION = None
_JOURNAL_PARENT_FD = None
_JOURNAL_PARENT_ID = None
_JOURNAL_PATH = None
_JOURNAL_LOCK_FD = None
_JOURNAL_LOCK_ID = None
_JOURNAL_COLLECTION_ID = None
_JOURNAL_DEPTH = 0
_JOURNAL_FATAL = False
_JOURNAL_DIRTY = False
_JOURNAL_SAVE_ATTEMPTED = False
_JOURNAL_BOOTSTRAP_ALLOWED = False
_JOURNAL_NEW = False
_JOURNAL_FAILED_STATE = None


def journal_version(info):
    """Identify observable file generations without adopting a new inode."""
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns


def journal_descriptor(descriptor, identity, directory=False, unlinked=False):
    info = os.fstat(descriptor)
    if (
        (info.st_dev, info.st_ino) != identity
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != (0o700 if directory else 0o600)
        or directory
        and not stat.S_ISDIR(info.st_mode)
        or not directory
        and (
            not stat.S_ISREG(info.st_mode)
            or info.st_nlink not in ((0, 1) if unlinked else (1,))
        )
    ):
        raise AdapterError("Original publisher descriptor changed", "access")
    return info


def journal_parent():
    journal_descriptor(_JOURNAL_PARENT_FD, _JOURNAL_PARENT_ID, True)
    named = os.stat(os.path.dirname(_JOURNAL_PATH), follow_symlinks=False)
    if (named.st_dev, named.st_ino) != _JOURNAL_PARENT_ID:
        raise AdapterError("Original publisher directory changed", "access")


def journal_poison():
    """Invalidate the held original only; preserve unrelated generations."""
    if _JOURNAL_FD is None:
        return
    journal_parent()
    info = journal_descriptor(_JOURNAL_FD, _JOURNAL_ID, unlinked=True)
    if not _JOURNAL_DIRTY and journal_version(info) != _JOURNAL_VERSION:
        raise AdapterError("Stronger publisher generation preserved", "access")
    os.ftruncate(_JOURNAL_FD, 0)
    os.fsync(_JOURNAL_FD)


def journal_failure(candidate=None):
    """Latch every journal authority or persistence failure across reentry."""
    global _JOURNAL_FATAL, _PUBLISHER_GATE_FAILED, _STATE_TRUSTED
    global _JOURNAL_FAILED_STATE
    _JOURNAL_FATAL = _PUBLISHER_GATE_FAILED = True
    _STATE_TRUSTED = False
    if candidate is not None:
        with contextlib.suppress(BaseException):
            _JOURNAL_FAILED_STATE = copy.deepcopy(candidate)
    with contextlib.suppress(BaseException):
        journal_poison()


def journal_close_descriptor(descriptor, identity, directory=False):
    """Release our acquisition, preserving a primary error and foreign FD."""
    primary = sys.exc_info()[1]
    try:
        journal_descriptor(descriptor, identity, directory, unlinked=True)
        os.close(descriptor)
    except BaseException:
        journal_failure()
        if primary is None:
            raise


def journal_verify(generation=True):
    try:
        if _JOURNAL_FATAL:
            raise AdapterError("Publisher journal gate is sticky", "access")
        journal_parent()
        info = journal_descriptor(_JOURNAL_FD, _JOURNAL_ID)
        named = os.stat(
            os.path.basename(_JOURNAL_PATH),
            dir_fd=_JOURNAL_PARENT_FD,
            follow_symlinks=False,
        )
        if (named.st_dev, named.st_ino) != _JOURNAL_ID or (
            generation and journal_version(info) != _JOURNAL_VERSION
        ):
            raise AdapterError("Publisher journal generation changed", "access")
        if _JOURNAL_LOCK_FD is not None:
            journal_descriptor(_JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID)
            if _JOURNAL_LOCK_ID != _JOURNAL_ID:
                lock = os.stat(
                    "state.lock",
                    dir_fd=_JOURNAL_PARENT_FD,
                    follow_symlinks=False,
                )
                if (lock.st_dev, lock.st_ino) != _JOURNAL_LOCK_ID:
                    raise AdapterError("Publisher state lock changed", "access")
        return info
    except BaseException:
        journal_failure()
        raise


def journal_acquire():
    """Retain only a fully verified original RW inode and lock acquisition."""
    global _JOURNAL_FD, _JOURNAL_ID, _JOURNAL_VERSION, _JOURNAL_PATH
    global _JOURNAL_PARENT_FD, _JOURNAL_PARENT_ID, _JOURNAL_NEW
    global _JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID
    if _JOURNAL_FATAL:
        raise AdapterError("Publisher journal gate is sticky", "access")
    if _JOURNAL_FD is not None:
        journal_verify()
        return
    path = journal_file_path()
    _JOURNAL_PATH = path
    parent, parent_id = journal_open_directory(os.path.dirname(path))
    _JOURNAL_PARENT_FD, _JOURNAL_PARENT_ID = parent, parent_id
    try:
        expected = None
        try:
            descriptor, identity = journal_open_original(
                parent, os.path.basename(path), os.O_RDWR, expected
            )
        except FileNotFoundError:
            if not (
                _STATE_INITIALIZING
                and _JOURNAL_BOOTSTRAP_ALLOWED
                and not _JOURNAL_SAVE_ATTEMPTED
            ):
                raise AdapterError(
                    "Mature publisher state is missing", "access"
                )
            descriptor, identity = journal_open_original(
                parent,
                os.path.basename(path),
                os.O_RDWR | os.O_CREAT | os.O_EXCL,
            )
            _JOURNAL_NEW = True
        info = journal_descriptor(descriptor, identity)
        _JOURNAL_FD, _JOURNAL_ID = descriptor, identity
        _JOURNAL_VERSION = journal_version(info)
        journal_verify()
        flags = os.O_RDWR
        if _STATE_INITIALIZING and _JOURNAL_BOOTSTRAP_ALLOWED:
            flags |= os.O_CREAT
        lock, lock_id = journal_open_original(parent, "state.lock", flags)
        _JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID = lock, lock_id
        journal_verify()
    except BaseException:
        journal_failure()
        raise


@contextlib.contextmanager
def journal_locked():
    global _JOURNAL_DEPTH
    journal_acquire()
    if _JOURNAL_DEPTH == 0:
        try:
            fcntl.flock(_JOURNAL_LOCK_FD, fcntl.LOCK_EX)
        except BaseException:
            journal_failure()
            raise
    _JOURNAL_DEPTH += 1
    try:
        journal_verify()
        yield
    finally:
        primary = sys.exc_info()[1]
        _JOURNAL_DEPTH -= 1
        if _JOURNAL_DEPTH == 0:
            try:
                journal_descriptor(_JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID)
                fcntl.flock(_JOURNAL_LOCK_FD, fcntl.LOCK_UN)
                journal_descriptor(_JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID)
            except BaseException:
                journal_failure()
                if primary is None:
                    raise


def journal_read():
    journal_acquire()
    before = journal_verify()
    try:
        raw = os.pread(_JOURNAL_FD, 16385, 0)
        after = journal_verify()
        if (
            journal_version(before) != journal_version(after)
            or len(raw) > 16384
        ):
            raise AdapterError(
                "Publisher journal changed during read", "access"
            )
        return raw
    except BaseException:
        journal_failure()
        raise


def journal_write(state):
    global _JOURNAL_VERSION, _JOURNAL_DIRTY, _JOURNAL_SAVE_ATTEMPTED
    global _JOURNAL_NEW, _STATE_INITIALIZING
    try:
        validate_budget(state)
        raw = json.dumps(state, ensure_ascii=True).encode()
        if not raw or len(raw) > 16384:
            raise AdapterError("Oversized publisher journal", "access")
        journal_verify()
        _JOURNAL_SAVE_ATTEMPTED = True
        _JOURNAL_DIRTY = True
        os.ftruncate(_JOURNAL_FD, 0)
        os.fsync(_JOURNAL_FD)
        offset = 0
        while offset < len(raw):
            journal_verify(False)
            written = os.pwrite(_JOURNAL_FD, raw[offset:], offset)
            journal_verify(False)
            if written <= 0:
                raise AdapterError(
                    "Incomplete publisher journal write", "access"
                )
            offset += written
        journal_verify(False)
        os.ftruncate(_JOURNAL_FD, len(raw))
        journal_verify(False)
        os.fsync(_JOURNAL_FD)
        before = journal_verify(False)
        actual = os.pread(_JOURNAL_FD, 16385, 0)
        after = journal_verify(False)
        if actual != raw or journal_version(before) != journal_version(after):
            _JOURNAL_DIRTY = False
            raise AdapterError("Publisher journal readback changed", "access")
        _JOURNAL_VERSION = journal_version(after)
        _JOURNAL_DIRTY = False
        _JOURNAL_NEW = False
        _STATE_INITIALIZING = False
    except BaseException:
        _JOURNAL_SAVE_ATTEMPTED = True
        journal_failure(state)
        raise


def journal_bind_collection(descriptor, expected=None):
    global _JOURNAL_COLLECTION_ID
    try:
        info = os.fstat(descriptor)
        identity = (info.st_dev, info.st_ino)
        if expected is not None and identity != expected:
            raise AdapterError(
                "Lifecycle FD changed after acquisition", "access"
            )
        _JOURNAL_COLLECTION_ID = expected if expected is not None else identity
        journal_descriptor(descriptor, _JOURNAL_COLLECTION_ID)
    except BaseException:
        journal_failure()
        raise


def journal_verify_collection():
    journal_descriptor(_COLLECTION_LOCK_FD, _JOURNAL_COLLECTION_ID)

    named = os.stat(
        os.path.join(os.path.dirname(_JOURNAL_PATH), "collection.lock"),
        follow_symlinks=False,
    )
    if (named.st_dev, named.st_ino) != _JOURNAL_COLLECTION_ID:
        raise AdapterError("Original lifecycle lock changed", "access")


def journal_before_wire():
    try:
        if _PUBLISHER_GATE_FAILED:
            raise AdapterError("Publisher completion gate is sticky", "access")
        journal_verify()
        journal_verify_collection()
    except BaseException:
        journal_failure()
        raise


def journal_release():
    """Attempt independent releases; never clear the sticky failure gate."""
    global _JOURNAL_FD, _JOURNAL_LOCK_FD, _JOURNAL_PARENT_FD
    global _COLLECTION_LOCK_FD, _JOURNAL_COLLECTION_ID
    global _JOURNAL_ID, _JOURNAL_LOCK_ID, _JOURNAL_PARENT_ID
    primary = sys.exc_info()[1]
    errors = []
    releases = [
        (_COLLECTION_LOCK_FD, _JOURNAL_COLLECTION_ID, False),
        (_JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID, False),
        (_JOURNAL_FD, _JOURNAL_ID, False),
        (_JOURNAL_PARENT_FD, _JOURNAL_PARENT_ID, True),
    ]
    seen = set()
    for descriptor, identity, directory in releases:
        if descriptor is None or descriptor in seen:
            continue
        seen.add(descriptor)
        try:
            journal_close_descriptor(descriptor, identity, directory)
        except BaseException as error:
            errors.append(error)
    _COLLECTION_LOCK_FD = _JOURNAL_COLLECTION_ID = None
    _JOURNAL_FD = _JOURNAL_LOCK_FD = _JOURNAL_PARENT_FD = None
    _JOURNAL_ID = _JOURNAL_LOCK_ID = _JOURNAL_PARENT_ID = None
    if _JOURNAL_FATAL:
        with contextlib.suppress(BaseException):
            journal_invalidate_export()
    if errors and primary is None:
        raise errors[0]


class JournalLease:
    """Preserve the existing immediate-lock and explicit-close interface."""

    def __init__(self):
        self.context = journal_locked()
        self.context.__enter__()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *failure):
        if not self.closed:
            self.closed = True
            return self.context.__exit__(*failure)

    def close(self):
        self.__exit__(*sys.exc_info())

    def fileno(self):
        journal_descriptor(_JOURNAL_LOCK_FD, _JOURNAL_LOCK_ID)
        return _JOURNAL_LOCK_FD


def journal_file_path():
    budget_file()
    return _STATE_PATH


def journal_invalidate_export():
    path = os.environ.get("STUDYINCROATIA_PACING_ARTIFACT_PATH")
    if path:
        journal_invalidate_owned_output(path)


def output_identity(descriptor, expected, directory=False, unlinked=False):
    info = os.fstat(descriptor)
    if (
        (info.st_dev, info.st_ino) != expected
        or info.st_uid != os.getuid()
        or directory
        and (
            not stat.S_ISDIR(info.st_mode)
            or info.st_mode & 0o022
            or info.st_mode & 0o700 != 0o700
        )
        or not directory
        and (
            not stat.S_ISREG(info.st_mode)
            or info.st_mode & 0o022
            or info.st_nlink not in ((0, 1) if unlinked else (1,))
        )
    ):
        raise AdapterError("Original owned output changed", "access")
    return info


def output_close(descriptor, expected, directory=False):
    primary = sys.exc_info()[1]
    try:
        output_identity(descriptor, expected, directory, True)
        os.close(descriptor)
    except BaseException:
        journal_failure()
        if primary is None:
            raise


def output_parent(parent, root, expected):
    output_identity(parent, expected, True)
    current = os.stat(root, follow_symlinks=False)
    if (current.st_dev, current.st_ino) != expected:
        raise AdapterError("Owned output directory changed", "access")


def output_poison(descriptor, expected):
    info = output_identity(descriptor, expected, unlinked=True)
    if stat.S_IMODE(info.st_mode) != 0o600:
        raise AdapterError("Unsafe owned artifact permissions", "access")
    os.ftruncate(descriptor, 0)
    os.fsync(descriptor)


def output_open_parent(path):
    configured = os.environ.get("RUNNER_TEMP", "")
    if not configured or not os.path.isabs(configured):
        raise AdapterError("Explicit runner temporary root required", "access")
    root = os.path.realpath(configured)
    if os.path.dirname(os.path.abspath(path)) != root:
        raise AdapterError("Unsafe pacing artifact path", "access")
    named_root = os.stat(root, follow_symlinks=False)
    expected_root = (named_root.st_dev, named_root.st_ino)
    parent = os.open(
        root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    )
    info = os.fstat(parent)
    identity = expected_root
    try:
        output_parent(parent, root, identity)
    except BaseException:
        with contextlib.suppress(BaseException):
            journal_close_acquired(parent, identity)
        raise
    return parent, root, identity


def journal_invalidate_owned_output(path):
    """Invalidate a verified owned inode before fallible cleanup/signals."""
    parent, root, parent_id = output_open_parent(path)
    descriptor = None
    identity = None
    try:
        try:
            named_before = os.stat(
                os.path.basename(path), dir_fd=parent, follow_symlinks=False
            )
            identity = (named_before.st_dev, named_before.st_ino)
            descriptor = os.open(
                os.path.basename(path),
                os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=parent,
            )
        except FileNotFoundError:
            return
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) != identity:
            raise AdapterError("Owned invalidation FD changed", "access")
        output_identity(descriptor, identity)
        current = os.stat(
            os.path.basename(path), dir_fd=parent, follow_symlinks=False
        )
        if (current.st_dev, current.st_ino) != identity:
            raise AdapterError("Owned output identity changed", "access")
        output_parent(parent, root, parent_id)
        output_poison(descriptor, identity)
        output_parent(parent, root, parent_id)
        current = os.stat(
            os.path.basename(path), dir_fd=parent, follow_symlinks=False
        )
        if (current.st_dev, current.st_ino) == identity:
            os.unlink(os.path.basename(path), dir_fd=parent)
            os.fsync(parent)
    finally:
        primary = sys.exc_info()[1]
        errors = []
        for fd, expected, directory in (
            (descriptor, identity, False),
            (parent, parent_id, True),
        ):
            if fd is not None:
                try:
                    output_close(fd, expected, directory)
                except BaseException as error:
                    errors.append(error)
        if errors and primary is None:
            raise errors[0]


def journal_output_signal(value):
    """Bind fresh step output and all nested descriptors through close."""
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise AdapterError("Fresh workflow output required", "access")
        return
    configured = os.environ.get("RUNNER_TEMP", "")
    root = os.path.realpath(configured)
    if not configured or not os.path.isabs(path):
        raise AdapterError("Unsafe workflow output", "access")
    relative = os.path.relpath(path, root)
    parts = relative.split(os.sep)
    if any(p in ("", ".", "..") for p in parts):
        raise AdapterError("Workflow output outside runner root", "access")
    parent, root, root_id = output_open_parent(
        os.path.join(root, ".output-binding")
    )
    handles = [(parent, root_id, True, None, None)]
    try:
        output_parent(parent, root, root_id)
        for name in parts[:-1]:
            named_before = os.stat(name, dir_fd=parent, follow_symlinks=False)
            expected_before = (named_before.st_dev, named_before.st_ino)
            fd = os.open(
                name,
                os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK,
                dir_fd=parent,
            )
            info = os.fstat(fd)
            identity = expected_before
            if (info.st_dev, info.st_ino) != identity:
                journal_failure()
                raise AdapterError(
                    "Step directory FD changed during open", "access"
                )
            handles.append((fd, identity, True, parent, name))
            output_identity(fd, identity, True)
            parent = fd
        named_before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        expected_before = (named_before.st_dev, named_before.st_ino)
        descriptor = os.open(
            parts[-1],
            os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=parent,
        )
        info = os.fstat(descriptor)
        identity = expected_before
        if (info.st_dev, info.st_ino) != identity:
            journal_failure()
            raise AdapterError(
                "Workflow output FD changed during open", "access"
            )
        handles.append((descriptor, identity, False, parent, parts[-1]))
        if value == "true" and info.st_size != 0:
            raise AdapterError("Fresh workflow output required", "access")

        def verify():
            output_parent(handles[0][0], root, root_id)
            for fd, expected, directory, base, name in handles[1:]:
                output_identity(fd, expected, directory)
                named = os.stat(name, dir_fd=base, follow_symlinks=False)
                if (named.st_dev, named.st_ino) != expected:
                    raise AdapterError("Workflow output path changed", "access")

        verify()
        line = ("pacing_ready=" + value + "\n").encode()
        if os.write(descriptor, line) != len(line):
            raise AdapterError("Incomplete workflow output signal", "access")
        verify()
        os.fsync(descriptor)
        verify()
    finally:
        primary = sys.exc_info()[1]
        errors = []
        for fd, expected, directory, _, _ in reversed(handles):
            try:
                output_close(fd, expected, directory)
            except BaseException as error:
                errors.append(error)
        if errors and primary is None:
            raise errors[0]


def journal_export_envelope(path, envelope, atomic=False, signal=False):
    """Retain owned output references through finalization and all releases."""
    parent, root, parent_id = output_open_parent(path)
    name = os.path.basename(path)
    handles = []
    named_id = None
    temporary = None
    primary = None
    try:
        try:
            named_before = os.stat(name, dir_fd=parent, follow_symlinks=False)
            old_expected = (named_before.st_dev, named_before.st_ino)
            old = os.open(
                name, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent
            )
        except FileNotFoundError:
            old = None
        if old is not None:
            info = os.fstat(old)
            named_id = old_expected
            named_after = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if (info.st_dev, info.st_ino) != named_id or (
                named_after.st_dev,
                named_after.st_ino,
            ) != named_id:
                journal_failure()
                raise AdapterError(
                    "Prior output changed during acquisition", "access"
                )
            handles.append((old, named_id))
            output_identity(old, named_id)
            if stat.S_IMODE(info.st_mode) != 0o600:
                raise AdapterError("Unsafe old pacing artifact", "access")
            if not atomic:
                output_poison(old, named_id)
                output_parent(parent, root, parent_id)
                named = os.stat(name, dir_fd=parent, follow_symlinks=False)
                if (named.st_dev, named.st_ino) != named_id:
                    raise AdapterError("Old artifact was replaced", "access")
                os.unlink(name, dir_fd=parent)
                named_id = None
        check_deadline()
        journal_before_wire()
        if callable(envelope):
            envelope = envelope()
        temporary = ".owned-pacing-" + os.urandom(16).hex() if atomic else name
        descriptor = os.open(
            temporary,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600,
            dir_fd=parent,
        )
        info = os.fstat(descriptor)
        named_new = os.stat(temporary, dir_fd=parent, follow_symlinks=False)
        identity = (named_new.st_dev, named_new.st_ino)
        if (info.st_dev, info.st_ino) != identity:
            journal_failure()
            raise AdapterError(
                "New output FD changed during acquisition", "access"
            )
        handles.append((descriptor, identity))
        guard = os.dup(descriptor)
        handles.append((guard, identity))
        raw = json.dumps(envelope, separators=(",", ":")).encode()
        if len(raw) > 16384:
            raise AdapterError("Oversized pacing artifact", "access")
        offset = 0
        while offset < len(raw):
            check_deadline()
            output_parent(parent, root, parent_id)
            output_identity(descriptor, identity)
            written = os.pwrite(descriptor, raw[offset:], offset)
            output_identity(descriptor, identity)
            if written <= 0:
                raise AdapterError("Incomplete pacing artifact write", "access")
            offset += written
        output_identity(descriptor, identity)
        os.ftruncate(descriptor, len(raw))
        output_identity(descriptor, identity)
        os.fsync(descriptor)
        before = output_identity(guard, identity)
        actual = os.pread(guard, 16385, 0)
        after = output_identity(guard, identity)
        if actual != raw or journal_version(before) != journal_version(after):
            raise AdapterError("Pacing artifact changed during read", "access")
        output_parent(parent, root, parent_id)
        if atomic:
            try:
                current = os.stat(name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                current = None
            if (
                None if current is None else (current.st_dev, current.st_ino)
            ) != named_id:
                raise AdapterError("Prior pacing artifact changed", "access")
            os.replace(temporary, name, src_dir_fd=parent, dst_dir_fd=parent)
            temporary = None
        os.fsync(parent)
        journal_before_wire()
        if signal:
            journal_output_signal("true")
        journal_before_wire()
        output_parent(parent, root, parent_id)
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        output_identity(descriptor, identity)
        output_identity(guard, identity)
        if (current.st_dev, current.st_ino) != identity:
            raise AdapterError("Final pacing artifact was replaced", "access")
    except BaseException:
        journal_failure()
        raise
    finally:
        primary = sys.exc_info()[1]
        errors = []
        failed = primary is not None or _JOURNAL_FATAL
        if failed:
            for fd, identity in handles:
                with contextlib.suppress(BaseException):
                    output_poison(fd, identity)
        for fd, identity in reversed(handles):
            try:
                output_close(fd, identity)
            except BaseException as error:
                errors.append(error)
        try:
            output_close(parent, parent_id, True)
        except BaseException as error:
            errors.append(error)
        if failed or errors or _JOURNAL_FATAL:
            # Reopen only the safely owned current output for the known ID.
            # Existing unsafe/replacement objects must remain untouched.
            with contextlib.suppress(BaseException):
                journal_invalidate_known_output(path, handles, parent_id)
            if signal:
                with contextlib.suppress(BaseException):
                    journal_output_signal("false")
        if errors and primary is None:
            raise errors[0]


def journal_invalidate_known_output(path, handles, expected_parent):
    """Last-close recovery cannot invalidate a different replacement inode."""
    parent, root, parent_id = output_open_parent(path)
    if parent_id != expected_parent:
        output_close(parent, parent_id, True)
        raise AdapterError("Original output parent replaced", "access")
    descriptor = None
    identity = None
    try:
        named_before = os.stat(
            os.path.basename(path), dir_fd=parent, follow_symlinks=False
        )
        identity = (named_before.st_dev, named_before.st_ino)
        if identity not in [expected for _, expected in handles]:
            raise AdapterError("Unrelated owned output preserved", "access")
        descriptor = os.open(
            os.path.basename(path),
            os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
            dir_fd=parent,
        )
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) != identity:
            raise AdapterError("Owned cleanup FD changed", "access")
        if identity not in [expected for _, expected in handles]:
            raise AdapterError("Unrelated owned output preserved", "access")
        output_parent(parent, root, parent_id)
        output_poison(descriptor, identity)
        output_parent(parent, root, parent_id)
        current = os.stat(
            os.path.basename(path), dir_fd=parent, follow_symlinks=False
        )
        if (current.st_dev, current.st_ino) == identity:
            os.unlink(os.path.basename(path), dir_fd=parent)
            os.fsync(parent)
    finally:
        if descriptor is not None:
            output_close(descriptor, identity)
        output_close(parent, parent_id, True)


def journal_close_acquired(descriptor, expected):
    """Rollback only an actual named acquisition, never an unknown FD."""
    if expected is None:
        return
    primary = sys.exc_info()[1]
    try:
        info = os.fstat(descriptor)
        if (info.st_dev, info.st_ino) != expected:
            raise AdapterError("Acquired descriptor was recycled", "access")
        os.close(descriptor)
    except BaseException:
        journal_failure()
        if primary is None:
            raise


def journal_open_directory(path):
    before = os.stat(path, follow_symlinks=False)
    expected = (before.st_dev, before.st_ino)
    descriptor = os.open(
        path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    )
    try:
        info = journal_descriptor(descriptor, expected, True)
        current = os.stat(path, follow_symlinks=False)
        if (current.st_dev, current.st_ino) != expected:
            raise AdapterError(
                "Publisher parent changed at acquisition", "access"
            )
        return descriptor, expected
    except BaseException:
        journal_failure()
        with contextlib.suppress(BaseException):
            journal_close_acquired(descriptor, expected)
        raise


def journal_open_original(parent, name, flags, expected=None):
    """Validate both named generations before publishing an FD as authority."""
    try:
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        previous = (before.st_dev, before.st_ino)
    except FileNotFoundError:
        previous = None
        if not flags & os.O_CREAT:
            raise
        flags |= os.O_EXCL
    if expected is not None and previous != expected:
        raise AdapterError("Expected publisher inode changed", "access")
    descriptor = os.open(
        name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=parent
    )
    safe_close = previous
    try:
        named = os.stat(name, dir_fd=parent, follow_symlinks=False)
        identity = (named.st_dev, named.st_ino)
        if previous is not None and identity != previous:
            raise AdapterError("Publisher name changed during open", "access")
        journal_descriptor(descriptor, identity)
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (current.st_dev, current.st_ino) != identity:
            raise AdapterError(
                "Publisher file changed at acquisition", "access"
            )
        safe_close = identity
        _JOURNAL_ACQUIRED_IDS[descriptor] = identity
        return descriptor, identity
    except BaseException:
        journal_failure()
        with contextlib.suppress(BaseException):
            journal_close_acquired(descriptor, safe_close)
        raise


_JOURNAL_ACQUIRED_IDS = {}


def journal_lifecycle_open(path, create):
    """Capture the actual collection acquisition before flock or cleanup."""
    directory = os.path.dirname(path)
    named = os.stat(directory, follow_symlinks=False)
    parent_id = (named.st_dev, named.st_ino)
    parent = os.open(
        directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_NONBLOCK
    )
    descriptor = identity = None
    try:
        held = os.fstat(parent)
        current = os.stat(directory, follow_symlinks=False)
        if (held.st_dev, held.st_ino) != parent_id or (
            current.st_dev,
            current.st_ino,
        ) != parent_id:
            raise AdapterError("Lifecycle parent changed during open", "access")
        flags = os.O_RDWR | (os.O_CREAT if create else 0)
        descriptor, identity = journal_open_original(
            parent, os.path.basename(path), flags
        )
        return descriptor
    except BaseException:
        journal_failure()
        if descriptor is not None:
            with contextlib.suppress(BaseException):
                journal_close_acquired(descriptor, identity)
        raise
    finally:
        primary = sys.exc_info()[1]
        try:
            journal_close_acquired(parent, parent_id)
        except BaseException:
            if descriptor is not None:
                with contextlib.suppress(BaseException):
                    journal_close_acquired(descriptor, identity)
            if primary is None:
                raise


class HeaderRateLimitStop(AdapterError):
    """A header-only HTTP 429 stop assessed after safe closure."""


@contextlib.contextmanager
def header_rate_limit_response(response):
    """Retain existing barriers when closing an HTTP 429 fails."""
    try:
        with response:
            yield
    except HeaderRateLimitStop:
        raise
    except BaseException as error:
        error._header429_unassessed = True
        # Latch before any fallible best-effort diagnostics.
        with contextlib.suppress(BaseException):
            journal_failure()
        raise


if __name__ == "__main__":
    sys.exit(main())
