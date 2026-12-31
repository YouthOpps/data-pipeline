"""Read the public Dell Oracle HCM inventory."""

import gzip
import http.client
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib

from common import http_access, rate_limit, robots

SITE = ('https://enterpriseplatform.dell.com/hcmUI/'
        'CandidateExperience/en/sites/careers')
SEARCH = (
    'https://enterpriseplatform.dell.com/hcmRestApi/resources/latest/'
    'recruitingCEJobRequisitions?onlyData=true'
    '&expand=requisitionList.secondaryLocations'
    '&finder=findReqs;siteNumber=CX_1001,facetsList=NONE,limit=24'
)

INTERNSHIP = re.compile(r'\bintern(?:ship)?\b|\bco[ -]?op\b', re.I)
GRADUATE = re.compile(
    r'\bgraduate\b|\b(?:new|recent)[ -]?grad\b|\bentry[ -]level\b', re.I)
SENIOR = re.compile(
    r'\b(?:senior|principal|staff|director|head|manager)\b', re.I)
AUDIENCE = r'(?:internships?|interns?|graduates?|early[ -]career|university)'
OWNER = r'(?:manager|director|head|recruiter|coordinator)'
PROGRAM_OWNER = re.compile(
    rf'\b{AUDIENCE}\s+(?:program(?:me)?s?\s+)?{OWNER}\b|'
    rf'\b{OWNER}\W+(?:(?:of|for)\s+)?{AUDIENCE}\s+'
    rf'(?:program(?:me)?s?|recruitment)\b|'
    rf'\b(?:director|head)\s+of\s+{AUDIENCE}\b', re.I)
POOL = re.compile(
    r'talent (?:community|pool|network)|future opportunities|'
    r'expression of interest', re.I)
CLOSURE = re.compile(
    r'\b(?:applications (?:are )?closed|no longer accepting applications|'
    r'(?:position|vacancy|requisition) (?:is )?(?:closed|filled))\b', re.I)


def category(title):
    if POOL.search(title) or PROGRAM_OWNER.search(title):
        return None
    if INTERNSHIP.search(title):
        return 'internships'
    if GRADUATE.search(title) and not SENIOR.search(title):
        return 'jobs'
    return None


def classify(job):
    """Return the eligible track and any explicit closure for that role."""
    if job['PrimaryLocationCountry'] != 'US':
        return None, False
    title = job['Title']
    fields = ('ShortDescriptionStr', 'ExternalQualificationsStr',
              'ExternalResponsibilitiesStr')
    description = ' '.join(job.get(key) or '' for key in fields)
    role = category(title)
    if not role or POOL.search(description):
        return None, False
    return role, bool(CLOSURE.search(title + ' ' + description))


def publication_facts(job):
    """Compare only facts that affect eligibility or the published record."""
    return (job['PrimaryLocationCountry'], job['Title'], classify(job),
            job.get('PrimaryLocation'), job.get('PostedDate'),
            job.get('PostingEndDate'))


def track(job):
    """Count only open vacancies in the inventory and keyword checks."""
    role, closed = classify(job)
    return None if closed else role


class PageError(ValueError):
    """A recoverable inventory gap with a safe diagnostic."""


