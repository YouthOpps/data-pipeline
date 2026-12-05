"""Read the visible requisition inventory from the official GM English search."""

from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from html.parser import HTMLParser
import hashlib
import json
import re
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree


NATIVE_ID = re.compile(r'jr-[0-9]+', re.IGNORECASE)
YOUTH_TEAM = 'Students & Recent Graduates'
SEARCH = 'https://search-careers.gm.com/en/jobs/'
FILTER = 'team=Students+%26+Recent+Graduates&pagesize=20'
FIRST_PAGE = SEARCH + '?search=&' + FILTER
FEATURED_URL = 'https://search-careers.gm.com/en/early-careers/'
FEATURED_ATTRIBUTION = 'General Motors official featured early-career vacancies'
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link',
        'meta', 'param', 'source', 'track', 'wbr'}


class InventoryError(ValueError):
    pass


@dataclass
class Card:
    identifier: str = ''
    href: str = ''
    team: list[str] = field(default_factory=list)
    title: list[str] = field(default_factory=list)
    team_markers: int = 0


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
                if self.current.identifier or not NATIVE_ID.fullmatch(identifier):
                    raise InventoryError('Invalid job card identity')
                self.current.identifier = identifier.upper()
            elif tag == 'li' and 'list-inline-item' in classes:
                role = 'metadata'
            elif tag == 'use' and (attrs.get('xlink:href') or attrs.get('href', '')).endswith('#briefcase'):
                self.current.team_markers += 1
                if self.current.team_markers != 1:
                    raise InventoryError('Conflicting team markers on a job card')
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


def parse_page(body):
    parser = InventoryParser()
    parser.feed(body.decode('utf-8'))
    parser.close()
    number = r'(0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)'
    summary = re.fullmatch(rf'Showing {number} to {number} of {number} matching jobs',
                           text(parser.summary))
    if not summary or not parser.grid or parser.current:
        raise InventoryError('Incomplete search inventory')
    first, last, total = (int(value.replace(',', '')) for value in summary.groups())
    if not 1 <= first <= last <= total or len(parser.cards) != last - first + 1:
        raise InventoryError('Result count does not match the visible cards')
    rows = {}
    for card in parser.cards:
        team, title = text(card.team), text(card.title)
        link = urlsplit(card.href)
        path = re.fullmatch(r'/en/jobs/(jr-[0-9]+)/[^/]+/', link.path, re.IGNORECASE)
        official_link = card.href.startswith('/en/jobs/') or card.href.startswith(
            'https://search-careers.gm.com/en/jobs/')
        if (not official_link or not path or
                link.query or link.fragment or path[1].upper() != card.identifier or
                card.identifier in rows or not team or not title):
            raise InventoryError('Inconsistent requisition, team, title or detail link')
        rows[card.identifier] = {'title': title, 'team': team,
                                 'url': 'https://search-careers.gm.com' + link.path}
    return first, last, total, rows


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
    parser.feed(body.decode('utf-8'))
    parser.close()
    if (not parser.grid or parser.current or not parser.cards
            or [text(parts) for parts in parser.headings] != [
                'Latest jobs for students and recent graduates']
            or len(set(parser.all_jobs_links)) != 1):
        raise InventoryError('Incomplete official featured early-career section')
    rows = {}
    for card in parser.cards:
        title, team = text(card.title), text(card.team)
        link = urlsplit(card.href)
        path = JOB_PATH.fullmatch(link.path)
        if (not path or link.query or link.fragment
                or link.scheme not in ('', 'https')
                or link.netloc not in ('', 'search-careers.gm.com')
                or card.identifier != path[1].upper()
                or card.identifier in rows or not title or not team):
            raise InventoryError('Invalid featured requisition identity')
        rows[card.identifier] = {
            'title': title,
            'team': team,
            'url': 'https://search-careers.gm.com' + link.path,
        }
    return rows


