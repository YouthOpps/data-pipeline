"""Index the exact Université Paris-Saclay PhD Track announcement."""

import contextlib
import copy
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
from html.parser import HTMLParser
import json
import math
import os
from pathlib import Path
import re
import signal
import stat
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import argparse
import base64
import io
import sys
import zipfile

FAMILY = 'youthopps-saclay-publisher-v1'
USER_AGENT = 'YouthOppsBot/1.0 (+https://youthopps.org/bot/)'
ROBOTS = 'https://www.universite-paris-saclay.fr/robots.txt'
ENTRY = 'https://www.universite-paris-saclay.fr/phd-track-programme-daccompagnement-vers-le-doctorat'
URLS = (ROBOTS, ENTRY)
_EIDOS_REP = {
    'url': 'https://eidos.universite-paris-saclay.fr/robots.txt',
    'status': 200, 'unavailable': False, 'new_allowed': True, 'legacy_allowed': True,
    'body_sha256': 'cfeed488bc3adaf5891974eb0667fcf96a4e4cd9849ebcaad39787c2e3c65be5',
}
PARENT = Path('/tmp')
MAX_BODY = 8 * 1024 * 1024
MAX_STATE = 16384
MAX_CLOCK = 253402300799
BODY_SECONDS = 25
CLOCK = time
GATE_FAILED = False
AUDIT = {'requests': [], 'persistence': [], 'errors': []}
_GITHUB = 'https://api.github.com/repos/YouthOpps/data-source'
_PIPELINE = 'https://api.github.com/repos/YouthOpps/data-pipeline'
_WORKFLOW_PATH = '.github/workflows/fetch-fr-paris-saclay-phd-track.yml'
_ARTIFACT = 'fr-paris-saclay-phd-track-pacing-state'
_HOSTED_DECISION = 'https://github.com/YouthOpps/data-pipeline/issues/424#issuecomment-8063432062'
_HISTORY_WORKFLOW = 421943254
_RETAINED_HEAD = '3201d36c0d98e80a38620f3a8b8d71b95772c42d'
_RETAINED_ARCHIVE = 'sha256:fbd0ce76b619aa54cdb69eefb38d9805d3f9f354eef619fe03ec4259b9229e5c'
_RETAINED_STARTS = (
    1794949384.3112829, 1794949384.3135965, 1794949398.5969036,
    1794949398.6021018, 1794953188.5664055, 1794953188.5680954,
    1794953203.0309215, 1794953203.032766, 1794954037.2786708,
    1794954037.2810295, 1794954037.281085, 1794954052.4062028,
    1794954052.408576, 1794954052.4086194, 1794954445.1347392,
    1794954445.136327, 1794954445.136373, 1794954460.723864,
)
_HISTORY_START = {
    'cutoff': '2026-12-25T00:00:00Z',
    'history_incomplete': True,
    'retained_run': 44189997897,
    'retained_artifact': 14375524580,
    'retained_state_sha256':
        '3ad00905ad7dcbf171da2be29d5256f838e976ade7a38e4ef0ecc8cf427121e5',
    'unassessed_request': {
        'logical_id': '1d54f49bdf464aa4a6c4fbc1bb7935a9',
        'physical_id': 'e8a46108173b45719e4e3a3a088b43d8',
        'physical_started': 1794954460.723864,
        'target': ENTRY,
        'physical_pending': True,
        'in_flight': True,
        'outcome': 'reserved',
    },
}
_QA_APPROVAL = None
_QA_BRANCH = 'qa/424-saclay-phd-track-native'
_QA_PATH = '.github/workflows/verify-saclay-phd-track-424.yml'
_ACTIVE_AUTHORITY = None

class Stop(Exception):
    """The exact research attempt cannot proceed."""


class Deadline(Stop):
    """A physical operation or its closure exceeded its bound."""


class RateLimited(Stop):
    """A fully assessed timed limit, distinct from an unknown pending wire."""


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode()


def now():
    value = CLOCK.time()
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or not 0 <= value <= MAX_CLOCK):
        raise Stop('Unsupported current clock')
    return value


def decision(value):
    return (isinstance(value, str) and re.fullmatch(
        r'https://github\.com/YouthOpps/data-pipeline/issues/424'
        r'#issuecomment-[1-9][0-9]*', value))


def paths():
    leaf = FAMILY + '-' + str(os.getuid())
    return PARENT / leaf, PARENT / (leaf + '-issue424-adopted.claim')


def machine():
    return digest(Path('/etc/machine-id').read_bytes())


def source_sha():
    return digest(Path(__file__).read_bytes())



def identity(info):
    return (info.st_dev, info.st_ino)


def version(info):
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid,
            stat.S_IMODE(info.st_mode), info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def private_file(info):
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
            or info.st_nlink != 1 or stat.S_IMODE(info.st_mode) != 0o600):
        raise Stop('Unsafe owned file')


def parent_safe(info):
    mode = stat.S_IMODE(info.st_mode)
    if (not stat.S_ISDIR(info.st_mode)
            or not (mode == 0o1777 or info.st_uid in (0, os.getuid())
                    and not mode & 0o022)):
        raise Stop('Unsafe temporary parent')


def held_flock(fd):
    """Verify this open-file description, without silently reacquiring."""
    lines = Path('/proc/self/fdinfo/' + str(fd)).read_text().splitlines()
    if not any(line.startswith('lock:') and 'FLOCK' in line
               and 'WRITE' in line for line in lines):
        raise Stop('Original flock was lost')


def checked_close(handles, primary=None):
    errors = []
    for fd, expected in reversed(handles):
        try:
            if identity(os.fstat(fd)) != expected:
                raise Stop('Descriptor identity changed before close')
            os.close(fd)
        except BaseException as error:
            errors.append(error)
    if errors:
        global GATE_FAILED
        GATE_FAILED = True
        AUDIT['errors'].extend('descriptor-close:' + type(e).__name__
                               for e in errors)
        if primary is None:
            raise errors[0]


def validate(value):
    keys = {'schema', 'family', 'observed_at', 'not_before', 'interval',
            'page_interval', 'completed', 'inventory_completed', 'starts',
            'rate_limit_strikes', 'rate_limit_until',
            'legacy_rate_history_unknown', 'legacy_policy_history_unknown',
            'blocked', 'logical_id', 'completed_logical_id', 'physical_id',
            'completed_physical_id', 'physical_started', 'target',
            'in_flight', 'physical_pending', 'outcome', 'rates', 'policy', 'retained_eidos_rep'}
    if type(value) is dict and 'history_start' in value:
        if canonical(value['history_start']) != canonical(_HISTORY_START):
            raise Stop('Invalid historical source provenance')
        keys.add('history_start')
    if type(value) is not dict or set(value) != keys:
        raise Stop('Unknown research state shape')
    if type(value['schema']) is not int or value['schema'] != 1:
        raise Stop('Unknown research state schema')
    if value['family'] != FAMILY:
        raise Stop('Wrong university family')
    numbers = ('observed_at', 'not_before', 'interval', 'page_interval',
               'completed', 'inventory_completed', 'rate_limit_until',
               'physical_started')
    for key in numbers:
        v = value[key]
        if (type(v) not in (int, float) or not math.isfinite(v) or v < 0
                or key not in ('interval', 'page_interval')
                and v > MAX_CLOCK):
            raise Stop('Unsupported research number: ' + key)
    if value['interval'] < 12.2 or value['page_interval'] < 30:
        raise Stop('Research floor was weakened')
    for key in ('legacy_rate_history_unknown',
                'legacy_policy_history_unknown', 'blocked', 'in_flight',
                'physical_pending'):
        if type(value[key]) is not bool:
            raise Stop('Invalid research flag')
    if (not value['legacy_rate_history_unknown']
            or not value['legacy_policy_history_unknown']):
        raise Stop('Historical unknowns cannot be cleared by research')
    strikes = value['rate_limit_strikes']
    if type(strikes) is not int or strikes < 0:
        raise Stop('Invalid rate counter')
    starts = value['starts']
    if (type(starts) is not list or starts != sorted(set(starts))
            or any(type(t) not in (int, float) or not math.isfinite(t)
                   or not 0 <= t <= MAX_CLOCK for t in starts)):
        raise Stop('Invalid timing observations')
    if 'history_start' in value and not set(_RETAINED_STARTS).issubset(starts):
        raise Stop('Lost historical publisher observations')
    if (any(t > value['observed_at'] for t in starts)
            or value['completed'] > value['observed_at']
            or value['inventory_completed'] > value['completed']
            or value['physical_started'] > value['observed_at']):
        raise Stop('Research timing chronology differs')
    for key in ('logical_id', 'completed_logical_id', 'physical_id',
                'completed_physical_id'):
        v = value[key]
        if v is not None and (not isinstance(v, str)
                              or not re.fullmatch('[0-9a-f]{32}', v)):
            raise Stop('Invalid transaction owner')
    if value['target'] is not None and value['target'] not in URLS:
        raise Stop('Unreviewed target')
    if value['outcome'] not in ('initial_reviewed_state', 'reserved',
                                'response_assessed'):
        raise Stop('Invalid transaction outcome')
    if value['physical_pending'] and not value['in_flight']:
        raise Stop('Physical owner escaped logical owner')
    if value['in_flight'] != (
            value['logical_id'] != value['completed_logical_id']):
        raise Stop('Logical ownership mismatch')
    if value['physical_pending'] != (
            value['physical_id'] != value['completed_physical_id']):
        raise Stop('Physical ownership mismatch')
    if type(value['rates']) is not list or len(value['rates']) > 32:
        raise Stop('Unassessed REP rate capacity')
    for rate in value['rates']:
        if (type(rate) is not dict or set(rate) != {'count', 'period'}
                or type(rate['count']) is not int or rate['count'] < 1
                or type(rate['period']) not in (int, float)
                or not math.isfinite(rate['period'])
                or not 0 < rate['period'] <= MAX_CLOCK):
            raise Stop('Unsupported REP rate')
    if value['retained_eidos_rep'] != _EIDOS_REP:
        raise Stop('Original Eidos REP receipt differs')
    if value['policy'] is None:
        raise Stop('Missing established www REP receipt')
    if value['policy'] is not None:
        policy = value['policy']
        if (type(policy) is not dict or set(policy) != {
                'url', 'status', 'body_sha256', 'unavailable',
                'new_allowed', 'legacy_allowed'}
                or policy['url'] != ROBOTS
                or type(policy['status']) is not int
                or not 200 <= policy['status'] <= 599
                or not re.fullmatch('[0-9a-f]{64}', policy['body_sha256'])
                or any(type(policy[k]) is not bool for k in
                       ('unavailable', 'new_allowed', 'legacy_allowed'))):
            raise Stop('Untrusted REP provenance')
    return value


