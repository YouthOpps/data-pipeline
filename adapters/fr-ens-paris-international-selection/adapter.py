"""Collect the official ENS Paris International Selection admission windows."""

import argparse
import base64
import contextlib
import copy
from datetime import datetime, timedelta, timezone
from email.message import Message
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
from hashlib import sha256
import http.client
from html.parser import HTMLParser
from unicodedata import normalize
import io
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
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from zoneinfo import ZoneInfo


FAMILY = 'youthopps-ens-paris-publisher-v1'
USER_AGENT = 'YouthOppsBot/1.0 (+https://youthopps.org/bot/)'
ROBOTS = 'https://www.ens.psl.eu/robots.txt'
ENTRY = 'https://www.ens.psl.eu/une-formation-d-exception/admission-concours/international/concours-selection-internationale'
URLS = (ROBOTS, ENTRY)
PARENT = Path('/tmp')
MAX_BODY = 8 * 1024 * 1024
MAX_STATE = 65536
MAX_CLOCK = 253402300799
BODY_SECONDS = 25
CLOCK = time
GATE_FAILED = False
AUDIT = {'requests': [], 'persistence': [], 'errors': []}


class Stop(Exception):
    """A publisher operation cannot safely proceed."""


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


SOURCE_ID = 'fr-ens-paris-international-selection'
COPYRIGHT_NOTICE = 'https://www.ens.psl.eu/mentions-legales'
SOURCE_URL = ENTRY
WEBSITE_URL = ENTRY
DISPLAY_NAME = 'ENS Paris'


class IndexingDenied(Stop):
    """An applicable publisher directive declines indexing."""


URL = ('https://www.ens.psl.eu/une-formation-d-exception/admission-concours/'
       'international/concours-selection-internationale')
TRACKS = {'lettres': 'arts-humanities', 'sciences': 'sciences'}
MONTHS = dict(zip(('janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
                  'août', 'septembre', 'octobre', 'novembre', 'décembre'), range(1, 13)))
LOCAL_DATE = re.compile(
    r'\b(\d{1,2}) (' + '|'.join(MONTHS) + r') (\d{4})\s*\(\s*'
    r'(\d{1,2})\s*(?:heures?|h)\s*(\d{2})?\s*,?\s*(?:heure\s*|h\.?\s*)?de Paris\s*\)',
    re.IGNORECASE,
)
NO_INDEX = re.compile(r'\b(?:noindex|none)\b', flags=re.IGNORECASE)


class AdmissionPage(HTMLParser):
    """Read the headings, application bullets and table rows of visible main content."""

    def __init__(self):
        super().__init__()
        self.stack = []
        self.blocks = []
        self.rows = []
        self.table = 0
        self.noindex = False

    def handle_starttag(self, tag, attributes):
        attrs = {k: v or '' for k, v in attributes}
        if tag == 'meta' and attrs.get('name', '').lower() in {'robots', 'youthoppsbot'}:
            self.noindex = self.noindex or bool(NO_INDEX.search(attrs.get('content', '')))
        _, main, hidden, block = self.stack[-1] if self.stack else (None, False, False, None)
        main = main or tag == 'main' or attrs.get('role') == 'main'
        hidden = (hidden or tag in {'script', 'style', 'template', 'nav', 'footer', 'aside'}
                  or 'hidden' in attrs or attrs.get('aria-hidden') == 'true'
                  or bool(re.search(r'(?:display\s*:\s*none|visibility\s*:\s*hidden)', attrs.get('style', ''), re.I)))
        if tag in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
                   'param', 'source', 'track', 'wbr'}:
            return
        if main and not hidden:
            if tag == 'table':
                self.table += 1
            if tag == 'tr':
                block = []
                self.rows.append((self.table, block))
            elif tag in {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'li'} and not any(
                    row[0] == 'tr' for row in self.stack):
                block = []
                self.blocks.append((tag, block))
        self.stack.append((tag, main, hidden, block))

    def handle_endtag(self, tag):
        for index in reversed(range(len(self.stack))):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, text):
        if self.stack:
            _, _, hidden, block = self.stack[-1]
            if not hidden and block is not None:
                block.append(text)


def text(parts):
    return normalize('NFC', ' '.join(''.join(parts).split()))


def time_window(value):
    return tuple(datetime(int(year), MONTHS[month.casefold()], int(day), int(hour),
                          int(minute or 0), tzinfo=ZoneInfo('Europe/Paris'))
                 for day, month, year, hour, minute in LOCAL_DATE.findall(value))


def notice_facts(row):
    if row['url'] != URL or row['status'] != 200:
        raise ValueError('The exact French ENS selection page is required')
    headers = Message()
    for key, value in row['headers']:
        headers[key] = value
    if (headers.get_content_type() not in {'text/html', 'application/xhtml+xml'}
            or any(NO_INDEX.search(header) for header in headers.get_all('X-Robots-Tag', []))):
        raise IndexingDenied('ENS selection response cannot support an index assessment')
    body = b''.join(row['segments'])
    parser = AdmissionPage()
    parser.feed(body.decode(headers.get_content_charset() or 'utf-8', errors='strict'))
    parser.close()
    if parser.noindex:
        raise IndexingDenied('The publisher declined indexing of the ENS calendar')
    if not any(tag == 'h1' and re.search(r'sélection internationale', text(parts), re.I)
                                 for tag, parts in parser.blocks):
        raise ValueError('Missing indexable ENS selection heading')
    track = None
    summary = {}
    for tag, parts in parser.blocks:
        value = text(parts)
        if tag.startswith('h'):
            label = re.search(r'sélection internationale\s+(Lettres|Sciences)\s+2027\b', value, re.I)
            track = TRACKS[label[1].casefold()] if label else None
        elif track and re.match(r'Candidatures\s*:', value, re.I):
            if track in summary:
                raise ValueError('Duplicate ENS round summary')
            summary[track] = time_window(value)
    if (set(summary) != set(TRACKS.values())
            or any(len(window) != 2 or window[0] >= window[1]
                   or any(d.year != 2026 for d in window) for window in summary.values())
            or len(set(summary.values())) != 1):
        raise ValueError('ENS French track windows are ambiguous')
    tables = {}
    for table, parts in parser.rows:
        value = text(parts)
        if re.search(r'candidatur', value, re.I):
            window = time_window(value)
            if window:
                if len(window) != 2 or table in tables:
                    raise ValueError('Ambiguous dated ENS application row')
                tables[table] = window
    if len(tables) != 2 or set(tables.values()) != set(summary.values()):
        raise ValueError('French ENS summaries and detailed application calendars disagree')
    return {'url': URL, 'response_bytes': len(body), 'response_sha256': sha256(body).hexdigest(),
            'round_year': 2027, 'timezone': 'Europe/Paris', 'agreement': 'two_french_summaries_and_tables',
            'tracks': [{'track': key, 'apply_from': start.isoformat(), 'apply_until': end.isoformat()}
                       for key, (start, end) in sorted(summary.items())]}


TRACK_LABELS = {'arts-humanities': 'Arts and Humanities', 'sciences': 'Sciences'}
TIMESTAMPS = ('created_at', 'updated_at', 'first_seen_at', 'last_seen_at', 'last_checked_at')


def utc_iso(value):
    """Encode a timezone-aware instant without losing clock precision."""
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError('ENS opportunity times must be timezone-aware')
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


def local_timestamp(value):
    """Require the stated wall time and seasonal UTC offset to agree."""
    if type(value) is not str:
        raise ValueError('ENS application dates require explicit offsets')
    parsed = datetime.fromisoformat(value)
    local = parsed.astimezone(ZoneInfo('Europe/Paris')) if parsed.utcoffset() is not None else None
    if local is None or local.isoformat() != value:
        raise ValueError('ENS application date differs from the published Paris time')
    return local


def validated_windows(facts):
    if (type(facts) is not dict or facts.get('url') != URL or facts.get('round_year') != 2027
            or facts.get('timezone') != 'Europe/Paris'
            or facts.get('agreement') != 'two_french_summaries_and_tables'
            or type(facts.get('response_bytes')) is not int or facts['response_bytes'] <= 0
            or not re.fullmatch(r'[0-9a-f]{64}', facts.get('response_sha256') or '')):
        raise ValueError('Unexpected ENS French assessment provenance')
    rows = facts.get('tracks')
    if type(rows) is not list or len(rows) != len(TRACK_LABELS):
        raise ValueError('ENS French assessment must cover both tracks')
    windows = {}
    for row in rows:
        if (type(row) is not dict or set(row) != {'track', 'apply_from', 'apply_until'}
                or row['track'] not in TRACK_LABELS or row['track'] in windows):
            raise ValueError('Unexpected ENS admission track')
        opening = local_timestamp(row['apply_from'])
        closing = local_timestamp(row['apply_until'])
        if opening.year != 2026 or closing.year != 2026 or opening >= closing:
            raise ValueError('ENS application dates differ from the 2027 intake')
        windows[row['track']] = opening, closing
    if len(set(windows.values())) != 1:
        raise ValueError('The ENS track application windows disagree')
    return windows


