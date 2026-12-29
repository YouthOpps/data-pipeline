"""Read the public KAUST research project inventory."""

from datetime import datetime, timezone
import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import os
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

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
                    body = response.read()
                    length = headers.get("Content-Length")
                    if length and len(body) != int(length):
                        raise ValueError(f"Truncated response at {path}")
                    if body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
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
            if status == 429 or 500 <= status < 600:
                print(f"HTTP {status} {path}, publisher delay")
                if not attempt:
                    continue
                if status == 429:
                    raise Cooldown(f"HTTP 429 at {path}, cooldown")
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
        if tag == "meta" and attrs.get("name", "").lower() in (
            "robots", "youthoppsbot"
        ):
            check_indexing(attrs.get("content", ""))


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
            href = dict(pairs).get("href", "")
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
        classes = attrs.get("class", "").split()
        if "isotope-grid-wrkshp" in classes:
            self.grids += 1
            self.depth = 1
            if "data-total" in attrs:
                self.total = int(attrs["data-total"])
        elif tag == "div" and self.depth:
            self.depth += 1
        if "isotope-project-item" in classes:
            self.cards += 1
            if not self.url or not self.depth or self.card:
                raise ValueError("Unlinked KAUST project card")
            self.card = True
        if tag in ("a", "link") and "next" in attrs.get("rel", "").split():
            raise ValueError("Unexpected KAUST pagination")
        if "pagination" in classes or "load-more" in classes:
            raise ValueError("Unexpected KAUST pagination")
        if tag == "a":
            url = urljoin(ENTRY, attrs.get("href", ""))
            if self.depth and url.startswith(PROJECT_PREFIX):
                tail = url[len(PROJECT_PREFIX):]
                if not re.fullmatch(r"[^/?#\\\s]+", tail):
                    raise ValueError("Invalid KAUST project URL")
                if self.url or url in self.projects:
                    raise ValueError("Duplicate project link")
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
                raise ValueError("Missing KAUST project title")
            self.projects[self.url] = title
            self.url = None
            self.card = False


def inventory(document, headers):
    check_indexing(headers.get("X-Robots-Tag", ""))
    parser = Inventory()
    parser.feed(document)
    parser.close()
    if (parser.grids != 1 or parser.url or not parser.projects
            or not parser.body_complete or parser.cards != len(parser.projects)
            or parser.total not in (None, parser.cards)):
        raise ValueError("Incomplete KAUST project grid")
    print(f"Inventory: {len(parser.projects)} projects")
    return parser.projects


def details(client, projects):
    """Read each project once, continuing past isolated page failures."""
    failures = []
    for url in projects:
        try:
            page = client.get(url)
        except (Blocked, Cooldown):
            raise
        except (ValueError, RuntimeError, OSError, HTTPException) as error:
            print(f"{urlsplit(url).path}: {type(error).__name__}")
            failures.append(urlsplit(url).path)
            continue
        yield url, page
    if failures:
        raise RuntimeError(f"Unresolved project pages: {', '.join(failures)}")


def get_data(client):
    """Check policy before reading the complete project grid."""
    response = client.check_access()
    client.check_robots(response)
    projects = inventory(*client.get(ENTRY, inventory=True))
    pages = dict(details(client, projects))
    return projects, {
        url: availability(title, *pages[url]) for url, title in projects.items()
    }