class Journal:
    """Original descriptors, flocks, parent and acknowledged bytes."""

    def __init__(self, expected):
        self.expected = expected
        self.handles = []
        self.directory = None
        self.fd = None
        self.ack = None
        self.ack_version = None
        self.capture_claim = None

    def verify_capture(self):
        verify_current_collection()
        self.verify()
        if self.capture_claim is None:
            raise Stop('No exclusive research capture authority')
        raw, expected = self.capture_claim
        named = os.stat('source-collection.claim',
                        dir_fd=self.directory, follow_symlinks=False)
        private_file(named)
        if (identity(named) != expected
                or read_private_claim(self.directory,
                                      'source-collection.claim') != raw):
            raise Stop('Original one-use research claim changed')

    def __enter__(self):
        global GATE_FAILED
        primary = None
        try:
            self.parent = os.open(
                PARENT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            p = os.fstat(self.parent)
            parent_safe(p)
            self.parent_id = identity(p)
            self.parent_metadata = (p.st_uid, p.st_gid,
                                    stat.S_IMODE(p.st_mode))
            if (list(self.parent_id) != self.expected['parent_identity']
                    or list(self.parent_metadata)
                    != self.expected['parent_metadata']):
                raise Stop('Initialized parent authority changed')
            self.handles.append((self.parent, self.parent_id))
            leaf, _ = paths()
            self.directory = os.open(
                leaf.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW,
                dir_fd=self.parent)
            d = os.fstat(self.directory)
            self.directory_id = identity(d)
            self.handles.append((self.directory, self.directory_id))
            if list(self.directory_id) != self.expected['directory_identity']:
                raise Stop('Initialized directory was replaced')
            self.files = {}
            for name in ('collection.lock', 'state.lock', 'state.json'):
                fd = os.open(name, os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK,
                             dir_fd=self.directory)
                info = os.fstat(fd)
                private_file(info)
                self.files[name] = (fd, identity(info))
                self.handles.append((fd, identity(info)))
                if name != 'state.json':
                    if list(identity(info)) != self.expected['locks'][name]:
                        raise Stop('Initialized lock was replaced')
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.fd = self.files['state.json'][0]
            if list(self.files['state.json'][1]) != self.expected[
                    'state_identity']:
                raise Stop('Initialized journal was replaced')
            self.verify()
            self.read()
            return self
        except BaseException as error:
            GATE_FAILED = True
            primary = error
            raise
        finally:
            if primary is not None:
                checked_close(self.handles, primary)

    def verify(self):
        p = os.fstat(self.parent)
        named = PARENT.lstat()
        parent_safe(p)
        if (identity(p) != identity(named) or identity(p) != self.parent_id
                or (p.st_uid, p.st_gid, stat.S_IMODE(p.st_mode))
                != self.parent_metadata
                or (named.st_uid, named.st_gid,
                    stat.S_IMODE(named.st_mode)) != self.parent_metadata):
            raise Stop('Original temporary parent authority changed')
        leaf, _ = paths()
        d = os.fstat(self.directory)
        named = os.stat(leaf.name, dir_fd=self.parent,
                        follow_symlinks=False)
        if (identity(d) != self.directory_id
                or identity(named) != self.directory_id
                or not stat.S_ISDIR(d.st_mode) or d.st_uid != os.getuid()
                or stat.S_IMODE(d.st_mode) != 0o700
                or named.st_uid != d.st_uid or named.st_gid != d.st_gid
                or stat.S_IMODE(named.st_mode) != 0o700):
            raise Stop('Original family directory authority changed')
        if ([d.st_uid, d.st_gid, stat.S_IMODE(d.st_mode)]
                != self.expected['directory_metadata']):
            raise Stop('Original family metadata changed')
        for name, (fd, expected) in self.files.items():
            info = os.fstat(fd)
            named = os.stat(name, dir_fd=self.directory,
                            follow_symlinks=False)
            private_file(info)
            private_file(named)
            if identity(info) != expected or identity(named) != expected:
                raise Stop('Original journal or lock was replaced')
            if name != 'state.json':
                held_flock(fd)
            elif [info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode),
                  info.st_nlink] != self.expected['state_metadata']:
                raise Stop('Original state metadata changed')

    def read(self):
        self.verify()
        before = os.fstat(self.fd)
        if not 0 < before.st_size <= MAX_STATE:
            raise Stop('Missing or empty established journal')
        raws = []
        for _ in range(2):
            raw = b''
            while len(raw) < before.st_size:
                self.verify()
                segment = os.pread(
                    self.fd, before.st_size - len(raw), len(raw))
                if not segment:
                    raise Stop('Short established journal read')
                raw += segment
            raws.append(raw)
        self.verify()
        after = os.fstat(self.fd)
        if version(before) != version(after) or raws[0] != raws[1]:
            raise Stop('Journal changed during read')
        if self.ack is not None and (
                self.ack != raws[0] or self.ack_version != version(after)):
            raise Stop('Acknowledged journal generation changed')
        self.state = validate(json.loads(raws[0]))
        self.ack = raws[0]
        self.ack_version = version(after)
        return copy.deepcopy(self.state)

    def invalidate_owned(self, prospective=None):
        try:
            self.verify()
            info = os.fstat(self.fd)
            raw = os.pread(self.fd, MAX_STATE + 1, 0)
            if (self.ack_version is None
                    or raw not in (self.ack, prospective)
                    or version(info) != version(os.fstat(self.fd))):
                return
            os.ftruncate(self.fd, 0)
            os.fsync(self.fd)
        except BaseException as error:
            AUDIT['errors'].append('invalidation:' + type(error).__name__)

    def save(self, value):
        global GATE_FAILED
        validate(value)
        before = self.read()
        monotonic = ('observed_at', 'not_before', 'interval', 'page_interval',
                     'completed', 'inventory_completed', 'rate_limit_strikes',
                     'rate_limit_until')
        if (any(value[k] < before[k] for k in monotonic)
                or before['blocked'] and not value['blocked']
                or before.get('history_start') != value.get('history_start')
                or not retained_starts(before, value)
                or any(rate not in value['rates']
                       for rate in before['rates'])):
            GATE_FAILED = True
            raise Stop('Retained constraints cannot be weakened')
        raw = canonical(value)
        event = {'before': before, 'after': None,
                 'intended': copy.deepcopy(value),
                 'bytes': raw, 'acknowledged': False,
                 'monotonic': CLOCK.monotonic()}
        AUDIT['persistence'].append(event)
        if len(raw) > MAX_STATE:
            GATE_FAILED = True
            raise Stop('Research journal capacity exceeded')
        try:
            self.verify()
            offset = 0
            while offset < len(raw):
                self.verify()
                count = os.pwrite(self.fd, raw[offset:], offset)
                if count <= 0:
                    raise Stop('Short journal write')
                offset += count
            os.ftruncate(self.fd, len(raw))
            os.fsync(self.fd)
            self.verify()
            stored = os.pread(self.fd, MAX_STATE + 1, 0)
            if stored != raw:
                raise Stop('Journal readback differs')
            self.ack = raw
            self.ack_version = version(os.fstat(self.fd))
            self.state = copy.deepcopy(value)
            event['after'] = copy.deepcopy(value)
            event['acknowledged'] = True
            event['completed_monotonic'] = CLOCK.monotonic()
        except BaseException as error:
            GATE_FAILED = True
            event['error'] = type(error).__name__
            # An irreversible capture claim also denies every fresh reentry.
            # Never touch an unrelated or stronger replacement generation.
            self.invalidate_owned(raw)
            raise
        finally:
            event['RAM_state'] = copy.deepcopy(self.state)
            try:
                self.verify()
                before_read = os.fstat(self.fd)
                actual = os.pread(self.fd, MAX_STATE + 1, 0)
                if version(before_read) != version(os.fstat(self.fd)):
                    raise Stop('Post-write capture generation changed')
                event['actual_journal_bytes'] = actual
            except BaseException as capture_error:
                event['actual_journal_unavailable'] = type(
                    capture_error).__name__

    def __exit__(self, kind, error, traceback):
        global GATE_FAILED
        primary = error
        try:
            self.read()
        except BaseException as own:
            GATE_FAILED = True
            if primary is None:
                primary = own
        try:
            checked_close(self.handles, primary)
        except BaseException:
            GATE_FAILED = True
            raise
        if primary is not None and error is None:
            raise primary
        return False


def create_once(parent, name, value):
    raw = canonical(value)
    fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=parent)
    expected = identity(os.fstat(fd))
    primary = None
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            if count <= 0:
                raise Stop('Incomplete exclusive claim')
            offset += count
        os.fsync(fd)
        private_file(os.fstat(fd))
        named = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if identity(named) != expected or os.pread(fd, len(raw) + 1, 0) != raw:
            raise Stop('Exclusive claim readback differs')
        os.fsync(parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close([(fd, expected)], primary)
    return raw, expected



@contextlib.contextmanager
def operation_deadline():
    """The repeated cancellation also bounds close during unwinding."""
    old_handler = signal.getsignal(signal.SIGALRM)
    old_timer = signal.getitimer(signal.ITIMER_REAL)
    started = time.monotonic()

    def expired(signum, frame):
        signal.setitimer(signal.ITIMER_REAL, 0.25, 0.25)
        raise Deadline('University operation deadline')

    signal.signal(signal.SIGALRM, expired)
    first = (min(BODY_SECONDS, old_timer[0]) if old_timer[0] > 0
             else BODY_SECONDS)
    signal.setitimer(signal.ITIMER_REAL, first)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old_handler)
        if old_timer[0] > 0:
            signal.setitimer(signal.ITIMER_REAL,
                             max(0.000001, old_timer[0]
                                 - (time.monotonic() - started)),
                             old_timer[1])


def date_patterns():
    short = r'(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)'
    long = r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)'
    month = r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)'
    clock = r'[0-9]{2}:[0-9]{2}:[0-9]{2}'
    return (short + r', *[0-9]{2} ' + month + r' [0-9]{4,} '
            + clock + r' GMT', long + r', *[0-9]{2}-' + month
            + r'-[0-9]{2} ' + clock + r' GMT', short + ' ' + month
            + r' (?:[0-9]{2}| [0-9]) ' + clock + r' [0-9]{4,}')


def http_date(value, reference):
    form = next((i for i, p in enumerate(date_patterns())
                 if re.fullmatch(p, value, re.I)), None)
    if form is None:
        return None
    parsed = parsedate_to_datetime(value)
    if form == 1:
        ref = datetime.fromtimestamp(reference, timezone.utc)
        year = ref.year // 100 * 100 + int(
            re.search(r'-([0-9]{2}) ', value)[1])
        parsed = parsed.replace(year=year)
        lower = (ref.year - 50, ref.month, ref.day, ref.hour,
                 ref.minute, ref.second)
        upper = (ref.year + 50, ref.month, ref.day, ref.hour,
                 ref.minute, ref.second)
        parts = lambda d: (d.year, d.month, d.day, d.hour, d.minute, d.second)
        if parts(parsed) <= lower:
            parsed = parsed.replace(year=year + 100)
        if parts(parsed) > upper:
            parsed = parsed.replace(year=parsed.year - 100)
    if parsed.utcoffset() is None:
        if form != 2:
            return None
        parsed = parsed.replace(tzinfo=timezone.utc)
    if parsed.utcoffset() != timedelta(0):
        return None
    return parsed.timestamp()


def known_status(journal, status, robots):
    state = journal.read()
    if status in (401, 403) and not robots:
        state['blocked'] = True
        journal.save(state)
    if status != 429:
        return
    stamp = now()
    state['rate_limit_strikes'] += 1
    unsupported = False
    for key, floor in [('interval', 12.2), ('page_interval', 30)]:
        doubled = state[key] * 2
        if math.isfinite(doubled):
            state[key] = max(doubled, floor)
        else:
            unsupported = True
    state['rate_limit_until'] = max(state['rate_limit_until'], stamp + 1800)
    state['not_before'] = max(state['not_before'], state['rate_limit_until'])
    journal.save(state)
    if unsupported or state['rate_limit_strikes'] > 28:
        raise Stop('Unrepresentable repeated rate limit; pending retained')
    until = stamp + 1800 * 2 ** (state['rate_limit_strikes'] - 1)
    if not math.isfinite(until) or until > MAX_CLOCK:
        raise Stop('Unrepresentable rate clock; pending retained')
    state['rate_limit_until'] = max(state['rate_limit_until'], until)
    state['not_before'] = max(state['not_before'], until)
    journal.save(state)


