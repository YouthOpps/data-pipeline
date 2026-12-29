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
from urllib.parse import urljoin, urlsplit
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common.robots import Blocked

WEBSITE = "https://admissions.kaust.edu.sa/"
ENTRY = WEBSITE + "internship/search"
PROJECT_PREFIX = ENTRY + "/project/"


class Cooldown(RuntimeError):
    """The request budget cannot support another attempt in this run."""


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
    if (not page.details or page.main
            or " ".join("".join(page.title).split()) != title):
        raise ValueError("Incomplete or mismatched KAUST project")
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
        datetime.fromisoformat(deadline)
        return ("closed" if closed else "open"), deadline
    if closed:
        return "closed", None
    if re.search(r"\bapplication deadline\b", text, re.I):
        raise ValueError("Unrecognized KAUST application deadline")
    return "unknown", None


class Inventory(Page):
    """Pair every grid card with its project permalink and heading."""

    def __init__(self):
        super().__init__()
        self.projects = {}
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
        rel = (attrs.get("rel") or "").split()
        if tag in ("a", "link") and "next" in rel:
            self.incomplete = True
        if "pagination" in classes or "load-more" in classes:
            self.incomplete = True
        if tag == "a" and self.depth:
            if self.url:
                self.incomplete = True
                self.url = None
                self.card = self.heading = False
            try:
                url = urljoin(ENTRY, attrs.get("href") or "")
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
            if self.card and self.projects.setdefault(self.url, title) != title:
                self.incomplete = True
            self.url = None
            self.card = self.heading = False


def inventory(document, headers):
    check_indexing(headers.get("X-Robots-Tag", ""))
    parser = Inventory()
    parser.feed(document)
    parser.close()
    if (parser.grids != 1 or parser.url or not parser.projects
            or not parser.body_complete
            or parser.total not in (None, parser.cards)):
        parser.incomplete = True
    print(f"Inventory: {len(parser.projects)} projects")
    return parser


def details(client, grid):
    """Read each project once, continuing past isolated page failures."""
    failures = ["incomplete KAUST project grid"] if grid.incomplete else []
    results = {}
    for url, title in grid.projects.items():
        try:
            results[url] = availability(title, *client.get(url))
        except (Blocked, Cooldown):
            raise
        except (ValueError, RuntimeError, OSError, HTTPException,
                LookupError) as error:
            print(f"{urlsplit(url).path}: {type(error).__name__}")
            failures.append(urlsplit(url).path)
    if failures:
        raise RuntimeError(f"Unresolved coverage: {', '.join(failures)}")
    return results


def get_data(client):
    """Check policy before reading the complete project grid."""
    response = client.check_access()
    client.check_robots(response)
    grid = inventory(*client.get(ENTRY, inventory=True))
    return grid.projects, details(client, grid)
