"""Read the official L'Oréal careers programme overviews."""

from http.client import HTTPException
import re
from time import monotonic, time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request
from xml.etree import ElementTree

from common import rate_limit
from common.http_access import Client, USER_AGENT
from common.robots import Blocked

SITE = 'https://careers.loreal.com/'
SITEMAP = SITE + 'sitemap.xml'
TRACKS = {
    'internships': r'internship|apprentice',
    'jobs': r'seedz|management-trainee',
}
EXCLUDED_PATHS = {
    'job', 'jobs', 'search-jobs', 'location', 'category', 'employment',
    'business', 'custom_fields', 'saved-jobs',
}


class PublisherDeferred(RuntimeError):
    """The remaining requests share this publisher's cooldown."""


class Careers(Client):
    """Retain the publisher's minimum gaps even with explicit timing."""

    def __init__(self, window):
        self.window = window
        super().__init__(SITE)
        limit = self.limiter
        limit.physical_gap = 12.2
        limit.inventory_gap = 30
        limit.inventory_at = 0

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={'User-Agent': USER_AGENT})
        for attempt in range(2):
            self.window.check()
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap)
            if len(limit.starts) == 5:
                limit.retry_at = max(
                    limit.retry_at,
                    time() + limit.starts[0] + 60 - monotonic())
            try:
                limit.wait(inventory, timeout=90)
            except rate_limit.CollectionStopped:
                raise
            except RuntimeError as error:
                raise PublisherDeferred(str(error)) from error
            self.window.check(seconds=90)
            print(f'GET {path} attempt {attempt + 1}', flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    limit.retry_at = max(
                        limit.retry_at, time() + limit.inventory_gap)
                    if attempt:
                        raise RuntimeError(
                            f'{path} connection failed') from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status == 429:
                        if rate_limit._retry_delay(
                            headers.get('Retry-After')) is None:
                            delay = 1800 * 2 ** (limit.strikes - 1)
                            limit.retry_at = max(
                                limit.retry_at, time() + delay)
                        limit.physical_gap += min(limit.physical_gap, 60)
                        limit.inventory_gap += min(limit.inventory_gap, 60)
                    if status in (401, 403, 451):
                        raise Blocked(f'HTTP {status} at {path}')
                    if headers.get('cf-mitigated') == 'challenge':
                        raise Blocked(f'Publisher challenge at {path}')
                    if path == '/robots.txt' and status in (404, 410):
                        return status, headers, b''
                    body = response.read()
                print(f'Completed {path} at {time()}', flush=True)
                visible = re.sub(
                    rb'<(script|style)\b.*?</\1>|<!--.*?-->', b' ', body,
                    flags=re.I | re.S)
                if path == '/robots.txt':
                    visible = re.sub(rb'(?m)^\s*#.*$', b'', visible)
                visible = re.sub(rb'<[^>]+>|\s+', b' ', visible)
                if re.search(
                    rb'verify (?:that )?you are human|complete the captcha|'
                    rb'checking your browser|access denied|request blocked|'
                    rb'just a moment\.\.\.|unusual traffic|'
                    rb'permission denied|request denied|'
                    rb'enable javascript and cookies to continue',
                    visible, re.I
                ):
                    raise Blocked(f'Publisher challenge at {path}')
                if status in (301, 302, 303, 307, 308) and re.search(
                    r'/(?:login|sign-in|signin|captcha)(?:[/?#]|$)',
                    headers.get('Location', ''), re.I
                ):
                    raise Blocked(f'Authentication required at {path}')
                if status == 429 or 500 <= status < 600:
                    limit.retry_at = max(
                        limit.retry_at, time() + limit.inventory_gap)
                    if not attempt:
                        continue
                    if status == 429:
                        raise PublisherDeferred(f'HTTP 429 at {path}')
                    raise RuntimeError(f'HTTP {status} at {path}')
                return status, headers, body
            except (OSError, HTTPException) as error:
                limit.retry_at = max(
                    limit.retry_at, time() + limit.inventory_gap)
                raise RuntimeError(f'{path} response failed') from error
            finally:
                limit.complete(inventory)
                finished = time()
                if inventory:
                    limit.inventory_at = finished
                limit.retry_at = max(
                    limit.retry_at, finished + limit.physical_gap,
                    finished + limit.robots_delay,
                    finished + (limit.quota_interval or 0))


def overview_urls(xml):
    """Select English programme pages, excluding transcripts and job paths."""
    root = ElementTree.fromstring(xml)
    if not root.tag.endswith('urlset'):
        raise ValueError('Expected a complete careers URL set')
    urls = {}
    for location in root.findall('./{*}url/{*}loc'):
        url = (location.text or '').strip()
        match = re.fullmatch(
            re.escape(SITE) + r'en/((?:[a-z0-9-]+/)*[a-z0-9-]+)/?', url, re.I)
        if not match:
            continue
        path = match[1].lower()
        if ('transcript' in path
                or EXCLUDED_PATHS.intersection(path.split('/'))
                or re.search(r'/\d+(?:/|$)', path)):
            continue
        for track, pattern in TRACKS.items():
            if re.search(pattern, path):
                urls[url] = track
    return urls


def get_data(client, pages):
    """Read every programme overview in the official careers sitemap."""
    xml, _ = client.get(SITEMAP, inventory=True)
    client.window.check()
    failures = []
    urls = overview_urls(xml)
    missing = TRACKS.keys() - urls.values()
    for url, track in urls.items():
        client.window.check()
        try:
            pages[url] = track, client.get(url, inventory=True)
        except (Blocked, PublisherDeferred, rate_limit.CollectionStopped):
            raise
        except Exception as error:
            print(f'Failed to read {urlsplit(url).path}: '
                  f'{type(error).__name__}')
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__)
            failures.append(f'{urlsplit(url).path} ({reason})')
    client.window.check()
    if missing or failures:
        raise RuntimeError(
            f'Incomplete overviews: missing tracks {sorted(missing)}, '
            f'failed paths {failures}')