def retry_after(journal, headers):
    fields = headers.get_all('Retry-After', [])
    date = '(?:' + '|'.join(date_patterns()) + ')'
    ambiguous = False
    state = journal.read()
    stamp = now()
    untils = []
    for field in fields:
        if not isinstance(field, str):
            ambiguous = True
            continue
        value = field.strip()
        values = [value]
        if ',' in value and not re.fullmatch(date, value, re.I):
            ambiguous = True
            values = [m[1] for m in re.finditer(
                r'(?:^|,\s*)(' + date + r'|[0-9]+)(?=\s*(?:,|$))',
                value, re.I)]
        for value in values:
            try:
                if re.fullmatch('[0-9]+', value):
                    if len(value) > 12:
                        raise ValueError('Unsupported positive delay')
                    until = stamp + int(value)
                else:
                    until = http_date(value, stamp)
                    if until is None:
                        # Invalid fields create no hold or weaker allowance.
                        if value:
                            ambiguous = True
                        continue
                if not math.isfinite(until) or until > MAX_CLOCK:
                    raise ValueError('Unsupported positive clock')
                if until > stamp:
                    untils.append(until)
            except (ValueError, OverflowError, TypeError):
                ambiguous = True
    if untils:
        state['not_before'] = max(state['not_before'], *untils)
        state['rate_limit_until'] = max(state['rate_limit_until'], *untils)
        journal.save(state)
    if ambiguous:
        raise Stop('Unassessed Retry-After framing; pending retained')


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r'\s+', '', attrs.get('style', '').lower())
        hidden = (tag in ('script', 'style', 'template', 'nav', 'aside',
                          'footer') or 'hidden' in attrs
                  or attrs.get('aria-hidden', '').lower() == 'true'
                  or 'display:none' in style or 'visibility:hidden' in style)
        if tag not in ('br', 'img', 'hr', 'meta', 'link', 'input', 'source',
                       'area', 'base', 'col', 'embed', 'param', 'track',
                       'wbr'):
            self.stack.append((tag, hidden or any(
                x[1] for x in self.stack)))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, value):
        if not any(x[1] for x in self.stack):
            self.text.append(value)


def challenge(journal, body, headers, robots, status):
    encoding = headers.get_content_charset() or 'utf-8'
    text = body.decode(encoding, 'strict')
    if '<' in text:
        visible = Visible()
        visible.feed(text)
        text = ' '.join(visible.text)
    elif robots:
        # REP comments are not a visible human verification page.
        text = '\n'.join(x for x in text.splitlines()
                         if not x.lstrip().startswith('#'))
    text = ' '.join(text.casefold().split())
    phrases = ['verify you are human', 'verify that you are human',
               'complete the captcha', 'checking your browser',
               'enable javascript and cookies to continue']
    if not robots and status != 429:
        phrases += ['access denied', 'permission denied', 'request denied',
                    'request blocked', 'unusual traffic']
    if any(p in text for p in phrases):
        state = journal.read()
        state['blocked'] = True
        journal.save(state)
        raise Stop('Actual visible publisher challenge or denial')
    return text


def framing(headers):
    lengths = headers.get_all('Content-Length', [])
    transfers = headers.get_all('Transfer-Encoding', [])
    if len(lengths) > 1 or len(transfers) > 1 or lengths and transfers:
        raise Stop('Ambiguous response framing')
    if transfers and transfers[0].strip().casefold() != 'chunked':
        raise Stop('Unsupported transfer coding')
    if lengths:
        if not re.fullmatch('[0-9]+', lengths[0].strip()):
            raise Stop('Invalid content length')
        length = int(lengths[0])
        if length > MAX_BODY:
            raise Stop('Body exceeds the bounded research scope')
        return length
    return None


def robot_policy(journal, body, status):
    if 400 <= status < 500 and status != 429:
        return True, True, True
    if status != 200:
        raise Stop('REP unreachable or redirected; no follow')
    text = body.decode('utf-8-sig', 'strict')
    groups, agents, rules, directives = [], [], [], []
    saw_rule = False
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if not line or ':' not in line:
            continue
        name, value = (p.strip() for p in line.split(':', 1))
        name = name.casefold()
        if name == 'user-agent':
            if not value:
                raise Stop('Unassessed empty REP product token')
            if saw_rule:
                groups.append((agents, rules, directives))
                agents, rules, directives, saw_rule = [], [], [], False
            agents.append(value.casefold())
        elif agents:
            saw_rule = True
            if name in ('allow', 'disallow'):
                rules.append((name, value))
            elif name in ('crawl-delay', 'request-rate'):
                directives.append((name, value))
    if agents:
        groups.append((agents, rules, directives))
    state = journal.read()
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
                            raise Stop('Unassessed REP delay')
                        state['interval'] = max(state['interval'], delay)
                    else:
                        match = re.fullmatch(
                            r'([0-9]+)\s*/\s*([0-9]+)', value)
                        if not match:
                            raise Stop('Unassessed REP request rate')
                        count, period = (int(x) for x in match.groups())
                        if count < 1 or not 0 < period <= MAX_CLOCK:
                            raise Stop('Unrepresentable REP request rate')
                        rate = {'count': count, 'period': period}
                        if rate not in state['rates']:
                            state['rates'].append(rate)
                        state['interval'] = max(
                            state['interval'], period / count)
                except (Stop, ValueError, OverflowError):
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
                        urllib.parse.urlsplit(ENTRY).path)):
                    matches.append((len(prefix.replace('*', '')),
                                    name == 'allow'))
        if matches:
            length = max(x[0] for x in matches)
            permitted.append(any(allow for n, allow in matches if n == length))
        else:
            permitted.append(True)
    if not all(permitted):
        state['blocked'] = True
    journal.save(state)
    if unassessed:
        raise Stop('Unassessed REP directive; known limits retained')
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


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
INFRASTRUCTURE_OPENER = urllib.request.build_opener(NoRedirect())


def wait_for_request(journal, inventory):
    while True:
        if GATE_FAILED:
            raise Stop('Publisher gate is latched closed')
        state = journal.read()
        if state['blocked'] or state['in_flight'] or state['physical_pending']:
            raise Stop('Retained refusal or unresolved transaction')
        stamp = now()
        boundary = max(state['not_before'], state['rate_limit_until'],
                       state['completed'] + state['interval'])
        if inventory:
            boundary = max(boundary, state['inventory_completed']
                           + state['page_interval'])
        rates = [{'count': 5, 'period': 60}] + state['rates']
        for rate in rates:
            starts = [x for x in state['starts']
                      if x > stamp - rate['period']]
            if len(starts) >= rate['count']:
                boundary = max(boundary,
                               starts[-rate['count']] + rate['period'])
        delay = boundary - stamp
        if delay <= 0:
            return
        if delay > 300:
            raise Stop('Retained timing exceeds bounded research scope')
        CLOCK.sleep(min(delay, 1))


def _request(journal, url):
    """Exactly one physical request; no retry or redirect path exists."""
    global GATE_FAILED
    if not isinstance(journal, Journal):
        raise Stop('Original owned journal authority required')
    journal.verify_capture()
    if (url not in URLS
            or urllib.parse.urlsplit(url).hostname != 'www.universite-paris-saclay.fr'):
        raise Stop('Unreviewed university URL or external origin')
    robots = url == ROBOTS
    prior = journal.read()
    if robots and AUDIT['requests']:
        raise Stop('The first-contact robots request was already consumed')
    if not robots:
        policy = prior['policy']
        if (prior['target'] != ROBOTS or policy['url'] != ROBOTS
                or not policy['new_allowed'] or not policy['legacy_allowed']
                or len(AUDIT['requests']) != 1):
            raise Stop('Exact current policy is required for the entry')
    wait_for_request(journal, not robots)
    state = journal.read()
    verify_before_request(state)
    state = journal.read()
    state.update(logical_id=uuid.uuid4().hex,
                 physical_id=uuid.uuid4().hex, physical_started=now(),
                 target=url, in_flight=True, physical_pending=True,
                 outcome='reserved')
    state['starts'] = sorted(set(
        state['starts'] + [state['physical_started']]))
    state['observed_at'] = max(state['observed_at'], state['physical_started'])
    journal.save(state)
    headers = {'User-Agent': USER_AGENT, 'Accept-Encoding': 'identity'}
    req = urllib.request.Request(url, headers=headers, method='GET')
    journal.verify()
    journal.verify_capture()
    if dict((k.casefold(), v) for k, v in req.header_items()).get(
            'user-agent') != USER_AGENT:
        raise Stop('Actual outbound bot identity differs')
    receipt = {'url': url, 'request_id': state['physical_id'],
               'start': CLOCK.monotonic(), 'wall_start': now(),
               'completion': None, 'wall_completion': None,
               'request_headers': list(req.header_items()), 'headers': [],
               'segments': []}
    response = None
    primary = None
    body = b''
    try:
        with operation_deadline():
            try:
                try:
                    receipt['reserved_wall'] = state['physical_started']
                    receipt['reservation_sha256'] = digest(journal.ack)
                    AUDIT['requests'].append(receipt)
                    opened_wall, opened_monotonic = now(), CLOCK.monotonic()
                    receipt['actual_wall_start'] = opened_wall
                    receipt['actual_start'] = opened_monotonic
                    response = OPENER.open(req, timeout=BODY_SECONDS)
                except urllib.error.HTTPError as error:
                    response = error
                status = response.status
                if type(status) is not int or not 200 <= status <= 599:
                    raise Stop('Unassessed response status')
                receipt['status'] = status
                known_status(journal, status, robots)
                response_headers = response.headers
                for pair in response_headers.raw_items():
                    receipt['headers'].append(pair)
                receipt['headers_complete'] = True
                retry_after(journal, response_headers)
                length = framing(response_headers)
                while True:
                    try:
                        segment = response.read(
                            min(65536, MAX_BODY + 1 - len(body)))
                    except BaseException as error:
                        partial = getattr(error, 'partial', b'')
                        if isinstance(partial, bytes) and partial:
                            receipt['segments'].append(partial)
                        receipt['read_error'] = type(error).__name__
                        raise
                    if not isinstance(segment, bytes):
                        raise Stop('Unassessed response byte type')
                    receipt['segments'].append(segment)
                    body += segment
                    if len(body) > MAX_BODY:
                        raise Stop('Body exceeded research bound')
                    if not segment:
                        break
                if length is not None and len(body) != length:
                    raise Stop('Incomplete declared response body')
                encoding = response_headers.get('Content-Encoding', '')
                if encoding.casefold().strip() not in ('', 'identity'):
                    raise Stop('Unassessed encoding; raw body retained')
                receipt['body_complete'] = True
                challenge(journal, body, response_headers, robots, status)
                if 300 <= status < 400:
                    raise Stop('Redirect captured, never followed')
                if robots and status != 429:
                    new, legacy, unavailable = robot_policy(
                        journal, body, status)
                    state = journal.read()
                    state['policy'] = {
                        'url': ROBOTS, 'status': status,
                        'body_sha256': digest(body),
                        'unavailable': unavailable, 'new_allowed': new,
                        'legacy_allowed': legacy}
                    if not new or not legacy:
                        state['blocked'] = True
                    journal.save(state)
                elif not robots and status not in (200, 429):
                    raise Stop('Unexpected content status; no retry')
            except BaseException as error:
                primary = error
                raise
            finally:
                if response is not None:
                    try:
                        response.close()
                        receipt['closed'] = True
                    except BaseException as error:
                        receipt['close_error'] = type(error).__name__
                        GATE_FAILED = True
                        if primary is None:
                            raise
                receipt['completion'] = CLOCK.monotonic()
                try:
                    receipt['wall_completion'] = now()
                except BaseException as error:
                    receipt['completion_clock_error'] = type(error).__name__
                    GATE_FAILED = True
                    if primary is None:
                        raise
        state = journal.read()
        stamp = now()
        state['starts'] = sorted(set(state['starts'] + [
            receipt['wall_start'], receipt['actual_wall_start'],
        ]))
        state.update(completed_physical_id=state['physical_id'],
                     completed_logical_id=state['logical_id'],
                     completed=stamp, observed_at=max(state['observed_at'],
                                                     stamp),
                     in_flight=False, physical_pending=False,
                     outcome='response_assessed')
        state['not_before'] = max(state['not_before'],
                                  stamp + state['interval'])
        if not robots:
            state['inventory_completed'] = max(state['inventory_completed'],
                                                stamp)
        journal.save(state)
        receipt['settled_sha256'] = digest(journal.ack)
        if status == 429:
            raise RateLimited('Assessed rate limit; cooldown retained')
        if state['blocked']:
            raise Stop('Explicit current REP refusal retained')
        return body
    except BaseException as error:
        if not isinstance(error, RateLimited):
            GATE_FAILED = True
        receipt['error'] = type(error).__name__
        raise