def normalize_records(facts, checked_at):
    """Project the verified application windows as two distinct factual records."""
    stamp = utc_iso(checked_at)
    windows = validated_windows(facts)
    records = []
    for track, (opening, closing) in sorted(windows.items()):
        label = TRACK_LABELS[track]
        if checked_at < opening:
            status = 'unknown'
        elif checked_at < closing:
            status = 'open'
        else:
            status = 'expired'
        records.append({
            'id': f'{SOURCE_ID}-{track}-2027',
            'title': f'ENS Paris International Selection 2027 — {label}',
            'url': URL,
            'source_url': URL,
            'source': SOURCE_ID,
            'published_at': None,
            'summary': (f'International admissions for the {label} track at ENS Paris. '
                        f'See the official selection page for applicant requirements and the next steps.'),
            'tags': ['university-admissions', 'international-selection'],
            'location': 'Paris, France',
            'deadline': utc_iso(closing),
            'language': 'fr',
            'summary_language': 'en',
            'category': 'other',
            'categories': ['other'],
            'kind': 'opportunity',
            'host_countries': ['FR'],
            'eligible_countries': [],
            'publisher_country': 'FR',
            'status': status,
            'classification': {'method': 'publisher-french-admission-calendar', 'status': 'unknown',
                               'evidence': ['Agreed official French application calendars']},
            **dict.fromkeys(TIMESTAMPS, stamp),
        })
    return records


def expire(records, checked_at):
    """Exclude records at and after their precise published deadline."""
    utc_iso(checked_at)
    return [record for record in records if checked_at < datetime.fromisoformat(record['deadline'])]



def validate_records(records, *, allow_empty=False):
    if type(records) is not list or (not records and not allow_empty):
        raise ValueError('Expected two exact ENS admission tracks')
    ids = {f'{SOURCE_ID}-{key}-2027': label for key, label in TRACK_LABELS.items()}
    if (records and {record['id'] for record in records} != set(ids)) or len(records) not in (0, 2):
        raise ValueError('The original ENS collection must cover both tracks')
    for record in records:
        if not (record['source'] == SOURCE_ID and record['url'] == record['source_url'] == URL
                and record['title'] == 'ENS Paris International Selection 2027 — ' + ids[record['id']]
                and record['category'] == 'other' and record['categories'] == ['other']
                and record['language'] == 'fr' and record['summary_language'] == 'en'
                and record['kind'] == 'opportunity' and record['host_countries'] == ['FR']
                and record['eligible_countries'] == [] and record['publisher_country'] == 'FR'
                and record['status'] in {'open', 'expired', 'unknown'} and
                type(record['summary']) is str and 0 < len(record['summary']) <= 600):
            raise ValueError('Malformed or foreign ENS opportunity')
        for field in (*TIMESTAMPS, 'deadline'):
            if utc_iso(datetime.fromisoformat(record[field])) != record[field]:
                raise ValueError('Invalid canonical ENS date')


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


# Reviewed exception #655. This is provenance, never an empty rate allowance.
_HISTORY_START = {
    'cutoff': '2026-12-25T00:00:00Z',
    'history_incomplete': True,
    'last_missing_run': 51685238901,
    'retained_run': 50402772447,
    'retained_artifact': 17272992516,
    'retained_state_sha256':
        '85521887b510c26dc18caf0f41b7441913d4569a000f422025445ddfd5ae4ead',
    'unassessed_request': None,
}
_HISTORY_WORKFLOW = 423763040
_HISTORY_DIGEST = '6f9958dbe528bdf77d0a4f1a7493eecd31c7edc80c20b370e3dc11ddbec265eb'
_HISTORY_ARCHIVE = 'sha256:14c96c45d3b639b5722f565667fa0bcbb4cc2775315666ec4d7461907e691b01'
_HISTORY_LAST_HEAD = '24ae428a4e85a6b258e00e3b4c0510b5bac6ce52'
_HISTORY_RETAINED_HEAD = '4fd2f17b0a35a73cf87bb1013b5a636e1cf00857'


def validate(value):
    keys = {'schema', 'family', 'observed_at', 'not_before', 'interval',
            'page_interval', 'completed', 'inventory_completed', 'starts',
            'rate_limit_strikes', 'rate_limit_until',
            'legacy_rate_history_unknown', 'legacy_policy_history_unknown',
            'blocked', 'logical_id', 'completed_logical_id', 'physical_id',
            'completed_physical_id', 'physical_started', 'target',
            'in_flight', 'physical_pending', 'outcome', 'rates', 'policy'}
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
    if value['target'] is not None and value['target'] not in (*URLS, COPYRIGHT_NOTICE):
        raise Stop('Unreviewed target')
    if value['outcome'] not in ('initial_reviewed_state', 'reserved',
                                'response_assessed', 'no_http_response_assessed'):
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

    def __init__(self, expected, first_wire_proof):
        self.expected = expected
        self.first_wire_proof = first_wire_proof
        self.handles = []
        self.directory = None
        self.fd = None
        self.ack = None
        self.ack_version = None
        self.capture_claim = None

    def verify_capture(self):
        self.verify()
        if self.capture_claim is None:
            raise Stop('No exclusive research capture authority')
        raw, expected = self.capture_claim
        named = os.stat('collection.claim',
                        dir_fd=self.directory, follow_symlinks=False)
        private_file(named)
        if (identity(named) != expected
                or read_private_claim(self.directory,
                                      'collection.claim') != raw):
            raise Stop('Original one-use collection claim changed')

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
                or not set(before['starts']) <= set(value['starts'])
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
    date = '(?:' + '|'.join(date_patterns()) + ')'
    state = journal.read()
    stamp = now()
    untils = []
    unsupported = False
    for field in headers.get_all('Retry-After', []):
        if not isinstance(field, str):
            continue
        value = field.strip()
        values = [value]
        if ',' in value and not re.fullmatch(date, value, re.I):
            values = [m[1] for m in re.finditer(
                r'(?:^|,\s*)(' + date + r'|[0-9]+)(?=\s*(?:,|$))',
                value, re.I)]
        for item in values:
            if re.fullmatch('[0-9]+', item):
                digits = item.lstrip('0') or '0'
                if len(digits) > 12:
                    unsupported = True
                    continue
                until = stamp + int(digits)
            else:
                until = http_date(item, stamp)
                if until is None:
                    continue
            if not math.isfinite(until) or until > MAX_CLOCK:
                unsupported = True
            elif until > stamp:
                untils.append(until)
    if untils:
        state['not_before'] = max(state['not_before'], *untils)
        state['rate_limit_until'] = max(state['rate_limit_until'], *untils)
        journal.save(state)
    if unsupported:
        raise Stop('Unrepresentable positive Retry-After clock; pending retained')


class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.text = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        style = re.sub(r'\s+', '', (attrs.get('style') or '').lower())
        hidden = (tag in ('script', 'style', 'template', 'nav', 'aside',
                          'footer') or 'hidden' in attrs
                  or (attrs.get('aria-hidden') or '').lower() == 'true'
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


def robot_policy(journal, body, status, headers):
    if 400 <= status < 500 and status != 429:
        return True, True, True
    if status != 200:
        raise Stop('REP unreachable or redirected; no follow')
    media_types = headers.get_all('Content-Type', [])
    if (len(media_types) > 1
            or (media_types and media_types[0].split(';', 1)[0].strip().casefold() != 'text/plain')):
        raise Stop('Unrecognized successful robots representation')
    text = body.decode('utf-8-sig', 'strict')
    if re.search(r'(?m)^[ \t]*<', text) or '\x00' in text:
        raise Stop('Unrecognized successful robots body')
    groups, agents, rules, directives = [], [], [], []
    saw_rule = False
    saw_record = False
    saw_content = False
    for line in text.splitlines():
        line = line.split('#', 1)[0].strip()
        if not line:
            continue
        saw_content = True
        if ':' not in line:
            continue
        name, value = (p.strip() for p in line.split(':', 1))
        name = name.casefold()
        if name == 'user-agent':
            saw_record = True
            if not value:
                raise Stop('Unassessed empty REP product token')
            if saw_rule:
                groups.append((agents, rules, directives))
                agents, rules, directives, saw_rule = [], [], [], False
            agents.append(value.casefold())
        elif name == 'sitemap':
            saw_record |= value.startswith(('https://', 'http://'))
        elif agents and name in ('allow', 'disallow', 'crawl-delay', 'request-rate'):
            saw_rule = True
            if name in ('allow', 'disallow'):
                rules.append((name, value))
            else:
                directives.append((name, value))
    if saw_content and not saw_record:
        raise Stop('Unrecognized successful robots directives')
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


class WitnessResponse(http.client.HTTPResponse):
    """Record the observed status-line boundary and response-file closure."""

    def __init__(self, *args, witness, **kwargs):
        self.witness = witness
        super().__init__(*args, **kwargs)

    def _read_status(self):
        try:
            version, status, reason = super()._read_status()
        except http.client.RemoteDisconnected:
            self.witness["status_line_eof"] = True
            raise
        self.witness["statuses"].append(status)
        return version, status, reason

    def close(self):
        super().close()
        self.witness["response_file_closed"] = self.isclosed()


class WitnessConnection(http.client.HTTPSConnection):
    """Use the existing TLS path and retain positively observed close calls."""

    def __init__(self, host, *, witness, **kwargs):
        self.witness = witness
        super().__init__(host, **kwargs)

    def connect(self):
        self.witness["connection_started"] = True
        super().connect()
        self.witness["connection_established"] = True

    def response_class(self, *args, **kwargs):
        return WitnessResponse(*args, witness=self.witness, **kwargs)

    def getresponse(self):
        # Scope all recorded status and close events to the origin response.
        # Connecting through an existing proxy may already have parsed CONNECT.
        self.witness.update(statuses=[], status_line_eof=False,
                            response_file_closed=False, connection_closed=False)
        self.witness["response_started"] = True
        return super().getresponse()

    def close(self):
        super().close()
        self.witness["connection_closed"] = self.sock is None


class WitnessHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, request):
        witness = getattr(request, "_source_transport_witness", None)
        if witness is None:
            return super().https_open(request)

        def connection(host, **kwargs):
            return WitnessConnection(host, witness=witness, **kwargs)

        return self.do_open(connection, request, context=self._context)


