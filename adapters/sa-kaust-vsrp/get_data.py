"""Read the public KAUST research project inventory."""

from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException, IncompleteRead
import os
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urldefrag, urljoin, urlsplit
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.robots import Blocked

WEBSITE = "https://admissions.kaust.edu.sa/"
ENTRY = WEBSITE + "internship/search"
PROJECT_PREFIX = ENTRY + "/project/"


class Cooldown(RuntimeError):
    """The request budget cannot support another attempt in this run."""


class InvalidProject(ValueError):
    """A project validation error with a safe diagnostic."""


class Admissions(Client):
    """Keep the publisher's minimum spacing even with explicit quota headers."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        # Bound only waits that cannot finish within the Actions job.
        self.limiter.collect_until = float("inf")
        self.job_end = float(os.environ.get("KAUST_JOB_END", "inf"))

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            if limit.retry_at + 90 > self.job_end:
                until = datetime.fromtimestamp(limit.retry_at, timezone.utc)
                raise Cooldown(f"Publisher delay until {until.isoformat()}")
            limit.wait(inventory)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    limit.physical_gap = max(
                        limit.physical_gap, min(limit.physical_gap * 2, 60)
                    )
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path} failed with {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    limit.observe(status, headers)
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if status == 429 or 500 <= status < 600:
                        limit.physical_gap = max(
                            limit.physical_gap, min(limit.physical_gap * 2, 60)
                        )
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                        target = urlsplit(urljoin(url, headers["Location"]))
                        if re.search(
                            r"/(?:log-?in|sign-?in|sso)(?:[./]|$)", target.path, re.I
                        ):
                            raise Blocked(f"Login required after HTTP {status} at {path}")
                    body = b""
                    failure = None
                    try:
                        body = response.read()
                        length = headers.get("Content-Length")
                        truncated = length and len(body) != int(length)
                        encoding = headers.get("Content-Encoding", "").lower()
                        if body.startswith(b"\x1f\x8b") or encoding == "gzip":
                            body = gzip.decompress(body)
                        if truncated:
                            raise ValueError(f"Truncated response at {path}")
                    except IncompleteRead as error:
                        body = error.partial
                        failure = error
                    except (OSError, HTTPException, EOFError, zlib.error,
                            ValueError) as error:
                        failure = error
            finally:
                limit.complete(inventory)
                now = time.time()
                gap = max(limit.physical_gap, limit.robots_delay,
                          limit.quota_interval or 0)
                limit.retry_at = max(limit.retry_at, now + gap)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap
            if re.search(
                rb"cf-chl-|(?:verify|confirm) (?:that )?you are human|"
                rb"<(?:title|h1)[^>]*>\s*(?:access denied|request blocked|"
                rb"checking your browser|just a moment|captcha|"
                rb"please log in|sign in to continue)", body, re.I
            ):
                raise Blocked(f"Publisher challenge at {path}")
            if status == 429 and (attempt or failure is not None):
                raise Cooldown(f"HTTP 429 at {path}, cooldown") from failure
            if failure is not None:
                raise RuntimeError(
                    f"{path} failed with {type(failure).__name__}"
                ) from failure
            if status == 429 or 500 <= status < 600:
                print(f"HTTP {status} {path}, publisher delay")
                if not attempt:
                    continue
            return status, headers, body


def check_indexing(value):
    """Honor global and YouthOppsBot-specific indexing restrictions."""
    applies = True
    for part in value.lower().split(","):
        directive = part.strip()
        if ":" in directive:
            agent, _, directive = directive.partition(":")
            if agent in ("max-snippet", "max-image-preview",
                         "max-video-preview", "unavailable_after"):
                continue
            applies = agent.strip() in ("*", "youthoppsbot")
        if applies and directive.strip() in ("noindex", "none"):
            raise Blocked("KAUST declines indexing")


class Page(HTMLParser):
    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == "meta" and (attrs.get("name") or "").lower() in (
            "robots", "youthoppsbot"
        ):
            check_indexing(attrs.get("content") or "")


class Project(Page):
    """Read the project heading, application link and availability notices."""

    def __init__(self):
        super().__init__()
        self.main = self.heading = self.apply = False
        self.details = False
        self.title = []
        self.text = []

    def handle_starttag(self, tag, pairs):
        super().handle_starttag(tag, pairs)
        if tag == "main":
            self.main = True
        if self.main and dict(pairs).get("id") == "projectDetailsSection":
            self.details = True
        if self.main and tag == "h1":
            self.heading = True
        if self.main and tag == "a":
            href = dict(pairs).get("href") or ""
            if href.startswith("https://apply.kaust.edu.sa/"):
                self.apply = True

    def handle_data(self, data):
        if self.heading:
            self.title.append(data)
        if self.main:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "main":
            self.main = False
        if tag == "h1":
            self.heading = False


def availability(title, document, headers):
    check_indexing(headers.get("X-Robots-Tag", ""))
    page = Project()
    page.feed(document)
    page.close()
    if not page.details or page.main:
        raise InvalidProject("Incomplete KAUST project")
    heading = " ".join("".join(page.title).split())
    if heading.casefold() != title.casefold():
        raise InvalidProject("KAUST project heading mismatch")
    text = " ".join(" ".join(page.text).split())
    closed = re.search(
        r"\b(?:applications? (?:are |is )?closed|"
        r"(?:this )?project is (?:closed|no longer available)|"
        r"no longer accepting applications)\b", text, re.I
    )
    if not closed and not page.apply:
        print(f"No project application link: {title}")
    # A closed project may still list unrelated publication deadlines.
    label = (
        r"application deadline" if closed else r"(?:application |submission )?deadline"
    )
    match = re.search(
        rf"\b{label}\s*:?\s*"
        r"(\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2})?"
        r"(?:Z|[+-]\d{2}:\d{2}))?)(?![\dT])", text, re.I
    )
    if match:
        deadline = match.group(1)
        try:
            datetime.fromisoformat(deadline)
        except ValueError as error:
            raise InvalidProject("Invalid KAUST deadline") from error
        return ("closed" if closed else "open"), deadline
    if closed:
        return "closed", None
    if re.search(r"\bapplication deadline\b", text, re.I):
        raise InvalidProject("Unrecognized KAUST application deadline")
    return "unknown", None


class Inventory(Page):
    """Pair every grid card with its project permalink and heading."""

    def __init__(self, base=ENTRY):
        super().__init__()
        self.projects = {}
        self.base = base
        self.next_page = None
        self.pagination = False
        self.pager_tag = None
        self.pager_depth = 0
        self.page_links = set()
        self.incomplete = False
        self.cards = self.grids = 0
        self.depth = 0
        self.grid_complete = self.main_complete = self.body_complete = False
        self.total = None
        self.url = None
        self.card = False
        self.heading = False
        self.title = []

    def handle_starttag(self, tag, pairs):
        super().handle_starttag(tag, pairs)
        attrs = dict(pairs)
        classes = (attrs.get("class") or "").split()
        if "isotope-grid-wrkshp" in classes:
            self.grids += 1
            self.depth = 1
            if "data-total" in attrs:
                try:
                    self.total = int(attrs["data-total"])
                except (TypeError, ValueError):
                    self.incomplete = True
        elif tag == "div" and self.depth:
            self.depth += 1
        if "isotope-project-item" in classes:
            self.cards += 1
            if not self.url or not self.depth or self.card:
                self.incomplete = True
            self.card = bool(self.url and self.depth)
        rel = (attrs.get("rel") or "").lower().split()
        if tag in ("a", "link") and "next" in rel:
            try:
                target = urldefrag(urljoin(self.base, attrs.get("href") or "")).url
                if not attrs.get("href") or self.next_page not in (None, target):
                    self.incomplete = True
                self.next_page = target
            except ValueError:
                self.incomplete = True
        if "load-more" in classes:
            self.incomplete = True
        if "pagination" in classes:
            self.pagination = True
            if not self.pager_depth:
                self.pager_tag = tag
        if tag == self.pager_tag:
            self.pager_depth += 1
        if self.pager_depth and tag == "a" and attrs.get("href"):
            try:
                link = urldefrag(urljoin(self.base, attrs["href"])).url
                self.page_links.add(link)
            except ValueError:
                self.incomplete = True
        if tag == "a" and self.depth:
            if self.url:
                self.incomplete = True
                self.url = None
                self.card = self.heading = False
            try:
                url = urldefrag(urljoin(self.base, attrs.get("href") or "")).url
            except ValueError:
                self.incomplete = True
                return
            if url.startswith(PROJECT_PREFIX):
                tail = url[len(PROJECT_PREFIX):]
                if not re.fullmatch(r"[^/?#\\\s\x00-\x1f\x7f]+", tail):
                    self.incomplete = True
                    return
                self.url = url
                self.title = []
        if tag == "h4" and self.url:
            self.heading = True

    def handle_data(self, data):
        if self.heading:
            self.title.append(data)

    def handle_endtag(self, tag):
        if tag == self.pager_tag:
            self.pager_depth -= 1
            if not self.pager_depth:
                self.pager_tag = None
        if tag == "div" and self.depth:
            self.depth -= 1
            if not self.depth:
                self.grid_complete = True
        if tag == "main" and self.grid_complete:
            self.main_complete = True
        if tag == "body" and self.main_complete:
            self.body_complete = True
        if tag == "h4":
            self.heading = False
        if tag == "a" and self.url:
            title = " ".join("".join(self.title).split())
            if not title or not self.card:
                self.incomplete = True
            elif self.projects.setdefault(self.url, title) != title:
                self.incomplete = True
            self.url = None
            self.card = self.heading = False


def inventory(document, headers, base=ENTRY):
    check_indexing(headers.get("X-Robots-Tag", ""))
    parser = Inventory(base)
    parser.feed(document)
    parser.close()
    if (parser.grids != 1 or parser.url or parser.pager_depth
            or not parser.projects or not parser.body_complete):
        parser.incomplete = True
    print(f"Page: {parser.cards} cards, {len(parser.projects)} projects")
    return parser


def details(client, grid):
    """Revisit gaps only after the remaining independent projects."""
    failures = ["incomplete KAUST project grid"] if grid.incomplete else []
    results = {}
    pending = list(grid.projects)
    for attempt in (1, 2):
        gaps = []
        for url in pending:
            path = urlsplit(url).path
            stage = "request"
            try:
                response = client.get(url)
                stage = "parse"
                results[url] = availability(grid.projects[url], *response)
            except (Blocked, Cooldown):
                raise
            except (ValueError, RuntimeError, OSError, HTTPException,
                    LookupError) as error:
                # Only expose messages produced by our own validation.
                reason = type(error).__name__
                if isinstance(error, InvalidProject) or str(error) in (
                    "Unexpected publisher redirect origin",
                    "Publisher redirect limit exceeded",
                ):
                    reason = str(error)
                print(f"{path}: {stage} attempt {attempt}: {reason}")
                gaps.append(url)
        pending = gaps
    failures.extend(urlsplit(url).path for url in pending)
    if failures:
        raise RuntimeError(f"Unresolved coverage: {', '.join(failures)}")
    print(f"Verified {len(results)} project details")
    return results


def get_data(client):
    """Check policy before reading the complete project inventory."""
    response = client.check_access()
    client.check_robots(response)
    grid = Inventory()
    seen = set()
    totals = set()
    url = ENTRY
    while url:
        if url in seen:
            print("Repeated inventory page")
            grid.incomplete = True
            break
        seen.add(url)
        try:
            page = inventory(*client.get(url, inventory=True), base=url)
        except (Blocked, Cooldown):
            raise
        except (ValueError, RuntimeError, OSError, HTTPException,
                LookupError) as error:
            print(f"Inventory {urlsplit(url).path}: {type(error).__name__}")
            grid.incomplete = True
            break
        grid.incomplete |= page.incomplete
        grid.cards += page.cards
        grid.page_links.update(page.page_links)
        if page.total is not None:
            totals.add(page.total)
        for project, title in page.projects.items():
            if grid.projects.setdefault(project, title) != title:
                grid.incomplete = True
        url = page.next_page
        if not url and (grid.page_links - seen or (page.pagination and not totals)):
            print("Unresolved pagination without a next link")
            grid.incomplete = True
    if totals and totals != {grid.cards}:
        print(f"Inventory totals {sorted(totals)} disagree with {grid.cards} cards")
        grid.incomplete = True
    print(f"Inventory: {len(seen)} pages, {grid.cards} cards, "
          f"{len(grid.projects)} unique projects")
    return grid.projects, details(client, grid)