def request(journal, url):
    """Latch every pre-opener or received-response failure in this process."""
    global GATE_FAILED
    try:
        return _request(journal, url)
    except BaseException:
        GATE_FAILED = True
        raise


def read_private_claim(parent, name):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                 dir_fd=parent)
    primary = None
    expected = identity(os.fstat(fd))
    try:
        info = os.fstat(fd)
        private_file(info)
        raw = os.pread(fd, MAX_STATE + 1, 0)
        named = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if (version(info) != version(os.fstat(fd))
                or identity(named) != expected or len(raw) > MAX_STATE):
            raise Stop('Claim changed during read')
        return raw
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close([(fd, expected)], primary)



def capture(initialization):
    """Gate and latch one-use capture, including all finalizers."""
    global GATE_FAILED
    try:
        return _capture(initialization)
    except BaseException:
        GATE_FAILED = True
        raise

def create_hosted_namespace(retained):
    """Create an ephemeral hosted namespace from an authenticated owned state."""
    verify_current_collection()
    leaf, claim = paths()
    handles = []
    primary = None
    try:
        parent = os.open(PARENT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(parent)
        parent_safe(info)
        parent_id = identity(info)
        parent_meta = (info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode))
        handles.append((parent, parent_id))

        def verify_parent():
            p, named = os.fstat(parent), PARENT.lstat()
            if (identity(p) != parent_id or identity(named) != parent_id
                    or (p.st_uid, p.st_gid, stat.S_IMODE(p.st_mode))
                    != parent_meta
                    or (named.st_uid, named.st_gid,
                        stat.S_IMODE(named.st_mode)) != parent_meta):
                raise Stop('Initialization parent changed')
            parent_safe(p)

        verify_parent()
        for name in (leaf.name, claim.name):
            try:
                os.stat(name, dir_fd=parent, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise Stop('Existing university authority cannot be reset')
        pending_raw, pending_id = create_once(parent, claim.name, {
            'stage': 'pending', 'source_sha256': source_sha(),
            'history_sha256': _ACTIVE_AUTHORITY['lineage'], 'machine_sha256': machine(),
            'decision': _ACTIVE_AUTHORITY['decision']})
        verify_parent()
        os.mkdir(leaf.name, 0o700, dir_fd=parent)
        directory = os.open(leaf.name, os.O_RDONLY | os.O_DIRECTORY
                            | os.O_NOFOLLOW, dir_fd=parent)
        directory_id = identity(os.fstat(directory))
        handles.append((directory, directory_id))

        def verify_directory():
            verify_parent()
            d = os.fstat(directory)
            named = os.stat(leaf.name, dir_fd=parent,
                            follow_symlinks=False)
            if (identity(d) != directory_id or identity(named) != directory_id
                    or not stat.S_ISDIR(d.st_mode)
                    or d.st_uid != os.getuid()
                    or stat.S_IMODE(d.st_mode) != 0o700
                    or (named.st_uid, named.st_gid,
                        stat.S_IMODE(named.st_mode))
                    != (d.st_uid, d.st_gid, stat.S_IMODE(d.st_mode))):
                raise Stop('Initialization directory authority changed')

        state = validate(copy.deepcopy(retained))
        state_raw = canonical(validate(state))
        state_id = None
        locks = {}
        state_metadata = None
        for name, raw in [('collection.lock', b''), ('state.lock', b''),
                          ('state.json', state_raw)]:
            verify_directory()
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL
                         | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            expected = identity(os.fstat(fd))
            handles.append((fd, expected))
            private_file(os.fstat(fd))
            offset = 0
            while offset < len(raw):
                count = os.write(fd, raw[offset:])
                if count <= 0:
                    raise Stop('Initialization write incomplete')
                offset += count
            os.fsync(fd)
            if os.pread(fd, len(raw) + 1, 0) != raw:
                raise Stop('Initialization readback differs')
            if name == 'state.json':
                state_id = expected
                i = os.fstat(fd)
                state_metadata = [i.st_uid, i.st_gid,
                                  stat.S_IMODE(i.st_mode), i.st_nlink]
            else:
                locks[name] = list(expected)
        os.fsync(directory)
        verify_directory()
        d = os.fstat(directory)
        result = {'schema': 1, 'family': FAMILY,
                  'source_sha256': source_sha(),
                  'history_sha256': _ACTIVE_AUTHORITY['lineage'],
                  'machine_sha256': machine(),
                  'directory_identity': list(directory_id),
                  'directory_metadata': [d.st_uid, d.st_gid,
                                         stat.S_IMODE(d.st_mode)],
                  'parent_identity': list(parent_id),
                  'parent_metadata': list(parent_meta), 'locks': locks,
                  'state_identity': list(state_id),
                  'state_metadata': state_metadata,
                  'initializer_claim_identity': list(pending_id),
                  'state_sha256': digest(state_raw),
                  'decision': _ACTIVE_AUTHORITY['decision'],
                  'publisher_requests': 0}
        fd = os.open(claim.name, os.O_RDWR | os.O_NOFOLLOW,
                     dir_fd=parent)
        expected = identity(os.fstat(fd))
        handles.append((fd, expected))
        private_file(os.fstat(fd))
        named = os.stat(claim.name, dir_fd=parent, follow_symlinks=False)
        if (expected != pending_id or identity(named) != pending_id
                or os.pread(fd, len(pending_raw) + 1, 0) != pending_raw):
            raise Stop('Original initialization claim changed')
        raw = canonical(result)
        if os.pwrite(fd, raw, 0) != len(raw):
            raise Stop('Initialization claim write incomplete')
        os.ftruncate(fd, len(raw))
        os.fsync(fd)
        if os.pread(fd, len(raw) + 1, 0) != raw:
            raise Stop('Initialization claim differs')
        os.fsync(parent)
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close(handles, primary)
    return result

class AcademicHTML(HTMLParser):
    """Read structured visible facts only from the single programme document."""

    hidden_tags = {'head', 'script', 'style', 'template', 'nav', 'form', 'footer',
                   'aside', 'svg'}
    void_tags = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
                 'link', 'meta', 'param', 'source', 'track', 'wbr'}
    blocks = {'h1', 'h2', 'p', 'th', 'td', 'li'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.sections = []
        self.heading = None
        self.canonical = []
        self.main_count = 0
        self.body_count = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'link' and 'canonical' in (attrs.get('rel') or '').split():
            self.canonical.append(attrs.get('href'))
        if tag in self.void_tags:
            return
        parent = self.stack[-1] if self.stack else None
        style = attrs.get('style') or ''
        hidden = (parent is not None and parent['hidden'] or tag in self.hidden_tags
                  or 'hidden' in attrs or (attrs.get('aria-hidden') or '').casefold() == 'true'
                  or bool(re.search(r'(?:^|;)\s*(?:display\s*:\s*none|'
                                    r'visibility\s*:\s*hidden)\b', style, re.I)))
        in_main = (tag == 'main' or (parent is not None and parent['main'])) and not hidden
        if tag == 'main' and in_main:
            self.main_count += 1
        if tag == 'body' and not hidden:
            self.body_count += 1
        frame = {'tag': tag, 'hidden': hidden, 'main': in_main, 'text': [], 'links': [],
                 'href': attrs.get('href') if tag == 'a' else None, 'cells': []}
        self.stack.append(frame)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index]['tag'] == tag:
                break
        else:
            return
        frame = self.stack[index]
        del self.stack[index:]
        if frame['hidden'] or not frame['main']:
            return
        text = ' '.join(''.join(frame['text']).split())
        if tag in ('h1', 'h2'):
            self.heading = text
        if tag in self.blocks:
            self.sections.append((self.heading, tag, text, frame['links']))
        if tag == 'tr':
            self.sections.append((self.heading, tag, tuple(frame['cells']), []))
        if tag in ('td', 'th'):
            row = next((p for p in reversed(self.stack) if p['tag'] == 'tr'), None)
            if row is not None:
                row['cells'].append(text)
        if tag == 'a' and frame['href']:
            for node in self.stack:
                if node['tag'] in self.blocks:
                    node['links'].append((text, frame['href']))

    def handle_data(self, data):
        if not self.stack or self.stack[-1]['hidden'] or not self.stack[-1]['main']:
            return
        for frame in self.stack:
            if frame['tag'] in self.blocks or frame['tag'] == 'a':
                frame['text'].append(data)


SOURCE_ID = 'fr-paris-saclay-phd-track'
SOURCE_URL = ENTRY
DISPLAY_NAME = 'Université Paris-Saclay'
ATTRIBUTION = 'Source: Université Paris-Saclay, PhD Track'
TITLE = 'PhD Track : programme d’accompagnement vers le doctorat'
MONTHS = ('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
          'août', 'septembre', 'octobre', 'novembre', 'décembre')
_PERIOD = re.compile(
    r'du ([1-9][0-9]?) ([a-zéû]+) au ([1-9][0-9]?) ([a-zéû]+) (20[0-9]{2})', re.I
)
_DEPOSIT = re.compile(
    r"Déposer un dossier de candidature \(jusqu['’]au "
    r"([1-9][0-9]?)/([0-9]{1,2})/(20[0-9]{2}), ([0-9]{1,2})\s*h(?:\s*([0-9]{2}))?\)",
    re.I,
)


def exactly_one(items, context):
    items = list(items)
    if len(items) != 1:
        raise ValueError('Missing or ambiguous PhD Track ' + context)
    return items[0]