OPENER = urllib.request.build_opener(NoRedirect(), WitnessHTTPSHandler())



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
            or urllib.parse.urlsplit(url).hostname != 'www.ens.psl.eu'):
        raise Stop('Unreviewed university URL or external origin')
    robots = url == ROBOTS
    prior = journal.read()
    if robots and AUDIT['requests']:
        raise Stop('Current collection already obtained REP')
    if not robots:
        policy = prior['policy']
        if (prior['target'] != ROBOTS or policy is None
                or not policy['new_allowed'] or not policy['legacy_allowed']
                or len(AUDIT['requests']) != 1):
            raise Stop('Exact current policy is required for the entry')
    wait_for_request(journal, not robots)
    if robots:
        journal.first_wire_proof()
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
    receipt['transport'] = {
        "connection_started": False, "connection_established": False,
        "response_started": False, "statuses": [], "status_line_eof": False,
        "response_file_closed": False,
        "connection_closed": False, "opener_disconnected": False,
    }
    req._source_transport_witness = receipt['transport']
    AUDIT['requests'].append(receipt)
    response = None
    primary = None
    body = b''
    try:
        with operation_deadline():
            try:
                try:
                    response = OPENER.open(req, timeout=BODY_SECONDS)
                except urllib.error.HTTPError as error:
                    response = error
                except http.client.RemoteDisconnected:
                    receipt['transport']['opener_disconnected'] = True
                    raise
                status = response.status
                if type(status) is not int or not 200 <= status <= 599:
                    raise Stop('Unassessed response status')
                receipt['status'] = status
                known_status(journal, status, robots)
                response_headers = response.headers
                receipt['headers'] = list(response_headers.items())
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
                challenge(journal, body, response_headers, robots, status)
                if 300 <= status < 400:
                    raise Stop('Redirect captured, never followed')
                if robots and status != 429:
                    new, legacy, unavailable = robot_policy(
                        journal, body, status, response_headers)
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
        if status == 429:
            raise RateLimited('Assessed rate limit; cooldown retained')
        if state['blocked']:
            raise Stop('Explicit current REP refusal retained')
        return body
    except BaseException as error:
        if not isinstance(error, RateLimited):
            GATE_FAILED = True
        receipt['error'] = type(error).__name__
        if isinstance(error, urllib.error.URLError):
            # Never log a raw reason: proxy names, certificates or URLs may occur there.
            reason = error.reason
            for kind in (ssl.SSLCertVerificationError, ssl.SSLError, socket.gaierror,
                         ConnectionRefusedError, ConnectionResetError, TimeoutError):
                if isinstance(reason, kind):
                    receipt["transport"]["url_error_reason"] = kind.__name__
                    break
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



def paths():
    leaf = FAMILY + "-" + str(os.getuid())
    return PARENT / leaf, PARENT / (leaf + "-issue458-initialized.claim")


REPOSITORY = "YouthOpps/data-pipeline"
RESEARCH_REPOSITORY = "YouthOpps/ai-workspace"
API = "https://api.github.com"
WORKFLOW_PATH = ".github/workflows/fetch-fr-ens-paris-international-selection.yml"
WORKFLOW_FILE = WORKFLOW_PATH.rsplit("/", 1)[1]
WORKFLOW_SHA256 = "b8d1786ad5284ad459213f25239f0cf9310e8991a08361c983bbf08ecec10c89"
ARTIFACT_NAME = SOURCE_ID + "-pacing-state"
ADAPTER_PATH = f"adapters/{SOURCE_ID}/adapter.py"
NATIVE_BRANCH = "qa/458-ens-paris-selection-native"
NATIVE_PATH = f".github/workflows/verify-{SOURCE_ID}.yml"
NATIVE_FLOOR_SHA256 = '12f454a1ac14f329c008c3e02a8eafd11f0167a05fe332f27eb1a514dfaee597'
NATIVE_FLOOR = {'blocked': False,
 'completed': 1795086550.7811797,
 'completed_logical_id': '3d3a69ac1f094c8abd1e6cd86e388e82',
 'completed_physical_id': '79275f65a8294c2a9d09614b5b715371',
 'family': 'youthopps-ens-paris-publisher-v1',
 'in_flight': False,
 'interval': 12.2,
 'inventory_completed': 1795079564.6847496,
 'legacy_policy_history_unknown': True,
 'legacy_rate_history_unknown': True,
 'logical_id': '3d3a69ac1f094c8abd1e6cd86e388e82',
 'not_before': 1795086562.9811797,
 'observed_at': 1795086550.7811797,
 'outcome': 'response_assessed',
 'page_interval': 30,
 'physical_id': '79275f65a8294c2a9d09614b5b715371',
 'physical_pending': False,
 'physical_started': 1795086546.4964182,
 'policy': {'body_sha256': '8e8cb58d810473a52cce903be5ffb73d948eef981bbd101cffbf8dc2c02fcf4e',
            'legacy_allowed': True,
            'new_allowed': True,
            'status': 200,
            'unavailable': False,
            'url': 'https://www.ens.psl.eu/robots.txt'},
 'rate_limit_strikes': 0,
 'rate_limit_until': 0,
 'rates': [],
 'schema': 1,
 'starts': [1795079541.430582,
            1795079544.693271,
            1795079560.6148424,
            1795079563.377169,
            1795086521.9339435,
            1795086524.8515844,
            1795086546.4964182,
            1795086549.247433],
 'target': 'https://www.ens.psl.eu/une-formation-d-exception/admission-concours/international/concours-selection-internationale'}
FIRST_HOSTED = {'decision': 'https://github.com/YouthOpps/data-pipeline/issues/458#issuecomment-7007871247',
 'native': {'artifact_id': 14524891961,
            'artifact_name': 'ens-paris-selection-native-result-1',
            'branch': 'qa/458-ens-paris-selection-native',
            'head': '526d3e338a10c6c99dc8439b053a1d9648b058f3',
            'job': 'verify',
            'job_id': 135527832052,
            'path': '.github/workflows/verify-fr-ens-paris-international-selection.yml',
            'run_id': 44514781493,
            'workflow_id': 423747857,
            'zip_digest': 'sha256:0bd99b798839ad997f849cdec5234ba982553c29e3f76baa4a834c904e1e2218'},
 'review_packet_sha256': 'a688230d58bb07e7a7036c0d0a4ca808f60727b08bc89aaa5d906a287e7d9c6a',
 'state': {'blocked': False,
           'completed': 1795087670.910047,
           'completed_logical_id': '3c1c10cb5e694045a07e99045eacf28e',
           'completed_physical_id': '1b630dea95144fb0951c8630187cab99',
           'family': 'youthopps-ens-paris-publisher-v1',
           'in_flight': False,
           'interval': 12.2,
           'inventory_completed': 1795087670.910047,
           'legacy_policy_history_unknown': True,
           'legacy_rate_history_unknown': True,
           'logical_id': '3c1c10cb5e694045a07e99045eacf28e',
           'not_before': 1795087683.110047,
           'observed_at': 1795087670.910047,
           'outcome': 'response_assessed',
           'page_interval': 30,
           'physical_id': '1b630dea95144fb0951c8630187cab99',
           'physical_pending': False,
           'physical_started': 1795087669.8321557,
           'policy': {'body_sha256': '8e8cb58d810473a52cce903be5ffb73d948eef981bbd101cffbf8dc2c02fcf4e',
                      'legacy_allowed': True,
                      'new_allowed': True,
                      'status': 200,
                      'unavailable': False,
                      'url': 'https://www.ens.psl.eu/robots.txt'},
           'rate_limit_strikes': 0,
           'rate_limit_until': 0,
           'rates': [],
           'schema': 1,
           'starts': [1795079541.430582,
                      1795079544.693271,
                      1795079560.6148424,
                      1795079563.377169,
                      1795086521.9339435,
                      1795086524.8515844,
                      1795086546.4964182,
                      1795086549.247433,
                      1795087656.7776802,
                      1795087669.8321557],
           'target': 'https://www.ens.psl.eu/une-formation-d-exception/admission-concours/international/concours-selection-internationale'},
 'state_sha256': '3e4901b5d2cb7ed6eea7aafb7e960cd9723392025dc2d5e883335aaaffaea4a9'}