class DellClient(http_access.Client):
    """Keep Dell's minimum gaps even when the server supplies rate headers."""

    def __init__(self):
        super().__init__(SITE)
        rate = self.limiter
        rate.physical_gap = 12.2
        rate.inventory_gap = 30
        rate.inventory_at = 0

    def _request(self, url, inventory):
        rate = self.limiter
        path = urllib.parse.urlsplit(url).path
        request = urllib.request.Request(
            url, headers={'User-Agent': http_access.USER_AGENT})
        for attempt in range(2):
            rate.robots_delay = max(rate.robots_delay, rate.physical_gap)
            if inventory:
                rate.retry_at = max(rate.retry_at, rate.inventory_at)
            rate.wait(inventory, timeout=90)
            failed = False
            print(f'GET {path} attempt {attempt + 1}', flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except urllib.error.HTTPError as error:
                    response = error
                except (OSError, http.client.HTTPException) as error:
                    failed = True
                    reason = error
                    if isinstance(error, urllib.error.URLError):
                        reason = error.reason
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise PageError(
                            f'{path} connection failed: '
                            f'{type(reason).__name__}'
                        ) from error
                    continue
                with response:
                    failed = True
                    status, headers = response.status, response.headers
                    rate.observe(status, headers)
                    if (status == 429 and rate.strikes > 7
                            and rate_limit._retry_delay(
                                headers.get('Retry-After')) is None):
                        delay = 1800 * 2 ** (rate.strikes - 1)
                        rate.retry_at = max(rate.retry_at, time.time() + delay)
                    if status in (401, 403, 451):
                        raise robots.Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated', '').lower() == 'challenge':
                        raise robots.Blocked(f'Publisher challenge at {path}')
                    try:
                        body = response.read()
                        if body.startswith(b'\x1f\x8b'):
                            body = gzip.decompress(body)
                    except (EOFError, zlib.error, gzip.BadGzipFile) as error:
                        if status == 429:
                            return status, headers, b''
                        if not inventory and status in (404, 410):
                            return status, headers, b''
                        raise PageError(f'Invalid gzip at {path}') from error
                if re.search(
                    rb'<(?:title|h1)\b[^>]*>\s*(?:access denied|'
                    rb'request blocked|'
                    rb'verify (?:that )?you are human|checking your browser|'
                    rb'just a moment\.\.\.)\s*</(?:title|h1)>|'
                    rb'^\s*(?:access denied|request blocked|'
                    rb'verify (?:that )?you are human)\s*$', body, re.I
                ):
                    raise robots.Blocked(f'Publisher challenge at {path}')
                failed = status == 429 or 500 <= status < 600
                if failed and not attempt:
                    continue
                if inventory and status not in (200, 429) and not (
                    status in (301, 302, 303, 307, 308)
                    and headers.get('Location')
                ):
                    raise PageError(f'HTTP {status} at {path}')
                return status, headers, body
            finally:
                rate.complete(inventory, transport_error=failed)
                now = time.time()
                if failed:
                    if rate.physical_gap < 30:
                        rate.physical_gap = min(30, rate.physical_gap + 1)
                    if rate.inventory_gap < 60:
                        rate.inventory_gap = min(60, rate.inventory_gap + 2)
                rate.retry_at = max(rate.retry_at, now + max(
                    rate.physical_gap, rate.robots_delay,
                    rate.quota_interval or 0))
                if inventory:
                    rate.inventory_at = now + rate.inventory_gap


def page(client, offset, keyword, progress, window):
    url = SEARCH
    if keyword:
        url += f',keyword=%22{keyword}%22'
    if offset:
        url += f',offset={offset}'
    text, _ = client.get(url, inventory=True)
    data = json.loads(text)
    if (not isinstance(data, dict) or data.get('count') != 1
            or data.get('hasMore') is not False
            or not isinstance(data.get('items'), list)
            or len(data['items']) != 1):
        raise PageError('Incomplete Dell search envelope')
    result = data['items'][0]
    if not isinstance(result, dict):
        raise PageError('Invalid Dell search result')
    rows = result.get('requisitionList')
    total = result.get('TotalJobsCount')
    if (result['SiteNumber'] != 'CX_1001' or result['Offset'] != offset
            or result['Limit'] != 24 or result.get('Keyword') != keyword
            or result['Facets'] != 'NONE' or result.get('Location')
            or result.get('WorkLocationCountryCode')
            or result.get('CorrectedKeyword') or type(total) is not int
            or total < 0 or not isinstance(rows, list)):
        raise PageError('Invalid search filters, total or page length')
    gap = None
    if len(rows) != min(24, max(0, total - offset)):
        gap = 'Invalid search page length'
    for row in rows:
        window.check()
        if (not isinstance(row, dict) or not isinstance(row.get('Id'), str)
                or not re.fullmatch(r'[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*',
                                    row['Id'])):
            gap = 'Invalid requisition ID'
            continue
        key = row['Id']
        if (not isinstance(row.get('Title'), str) or not row['Title'].strip()
                or not isinstance(row.get('PrimaryLocationCountry'), str)
                or not re.fullmatch(r'[A-Z]{2}',
                                    row['PrimaryLocationCountry'])):
            progress[key] = None
            gap = 'Missing or invalid requisition title or country'
            continue
        try:
            facts = publication_facts(row)
        except TypeError:
            progress[key] = None
            gap = 'Invalid requisition description'
            continue
        prior = progress.setdefault(key, row)
        if prior is not None and publication_facts(prior) != facts:
            progress[key] = None
    print(f'{keyword or "all"} {offset} / {total} ({len(rows)})', flush=True)
    return total, rows, gap


def _inventory(client, progress, window, keyword=None):
    """Fill gaps against the latest total, including after a count reversal."""
    pages = {}
    total = 0
    failures = {}
    for sweep in range(1, 4):
        offset = 0
        while offset < max(1, total):
            window.check()
            if offset not in pages:
                try:
                    current, rows, gap = page(
                        client, offset, keyword, progress, window)
                except (robots.Blocked, rate_limit.CollectionStopped):
                    raise
                except (OSError, http.client.HTTPException, ValueError,
                        LookupError, TypeError, RuntimeError) as error:
                    if str(error).startswith('HTTP 429'):
                        raise
                    reason = (str(error) if isinstance(error, PageError)
                              else type(error).__name__)
                    failures[offset] = reason
                    print(f'{keyword or "all"} offset {offset}: {reason}',
                          flush=True)
                else:
                    if current != total:
                        pages.clear()
                        total = current
                    if gap:
                        failures[offset] = gap
                        print(f'Dell offset {offset}: {gap}', flush=True)
                    elif offset < max(1, total):
                        pages[offset] = rows
            offset += 24
        try:
            return reconcile(pages, total, window)
        except PageError as error:
            print(f'Dell sweep {sweep}: {error}', flush=True)
            if sweep == 3:
                missing = next((i for i in range(0, max(1, total), 24)
                                if i not in pages), None)
                if missing in failures:
                    raise PageError(
                        f'{error}: {failures[missing]}') from error
                raise
            # A same-count reshuffle can move jobs across any page boundary.
            if len(pages) == max(1, (total + 23) // 24):
                pages.clear()


def reconcile(pages, total, window):
    """Require every offset and one distinct requisition per reported job."""
    jobs = {}
    for offset in range(0, max(1, total), 24):
        window.check()
        if offset not in pages:
            raise PageError(f'Missing Dell page at offset {offset}')
        for row in pages[offset]:
            key = row['Id']
            if (key in jobs and
                    publication_facts(jobs[key]) != publication_facts(row)):
                raise PageError(f'Conflicting Dell ID at offset {offset}')
            jobs[key] = row
    if len(jobs) != total:
        raise PageError(f'Incomplete inventory: {len(jobs)}/{total}')
    return jobs


def get_data(client, progress, window):
    """Use the unfiltered catalog and check both legacy searches on zero."""
    jobs = _inventory(client, progress, window)
    for row in jobs.values():
        window.check()
        if track(row):
            return jobs
    gaps = []
    for term in ('intern', 'graduate'):
        try:
            matches = _inventory(client, progress, window, term)
        except PageError as error:
            gaps.append(f'{term}: {error}')
            continue
        for row in matches.values():
            window.check()
            if track(row):
                gaps.append(f'Dell inventory omitted {term} vacancies')
                break
    if gaps:
        raise PageError(', '.join(gaps))
    return jobs