def extract_announcement(body):
    if (not body.lstrip().lower().startswith(b'<!doctype html')
            or not re.search(br'</body>\s*</html>\s*$', body, re.I)):
        raise ValueError('Incomplete programme HTML document')
    page = AcademicHTML()
    page.feed(body.decode('utf-8', 'strict'))
    page.close()
    if (page.main_count != 1 or page.body_count != 1
            or page.canonical not in ([ENTRY], [ENTRY.replace('https:', 'http:', 1)])
            or [text for _, tag, text, _ in page.sections if tag == 'h1'] != [TITLE]):
        raise ValueError('Exact PhD Track document identity differs')
    visible = ' '.join(text.casefold() for _, tag, text, _ in page.sections if tag != 'tr')
    if re.search(
            r'\b(?:accès automatisé|collecte automatisée|extraction automatisée|'
            r'extraction (?:de la|des) base[s]? de données|interdit[^.]{0,60}(?:reproduire|réutiliser)|'
            r'automat(?:ed|ic) (?:access|collection|requests?)|web scraping|prohibited reuse)\b',
            visible):
        raise ValueError('Programme page has a newly visible access or reuse condition')
    headings = [text for _, tag, text, _ in page.sections if tag == 'h2']
    calendar = exactly_one((x for x in headings if re.fullmatch(
        r'Calendrier 20[0-9]{2}\s*[-–]\s*20[0-9]{2}', x)), 'calendar')
    cohort_start, cohort_end = map(int, re.findall(r'20[0-9]{2}', calendar))
    period = exactly_one((cells[1] for section, tag, cells, _ in page.sections
                          if section == calendar and tag == 'tr' and len(cells) == 2
                          and cells[0] == 'Candidatures'), 'application row')
    dates = _PERIOD.fullmatch(period)
    if not dates:
        raise ValueError('Unsupported application dates')
    day_start, month_start, day_end, month_end, year = dates.groups()
    month_start, month_end = MONTHS.index(month_start.casefold()) + 1, MONTHS.index(month_end.casefold()) + 1
    end_year = int(year)
    opening = date(end_year - (month_start > month_end), month_start, int(day_start))
    closing = date(end_year, month_end, int(day_end))
    deposit = exactly_one((x for x in headings if x.startswith('Déposer un dossier de candidature')),
                          'submission heading')
    cutoff = _DEPOSIT.fullmatch(deposit)
    if not cutoff:
        raise ValueError('Unsupported application cutoff wording')
    day, month, year, hour, minute = cutoff.groups()
    cutoff_time = datetime(int(year), int(month), int(day), int(hour), int(minute or '0'))
    if cutoff_time.date() != closing or opening > closing or not (
            cohort_start <= opening.year <= end_year == cohort_end == cohort_start + 1):
        raise ValueError('Inconsistent programme calendar and cutoff')
    eligible = exactly_one((text.casefold() for section, tag, text, _ in page.sections
                            if section == 'Qui est concerné·e ?' and tag == 'p'),
                           'eligibility paragraph')
    if not all(phrase in eligible for phrase in (
            'actuellement inscrits en m1 à l’université paris-saclay',
            '2ème année d’école d’ingénieur',
            'sous réserve de suivre un m2 de l’université paris-saclay en 3ème année',
            'ouvert à toutes les disciplines')):
        raise ValueError('Programme eligibility wording changed')
    places = exactly_one(re.findall(r'\b([1-9][0-9]*) candidat·es seront sélectionné·es\b', eligible),
                         'selection count')
    benefits = ' '.join(text.casefold() for section, tag, text, _ in page.sections
                        if section == 'Contenu du programme' and tag == 'li')
    if not all(phrase in benefits for phrase in ('mentor', 'une bourse d’étude en master',
                                                'sous réserve d’un avis favorable de l’école doctorale')):
        raise ValueError('Programme funding wording changed')
    if not any(tag == 'p' and 'chaque étudiant doit prendre contact avec le référent désigné'
               in text.casefold() for _, tag, text, _ in page.sections):
        raise ValueError('Programme prerequisite wording changed')
    # A scheduled date does not prove a live submission route. This landing
    # page stays the only outgoing URL even when the publisher enables its form.
    live_label = [
        href for section, tag, _, links in page.sections
        if section == deposit and tag == 'p'
        for name, href in links
        if name == 'Déposer un dossier de candidature'
        and urllib.parse.urlsplit(urllib.parse.urljoin(ENTRY, href)).scheme == 'https'
        and urllib.parse.urlsplit(urllib.parse.urljoin(ENTRY, href)).hostname
        and not href.startswith(('#', '?'))
    ]
    if len(live_label) > 1:
        raise ValueError('Ambiguous PhD Track submission label')
    return {'cohort': cohort_end, 'places': int(places), 'opens': opening,
            'deadline': closing, 'documented_hour': cutoff_time.strftime('%H:%M'),
            'submission_enabled': bool(live_label)}


def expiry_day(clock):
    if clock.tzinfo is None:
        raise ValueError('PhD Track requires an aware check timestamp')
    return clock.astimezone(timezone(timedelta(hours=-12))).date()


def record_from_announcement(call, checked):
    stamp = checked.astimezone(timezone.utc).isoformat(timespec='milliseconds')
    # The public page supplies a time but no timezone. Use the documented
    # calendar date for cleanup and preserve the published time in the summary.
    first_certain_day = checked.astimezone(timezone(timedelta(hours=-12))).date()
    first_possible_day = checked.astimezone(timezone(timedelta(hours=14))).date()
    if call['deadline'] < expiry_day(checked):
        status = 'expired'
    elif (call['submission_enabled'] and call['opens'] <= first_certain_day
          and first_possible_day < call['deadline']):
        status = 'open'
    else:
        status = 'unknown'
    return {
        'id': f'{SOURCE_ID}-{call["cohort"]}',
        'title': f'Université Paris-Saclay PhD Track · {call["cohort"]} call',
        'url': ENTRY, 'source': SOURCE_ID, 'source_url': ENTRY, 'published_at': None,
        'summary': (
            f'Applications: {call["opens"].isoformat()} to {call["deadline"].isoformat()}, '
            f'{call["documented_hour"]} closing time (time zone unspecified). '
            f'{call["places"]} places for current Paris-Saclay M1 students or second-year '
            'engineering students who will pursue a Paris-Saclay M2 in year three. '
            'Contact the relevant Graduate School before applying. The track offers mentoring '
            'and master’s funding. The doctoral contract requires doctoral-school approval.'
        ),
        'tags': ['doctoral-pathway', 'university-admissions', 'research', 'master-students'],
        'category': 'scholarships', 'categories': ['scholarships'], 'kind': 'opportunity',
        'location': 'Paris-Saclay, France', 'language': 'fr', 'summary_language': 'en',
        'host_countries': ['FR'], 'eligible_countries': [], 'publisher_country': 'FR',
        'attribution': ATTRIBUTION, 'deadline': call['deadline'].isoformat(), 'status': status,
        'created_at': stamp, 'updated_at': stamp, 'first_seen_at': stamp,
        'last_seen_at': stamp, 'last_checked_at': stamp,
        'classification': {'method': 'editorial-review', 'status': 'unknown',
                           'evidence': [ENTRY]},
    }


def remove_expired_records(records, checked_at):
    checked = datetime.fromisoformat(checked_at.replace('Z', '+00:00'))
    earliest = expiry_day(checked)
    return [row for row in records if row['status'] != 'expired'
            and date.fromisoformat(row['deadline']) >= earliest]


class AdapterError(Exception):
    def __init__(self, message, stage='access', status=None):
        super().__init__(message)
        self.stage, self.status = stage, status


def retained_starts(before, after):
    removed = set(before['starts']) - set(after['starts'])
    period = max(90 * 86400, *(rate['period'] for rate in after['rates']), 60)
    return all(stamp <= after['observed_at'] - period for stamp in removed)


def cutoff_state(state):
    period = max(90 * 86400, *(rate['period'] for rate in state['rates']), 60)
    retained = _RETAINED_STARTS if 'history_start' in state else ()
    state['starts'] = [s for s in state['starts']
                       if s in retained or s > state['observed_at'] - period]
    return state


def safe_clock():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


def request_bytes(url, *, method='GET', headers=None, payload=None, maximum=8 * 1024 * 1024):
    """Receive bounded GitHub infrastructure responses and do not follow redirects."""
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ''
    if (parsed.scheme != 'https' or parsed.netloc != host or parsed.fragment
            or not (host == 'api.github.com'
                    or host.endswith(('.blob.core.windows.net', '.actions.githubusercontent.com')))):
        raise AdapterError('Unexpected GitHub infrastructure URL')
    if host != 'api.github.com' and (headers or method != 'GET' or payload is not None):
        raise AdapterError('Credentials or body refused for storage request')
    request = urllib.request.Request(url, method=method, data=payload,
                                     headers=headers or {})
    try:
        try:
            response = INFRASTRUCTURE_OPENER.open(request, timeout=20)
        except urllib.error.HTTPError as received:
            response = received
        with response:
            body = response.read(maximum + 1)
            if len(body) > maximum:
                raise AdapterError('GitHub infrastructure response exceeds its bound')
            return response.status, response.headers, body
    except (OSError, TimeoutError, ValueError):
        raise AdapterError('GitHub infrastructure response unavailable') from None


def workflow_api(path, allow_missing=False):
    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        raise AdapterError('GITHUB_TOKEN is required for pacing chronology')
    status, _, body = request_bytes(_PIPELINE + path, headers={
        'Authorization': 'Bearer ' + token,
        'Accept': 'application/vnd.github+json',
    })
    if allow_missing and status == 404:
        return None
    if status != 200:
        raise AdapterError('GitHub pacing chronology request failed', status=status)
    try:
        return json.loads(body)
    except (ValueError, UnicodeError):
        raise AdapterError('GitHub pacing chronology response malformed') from None


def workflow_definition(allow_missing=False):
    filename = _WORKFLOW_PATH.rsplit('/', 1)[-1]
    value = workflow_api('/actions/workflows/' + filename, allow_missing=allow_missing)
    if value is None:
        return None
    if (value.get('path') != _WORKFLOW_PATH or type(value.get('id')) is not int
            or value['id'] <= 0):
        raise AdapterError('Workflow definition identity differs')
    return value


def verify_run(row, workflow_id, run_id, attempt):
    if (row.get('id') != run_id or row.get('run_attempt') != attempt
            or row.get('workflow_id') != workflow_id or row.get('path') != _WORKFLOW_PATH
            or row.get('head_branch') != 'main'
            or row.get('head_repository', {}).get('full_name') != 'YouthOpps/data-pipeline'
            or row.get('repository', {}).get('full_name') != 'YouthOpps/data-pipeline'
            or not re.fullmatch(r'[0-9a-f]{40}', row.get('head_sha') or '')
            or row.get('event') not in ('push', 'workflow_dispatch', 'schedule')):
        raise AdapterError('Untrusted source workflow run')
    return row


def attempt_and_job(run, attempt, expect_status):
    verified = workflow_api(f"/actions/runs/{run['id']}/attempts/{attempt}")
    verify_run(verified, run['workflow_id'], run['id'], attempt)
    if verified['head_sha'] != run['head_sha'] or verified['status'] != expect_status:
        raise AdapterError('Source attempt head or status differs')
    result = workflow_api(f"/actions/runs/{run['id']}/attempts/{attempt}/jobs?per_page=100")
    jobs = result.get('jobs')
    if type(jobs) is not list or result.get('total_count') != 1 or len(jobs) != 1:
        raise AdapterError('One exact source collect job is required')
    job = jobs[0]
    if (job.get('run_id') != run['id'] or job.get('run_attempt') != attempt
            or job.get('head_sha') != run['head_sha'] or job.get('head_branch') != 'main'
            or job.get('status') != expect_status or job.get('name') != 'collect'):
        raise AdapterError('Foreign or incomplete source collect job')
    return verified, job


def source_at_revision(head):
    path = f'/contents/adapters/{SOURCE_ID}/adapter.py?ref={head}'
    blob = workflow_api(path)
    if blob.get('encoding') != 'base64':
        raise AdapterError('Producer source bytes unavailable')
    content = base64.b64decode(''.join(blob['content'].split()), validate=True)
    signed = hashlib.sha1(b'blob ' + str(len(content)).encode() + b'\x00' + content)
    if signed.hexdigest() != blob.get('sha'):
        raise AdapterError('Producer source blob differs')
    return digest(content)