def reconcile(pages):
    """Require complete contiguous, stable and nonduplicated inventory first."""
    rows = {}
    expected_total = None
    for body in pages:
        first, _, total, page = parse_page(body)
        if expected_total is None:
            expected_total = total
        if total != expected_total or first != len(rows) + 1 or rows.keys() & page.keys():
            raise InventoryError('Inventory changed or a page is missing')
        rows.update(page)
    if not rows or len(rows) != expected_total:
        raise InventoryError('Inventory is incomplete')
    return {key: row for key, row in rows.items() if row['team'] == YOUTH_TEAM}


class PaginationParser(HTMLParser):
    """Read only the pagination navigation's declared immediate successor."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.nav = []
        self.next_links = []
        self.restricted = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'nav':
            self.nav.append(attrs.get('aria-label') == 'Pagination')
        if tag == 'meta' and (attrs.get('name') or '').casefold() in ('robots', 'youthoppsbot'):
            self.restricted |= restricts_follow(attrs.get('content') or '')
        if tag == 'a' and self.nav and self.nav[-1]:
            rel = (attrs.get('rel') or '').casefold().split()
            if 'page-link' in (attrs.get('class') or '').split() and 'next' in rel:
                self.next_links.append((attrs.get('href'), 'nofollow' in rel))

    def handle_endtag(self, tag):
        if tag == 'nav' and self.nav:
            self.nav.pop()


def restricts_follow(value):
    return bool({'nofollow', 'none'}.intersection(re.split(r'[,;:\s]+', value.casefold())))


def collect_inventory(fetch_page, max_pages):
    """Fetch only a complete publisher-linked inventory within the supplied budget.

    The caller handles REP, source-family pacing and the response lifecycle. It
    returns (body bytes, response header pairs) after the response has closed.
    """
    url = FIRST_PAGE
    rows = {}
    total = None
    for number in range(1, max_pages + 1):
        body, headers = fetch_page(url)
        first, last, current_total, page = parse_page(body)
        if total is None:
            total = current_total
        if (total > 20 * max_pages or current_total != total or
                first != len(rows) + 1 or last != min(number * 20, total) or rows.keys() & page.keys()):
            raise InventoryError('Catalogue changed, contains duplicates or exceeds complete collection budget')
        rows.update(page)
        nav = PaginationParser()
        nav.feed(body.decode('utf-8'))
        nav.close()
        if last == total:
            if nav.next_links or len(rows) != total:
                raise InventoryError('Final inventory range is inconsistent with navigation')
            return {key: row for key, row in rows.items() if row['team'] == YOUTH_TEAM}
        successor = f'{SEARCH}?page={number + 1}&{FILTER}'
        if (nav.restricted or any(name.casefold() == 'x-robots-tag' and restricts_follow(value)
                                  for name, value in headers) or
                nav.next_links != [(successor + '#results', False)]):
            raise InventoryError('No permitted official link to the next inventory page')
        url = successor
    raise InventoryError('Inventory exceeds complete collection budget')


class DetailError(ValueError):
    pass


JOB_PATH = re.compile(r'/en/jobs/(jr-[0-9]+)/[^\W_]+(?:-[^\W_]+)*/', re.IGNORECASE)
ENROLLMENT = re.compile(r'\b(currently (?:pursuing|enrolled)|must be (?:pursuing|enrolled))\b', re.I)
WORK_RIGHTS = re.compile(r'\b(?:visa sponsorship|immigration sponsorship|work authori[sz]ation|'
                         r'authori[sz]ed to work|sponsor(?:ship)? (?:for a )?(?:work|employment) visa)\b', re.I)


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
        elif self.active('hero') and tag == 'p' and 'hero-sub-heading' in classes:
            role, parts = 'team', []
            self.teams.append(parts)
        elif self.active('hero') and tag == 'ul' and 'job-meta' in classes:
            role = 'meta'
        elif self.active('meta') and tag == 'li':
            role, parts = 'meta_item', []
            self.meta.append(parts)
        elif self.active('meta_item') and tag == 'time':
            self.posting_dates.append(attrs.get('datetime'))
        elif self.active('detail') and tag == 'article' and 'cms-content' in classes:
            role = 'article'
        elif self.active('article') and tag in ('p', 'li'):
            role, parts = 'statement', []
            self.statements.append(parts)
        elif self.active('detail') and tag == 'a' and attrs.get('id') == 'js-apply-external':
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
        if types == 'JobPosting' or (isinstance(types, list) and 'JobPosting' in types):
            yield value
        if '@graph' in value:
            yield from job_schemas(value['@graph'])


def timestamp(value):
    if not isinstance(value, str):
        raise DetailError('Missing posting timestamp')
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        date.fromisoformat(value)
    else:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise DetailError('Ambiguous local timestamp')
    return value


def detail_identity(body, url, identifier):
    """Return verified facts only. Missing eligibility and deadlines stay unknown."""
    ref = urlsplit(url)
    path = JOB_PATH.fullmatch(ref.path)
    if (not NATIVE_ID.fullmatch(identifier) or identifier != identifier.upper() or not path or path[1].upper() != identifier
            or ref.scheme != 'https' or ref.netloc != 'search-careers.gm.com'
            or ref.query or ref.fragment):
        raise DetailError('Unexpected source reference')
    page = DetailParser()
    page.feed(body.decode('utf-8'))
    page.close()
    schemas = [job for chunk in page.scripts for job in job_schemas(json.loads(''.join(chunk)))]
    if (page.canonical != [url] or page.detail_ids != [identifier] or len(schemas) != 1
            or len(page.titles) != 1 or len(page.teams) != 1):
        raise DetailError('Missing unique visible title or team')
    title = normalized(page.titles[0])
    team = normalized(page.teams[0])
    if not title or not team:
        raise DetailError('Visible identity or source team does not match inventory')
    job = schemas[0]
    if (job.get('identifier') != identifier or job.get('title') != title or job.get('url') != url
            or job.get('mainEntityOfPage') != url or job.get('hiringOrganization', {}).get('name') != 'General Motors'):
        raise DetailError('Structured posting identity mismatch')
    meta = [normalized(item) for item in page.meta]
    if meta.count('Job Requisition ' + identifier) != 1:
        raise DetailError('Visible requisition mismatch')
    posted = timestamp(job.get('datePosted'))
    if page.posting_dates != [posted[:10]]:
        raise DetailError('Visible posted date disagrees with structured posting')
    return page, job, title, team, posted


def parse_detail(body, url, identifier, title):
    page, job, actual_title, team, posted = detail_identity(body, url, identifier)
    if actual_title != title or team != YOUTH_TEAM:
        raise DetailError('Visible identity or source team does not match inventory')
    return youth_detail(page, job, title, url, identifier, posted)


def youth_detail(page, job, title, url, identifier, posted):
    if len(page.apply) != 1 or normalized(page.apply[0][1]) != 'Apply Now':
        raise DetailError('Current application link is unverified')
    apply_url = page.apply[0][0] or ''
    validate_application_link(apply_url, identifier)
    facts = [normalized(item) for item in page.statements]
    deadline = timestamp(job['validThrough']) if job.get('validThrough') else None
    return {'identifier': identifier, 'title': title, 'url': url, 'apply_url': apply_url,
            'posted': posted, 'deadline': deadline,
            'enrollment_evidence': [line for line in facts if ENROLLMENT.search(line)],
            'work_authorization_evidence': [line for line in facts if WORK_RIGHTS.search(line)]}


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
            if (not isinstance(address, dict)
                    or address.get('@type') != 'PostalAddress'
                    or not isinstance(address.get('addressCountry'), str)
                    or not address['addressCountry'].strip()):
                raise DetailError('Unreviewed postal-country representation')
            if address['addressCountry'] not in (
                    'United States of America', 'United States', 'US', 'USA'):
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
    timestamp(value)
    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', value):
        return None
    return datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(
        timezone.utc).isoformat().replace('+00:00', 'Z')


def observe_featured_detail(body, card, identifier, checked):
    """Classify one actual featured detail and return only minimal US facts."""
    checked = aware_timestamp(checked)
    if checked is None:
        raise DetailError('An unambiguous observation clock is required')
    page, job, title, team, posted = detail_identity(
        body, card['url'], identifier)
    if title != card['title'] or team != card['team']:
        raise DetailError('Featured card changed before detail verification')
    if team != YOUTH_TEAM:
        return {'included': False, 'reason': 'outside_publisher_youth_team'}
    locations = us_locations(job)
    if not locations:
        return {'included': False, 'reason': 'no_explicit_us_location'}
    detail = youth_detail(page, job, title, card['url'], identifier, posted)
    deadline = aware_timestamp(detail['deadline']) if detail['deadline'] else None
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
        summary += (' The publisher gives a closing date of '
                    + detail['deadline'] + ' without a verified timezone.')
    record = {
        'id': 'general-motors-' + identifier.lower(),
        'source': 'general-motors',
        'source_url': FEATURED_URL,
        'title': title,
        'url': card['url'],
        'category': category,
        'summary': summary,
        'status': 'expired' if deadline and datetime.fromisoformat(
            deadline.replace('Z', '+00:00')) < datetime.fromisoformat(
                checked.replace('Z', '+00:00')) else 'open',
        'deadline': deadline,
        'published_at': aware_timestamp(posted),
        'host_countries': ['US'],
        'eligible_countries': [],
        'location': '; '.join(locations),
        'employer': 'General Motors',
        'publisher_country': 'US',
        'attribution': FEATURED_ATTRIBUTION,
        'source_documents': [FEATURED_URL, card['url']],
        'created_at': checked,
        'updated_at': checked,
        'first_seen_at': checked,
        'last_seen_at': checked,
        'last_checked_at': checked,
    }
    return {'included': True, 'record': record}


def collect_featured(request, checked):
    """Reconcile the complete published featured section around every detail.

    The caller must supply the adapter's separately qualified source-owned
    transport. This parser entry point does not establish access authority.
    """
    cards = parse_featured_hub(request(FEATURED_URL, inventory=True))
    records = []
    for identifier, card in sorted(cards.items()):
        body = request(detail_wire_url(card['url']), inventory=False)
        observation = observe_featured_detail(body, card, identifier, checked)
        if observation['included']:
            records.append(observation['record'])
    closing = parse_featured_hub(request(FEATURED_URL, inventory=True))
    if cards != closing:
        raise InventoryError('Featured inventory changed during reconciliation')
    if not records:
        raise InventoryError('No verified US featured youth records collected')
    identities = [record['id'].casefold() for record in records]
    if len(identities) != len(set(identities)):
        raise InventoryError('Duplicate final featured record identity')
    return records


def validate_application_link(apply_url, identifier):
    apply_ref = urlsplit(apply_url)
    if (apply_ref.scheme != 'https' or apply_ref.netloc != 'generalmotors.wd5.myworkdayjobs.com'
            or not re.fullmatch(r'/Careers_GM/job/[^/?#]+/[^/?#]+_' + identifier + '/apply', apply_ref.path)
            or apply_ref.query or apply_ref.fragment):
        raise DetailError('Application link does not identify this official requisition')


def parse_sitemap(body):
    """Return each global requisition's literal English URL and native lastmod.

    Translated paths are indexed by native ID only to detect an English
    coverage gap. A sitemap timestamp does not assert youth eligibility.
    """
    if re.search(br'<!\s*(?:DOCTYPE|ENTITY)\b', body, re.IGNORECASE):
        raise InventoryError('Unsupported sitemap declaration')
    tree = ElementTree.fromstring(body)
    ns = '{http://www.sitemaps.org/schemas/sitemap/0.9}'
    if tree.tag != ns + 'urlset':
        raise InventoryError('Unexpected sitemap structure')
    translated = set()
    english = {}
    for row in tree:
        locations = row.findall(ns + 'loc')
        if row.tag != ns + 'url' or len(locations) != 1 or not locations[0].text:
            raise InventoryError('Missing or conflicting sitemap URL')
        url = locations[0].text
        ref = urlsplit(url)
        if (ref.scheme != 'https' or ref.netloc != 'search-careers.gm.com' or ref.query or ref.fragment):
            raise InventoryError('Unexpected sitemap origin or URL form')
        match = re.fullmatch(r'/([^/]+)/[^/]+/(jr-[0-9]+)/[^/]+/', ref.path, re.IGNORECASE)
        if not match:
            if re.search(r'/jr-[0-9]+(?:/|$)', ref.path, re.IGNORECASE):
                raise InventoryError('Unrecognized requisition sitemap structure')
            continue
        identifier = match[2].upper()
        if match[1] != 'en':
            translated.add(identifier)
            continue
        if not ref.path.startswith('/en/jobs/') or identifier in english:
            raise InventoryError('English requisition path or unique identity changed')
        modified = row.findall(ns + 'lastmod')
        if len(modified) != 1 or not modified[0].text:
            raise InventoryError('Missing or conflicting requisition lastmod')
        english[identifier] = {'url': url, 'lastmod': timestamp(modified[0].text)}
    if not english or translated - english.keys():
        raise InventoryError('Global sitemap has requisitions without an English canonical URL')
    return english


def detail_wire_url(url):
    path = urlsplit(url).path
    if not JOB_PATH.fullmatch(path) or url != 'https://search-careers.gm.com' + path:
        raise InventoryError('Unreviewed canonical detail path')
    return 'https://search-careers.gm.com' + quote(path, safe='/-')


def observe_sitemap_detail(body, url, identifier):
    page, job, title, team, posted = detail_identity(body, url, identifier)
    result = {'team': team, 'detail_sha256': hashlib.sha256(body).hexdigest(), 'facts': None}
    if team == YOUTH_TEAM:
        detail = youth_detail(page, job, title, url, identifier, posted)
        # Keep private research text out of the catalogue frontier.
        result['facts'] = {key: detail[key] for key in ('identifier', 'title', 'url', 'apply_url',
                                                         'posted', 'deadline')}
        result['facts']['enrollment_condition_present'] = bool(detail['enrollment_evidence'])
        result['facts']['work_authorization_condition_present'] = bool(detail['work_authorization_evidence'])
    return result


def encode_frontier(frontier):
    return json.dumps(frontier, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                     allow_nan=False).encode()


def frontier_digest(frontier):
    return hashlib.sha256(encode_frontier(frontier)).hexdigest()


def begin_generation(generation):
    """Start an explicitly authorized NEW content scan, never a missing-owner fallback."""
    if not isinstance(generation, str) or not re.fullmatch(r'[0-9a-f]{32}', generation):
        raise InventoryError('Expected an immutable content generation identity')
    return {'schema': 1, 'generation': generation, 'inventory_sha256': None,
            'previous_sha256': None, 'observed': {}}


def load_frontier(raw, expected_sha256, generation):
    """Read immutable private content state only after its owned artifact is authenticated."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise InventoryError('Content checkpoint does not match its authenticated owner')
    frontier = json.loads(raw)
    if (not isinstance(frontier, dict) or set(frontier) != {
            'schema', 'generation', 'inventory_sha256', 'previous_sha256', 'observed'} or
            encode_frontier(frontier) != raw or type(frontier['schema']) is not int or
            frontier['schema'] != 1 or frontier['generation'] != generation or
            not re.fullmatch(r'[0-9a-f]{32}', generation) or
            any(not isinstance(frontier[key], str) or not re.fullmatch(r'[0-9a-f]{64}', frontier[key])
                for key in ('inventory_sha256', 'previous_sha256')) or
            not isinstance(frontier.get('observed'), dict)):
        raise InventoryError('Content checkpoint schema or generation mismatch')
    for identifier, record in frontier['observed'].items():
        if (not NATIVE_ID.fullmatch(identifier) or identifier != identifier.upper()
                or not isinstance(record, dict) or set(record) != {'entry', 'result'}
                or not isinstance(record['result'], dict)):
            raise InventoryError('Invalid observed requisition checkpoint')
        entry = record['entry']
        if (not isinstance(entry, dict) or set(entry) != {'url', 'lastmod'}
                or not isinstance(entry['url'], str) or not entry['url'].startswith(SEARCH + identifier.lower() + '/')):
            raise InventoryError('Invalid checkpoint sitemap entry')
        timestamp(entry['lastmod'])
        result = record['result']
        if set(result) != {'team', 'detail_sha256', 'facts'}:
            raise InventoryError('Unexpected checkpoint detail fields')
        if (not isinstance(result.get('team'), str) or not result['team'] or
                not re.fullmatch('[0-9a-f]{64}', result.get('detail_sha256', '')) or
                (result['team'] == YOUTH_TEAM) != isinstance(result.get('facts'), dict)):
            raise InventoryError('Incomplete requisition verification receipt')
        facts = result['facts']
        if result['team'] != YOUTH_TEAM and facts is not None:
            raise InventoryError('Excluded team has unexpected facts')
        if facts is not None and (set(facts) != {
                'identifier', 'title', 'url', 'apply_url', 'posted', 'deadline',
                'enrollment_condition_present', 'work_authorization_condition_present'} or
                facts.get('identifier') != identifier or facts.get('url') != entry['url'] or
                not isinstance(facts.get('title'), str) or not facts['title'] or
                not isinstance(facts.get('apply_url'), str) or
                type(facts.get('enrollment_condition_present')) is not bool or
                type(facts.get('work_authorization_condition_present')) is not bool):
            raise InventoryError('Detail identity differs from its checkpoint')
        if facts is not None:
            validate_application_link(facts['apply_url'], identifier)
            timestamp(facts['posted'])
            if facts['deadline'] is not None:
                timestamp(facts['deadline'])
    return frontier