HOSTED = os.environ.get("GITHUB_ACTIONS") == "true"
HOSTED_EXPORT = None
NATIVE_EXPORT = None


def own_source_hash():
    return digest(Path(__file__).read_bytes())


def api_bytes(repo, path, *, method="GET", payload=None, token_name="GITHUB_TOKEN",
              allow_missing=False, max_size=2_000_000):
    """Read or update only the exact GitHub repository and use no redirects."""
    if (repo not in (REPOSITORY, RESEARCH_REPOSITORY, "YouthOpps/data-source")
            or not path.startswith("/")
            or (repo == RESEARCH_REPOSITORY and (method != "GET" or token_name is not None))):
        raise Stop("Untrusted GitHub API route")
    token = os.environ.get(token_name) if token_name is not None else None
    if token_name is not None and not token:
        raise Stop("Missing GitHub credential for " + token_name)
    request = urllib.request.Request(
        API + "/repos/" + repo + path,
        data=None if payload is None else canonical(payload),
        method=method,
        headers={**({"Authorization": "Bearer " + token} if token else {}),
                 "User-Agent": USER_AGENT, "Accept": "application/vnd.github+json",
                 "Content-Type": "application/json"},
    )
    try:
        response = OPENER.open(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    except urllib.error.URLError:
        raise Stop("GitHub connection failed") from None
    with response:
        if response.status == 404 and allow_missing:
            return None
        if response.status not in (200, 201):
            raise Stop(f"GitHub API returned HTTP {response.status}")
        body = response.read(max_size + 1)
    if len(body) > max_size:
        raise Stop("Oversized GitHub response")
    return json.loads(body)


def workflow_api(path, *, allow_missing=False):
    return api_bytes(REPOSITORY, path, allow_missing=allow_missing)


def workflow_binding():
    """Authenticate the executing source and workflow at the immutable head."""
    if not HOSTED or os.environ.get("GITHUB_REPOSITORY") != REPOSITORY:
        raise Stop("Hosted guard requires the owning GitHub repository")
    head = os.environ.get("GITHUB_SHA", "")
    if os.environ.get("GITHUB_REF") != "refs/heads/main" or not re.fullmatch("[0-9a-f]{40}", head):
        raise Stop("Invalid current immutable hosted head")
    if (os.environ.get("GITHUB_WORKFLOW_SHA") != head
            or os.environ.get("GITHUB_WORKFLOW_REF")
            != REPOSITORY + "/" + WORKFLOW_PATH + "@refs/heads/main"):
        raise Stop("Invalid current immutable workflow reference")
    workflow = workflow_api("/actions/workflows/" + WORKFLOW_FILE)
    if workflow["path"] != WORKFLOW_PATH or workflow["state"] != "active" or type(workflow["id"]) is not int:
        raise Stop("Production workflow differs")
    if authenticated_blob_hash(WORKFLOW_PATH, head) != WORKFLOW_SHA256:
        raise Stop("Production workflow bytes differ from the reviewed definition")
    if authenticated_source_hash(head) != own_source_hash():
        raise Stop("Executing adapter differs from immutable head")
    run_id = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    workflow_id = workflow["id"]
    if min(run_id, attempt, workflow_id) <= 0:
        raise Stop("Production workflow lacks its exact run identity")
    endpoint = f"/actions/runs/{run_id}/attempts/{attempt}"
    current = workflow_api(endpoint)
    check_run(current, workflow_id, run_id, attempt, head)
    if current["status"] != "in_progress":
        raise Stop("The original production attempt is not running")
    jobs = workflow_api(endpoint + "/jobs?per_page=100")
    if jobs.get("total_count") != 1 or len(jobs["jobs"]) != 1:
        raise Stop("The original production collect job is not unique")
    job = jobs["jobs"][0]
    if (type(job.get("id")) is not int or job["id"] <= 0
            or job.get("name") != "collect" or job.get("run_id") != run_id
            or job.get("run_attempt") != attempt or job.get("head_sha") != head
            or job.get("head_branch") != "main" or job.get("status") != "in_progress"):
        raise Stop("The original production collect job differs")
    return workflow_id, run_id, attempt, head


def authenticated_blob_hash(path, head):
    info = workflow_api("/contents/" + path + "?ref=" + head)
    if (info.get("encoding") != "base64" or info.get("path") != path
            or info.get("type") != "file" or not re.fullmatch(r"[0-9a-f]{40}", info.get("sha") or "")):
        raise Stop("Cannot authenticate immutable source-owned bytes")
    body = base64.b64decode("".join(info["content"].split()), validate=True)
    if len(body) != info["size"]:
        raise Stop("Incomplete immutable source-owned bytes")
    return digest(body)


def authenticated_source_hash(head):
    return authenticated_blob_hash(ADAPTER_PATH, head)


def check_run(row, workflow_id, run_id, attempt, head):
    if (
        type(row.get("id")) is not int or row["id"] != run_id
        or type(row.get("run_attempt")) is not int or row["run_attempt"] != attempt
        or row["head_sha"] != head or row["head_branch"] != "main"
        or row["workflow_id"] != workflow_id or row["path"] != WORKFLOW_PATH
        or row["repository"]["full_name"] != REPOSITORY
        or row["head_repository"]["full_name"] != REPOSITORY
    ):
        raise Stop("Untrusted exact source workflow attempt")


# Exact failed receipts are reviewed in issue #528.
REVIEWED_PREACCESS_FAILURES = {45925739668: {'head': 'd0c2731027b50c6e85928883133c38cfe8153053',
               'jobs_sha256': 'dbf23a60b9e65518f67cf3b2b697b5482e70f5efe2034cca79f27d528172da42'},
 45965782420: {'head': 'bcba06a710c6f21c722f9ee3c2691c9180b944b1',
               'jobs_sha256': 'eb7a3bdb05296e1339c81fd64c8b589feb3514df1da90df441e5e9776bfefbe3'},
 46094670178: {'head': 'a9451c5a168699394f80c361230e0af0dd17067d',
               'jobs_sha256': '727577a6fd50adc0a78e2dfc97225387a5cf3cb6de033dce77977783c6c76cf9'}}


def verify_preaccess_failure(run, jobs):
    """Authenticate finite failed preflight attempts without inventing state."""
    expected = REVIEWED_PREACCESS_FAILURES[run['id']]
    if (run['run_attempt'] != 1 or run['head_sha'] != expected['head']
            or run.get('conclusion') != 'failure'
            or digest(canonical(jobs)) != expected['jobs_sha256']):
        raise Stop('Reviewed pre-access failure changed')
    artifacts = workflow_api(f"/actions/runs/{run['id']}/artifacts?per_page=100")
    if artifacts.get('total_count') != 0 or artifacts.get('artifacts') != []:
        raise Stop('Reviewed pre-access artifact inventory changed')


REVIEWED_NO_RESPONSE_RECEIPT = {'close_error': None,
 'completion': 135.616087067,
 'completion_clock_error': None,
 'error': 'URLError',
 'read_error': None,
 'request_id': 'b80a7384cdaa4cedb9e605777aff5325',
 'start': 133.870942718,
 'status': None,
 'transport': {'connection_closed': True,
               'opener_disconnected': False,
               'response_file_closed': False,
               'status_line_eof': False,
               'statuses': []},
 'url': 'https://www.ens.psl.eu/une-formation-d-exception/admission-concours/international/concours-selection-internationale',
 'wall_completion': 1795658526.9295967,
 'wall_start': 1795658525.1844518}


def settle_reviewed_no_response(state, owner, record):
    """Assess one closed historical transaction with no observed HTTP response."""
    if owner[1] != 45739453421:
        return state
    if (digest(canonical(REVIEWED_NO_RESPONSE_RECEIPT))
            != '76700c9faad4d1d7b79c47ee4a18db319937773911900842a2b149487cbbd02f'
            or owner[2:] != (1, '5f4d0f7c6b485a88e9f2901d6fe515ca5c1094db')
            or record['id'] != 15080258456
            or record['digest'] != 'sha256:0e6b04e2fda9b3a4282be4e841a29f7f16bead3cb435fba7f8ebe605b0e81a9c'
            or digest(canonical(state)) != '879e1afe234448adf75bd6c4f873ee718a6c363da5219ab6f5ff5eef8130ef49'):
        raise Stop('Reviewed no-response receipt or state changed')
    result = copy.deepcopy(state)
    # CPython 3.12.16 wrapped the original request-phase OSError before
    # getresponse. The exact log records no status and successful closure.
    # Its DNS/TLS/send subtype stays unknown; ordinary retries are unchanged.
    completed = REVIEWED_NO_RESPONSE_RECEIPT['wall_completion']
    result['completed'] = max(result['completed'], completed)
    result['observed_at'] = max(result['observed_at'], completed)
    result['inventory_completed'] = max(result['inventory_completed'], completed)
    result['not_before'] = max(result['not_before'], completed + result['interval'])
    result['completed_physical_id'] = result['physical_id']
    result['completed_logical_id'] = result['logical_id']
    result['in_flight'] = False
    result['physical_pending'] = False
    result['outcome'] = 'no_http_response_assessed'
    return validate(result)


def archived_attempt(row, current, previous):
    """Skip only the frozen, single-attempt jobs audited for issue #655."""
    if row['created_at'] >= _HISTORY_START['cutoff']:
        return False
    if row['id'] == current or row['run_attempt'] != 1 or row['status'] != 'completed':
        raise Stop('An archived producer changed or was rerun')
    previous.append([row['id'], row['run_attempt'], row['head_sha'], row['conclusion']])
    return row['id'] != _HISTORY_START['last_missing_run']


def verify_checkpoint(previous, latest):
    """The full baseline is mandatory until a marked successor takes over."""
    if (len(previous) >= 38 or latest == _HISTORY_START['last_missing_run']
            or latest is None):
        if digest(canonical(sorted(previous))) != _HISTORY_DIGEST:
            raise Stop('The authenticated historical checkpoint changed')


def workflow_history(binding):
    """Order terminal producer attempts by original exact-attempt job completion."""
    workflow_id, current_id, current_attempt, current_head = binding
    paths = f"/actions/workflows/{workflow_id}/runs?per_page=100&page="
    complete = []
    archived = []
    scanned = set()
    count = None
    for page in range(1, 101):
        result = workflow_api(paths + str(page))
        total, rows = result["total_count"], result["workflow_runs"]
        if type(total) is not int or total < 1 or type(rows) is not list or len(rows) > 100:
            raise Stop("Invalid source workflow inventory")
        if count is not None and count != total:
            raise Stop("Source workflow changed during restore")
        count = total
        for row in rows:
            run_id = row["id"]
            attempt = row["run_attempt"]
            head = row["head_sha"]
            if run_id in scanned:
                raise Stop("Duplicate source workflow run")
            scanned.add(run_id)
            check_run(row, workflow_id, run_id, attempt, head)
            if archived_attempt(row, current_id, archived):
                continue
            if run_id == current_id:
                if (attempt, head) != (current_attempt, current_head):
                    raise Stop("Current attempt/head differs")
                attempt -= 1
            elif row["status"] != "completed":
                raise Stop("A parallel source attempt is not terminal")
            for revision in range(1, attempt + 1):
                endpoint = f"/actions/runs/{run_id}/attempts/{revision}"
                exact = workflow_api(endpoint)
                check_run(exact, workflow_id, run_id, revision, head)
                if exact["status"] != "completed":
                    raise Stop("Prior exact source attempt is not terminal")
                jobs = workflow_api(endpoint + "/jobs?per_page=100")
                if type(jobs["total_count"]) is not int or not 0 < jobs["total_count"] == len(jobs["jobs"]) <= 100:
                    raise Stop("Incomplete prior exact-attempt jobs")
                ends = []
                seen_jobs = set()
                for job in jobs["jobs"]:
                    if (type(job["id"]) is not int or job["id"] in seen_jobs
                            or job["run_id"] != run_id or job["run_attempt"] != revision
                            or job["head_sha"] != head or job["head_branch"] != "main"
                            or job["status"] != "completed"):
                        raise Stop("Invalid prior source job provenance")
                    seen_jobs.add(job["id"])
                    begin = datetime.fromisoformat(job["started_at"].replace("Z", "+00:00")).timestamp()
                    end = datetime.fromisoformat(job["completed_at"].replace("Z", "+00:00")).timestamp()
                    if not 0 <= begin <= end <= time.time() + 1:
                        raise Stop("Invalid prior job chronology")
                    ends.append(end)
                if run_id in REVIEWED_PREACCESS_FAILURES:
                    verify_preaccess_failure(exact, jobs)
                else:
                    complete.append((max(ends), run_id, revision, head))
        if len(scanned) >= count:
            if len(scanned) != count or current_id not in scanned:
                raise Stop("The complete list does not contain the current source attempt")
            complete.sort()
            if len(complete) > 1 and complete[-1][0] == complete[-2][0]:
                raise Stop("Ambiguous source ownership chronology")
            verify_checkpoint(archived, complete[-1][1] if complete else None)
            return complete[-1] if complete else None
        if len(rows) != 100:
            raise Stop("Truncated source workflow history")
    raise Stop("Source workflow inventory exceeds the metadata bound")


def artifact_bytes(artifact_id, expected):
    """Retrieve the owned public GitHub redirect with no credential crossover."""
    token = os.environ.get("GITHUB_TOKEN")
    request = urllib.request.Request(
        API + "/repos/" + REPOSITORY + f"/actions/artifacts/{artifact_id}/zip",
        headers={"Authorization": "Bearer " + token, "User-Agent": USER_AGENT},
    )
    try:
        response = OPENER.open(request, timeout=20)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        targets = response.headers.get_all("Location", [])
        response.read(1001)
        if response.status != 302 or len(targets) != 1:
            raise Stop("Owned state did not produce one artifact redirect")
    target = urllib.parse.urlsplit(targets[0])
    if (
        target.scheme != "https" or target.username is not None or not target.hostname
        or target.port is not None or target.fragment or not target.hostname.endswith(
            (".blob.core.windows.net", ".actions.githubusercontent.com")
        )
    ):
        raise Stop("Unexpected owned state artifact authority")
    request = urllib.request.Request(targets[0], headers={"User-Agent": USER_AGENT})
    try:
        with OPENER.open(request, timeout=20) as response:
            if response.status != 200:
                raise Stop("Owned state artifact retrieval failed")
            body = response.read(131073)
    except urllib.error.URLError:
        raise Stop("Owned state artifact transport failed") from None
    if len(body) > 131072 or expected != "sha256:" + digest(body):
        raise Stop("Owned state artifact bytes differ")
    return body


def owned_state(owner, *, approved_archive=None):
    receipt_owner = owner
    _, run_id, attempt, head = owner
    inventory = workflow_api(f"/actions/runs/{run_id}/artifacts?per_page=100")
    rows = inventory["artifacts"]
    if type(inventory["total_count"]) is not int or not 0 < inventory["total_count"] == len(rows) <= 100:
        raise Stop("Newest exact attempt has no owned state inventory")
    matches = [row for row in rows if row["name"] == f"{ARTIFACT_NAME}-{attempt}"]
    if len(matches) != 1:
        raise Stop("Newest exact attempt has no unique owned state")
    record = matches[0]
    if (approved_archive is not None
            and (record['id'], record.get('digest')) != approved_archive):
        raise Stop('Unexpected historical publisher archive')
    owner = record["workflow_run"]
    size = record["size_in_bytes"]
    if (
        record["expired"] is not False or type(record["id"]) is not int or record["id"] < 1
        or type(size) is not int or not 0 < size <= 131072
        or owner["id"] != run_id or owner["head_sha"] != head or owner["head_branch"] != "main"
        or owner["repository_id"] != 1163601208 or owner["head_repository_id"] != 1163601208
        or not re.fullmatch("sha256:[0-9a-f]{64}", record.get("digest") or "")
    ):
        raise Stop("Newest exact artifact provenance differs")
    body = artifact_bytes(record["id"], record["digest"])
    if len(body) != size:
        raise Stop("Newest exact artifact size differs")
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        entries = archive.infolist()
        if len(entries) != 1 or entries[0].filename != "pacing-state.json":
            raise Stop("Unexpected owned state ZIP members")
        entry = entries[0]
        if entry.file_size > MAX_STATE + 1024 or entry.flag_bits & 1 or entry.external_attr >> 16 & 0o170000 == 0o120000:
            raise Stop("Unexpected owned state ZIP member")
        state_envelope = json.loads(archive.read(entry))
    expected = {"schema": 1, "repository": REPOSITORY, "source": SOURCE_ID, "run_id": run_id,
                "run_attempt": attempt, "head_sha": head, "adapter_sha256": authenticated_source_hash(head)}
    if set(state_envelope) != set(expected) | {"state", "state_sha256"}:
        raise Stop("Unexpected owned state envelope")
    if any(type(state_envelope[key]) is not type(value) or state_envelope[key] != value
           for key, value in expected.items()):
        raise Stop("Newest exact owned state has foreign provenance")
    state = validate(state_envelope["state"])
    if digest(canonical(state)) != state_envelope["state_sha256"]:
        raise Stop("Newest exact owned state has changed bytes")
    return settle_reviewed_no_response(state, receipt_owner, record)


def exact_fields(row, expected, label):
    if any(type(row.get(key)) is not type(value) or row[key] != value
           for key, value in expected.items()):
        raise Stop(label)


def active_native_entity(read, expected, label):
    for attempt in range(5):
        row = read()
        exact_fields(row, expected, label)
        if row.get('status') == 'in_progress':
            return row
        if row.get('status') not in {'queued', 'requested', 'pending', 'waiting'} or attempt == 4:
            raise Stop(label)
        time.sleep(2)


def exact_owned_attempt(read, owner, repo):
    workflow_id, workflow_path = owner['workflow_id'], owner['path']
    run_id = owner['run_id']
    workflow = read(f'/actions/workflows/{workflow_id}')
    exact_fields(workflow, {'id': workflow_id, 'path': workflow_path, 'state': 'disabled_manually'},
                 'Previous publisher owner has not been retired')
    inventory = read(f'/actions/workflows/{workflow_id}/runs?per_page=2')
    if inventory.get('total_count') != 1 or len(inventory.get('workflow_runs', [])) != 1:
        raise Stop('Previous owner has more than one or no run')
    endpoint = f'/actions/runs/{run_id}/attempts/1'
    expected = {'id': run_id, 'workflow_id': workflow_id, 'run_attempt': 1,
                'path': workflow_path, 'head_sha': owner['head'], 'head_branch': owner['branch'],
                'event': 'push', 'status': 'completed', 'conclusion': 'success'}
    for run in (read(endpoint), inventory['workflow_runs'][0]):
        exact_fields(run, expected, 'Exact previous publisher run changed')
        for field in ('repository', 'head_repository'):
            if run.get(field, {}).get('full_name') != repo:
                raise Stop('Previous publisher repository changed')
    jobs = read(endpoint + '/jobs?per_page=2')
    if jobs.get('total_count') != 1 or len(jobs.get('jobs', [])) != 1:
        raise Stop('Previous publisher job inventory changed')
    exact_fields(jobs['jobs'][0], {'id': owner['job_id'], 'name': owner['job'], 'run_id': run_id,
        'run_attempt': 1, 'head_sha': owner['head'], 'status': 'completed', 'conclusion': 'success'},
        'Previous publisher job changed')

    inventory = read(f'/actions/runs/{run_id}/artifacts?per_page=2')
    if inventory.get('total_count') != 1 or len(inventory.get('artifacts', [])) != 1:
        raise Stop('Previous publisher artifact inventory changed')
    artifact = inventory['artifacts'][0]
    exact_fields(artifact, {'id': owner['artifact_id'], 'name': owner['artifact_name'],
        'digest': owner['zip_digest'], 'expired': False}, 'Previous publisher artifact changed')
    exact_fields(artifact['workflow_run'], {'id': run_id, 'head_sha': owner['head'],
        'head_branch': owner['branch']}, 'Previous publisher artifact owner changed')


def verify_research_owner():
    legal_owner = {'artifact_id': 14514780487,
 'artifact_name': 'ensparis458legal-first-contact-44494065193-1',
 'branch': 'qa/ens-paris-legal-first-contact',
 'head': '1e20d2a3b6553fea46b5b29cdd724631229835a8',
 'job': 'First contact ensparis458legal',
 'job_id': 135456662466,
 'path': '.github/workflows/qa-ens-paris-legal-first-contact.yml',
 'run_id': 44494065193,
 'workflow_id': 423619248,
 'zip_digest': 'sha256:9d1607453ee827170f2d36a595f7d82edf952aded43e375931348280ad40b11a'}
    selection_owner = {'artifact_id': 14523567412,
 'artifact_name': 'selection-research-ensparis458selection-44511911771-1',
 'branch': 'qa/ens-paris-international-selection',
 'head': 'dcc2ca7ff75eb2f5d28c80b9c4fc9e234e440f9b',
 'job': 'First contact ensparis458selection',
 'job_id': 135518013268,
 'path': '.github/workflows/qa-ens-paris-international-selection.yml',
 'run_id': 44511911771,
 'workflow_id': 423729293,
 'zip_digest': 'sha256:1490bec77cbc929729b2ff1f01cbf8aecc5d06963e5b9d7e89de5b31f356b3a6'}
    for owner in (legal_owner, selection_owner):
        exact_owned_attempt(lambda path: api_bytes(RESEARCH_REPOSITORY, path, token_name=None),
                            owner, RESEARCH_REPOSITORY)
    if (digest(canonical(NATIVE_FLOOR)) != NATIVE_FLOOR_SHA256
            or NATIVE_FLOOR['target'] != ENTRY
            or any(NATIVE_FLOOR[key] for key in ('blocked', 'in_flight', 'physical_pending'))):
        raise Stop('Retained ENS research state differs from the exact settled selection floor')


def maintainer_grant(lines, run_created):
    matches = []
    for page in range(1, 6):
        comments = workflow_api(f'/issues/458/comments?per_page=100&page={page}')
        if type(comments) is not list or len(comments) > 100:
            raise Stop('Incomplete selection grants')
        for comment in comments:
            contents = (comment.get('body') or '').splitlines()
            if any(contents.count(line) != 1 for line in lines):
                continue
            user, identifier, created = comment.get('user', {}), comment.get('id'), comment.get('created_at')
            if (type(identifier) is int and identifier > 0 and type(user.get('id')) is int
                    and user['id'] == 12278069 and user.get('type') == 'User'
                    and comment.get('issue_url') == API + '/repos/' + REPOSITORY + '/issues/458'
                    and comment.get('html_url') == f'https://github.com/{REPOSITORY}/issues/458#issuecomment-{identifier}'
                    and type(created) is str and comment.get('updated_at') == created
                    and datetime.fromisoformat(created) < datetime.fromisoformat(run_created)):
                matches.append(comment['html_url'])
        if len(comments) < 100:
            break
    else:
        raise Stop('Incomplete selection grant pagination')
    if len(matches) != 1:
        raise Stop('Expected one exact unedited pre-run selection grant')
    return matches[0]


def native_binding():
    env = os.environ
    ref = 'refs/heads/' + NATIVE_BRANCH
    head = env.get('GITHUB_SHA', '')
    expected = {'GITHUB_ACTIONS': 'true', 'GITHUB_REPOSITORY': REPOSITORY, 'GITHUB_REF': ref,
                'GITHUB_EVENT_NAME': 'push', 'GITHUB_RUN_ATTEMPT': '1', 'GITHUB_JOB': 'verify',
                'GITHUB_WORKFLOW_SHA': head, 'GITHUB_WORKFLOW_REF': REPOSITORY + '/' + NATIVE_PATH + '@' + ref,
                'GITHUB_ACTOR_ID': '12278069'}
    exact_fields(dict(env), expected, 'Native selection collection is GitHub-only and OFF locally')
    if ('DATA_SOURCE_TOKEN' in env or not re.fullmatch(r'[0-9a-f]{40}', head)
            or not re.fullmatch(r'[1-9][0-9]*', env.get('GITHUB_RUN_ID', ''))):
        raise Stop('Forbidden publication credential or invalid current native revision')
    event = json.loads(Path(env['GITHUB_EVENT_PATH']).read_bytes())
    exact_fields(event, {'created': True, 'deleted': False, 'ref': ref, 'before': '0' * 40,
                        'after': head}, 'Native selection requires one first branch creation')
    exact_fields(event['repository'], {'full_name': REPOSITORY}, 'Native event repository differs')
    exact_fields(event['sender'], {'id': 12278069, 'type': 'User'}, 'Unauthorized native sender')
    run_id = int(env['GITHUB_RUN_ID'])
    endpoint = f'/actions/runs/{run_id}/attempts/1'
    run = active_native_entity(lambda: workflow_api(endpoint), {
        'id': run_id, 'run_attempt': 1, 'head_sha': head, 'head_branch': NATIVE_BRANCH,
        'path': NATIVE_PATH, 'event': 'push',
    }, 'Native selection run differs')
    workflow_id = run['workflow_id']
    for field in ('actor', 'triggering_actor'):
        exact_fields(run[field], {'id': 12278069, 'type': 'User'}, 'Native selection actor differs')
    for field in ('repository', 'head_repository'):
        exact_fields(run[field], {'full_name': REPOSITORY}, 'Native selection repository differs')
    if type(workflow_id) is not int or workflow_id <= 0:
        raise Stop('Native workflow ID differs')
    workflow = workflow_api(f'/actions/workflows/{workflow_id}')
    exact_fields(workflow, {'id': workflow_id, 'path': NATIVE_PATH, 'state': 'active'}, 'Native workflow differs')
    inventory = workflow_api(f'/actions/workflows/{workflow_id}/runs?per_page=2')
    if inventory.get('total_count') != 1 or [item['id'] for item in inventory.get('workflow_runs', [])] != [run_id]:
        raise Stop('Native selection workflow already has a run')
    def current_job():
        jobs = workflow_api(endpoint + '/jobs?per_page=2')
        if jobs.get('total_count') != 1 or len(jobs.get('jobs', [])) != 1:
            raise Stop('Native selection job inventory differs')
        return jobs['jobs'][0]

    active_native_entity(current_job, {
        'run_id': run_id, 'name': 'verify', 'run_attempt': 1,
        'head_sha': head, 'head_branch': NATIVE_BRANCH,
    }, 'Native selection job differs')
    if workflow_api('/actions/workflows/' + WORKFLOW_FILE, allow_missing=True) is not None:
        raise Stop('A production selection workflow already owns the publisher')
    test_path = str(Path(ADAPTER_PATH).with_name('test_adapter.py'))
    local_test = Path(__file__).with_name('test_adapter.py').read_bytes()
    if authenticated_source_hash(head) != own_source_hash() or authenticated_blob_hash(test_path, head) != digest(local_test):
        raise Stop('Native source or original test differs from GitHub')
    decision = maintainer_grant((f'Approved ENS Paris selection native head {head}',
                                 f'ENS Paris selection research floor {NATIVE_FLOOR_SHA256}'), run['created_at'])
    return workflow_id, run_id, 1, head, decision


def native_authority():
    binding = native_binding()
    verify_research_owner()
    state = copy.deepcopy(validate(NATIVE_FLOOR))
    stamp = now()
    state['observed_at'] = max(state['observed_at'], stamp)
    state['not_before'] = max(state['not_before'], stamp + 60)
    expected = initialize_hosted(state)

    def verify():
        if native_binding() != binding:
            raise Stop('Native selection run changed before publisher access')
        verify_research_owner()

    return binding, expected, verify


def verify_history_boundary(runs, current):
    """Match the complete frozen producer history plus one live first attempt."""
    rows = runs['workflow_runs']
    if (runs['total_count'] != len(rows) or len(rows) > 100
            or sum(row['id'] == current for row in rows) != 1):
        raise Stop('Incomplete or ambiguous dated source history')
    previous = []
    for row in rows:
        run_id, head = row['id'], row['head_sha']
        check_run(row, _HISTORY_WORKFLOW, run_id, 1, head)
        if run_id == current:
            if (row['status'] != 'in_progress' or head != os.environ['GITHUB_SHA']
                    or row['created_at'] < _HISTORY_START['cutoff']):
                raise Stop('Dated restart requires the current main producer')
        else:
            if row['status'] != 'completed':
                raise Stop('Another publisher attempt might still be active')
            previous.append([run_id, row['run_attempt'], head, row['conclusion']])
    if digest(canonical(sorted(previous))) != _HISTORY_DIGEST:
        raise Stop('Dated source history changed')


def start_dated_history():
    """Import authenticated restrictions at the single approved historical gap."""
    current = int(os.environ['GITHUB_RUN_ID'])
    runs = workflow_api(
        f'/actions/workflows/{_HISTORY_WORKFLOW}/runs?per_page=100&page=1')
    verify_history_boundary(runs, current)
    last = _HISTORY_START['last_missing_run']
    gap = workflow_api(f'/actions/runs/{last}/artifacts?per_page=100')
    if gap.get('total_count') != 0 or gap.get('artifacts') != []:
        raise Stop('The historical source gap no longer matches')
    retained = _HISTORY_START['retained_run']
    prior = (datetime.fromisoformat('2026-12-18T22:37:59Z').timestamp(),
             retained, 1, _HISTORY_RETAINED_HEAD)
    state = owned_state(prior, approved_archive=(
        _HISTORY_START['retained_artifact'], _HISTORY_ARCHIVE))
    return history_floor(state)


def history_floor(state):
    """Keep unknown history, prior starts, policies, limits and all embargoes."""
    validate(state)
    if (digest(canonical(state)) != _HISTORY_START['retained_state_sha256']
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
                               stamp + 85)  # Stagger the initial source publications.
    if state['in_flight'] or state['physical_pending']:
        raise Stop('Unexpected unresolved publisher reservation')
    return validate(result)


def hosted_floor(binding, owner):
    """Use the December exception once. Later attempts need their own state."""
    if owner is None:
        raise Stop('Missing established publisher history')
    if owner[1] == _HISTORY_START['last_missing_run']:
        if (owner[2:] != (1, _HISTORY_LAST_HEAD) or binding[0] != _HISTORY_WORKFLOW
                or owner[0] != datetime.fromisoformat('2026-12-24T23:20:27Z').timestamp()):
            raise Stop('Unexpected dated predecessor')
        return start_dated_history()
    state = owned_state(owner)
    if state.get('history_start') != _HISTORY_START:
        raise Stop('Missing post-cutoff publisher provenance')
    return state


def retained_native_state(*, include_unsettled=False):
    """Return the original closed, exact-run journal to the hosted observer."""
    if NATIVE_EXPORT is None:
        raise Stop('Native selection collection did not finish')
    binding, state, expected, claim = NATIVE_EXPORT
    if native_binding() != binding:
        raise Stop('Native selection owner changed before evidence export')
    with Journal(expected, lambda: None) as journal:
        journal.capture_claim = claim
        journal.verify_capture()
        raw = journal.ack
        if raw != canonical(state):
            raise Stop('Native publisher state changed before export')
        if not include_unsettled and any(state[k] for k in ('blocked', 'in_flight', 'physical_pending')):
            raise Stop('Native publisher state is unsettled')
        writes = AUDIT['persistence']
        if not writes or not writes[-1]['acknowledged'] or writes[-1].get('actual_journal_bytes') != raw:
            raise Stop('Native publisher state lacks its final acknowledgement')
    return copy.deepcopy(state)


def initialize_hosted(state):
    """Create ephemeral runner ownership only after immutable workflow proof."""
    leaf, _ = paths()
    handles = []
    primary = None
    try:
        parent = os.open(PARENT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        parent_info = os.fstat(parent)
        handles.append((parent, identity(parent_info)))
        parent_safe(parent_info)
        if identity(parent_info) != identity(PARENT.lstat()):
            raise Stop("Temporary parent identity changed")
        os.mkdir(leaf.name, 0o700, dir_fd=parent)
        directory = os.open(leaf.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        directory_info = os.fstat(directory)
        handles.append((directory, identity(directory_info)))
        values = {}
        for name, body in (("state.json", canonical(state)), ("state.lock", b""), ("collection.lock", b"")):
            am, ident = create_once(directory, name, json.loads(body)) if body else create_empty(directory, name)
            if am != body:
                raise Stop("Initial original journal differs")
            values[name] = list(ident)
        if (identity(os.stat(leaf.name, dir_fd=parent, follow_symlinks=False)) != identity(directory_info)
                or identity(PARENT.lstat()) != identity(parent_info)):
            raise Stop("Owned state namespace changed")
        os.fsync(parent)
        return {"directory_identity": list(identity(directory_info)),
                "directory_metadata": [directory_info.st_uid, directory_info.st_gid, stat.S_IMODE(directory_info.st_mode)],
                "state_metadata": [os.getuid(), os.getgid(), 0o600, 1],
                "parent_identity": list(identity(parent_info)),
                "parent_metadata": [parent_info.st_uid, parent_info.st_gid, stat.S_IMODE(parent_info.st_mode)],
                "locks": {name: values[name] for name in ("state.lock", "collection.lock")},
                "state_identity": values["state.json"]}
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close(handles, primary)


def create_empty(directory, name):
    fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    identity_before = identity(os.fstat(fd))
    primary = None
    try:
        private_file(os.fstat(fd))
        os.fsync(fd)
        os.fsync(directory)
        if os.read(fd, 1) or identity(os.stat(name, dir_fd=directory, follow_symlinks=False)) != identity_before:
            raise Stop("Initial lock changed")
        return b"", identity_before
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close([(fd, identity_before)], primary)


def hosted_authority():
    binding = workflow_binding()
    owner = workflow_history(binding)
    state = copy.deepcopy(hosted_floor(binding, owner))
    if state["blocked"] or state["in_flight"] or state["physical_pending"]:
        raise Stop("Newest state has unresolved access restrictions")
    now_value = now()
    state["observed_at"] = max(state["observed_at"], now_value)
    state["not_before"] = max(state["not_before"], now_value + 60)
    identity_proof = initialize_hosted(state)

    def verify():
        if workflow_binding() != binding or workflow_history(binding) != owner:
            raise Stop("Workflow ownership changed before first physical request")

    return binding, identity_proof, verify


def collect(*, publishing=False):
    """Collect the complete official intake under one exact hosted owner."""
    global HOSTED_EXPORT, NATIVE_EXPORT
    if GATE_FAILED or AUDIT["requests"]:
        raise Stop("Collection cannot reenter the original publisher authority")
    binding, expected, proof = hosted_authority() if publishing else native_authority()
    journal = Journal(expected, proof)
    records = None
    failure = None
    with journal:
        if journal.state["blocked"] or journal.state["in_flight"] or journal.state["physical_pending"]:
            raise Stop("Publisher state has unresolved access restrictions")
        journal.capture_claim = create_once(journal.directory, "collection.claim", {
            "source_sha256": own_source_hash(),
            "state_sha256": digest(journal.ack),
            "binding": binding,
        })
        settled = journal.read()
        stamp = now()
        settled["observed_at"] = max(settled["observed_at"], stamp)
        settled["not_before"] = max(settled["not_before"], stamp + 60)
        journal.save(settled)
        try:
            request(journal, ROBOTS)
            raw = request(journal, ENTRY)
            target = AUDIT["requests"][-1]
            headers = Message()
            for key, value in target["headers"]:
                headers[key] = value
            encoding = headers.get_content_charset() or "utf-8"
            checked_at = datetime.now(timezone.utc)
            page = Visible()
            page.feed(raw.decode(encoding, "strict"))
            page.close()
            visible = " ".join(" ".join(page.text).split())
            if re.search(r"\b(?:automated\s+access|scrap(?:e|ing)|crawler|accès\s+automatisé)\b",
                         visible, re.I):
                raise IndexingDenied("Public selection page requires renewed access-policy review")
            records = normalize_records(notice_facts(target), checked_at)
            validate_records(records)
        except IndexingDenied as error:
            hold = journal.read()
            hold["blocked"] = True
            journal.save(hold)
            failure = error
        except Exception as error:
            failure = error
        finally:
            state = copy.deepcopy(journal.read())
    export = binding, state, expected, journal.capture_claim
    if publishing:
        HOSTED_EXPORT = export
    else:
        NATIVE_EXPORT = export
    if failure is not None:
        raise failure
    return records


def data_api(path, *, method="GET", payload=None, allow_missing=False):
    return api_bytes("YouthOpps/data-source", path, method=method, payload=payload,
                     token_name="DATA_SOURCE_TOKEN", allow_missing=allow_missing)


def read_snapshot():
    head = data_api("/git/ref/heads/main")["object"]["sha"]
    tree = data_api(f"/git/commits/{head}")["tree"]["sha"]
    files = {}
    for name in ("data.json", "metadata.json"):
        file = data_api(f"/contents/datas/{SOURCE_ID}/{name}?ref={head}", allow_missing=True)
        if file is not None and (file["encoding"] != "base64"
                or file["path"] != f"datas/{SOURCE_ID}/{name}"):
            raise Stop("Incomplete or foreign source snapshot")
        files[name] = None if file is None else base64.b64decode(file["content"]).decode("utf-8")
    if (files["data.json"] is None) != (files["metadata.json"] is None):
        raise Stop("Incomplete source snapshot")
    return head, tree, files


def publish_files(snapshot, files):
    """Commit exactly scoped data and metadata together using a non-forced ref."""
    head, tree, previous = snapshot
    staged = []
    for name, value in files.items():
        if name not in {"data.json", "metadata.json"}:
            raise Stop("Unexpected source publication file")
        encoded = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
        if previous[name] == encoded:
            continue
        blob = data_api("/git/blobs", method="POST", payload={
            "content": base64.b64encode(encoded.encode()).decode(),
            "encoding": "base64",
        })
        staged.append({"path": f"datas/{SOURCE_ID}/{name}", "mode": "100644",
                       "type": "blob", "sha": blob["sha"]})
    if not staged:
        return
    updated = data_api("/git/trees", method="POST", payload={"base_tree": tree, "tree": staged})
    commit = data_api("/git/commits", method="POST", payload={
        "message": f"Refresh {SOURCE_ID}",
        "tree": updated["sha"], "parents": [head],
    })
    data_api("/git/refs/heads/main", method="PATCH",
             payload={"sha": commit["sha"], "force": False})


def publish_checked(snapshot, files):
    """Retry only when an unrelated source advanced the shared branch."""
    for attempt in range(3):
        try:
            publish_files(snapshot, files)
            return
        except Stop:
            current = read_snapshot()
            contents = current[2]
            expected = {**snapshot[2], **{
                name: json.dumps(value, ensure_ascii=False, indent=2) + "\n"
                for name, value in files.items()
            }}
            if contents == expected:
                return
            if attempt == 2 or current[0] == snapshot[0] or contents != snapshot[2]:
                raise
            snapshot = current


def metadata(attempt, previous, records, *, checked_at, failure=None):
    failed = failure is not None
    return {
        "display_name": DISPLAY_NAME,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": "fr",
        "publisher_country": "FR",
        "publisher_type": "university",
        "attribution": DISPLAY_NAME,
        "status": "fail" if failed else "success",
        "last_attempt_at": utc_iso(attempt),
        "last_success_at": previous.get("last_success_at") if failed else utc_iso(attempt),
        "last_checked_at": previous.get("last_checked_at") if failed else utc_iso(checked_at),
        "record_count": len(records),
        "message": ("Collection failed; retained the last successful dataset" if failed
                    else f"Collected and validated {len(records)} current ENS Paris selection records"),
        "failure_stage": "collection" if failed else None,
        "error": "The source could not produce a validated current admission calendar" if failed else None,
    }


def bound_snapshot(snapshot):
    files = snapshot[2]
    if files["data.json"] is None:
        return [], {}
    records = json.loads(files["data.json"])
    previous = json.loads(files["metadata.json"])
    validate_records(records, allow_empty=True)
    if previous["source"] != SOURCE_ID or previous["source_url"] != SOURCE_URL:
        raise Stop("Source metadata provenance differs")
    return records, previous


def publish():
    """Publish a complete valid refresh or preserve the previous dataset."""
    snapshot = read_snapshot()
    old, previous = bound_snapshot(snapshot)
    attempt = datetime.now(timezone.utc)
    try:
        records = collect(publishing=True)
        by_id = {record["id"]: record for record in old}
        for record in records:
            before = by_id.get(record["id"])
            if before is None:
                continue
            same = all(before.get(key) == value for key, value in record.items()
                       if key not in TIMESTAMPS)
            record["created_at"] = before["created_at"]
            record["first_seen_at"] = before["first_seen_at"]
            if same:
                record["updated_at"] = before["updated_at"]
        checked_at = datetime.now(timezone.utc)
        visible = expire(records, checked_at)
        validate_records(visible, allow_empty=True)
        publish_checked(snapshot, {"data.json": visible, "metadata.json": metadata(
            attempt, previous, visible, checked_at=checked_at)})
    except Exception as failure:
        if snapshot[2]["data.json"] is not None:
            original = snapshot[2]
            latest = read_snapshot()
            if latest[2] == original:
                publish_checked(latest, {"metadata.json": metadata(
                    attempt, previous, old, checked_at=attempt, failure=failure)})
        raise


def export_state():
    """Create the exact owned artifact after closure, with no overwrite path."""
    if HOSTED_EXPORT is None:
        return
    binding, state, expected, claim = HOSTED_EXPORT
    _, run_id, attempt, head = binding
    if workflow_binding() != binding:
        raise Stop("Production ownership changed before artifact export")
    encoded_state = canonical(state)
    with Journal(expected, lambda: None) as journal:
        if journal.ack != encoded_state:
            raise Stop("Publisher journal changed before artifact export")
        journal.capture_claim = claim
        journal.verify_capture()
        marker = json.loads(claim[0])
        if marker["source_sha256"] != own_source_hash() or marker["binding"] != list(binding):
            raise Stop("Publisher collection authority changed before artifact export")
        writes = AUDIT["persistence"]
        if (not writes or not writes[-1]["acknowledged"]
                or writes[-1].get("actual_journal_bytes") != encoded_state):
            raise Stop("Publisher journal lacks exact original acknowledgements")
    runner = Path(os.environ["RUNNER_TEMP"])
    target = Path(os.environ["ENS_PACING_ARTIFACT_PATH"])
    if runner.resolve() != runner or target != runner / "pacing-state.json":
        raise Stop("Owned artifact path differs")
    payload = {
        "schema": 1, "repository": REPOSITORY, "source": SOURCE_ID,
        "run_id": run_id, "run_attempt": attempt, "head_sha": head,
        "adapter_sha256": own_source_hash(), "state": validate(state),
        "state_sha256": digest(canonical(state)),
    }
    parent = os.open(runner, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    parent_id = identity(os.fstat(parent))
    primary = None
    try:
        parent_safe(os.fstat(parent))
        if identity(runner.lstat()) != parent_id:
            raise Stop("Original artifact parent differs")
        raw, state_id = create_once(parent, target.name, payload)
        if (identity(runner.lstat()) != parent_id or identity(target.lstat()) != state_id
                or target.read_bytes() != raw):
            raise Stop("Closed original artifact changed")
    except BaseException as error:
        primary = error
        raise
    finally:
        checked_close([(parent, parent_id)], primary)
    output = Path(os.environ["GITHUB_OUTPUT"])
    fd = os.open(output, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise Stop("Invalid owned workflow output")
        if os.write(fd, b"pacing_ready=true\n") != len(b"pacing_ready=true\n"):
            raise Stop("Incomplete pacing artifact confirmation")
        os.fsync(fd)
    finally:
        os.close(fd)


def require_settled_production():
    """Authenticate the producer and its pacing floor before opening the data-source repository."""
    binding = workflow_binding()
    state = hosted_floor(binding, workflow_history(binding))
    if any(state[key] for key in ("blocked", "in_flight", "physical_pending")):
        raise Stop("Newest publisher state has unresolved access restrictions")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Publish this source on its owning Action")
    args = parser.parse_args()
    if args.publish and not HOSTED:
        raise Stop("Only the owning GitHub Actions workflow may publish")
    if not args.publish:
        print(json.dumps(collect(), ensure_ascii=False))
        return
    require_settled_production()
    try:
        publish()
    finally:
        export_state()


if __name__ == "__main__":
    try:
        main()
    except Exception as problem:
        for request in AUDIT["requests"]:
            # Preserve observed protocol boundaries and exact request identity for recovery.
            # This diagnostic excludes response bodies and headers.
            observation = {key: request.get(key) for key in (
                "request_id", "url", "status", "transport", "wall_start", "wall_completion",
                "start", "completion", "error", "read_error", "close_error", "completion_clock_error",
            )}
            print("Publisher transport " + canonical(observation).decode(), file=sys.stderr)
        print(type(problem).__name__ + ": source collection or publication failed", file=sys.stderr)
        sys.exit(1)