def authenticated_hosted_run():
    if (os.environ.get('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'
            or not os.environ.get('DATA_SOURCE_TOKEN')):
        raise AdapterError('Hosted source requires its normal repository and publication credentials')
    run_id, attempt = [os.environ.get(key, '') for key in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT')]
    if not all(re.fullmatch(r'[1-9][0-9]*', value) for value in (run_id, attempt)):
        raise AdapterError('Malformed current workflow identity')
    definition = workflow_definition()
    if definition['state'] != 'active' or definition['id'] != _HISTORY_WORKFLOW:
        raise AdapterError('Hosted source workflow is not active')
    run_id, attempt = int(run_id), int(attempt)
    current = workflow_api(f'/actions/runs/{run_id}/attempts/{attempt}')
    verify_run(current, definition['id'], run_id, attempt)
    attempt_and_job(current, attempt, 'in_progress')
    head = os.environ.get('GITHUB_SHA')
    if (os.environ.get('GITHUB_WORKFLOW_SHA') != head
            or os.environ.get('GITHUB_WORKFLOW_REF')
            != 'YouthOpps/data-pipeline/' + _WORKFLOW_PATH + '@refs/heads/main'):
        raise AdapterError('Exact current workflow reference differs')
    if current['head_sha'] != head or source_at_revision(head) != source_sha():
        raise AdapterError('Current authenticated producer source does not match')
    return current


def inventory(workflow_id):
    """Read the entire bounded workflow chronology, without status filtering."""
    rows = []
    total = None
    for page in range(1, 11):
        result = workflow_api(f'/actions/workflows/{workflow_id}/runs?per_page=100&page={page}')
        batch = result.get('workflow_runs')
        count = result.get('total_count')
        if (type(count) is not int or not 1 <= count <= 1000
                or type(batch) is not list or len(batch) > 100
                or total is not None and total != count):
            raise AdapterError('Workflow chronology incomplete or exceeded its bound')
        total = count
        rows.extend(batch)
        if len(rows) >= total:
            break
        if len(batch) < 100:
            raise AdapterError('Workflow chronology prematurely ended')
    keys = [row.get('id') for row in rows]
    if len(rows) != total or len(set(keys)) != total:
        raise AdapterError('Workflow chronology contains missing or duplicate runs')
    return rows


def job_epoch(value):
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise AdapterError('Unaware exact source job timestamp')
    return dt.timestamp()


def exact_predecessor(current):
    rows = inventory(current['workflow_id'])
    matching = [r for r in rows if r['id'] == current['id']]
    if (current['workflow_id'] != _HISTORY_WORKFLOW or len(matching) != 1
            or matching[0]['run_attempt'] != current['run_attempt']
            or matching[0]['head_sha'] != current['head_sha']
            or matching[0]['status'] != 'in_progress'):
        raise AdapterError('Actual current workflow attempt missing from chronology')
    _, active = attempt_and_job(current, current['run_attempt'], 'in_progress')
    started_at = job_epoch(active['started_at'])
    completed = []
    for row in rows:
        verify_run(row, current['workflow_id'], row['id'], row['run_attempt'])
        if row['id'] == _HISTORY_START['retained_run'] and (
                row['run_attempt'] != 1 or row['status'] != 'completed'
                or row['head_sha'] != _RETAINED_HEAD or row['conclusion'] != 'failure'):
            raise AdapterError('Original producer changed or was rerun')
        if row['id'] == current['id']:
            last_attempt = row['run_attempt'] - 1
        elif row['status'] == 'completed':
            last_attempt = row['run_attempt']
        elif row['status'] in ('queued', 'waiting', 'pending', 'requested') and row['run_attempt'] == 1:
            waiting = workflow_api(f"/actions/runs/{row['id']}/attempts/1/jobs?per_page=2")
            if waiting.get('total_count') != 0 or waiting.get('jobs') != []:
                raise AdapterError('Unexpected queued producer job')
            continue
        else:
            raise AdapterError('Another source execution may own publisher access')
        for attempt in range(1, last_attempt + 1):
            run, job = attempt_and_job(row, attempt, 'completed')
            if run['id'] == _HISTORY_START['retained_run'] and (
                    run['event'] != 'push' or run['conclusion'] != 'failure'
                    or job['id'] != 134416528013 or job['conclusion'] != 'failure'
                    or job['started_at'] != '2026-11-17T22:26:02Z'
                    or job['completed_at'] != '2026-11-17T22:28:11Z'):
                raise AdapterError('Unverified original PhD Track producer')
            began, ended = job_epoch(job['started_at']), job_epoch(job['completed_at'])
            if not 0 < began <= ended <= started_at:
                raise AdapterError('Exact producer job has ambiguous chronology')
            completed.append((ended, run))
    if len({ended for ended, _ in completed}) != len(completed):
        raise AdapterError('Producer job completion order is ambiguous')
    if not completed:
        raise AdapterError('Missing established publisher history')
    prior = max(completed, key=lambda item: item[0])[1]
    if prior['id'] == _HISTORY_START['retained_run']:
        if (len(rows) != 2 or len(completed) != 1 or current['run_attempt'] != 1
                or job_epoch(current['created_at']) < job_epoch(_HISTORY_START['cutoff'])
                or started_at < job_epoch(_HISTORY_START['cutoff'])):
            raise AdapterError('The dated handoff requires the sole original producer')
    return prior


def approved_decision(value):
    return (isinstance(value, str) and re.fullmatch(
        r'https://github\.com/YouthOpps/data-pipeline/issues/424#issuecomment-[1-9][0-9]*', value))


def history_floor(state):
    """Keep unknown history, prior starts, policies, limits and all embargoes."""
    validate(state)
    if (digest(canonical(state)) != _HISTORY_START['retained_state_sha256']
            or tuple(state['starts']) != _RETAINED_STARTS
            or state['blocked'] or not state['policy']
            or not state['policy']['new_allowed'] or not state['policy']['legacy_allowed']):
        raise Stop('Unexpected historical publisher state or restriction')
    cutoff = datetime.fromisoformat(_HISTORY_START['cutoff']).timestamp()
    stamp = now()
    if state['observed_at'] >= cutoff or stamp < cutoff:
        raise Stop('Dated history boundary not reached')
    result = copy.deepcopy(state)
    result['history_start'] = copy.deepcopy(_HISTORY_START)
    result['observed_at'] = stamp
    result['not_before'] = max(state['not_before'], state['rate_limit_until'],
                               cutoff + max(state['interval'], state['page_interval']),
                               stamp + 60)
    # The old reservation stays unresolved in history_start. No completion is
    # inferred. The new journal has no transaction until the fresh REP check.
    unresolved = _HISTORY_START['unassessed_request']
    if (not state['in_flight'] or state['outcome'] != 'reserved'
            or any(state[key] != value for key, value in unresolved.items())):
        raise Stop('Unassessed historical reservation changed')
    result.update(logical_id=None, completed_logical_id=None, physical_id=None,
                  completed_physical_id=None, target=None, in_flight=False,
                  physical_pending=False, outcome='initial_reviewed_state')
    return validate(result)


def restore_hosted_state(prior):
    """The first production job consumed the QA transfer. Never reuse that seed."""
    if prior is None or prior['workflow_id'] != _HISTORY_WORKFLOW:
        raise AdapterError('Missing established publisher history')
    if prior['id'] == _HISTORY_START['retained_run']:
        if (prior['head_sha'] != _RETAINED_HEAD or prior['run_attempt'] != 1
                or prior['status'] != 'completed' or prior['conclusion'] != 'failure'):
            raise AdapterError('Unexpected dated predecessor')
        state = owned_pacing_state(prior, f'{_ARTIFACT}-1', {
            'artifact_id': _HISTORY_START['retained_artifact'],
            'artifact_sha256': _RETAINED_ARCHIVE,
        })
        return history_floor(state)
    state = owned_pacing_state(prior, f"{_ARTIFACT}-{prior['run_attempt']}")
    if state.get('history_start') != _HISTORY_START:
        raise AdapterError('Missing post-cutoff publisher provenance')
    return state


def owned_pacing_state(prior, name, approved_artifact=None):
    """Restore exact original owner bytes through the real GitHub artifact path."""
    result = workflow_api(f"/actions/runs/{prior['id']}/artifacts?per_page=100")
    artifacts = result.get('artifacts')
    if type(artifacts) is not list or len(artifacts) != result.get('total_count'):
        raise AdapterError('Prior owned artifact inventory incomplete')
    matching = [item for item in artifacts if item.get('name') == name]
    if len(matching) != 1:
        raise AdapterError('Newest exact prior pacing artifact is absent or ambiguous')
    item = matching[0]
    expected = item.get('digest') or ''
    zip_size = item.get('size_in_bytes')
    if (item.get('expired') is not False or type(zip_size) is not int
            or not 0 < zip_size <= 32768 or not re.fullmatch(r'sha256:[0-9a-f]{64}', expected)
            or type(item.get('id')) is not int or item['id'] <= 0
            or item.get('workflow_run', {}).get('id') != prior['id']
            or item.get('workflow_run', {}).get('head_sha') != prior['head_sha']
            or item['workflow_run'].get('head_branch') != 'main'
            or item['workflow_run'].get('repository_id') != 1163601208
            or item['workflow_run'].get('head_repository_id') != 1163601208):
        raise AdapterError('Foreign or unavailable predecessor artifact')
    if approved_artifact and (
            len(artifacts) != 1 or item['id'] != approved_artifact['artifact_id']
            or expected != approved_artifact['artifact_sha256']):
        raise AdapterError('Reviewed production artifact owner or digest differs')
    url = _PIPELINE + f"/actions/artifacts/{item['id']}/zip"
    code, headers, _ = request_bytes(url, maximum=10000, headers={
        'Authorization': 'Bearer ' + os.environ['GITHUB_TOKEN'],
        'Accept': 'application/vnd.github+json',
    })
    locations = headers.get_all('Location') or []
    if code != 302 or len(locations) != 1:
        raise AdapterError('Expected exact signed artifact redirect')
    location = urllib.parse.urlsplit(locations[0])
    if not (location.hostname or '').endswith(
            ('.blob.core.windows.net', '.actions.githubusercontent.com')):
        raise AdapterError('Unexpected signed artifact origin')
    code, _, raw = request_bytes(locations[0], maximum=32768)
    if code != 200 or len(raw) != zip_size or 'sha256:' + digest(raw) != expected:
        raise AdapterError('Signed artifact bytes differ')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if (len(members) != 1 or members[0].filename != 'pacing-state.json'
                or members[0].flag_bits & 1 or not 0 < members[0].file_size <= MAX_STATE
                or stat.S_ISLNK(members[0].external_attr >> 16)):
            raise AdapterError('Invalid pacing ZIP contents')
        envelope = json.loads(archive.read(members[0]))
    expected_owner = {
        'schema': 1, 'repository': 'YouthOpps/data-pipeline', 'source': SOURCE_ID,
        'run_id': prior['id'], 'run_attempt': prior['run_attempt'],
        'head_sha': prior['head_sha'], 'adapter_sha256': source_at_revision(prior['head_sha']),
    }
    if (type(envelope) is not dict
            or set(envelope) != set(expected_owner) | {'state','state_sha256'}
            or any(type(envelope[key]) is not type(value) or envelope[key] != value
                   for key, value in expected_owner.items())
            or digest(canonical(envelope['state'])) != envelope['state_sha256']):
        raise AdapterError('Owned pacing envelope differs from authenticated predecessor')
    return validate(envelope['state'])


def verify_current_collection():
    if GATE_FAILED or _ACTIVE_AUTHORITY is None or not __debug__:
        raise AdapterError('Current collection authority unavailable')
    if _ACTIVE_AUTHORITY['sha256'] != source_sha():
        raise AdapterError('Collection source bytes changed')


def verify_research_predecessor(seed):
    """Authenticate the exact retired public research run and captured journal."""
    expected_seed = '06ce0560c84ffb28f010b210e9d5756586f70ee98032da1f1692b332a81d632d'
    if digest(canonical(seed)) != expected_seed:
        raise AdapterError('Native QA seed differs from the original hosted terminal')
    api = 'https://api.github.com/repos/YouthOpps/ai-workspace'
    workflow = 421926461
    run_id = 44186502806

    def read(path):
        status, _, body = request_bytes(api + path, maximum=49152)
        if status != 200:
            raise AdapterError('Published research run identity is unavailable')
        return json.loads(body)

    definition = read(f'/actions/workflows/{workflow}')
    path = '.github/workflows/qa-saclay424-phd-track.yml'
    research = read(f'/actions/runs/{run_id}/attempts/1')
    inventory = read(f'/actions/workflows/{workflow}/runs?per_page=2')
    expected = {
        'id': run_id, 'path': path, 'workflow_id': workflow, 'run_attempt': 1,
        'head_sha': 'bed3d7936d3308512f5d3cc1702fb73ffb258d29',
        'head_branch': 'qa/saclay424-phd-track-hosted',
        'event': 'push', 'status': 'completed', 'conclusion': 'success',
    }
    runs = inventory.get('workflow_runs')
    if (definition.get('id') != workflow or definition.get('path') != path
            or definition.get('state') != 'disabled_manually'
            or inventory.get('total_count') != 1 or type(runs) is not list or len(runs) != 1
            or any(research.get(k) != v or runs[0].get(k) != v for k, v in expected.items())
            or any(research.get(k, {}).get('full_name') != 'YouthOpps/ai-workspace'
                   for k in ('repository', 'head_repository'))):
        raise AdapterError('Exact retired research owner differs')
    rows = read(f'/actions/runs/{run_id}/artifacts?per_page=2')
    artifacts = rows.get('artifacts')
    if rows.get('total_count') != 1 or type(artifacts) is not list or len(artifacts) != 1:
        raise AdapterError('Original hosted research artifact inventory differs')
    artifact = artifacts[0]
    expected_artifact = {
        'id': 14375101442, 'name': 'saclay424-phd-track-44186502806-1',
        'digest': 'sha256:ef4a90cb67a3a2c1e5718d3b9e9ec4b9df3146544eb2f338ce306d57c4a075ec',
        'size_in_bytes': 187796, 'expired': False,
    }
    if (any(artifact.get(k) != v for k, v in expected_artifact.items())
            or artifact.get('workflow_run', {}).get('id') != run_id
            or artifact.get('workflow_run', {}).get('head_sha') != expected['head_sha']):
        raise AdapterError('Original reviewed encrypted evidence artifact differs')


def qa_workflow_binding(*, admission=True):
    """Accept one reviewed GitHub push to the isolated original-test workflow."""
    approval = _QA_APPROVAL
    if (type(approval) is not dict
            or set(approval) != {'decision', 'seed', 'seed_sha256'}
            or not approved_decision(approval['decision'])
            or approval['decision'].rsplit('-', 1)[-1] in ('6960887934', '6962304022', '6962321756')
            or digest(canonical(approval['seed'])) != approval['seed_sha256']
            or os.environ.get('GITHUB_ACTIONS') != 'true'
            or os.environ.get('GITHUB_REPOSITORY') != 'YouthOpps/data-pipeline'
            or 'DATA_SOURCE_TOKEN' in os.environ
            or os.environ.get('GITHUB_REF') != 'refs/heads/' + _QA_BRANCH
            or os.environ.get('GITHUB_EVENT_NAME') != 'push'
            or os.environ.get('GITHUB_RUN_ATTEMPT') != '1'
            or os.environ.get('GITHUB_JOB') != 'verify'):
        raise AdapterError('Exact GitHub-only native QA authority is OFF')
    head = os.environ.get('GITHUB_SHA', '')
    run_id = os.environ.get('GITHUB_RUN_ID', '')
    if (not re.fullmatch(r'[0-9a-f]{40}', head)
            or not re.fullmatch(r'[1-9][0-9]*', run_id)
            or os.environ.get('GITHUB_WORKFLOW_SHA') != head
            or os.environ.get('GITHUB_WORKFLOW_REF')
            != 'YouthOpps/data-pipeline/' + _QA_PATH + '@refs/heads/' + _QA_BRANCH):
        raise AdapterError('Exact QA job identity differs')
    if admission:
        if workflow_definition(allow_missing=True) is not None:
            raise AdapterError('Production workflow already owns publisher allowance')
        verify_research_predecessor(approval['seed'])
    event = json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_bytes())
    if (event.get('created') is not True or event.get('deleted') is not False
            or event.get('ref') != 'refs/heads/' + _QA_BRANCH
            or event.get('before') != '0' * 40 or event.get('after') != head
            or event.get('repository', {}).get('full_name') != 'YouthOpps/data-pipeline'):
        raise AdapterError('Native QA requires one exact first branch creation')
    run_id = int(run_id)
    current = workflow_api(f'/actions/runs/{run_id}/attempts/1')
    workflow_id = current.get('workflow_id')
    if type(workflow_id) is not int or workflow_id <= 0:
        raise AdapterError('Missing native QA workflow identity')
    definition = workflow_api(f'/actions/workflows/{workflow_id}')
    if (definition.get('id') != workflow_id or definition.get('path') != _QA_PATH
            or (admission and definition.get('state') != 'active')):
        raise AdapterError('Native QA workflow definition differs')
    immutable_workflow = workflow_api(f'/contents/{_QA_PATH}?ref={head}')
    if (immutable_workflow.get('path') != _QA_PATH
            or not re.fullmatch(r'[0-9a-f]{40}', immutable_workflow.get('sha') or '')):
        raise AdapterError('Exact immutable QA workflow missing')
    expected = {
        'id': run_id, 'run_attempt': 1, 'workflow_id': workflow_id,
        'path': _QA_PATH, 'head_branch': _QA_BRANCH,
        'head_sha': head, 'event': 'push', 'status': 'in_progress',
    }
    if (any(current.get(key) != value for key, value in expected.items())
            or any(current.get(key, {}).get('full_name') != 'YouthOpps/data-pipeline'
                   for key in ('head_repository', 'repository'))):
        raise AdapterError('Current exact QA run differs')
    if admission:
        inventory_result = workflow_api(f'/actions/workflows/{workflow_id}/runs?per_page=2')
        runs = inventory_result.get('workflow_runs')
        if (inventory_result.get('total_count') != 1 or type(runs) is not list
                or len(runs) != 1 or any(runs[0].get(key) != value
                                        for key, value in expected.items())):
            raise AdapterError('One exact non-repeatable QA run is required')
    result = workflow_api(f'/actions/runs/{run_id}/attempts/1/jobs?per_page=2')
    jobs = result.get('jobs')
    expected_job = {
        'name': 'verify', 'run_id': run_id, 'run_attempt': 1,
        'head_sha': head, 'head_branch': _QA_BRANCH, 'status': 'in_progress',
    }
    if (result.get('total_count') != 1 or type(jobs) is not list
            or len(jobs) != 1 or any(jobs[0].get(key) != value
                                    for key, value in expected_job.items())):
        raise AdapterError('Expected one current verified native QA job')
    if source_at_revision(head) != source_sha():
        raise AdapterError('Running QA source differs from immutable GitHub source')
    return {'id': run_id, 'run_attempt': 1, 'head_sha': head, 'workflow_id': workflow_id}


def qa_authority():
    current = qa_workflow_binding()
    seed = validate(copy.deepcopy(_QA_APPROVAL['seed']))
    if seed['blocked'] or seed['in_flight'] or seed['physical_pending']:
        raise AdapterError('Reviewed predecessor still has an unresolved restriction')
    return {
        'kind': 'qa', 'sha256': source_sha(), 'current': current,
        'decision': _QA_APPROVAL['decision'], 'lineage': _QA_APPROVAL['seed_sha256'],
    }, seed

def github(method, path, payload=None, missing_ok=False):
    token = os.environ.get("DATA_SOURCE_TOKEN")
    if not token:
        raise AdapterError(
            "DATA_SOURCE_TOKEN is required for publication", "publish"
        )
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
            "GitHub connection failed; publication is unconfirmed", "publish"
        ) from error
    if status == 404 and missing_ok:
        return None
    if status not in (200, 201):
        raise AdapterError(
            f"GitHub publication API returned HTTP {status}", "publish", status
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
        if file is None:
            files[name] = None
            continue
        expected = file.get("sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", expected):
            raise AdapterError(
                "Invalid existing source blob identity", "publish"
            )
        if file.get("encoding") != "base64":
            file = github("GET", "/git/blobs/" + expected)
        if file.get("encoding") != "base64" or file.get("sha") != expected:
            raise AdapterError("Unsupported existing source blob", "publish")
        try:
            raw = base64.b64decode(
                re.sub(r"\s+", "", file["content"]), validate=True
            )
            actual = hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw
            ).hexdigest()
            if actual != expected:
                raise ValueError("Source blob digest mismatch")
            files[name] = raw.decode("utf-8")
        except (ValueError, TypeError, UnicodeError):
            raise AdapterError(
                "Invalid existing source blob bytes", "publish"
            ) from None
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise AdapterError(
            "Incomplete remote source snapshot; no files changed", "publish"
        )
    return {"head": head, "tree": tree, "files": files}