def advance_batch(inventory, frontier, limit, fetch_detail):
    """Produce a replacement checkpoint after the entire assigned batch succeeds.

    Only the caller holding the source lock may atomically replace the checkpoint.
    Publisher request history and cooldown are independently durable even when this
    function raises and returns no replacement checkpoint.
    """
    if type(limit) is not int or limit < 1 or not inventory:
        raise InventoryError('Invalid batch budget or empty inventory')
    observed = {key: old for key, old in frontier['observed'].items()
                if key in inventory and inventory[key] == old['entry']}
    pending = sorted(inventory.keys() - observed.keys())
    for key in pending[:limit]:
        entry = inventory[key]
        result = observe_sitemap_detail(fetch_detail(detail_wire_url(entry['url'])), entry['url'], key)
        observed[key] = {'entry': dict(entry), 'result': result}
    return {'schema': 1, 'generation': frontier['generation'], 'inventory_sha256': frontier_digest(inventory),
            'previous_sha256': frontier_digest(frontier), 'observed': observed}


def complete_batch(inventory, frontier):
    """Accept records only after an independently fetched closing sitemap agrees."""
    if (not inventory or frontier['inventory_sha256'] != frontier_digest(inventory)
            or inventory.keys() != frontier['observed'].keys()
            or any(row['entry'] != inventory[key] for key, row in frontier['observed'].items())):
        raise InventoryError('Full content reconciliation is still pending')
    return [row['result']['facts'] for key, row in sorted(frontier['observed'].items())
            if row['result']['team'] == YOUTH_TEAM]