def publish_files(snapshot, files):
    expected = snapshot["files"].copy()
    desired = {**expected, **files}
    for attempt in range(3):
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

# An authenticated floor may survive a snapshot read failure. Once collection
# begins, only the terminal journal is eligible for upload.
_PENDING_FLOOR = None
_EXPORT_BINDING = None


def export_identity(current):
    """Compare local immutable execution identity with authenticated preflight."""
    workflow, run = current['workflow_id'], current['id']
    attempt, head = current['run_attempt'], current['head_sha']
    expected = {
        "GITHUB_ACTIONS": "true",
        "GITHUB_REPOSITORY": "YouthOpps/data-pipeline",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_WORKFLOW_REF": "YouthOpps/data-pipeline/" + _WORKFLOW_PATH + "@refs/heads/main",
        "GITHUB_WORKFLOW_SHA": head,
        "GITHUB_SHA": head,
        "GITHUB_RUN_ID": str(run),
        "GITHUB_RUN_ATTEMPT": str(attempt),
        "GITHUB_JOB": "collect",
    }
    if any(os.environ.get(key) != value for key, value in expected.items()):
        raise AdapterError("Original producer identity changed")
    return workflow, run, attempt, head, source_sha()


def restore_for_publication():
    """Authenticate once before reading prior records, retaining all holds."""
    global _EXPORT_BINDING, _PENDING_FLOOR
    if (_EXPORT_BINDING is not None or _PENDING_FLOOR is not None or GATE_FAILED
            or _HOSTED_EXPORT is not None or AUDIT["requests"] or AUDIT["persistence"]):
        raise AdapterError("Publisher preflight cannot reenter")
    stage = "producer"
    try:
        current = authenticated_hosted_run()
        identity = export_identity(current)
        stage = "history"
        owner = exact_predecessor(current)
        stage = "predecessor"
        state = restore_hosted_state(owner)
        if export_identity(current) != identity:
            raise AdapterError("Producer changed while restoring predecessor")
        encoded = canonical(validate(state))
    except Exception as error:
        # Diagnostic only. It never substitutes for the missing producer state.
        print(json.dumps({
            "event": "publisher_preflight_interruption",
            "source": SOURCE_ID,
            "stage": stage,
            "error_type": type(error).__name__,
            "run": os.environ.get("GITHUB_RUN_ID"),
            "attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "head": os.environ.get("GITHUB_SHA"),
            "adapter_sha256": source_sha(),
            "transport_entered": False,
        }, sort_keys=True), file=sys.stderr, flush=True)
        raise
    _EXPORT_BINDING = identity
    _PENDING_FLOOR = (current, owner, encoded)
    if any(state[key] for key in ("blocked", "in_flight", "physical_pending")):
        raise AdapterError("Newest publisher state has unresolved access restrictions")


def take_publisher_floor():
    """Consume the exact predecessor once, before the first durable reservation."""
    global _PENDING_FLOOR
    if _PENDING_FLOOR is None:
        restore_for_publication()
    current, owner, encoded = _PENDING_FLOOR
    _PENDING_FLOOR = None
    if export_identity(current) != _EXPORT_BINDING:
        raise AdapterError("Producer binding changed before collection")
    return current, owner, validate(json.loads(encoded))


def finish_publication():
    """Retain a restored floor only when collection was never entered."""
    global _PENDING_FLOOR
    if _PENDING_FLOOR is None:
        export_pacing()
        return
    current, owner, encoded = _PENDING_FLOOR
    _PENDING_FLOOR = None
    if owner is None:
        return
    if (GATE_FAILED or _HOSTED_EXPORT is not None or AUDIT["requests"] or AUDIT["persistence"]
            or export_identity(current) != _EXPORT_BINDING):
        raise AdapterError("Cannot export the preflight floor after publisher activity")
    state = validate(json.loads(encoded))
    if canonical(state) != encoded:
        raise AdapterError("Restored floor changed before export")
    write_owned_state(current, state)
    print(json.dumps({
        "event": "publisher_preflight_retained",
        "source": SOURCE_ID, "state_sha256": digest(encoded),
        "transport_entered": False,
    }, sort_keys=True), file=sys.stderr, flush=True)


def hosted_authority():
    current, owner, retained = take_publisher_floor()
    if retained['blocked'] or retained['in_flight'] or retained['physical_pending']:
        raise AdapterError('Newest owned publisher state is unresolved')
    stamp = now()
    retained['observed_at'] = max(retained['observed_at'], stamp)
    retained['not_before'] = max(retained['not_before'], stamp + 60)
    return {
        'kind': 'hosted', 'sha256': source_sha(), 'current': current,
        'owner': owner, 'decision': _HOSTED_DECISION,
        'lineage': digest(canonical(retained)),
    }, retained


def validate_records(records, *, published=False):
    if type(records) is not list or len(records) > 1 or (not records and not published):
        raise ValueError('Unexpected PhD Track source cardinality')
    for row in records:
        if (not isinstance(row, dict)
                or row.get('source') != SOURCE_ID or row.get('source_url') != ENTRY
                or row.get('url') != ENTRY
                or not re.fullmatch(SOURCE_ID + r'-20[0-9]{2}', row.get('id', ''))
                or row.get('host_countries') != ['FR'] or row.get('eligible_countries') != []
                or row.get('category') != 'scholarships'
                or row.get('categories') != ['scholarships']
                or row.get('status') not in ('open', 'unknown', 'expired')
                or row.get('attribution') != ATTRIBUTION
                or row.get('classification') != {
                    'method': 'editorial-review', 'status': 'unknown', 'evidence': [ENTRY]}):
            raise ValueError('Unexpected PhD Track record identity or facts')
        for key in ('title', 'summary', 'location'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError('Missing PhD Track record field')
        deadline = row.get('deadline')
        if (not isinstance(deadline, str) or not re.fullmatch(r'20[0-9]{2}-[0-9]{2}-[0-9]{2}', deadline)
                or date.fromisoformat(deadline).year != int(row['id'][-4:])):
            raise ValueError('Malformed exact PhD Track deadline')
        for key in ('created_at', 'updated_at', 'first_seen_at', 'last_seen_at', 'last_checked_at'):
            value = datetime.fromisoformat(row[key].replace('Z', '+00:00'))
            if value.tzinfo is None:
                raise ValueError('PhD Track timestamp must be timezone-aware')


def extract_records(document, checked):
    records = [record_from_announcement(extract_announcement(document), checked)]
    validate_records(records)
    return records


_HOSTED_EXPORT = None


def verify_before_request(state):
    """Refresh workflow proof after the initial wait and before the socket."""
    authority = _ACTIVE_AUTHORITY
    if authority['kind'] == 'qa':
        if qa_workflow_binding() != authority['current']:
            raise AdapterError('QA workflow ownership changed before access')
    else:
        current = authenticated_hosted_run()
        if current != authority['current'] or exact_predecessor(current) != authority['owner']:
            raise AdapterError('Initial hosted ownership changed before access')
    if now() < max(state['not_before'], state['rate_limit_until']):
        raise AdapterError('Publisher time regressed during workflow verification')



def collect(*, publishing=False):
    """Run the complete one-page original inventory under current REP."""
    global _ACTIVE_AUTHORITY, _HOSTED_EXPORT
    if GATE_FAILED or AUDIT['requests'] or _ACTIVE_AUTHORITY is not None:
        raise AdapterError('Collection cannot reenter publisher authority')
    authorize = hosted_authority if publishing else qa_authority
    authority, retained = authorize()
    _ACTIVE_AUTHORITY = authority
    expected = create_hosted_namespace(retained)
    error = None
    records = None
    with Journal(expected) as journal:
        start = journal.read()
        if start['blocked'] or start['in_flight'] or start['physical_pending']:
            raise AdapterError('Original publisher journal is unresolved')
        journal.capture_claim = create_once(journal.directory, 'source-collection.claim', {
            'schema': 1, 'source_sha256': source_sha(),
            'initial_state_sha256': digest(journal.ack),
            'decision': authority['decision'],
        })
        stamp = now()
        start['observed_at'] = max(start['observed_at'], stamp)
        start['not_before'] = max(start['not_before'], stamp + 60)
        journal.save(cutoff_state(start))
        try:
            request(journal, ROBOTS)
            document = request(journal, ENTRY)
            records = extract_records(document, datetime.now(timezone.utc))
        except Exception as exc:
            error = exc
        final = journal.read()
    _HOSTED_EXPORT = (authority, expected, final, journal.capture_claim)
    if error is not None:
        raise error
    return records


def metadata(attempt, previous, records, *, checked_at, failed=False):
    return {
        'source': SOURCE_ID, 'display_name': DISPLAY_NAME,
        'source_url': SOURCE_URL, 'website_url': 'https://www.universite-paris-saclay.fr/',
        'language': 'fr', 'publisher_type': 'university', 'publisher_country': 'FR',
        'attribution': ATTRIBUTION, 'status': 'fail' if failed else 'success',
        'record_count': len(records), 'last_attempt_at': attempt,
        'last_success_at': previous.get('last_success_at') if failed else checked_at,
        'last_checked_at': previous.get('last_checked_at') if failed else checked_at,
        'message': ('Collection failed; retained the last successful dataset' if failed
                    else 'Collected and checked the official PhD Track announcement'),
        'failure_stage': 'collection' if failed else None,
        'error': 'Source could not produce a validated programme announcement' if failed else None,
    }


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def publish():
    """Replace the source pair atomically, or retain valid prior records."""
    attempt = safe_clock()
    snapshot = read_snapshot()
    old = json.loads(snapshot['files']['data.json'] or '[]')
    previous = json.loads(snapshot['files']['metadata.json'] or '{}')
    validate_records(old, published=True)
    if previous and (previous.get('source') != SOURCE_ID or previous.get('source_url') != SOURCE_URL):
        raise AdapterError('Unexpected prior source identity', 'publish')
    try:
        records = collect(publishing=True)
        prior_records = {row['id']: row for row in old}
        transient = ('created_at', 'updated_at', 'first_seen_at', 'last_seen_at', 'last_checked_at')
        for row in records:
            prior = prior_records.get(row['id'])
            if prior is None:
                continue
            row['created_at'] = prior['created_at']
            row['first_seen_at'] = prior['first_seen_at']
            if all(prior.get(key) == value for key, value in row.items() if key not in transient):
                row['updated_at'] = prior['updated_at']
        checked_at = safe_clock()
        records = remove_expired_records(records, checked_at)
        validate_records(records, published=True)
    except Exception:
        if snapshot['files']['metadata.json'] is not None:
            latest = read_snapshot()
            if latest['files'] == snapshot['files']:
                publish_files(latest, {'metadata.json': json_text(
                    metadata(attempt, previous, old, checked_at=attempt, failed=True)
                )})
        raise
    publish_files(snapshot, {
        'data.json': json_text(records),
        'metadata.json': json_text(metadata(attempt, previous, records, checked_at=checked_at)),
    })


def retained_result():
    """Read the exact terminal acknowledged state under its original custody."""
    if _HOSTED_EXPORT is None:
        return
    authority, expected, retained, claim = _HOSTED_EXPORT
    current = authority['current']
    if authority['kind'] == 'qa':
        if qa_workflow_binding(admission=False) != current:
            raise AdapterError('Export ownership changed')
    elif authority['kind'] != 'hosted' or export_identity(current) != _EXPORT_BINDING:
        raise AdapterError('Export ownership changed')
    with Journal(expected) as journal:
        if journal.ack != canonical(retained):
            raise AdapterError('Acknowledged retained state changed')
        raw, inode = claim
        if (identity(os.stat('source-collection.claim', dir_fd=journal.directory,
                             follow_symlinks=False)) != inode
                or read_private_claim(journal.directory, 'source-collection.claim') != raw):
            raise AdapterError('Exclusive collection claim changed')
    if (not AUDIT['persistence']
            or not AUDIT['persistence'][-1]['acknowledged']
            or AUDIT['persistence'][-1].get('actual_journal_bytes') != canonical(retained)):
        raise AdapterError('Terminal journal lacks its original acknowledgement')
    return current, retained


def export_pacing(owned=None):
    """Export closed acknowledged state for the exact owning run, even if blocked."""
    result = retained_result()
    if result is None:
        return
    if owned is not None and owned != result:
        raise AdapterError('Terminal ownership changed before export')
    write_owned_state(*result)


def write_owned_state(current, retained):
    """Write a verified state using the original workflow envelope."""
    if _EXPORT_BINDING is not None and retained.get('history_start') != _HISTORY_START:
        raise AdapterError('Export requires the original dated history')
    root = Path(os.environ['RUNNER_TEMP'])
    target = Path(os.environ['SACLAY_PACING_ARTIFACT_PATH'])
    if root.resolve() != root or target != root / 'pacing-state.json':
        raise AdapterError('Unexpected pacing artifact path')
    envelope = {
        'schema': 1, 'repository': 'YouthOpps/data-pipeline', 'source': SOURCE_ID,
        'run_id': current['id'], 'run_attempt': current['run_attempt'],
        'head_sha': current['head_sha'], 'adapter_sha256': source_sha(),
        'state': validate(retained), 'state_sha256': digest(canonical(retained)),
    }
    parent = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    parent_id = identity(os.fstat(parent))
    primary = None
    try:
        parent_safe(os.fstat(parent))
        if identity(root.lstat()) != parent_id:
            raise AdapterError('Pacing path replaced')
        contents, inode = create_once(parent, target.name, envelope)
        if (identity(root.lstat()) != parent_id or identity(target.lstat()) != inode
                or target.read_bytes() != contents):
            raise AdapterError('Pacing artifact changed')
    except BaseException as exc:
        primary = exc
        raise
    finally:
        checked_close([(parent, parent_id)], primary)
    output = Path(os.environ['GITHUB_OUTPUT'])
    fd = os.open(output, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK)
    info = os.fstat(fd)
    output_id = identity(info)
    primary = None
    try:
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o022
                or output.parent != root / '_runner_file_commands'
                or not output.name.startswith('set_output_')
                or identity(output.lstat()) != output_id):
            raise AdapterError('Workflow output changed')
        value = b'pacing_ready=true\n'
        if os.write(fd, value) != len(value):
            raise AdapterError('Short workflow output write')
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        checked_close([(fd, output_id)], primary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--publish', action='store_true')
    args = parser.parse_args()
    if not args.publish:
        print(json.dumps(collect(), ensure_ascii=False))
        return
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        raise AdapterError('Publication requires the owning Actions execution')
    try:
        restore_for_publication()
        publish()
    finally:
        finish_publication()


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        # Keep raw publisher bodies, headers, tokens and exception text private.
        fields = ('request_id', 'status', 'body_complete', 'closed',
                  'read_error', 'close_error', 'completion_clock_error')
        phases = [{key: receipt.get(key) for key in fields} for receipt in AUDIT['requests']]
        print(json.dumps({'source': SOURCE_ID, 'failure_type': type(error).__name__,
                          'publisher_phases': phases}), file=sys.stderr)
        sys.exit(1)
