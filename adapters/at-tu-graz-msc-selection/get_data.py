"""Collect the public TU Graz master's selection calendar."""

from datetime import date
import gzip
from http.client import HTTPException, IncompleteRead
from html.parser import HTMLParser
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request
import zlib

from common import http_access
from common.robots import Blocked

WEBSITE = "https://www.tugraz.at/en/"
ENTRY = (
    WEBSITE + "studying-and-teaching/studying-at-tu-graz/prospective-students/"
    "admission/masters-programme-with-admission-procedure"
)


ACADEMIC_YEAR = re.compile(
    r"Academic year\s+(20\d{2})\s*/\s*((?:20)?\d{2}):?", re.I
)
MONTHS = {
    month: number for number, month in enumerate(
        ("January", "February", "March", "April", "May", "June",
         "July", "August", "September", "October", "November", "December"), 1
    )
}
REGISTRATION = re.compile(
    r"Registration(?: (?:and|&) upload of documents)?\b", re.I
)
CLOSED = re.compile(
    r"(?: period)?\s*:?(?: (?:is|has|has been))?\s*"
    r"(?:closed|ended|over|cancelled)\.?", re.I
)
WINDOW = re.compile(
    r"\s*:\s*"
    r"(\d{1,2}) (" + "|".join(MONTHS) +
    r")(?: (20\d{2}))?\s*(?:\bto\b|[-–—])\s*(\d{1,2}) ("
    + "|".join(MONTHS) + r") (20\d{2})\.?", re.I
)
HIDDEN = frozenset({"script", "style", "nav", "footer", "template", "noscript"})
VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                  "link", "meta", "param", "source", "track", "wbr"})


class AdmissionCalendar(HTMLParser):
    """Capture visible calendar blocks and indexing directives."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.blocks = []
        self.title = []
        self.visible = []
        self.index_directives = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = set((attrs.get("class") or "").split())
        style = re.sub(r"\s+", "", (attrs.get("style") or "").casefold())
        hidden = (
            tag in HIDDEN or "hidden" in attrs
            or (attrs.get("aria-hidden") or "").casefold() == "true"
            or "display:none" in style or "visibility:hidden" in style
        )
        parent = (False, False, None, None)
        if self.stack:
            parent = self.stack[-1][1:]
        parent_hidden, content, block, fragments = parent
        hidden = hidden or parent_hidden
        name = (attrs.get("name") or "").casefold()
        if tag == "meta" and name in {"robots", "youthoppsbot"}:
            self.index_directives.append(attrs.get("content") or "")
        if not hidden:
            if tag == "h1":
                fragments = []
                self.title.append(fragments)
            content = content or attrs.get("id") == "int-content"
            if content:
                if tag == "div" and "int-content-box" in classes:
                    block, fragments = [], None
                    self.blocks.append(block)
                if tag == "h2" or "int-header-fakeh2" in classes:
                    fragments = []
                    if block is not None:
                        block.append(("heading", fragments))
                elif block is not None and (
                    "int-header-fakeh3" in classes or tag in {"li", "h3"}
                ):
                    fragments = []
                    kind = "item" if tag == "li" else "cohort"
                    block.append((kind, fragments))
                elif tag == "br" and fragments is not None:
                    fragments.append(" ")
        if tag not in VOID:
            self.stack.append((tag, hidden, content, block, fragments))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, text):
        if self.stack:
            _, hidden, _, _, fragments = self.stack[-1]
            if not hidden:
                self.visible.append(text)
                if fragments is not None:
                    fragments.append(text)


def canonical_text(fragments):
    return " ".join("".join(fragments).split())


def denies_indexing(directives, *, headers=False):
    """Check the common directive and any directive scoped to YouthOppsBot."""
    for value in directives:
        applies = True
        for part in value.casefold().split(","):
            directive = part.strip()
            if headers and ":" in directive:
                name, _, content = directive.partition(":")
                if name.strip() in {
                    "max-snippet", "max-video-preview", "max-image-preview",
                    "unavailable_after",
                }:
                    continue
                applies = name.strip() in {"*", "youthoppsbot"}
                directive = content.strip()
            if applies and directive in {"noindex", "none"}:
                return True
    return False


def check_refusal(path, status, body):
    """Check readable response bytes for publisher access controls."""
    if re.search(
        rb"(?is)<(?:title|h1)\b[^>]*>\s*(?:access denied|"
        rb"request blocked|verify (?:that )?you are human|"
        rb"checking your browser|just a moment|login required)|"
        rb"/cdn-cgi/challenge-platform/|id=['\"]challenge-form|"
        rb"\b(?:verify (?:that )?you are human|"
        rb"complete the captcha)\b",
        body,
    ):
        raise Blocked(f"Publisher challenge at {path}")
    if status >= 400 and re.search(
        rb"\b(?:access denied|request blocked|login required|"
        rb"human verification|captcha)\b", body, re.I
    ):
        raise Blocked(f"Publisher refusal at {path}")


class CalendarClient(http_access.Client):
    """Check response bodies before retrying and retain completion spacing."""

    def _request(self, url, inventory):
        limiter = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(1, 5):
            if inventory:
                limiter.retry_at = max(limiter.retry_at, limiter.inventory_at)
            limiter.wait(inventory)
            print(f"GET {path} (attempt {attempt})", flush=True)
            status = None
            failure = None
            cause = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    limiter.observe(status, headers)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    encoding = headers.get("Content-Encoding", "").strip().lower()
                    try:
                        body = response.read()
                    except IncompleteRead as error:
                        if encoding in ("", "identity") and (
                            not error.partial.startswith(b"\x1f\x8b")
                        ):
                            check_refusal(path, status, error.partial)
                        raise
                    if encoding == "gzip" or body.startswith(b"\x1f\x8b"):
                        body = gzip.decompress(body)
                    check_refusal(path, status, body)
                if status not in (408, 429) and not 500 <= status < 600:
                    return status, headers, body
                failure = f"HTTP {status} at {path}"
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                # A close error must never mask a refusal from the response.
                if isinstance(error.__context__, Blocked):
                    raise Blocked(str(error.__context__)) from error
                reason = getattr(error, "reason", error)
                if isinstance(reason, ssl.SSLCertVerificationError) or (
                    status is not None and 400 <= status < 500
                    and status not in (408, 429)
                ):
                    raise RuntimeError(
                        f"{path}: {type(reason).__name__}"
                    ) from error
                failure = f"{path}: {type(reason).__name__}"
                cause = error
            finally:
                # Learn even on the last attempt for the next run.
                if failure:
                    gap = max(60, min(300, 2 * limiter.physical_gap))
                    limiter.physical_gap = max(limiter.physical_gap, gap)
                    print(f"Physical gap: {limiter.physical_gap}s")
                limiter.complete(inventory)
                now = time.time()
                gap = max(limiter.physical_gap, limiter.robots_delay)
                if limiter.quota_until > now:
                    gap = max(gap, limiter.quota_interval)
                limiter.retry_at = max(limiter.retry_at, now + gap)
                if inventory:
                    limiter.inventory_at = now + limiter.inventory_gap
            if attempt == 4:
                if cause is None:
                    return status, headers, body
                raise RuntimeError(failure) from cause
            print(f"{failure}, retrying after pacing")


def get_data(client):
    """Read the entire unpaginated calendar after checking current access."""
    limiter = client.limiter
    limiter.physical_gap = max(12.2, getattr(limiter, "physical_gap", 0))
    limiter.inventory_gap = max(30, getattr(limiter, "inventory_gap", 0))
    limiter.inventory_at = getattr(limiter, "inventory_at", 0)
    print("1. HTTP access")
    response = client.check_access()
    print("2. Robots rules")
    client.check_robots(response)
    if limiter.robots_delay:
        limiter.retry_at = max(
            limiter.retry_at, time.time() + limiter.robots_delay
        )
    client.rules.check(ENTRY)
    print("3. Calendar")
    document, headers = client.get(ENTRY, inventory=True)
    return extract_facts(document, headers)


def registration_dates(window):
    start, month, year, end, last_month, last_year = window.groups()
    opening = date(int(year or last_year), MONTHS[month.title()], int(start))
    deadline = date(int(last_year), MONTHS[last_month.title()], int(end))
    if opening > deadline:
        raise ValueError("Inconsistent registration dates")
    return opening, deadline


def extract_facts(document, headers):
    """Associate each registration row with its own academic year."""
    if headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
        raise ValueError("Expected the admissions calendar in HTML")
    page = AdmissionCalendar()
    page.feed(document)
    page.close()
    if denies_indexing(page.index_directives) or denies_indexing(
        headers.get_all("X-Robots-Tag", []), headers=True
    ):
        raise Blocked("TU Graz declined indexing of the calendar")
    visible = " ".join(page.visible)
    if re.search(
        r"\b(?:scraping|automated access|republication)\s+"
        r"(?:is |are )?(?:prohibited|forbidden|not permitted)\b", visible, re.I
    ):
        raise Blocked("TU Graz prohibits collection")
    title = " ".join(canonical_text(t) for t in page.title)
    if not re.search(r"master", title, re.I) or not re.search(
        r"admission|selection", title, re.I
    ):
        raise ValueError("Missing master's admissions heading")
    if not re.search(r"</html\s*>", document, re.I):
        raise ValueError("Incomplete calendar document")

    years = {}
    for block in page.blocks:
        year = None
        for kind, fragments in block:
            label = canonical_text(fragments)
            if kind != "item":
                year = None
                if kind == "cohort" and label.lower().startswith(
                    "academic year"
                ):
                    match = ACADEMIC_YEAR.fullmatch(label)
                    if not match:
                        raise ValueError("Unreadable academic year")
                    year = int(match[1])
                    next_year = str(year + 1)
                    if match[2] not in (next_year, next_year[-2:]):
                        raise ValueError("Inconsistent academic year")
                    years.setdefault(year, [])
            elif year is not None:
                years[year].append(label)
            elif REGISTRATION.match(label):
                raise ValueError("Registration without an academic year")

    if not years:
        raise ValueError("Missing academic calendar")
    windows = {}
    ranking = re.compile(r"\b(?:ranking|commission|results?)\b", re.I)
    for year, rows in sorted(years.items()):
        closed = False
        dates = None
        for label in rows:
            registration = REGISTRATION.match(label)
            if not registration:
                continue
            detail = label[registration.end():]
            if CLOSED.fullmatch(detail):
                closed = True
                continue
            window = WINDOW.match(detail)
            if not window:
                raise ValueError(f"Unclear registration period for {year}")
            suffix = detail[window.end():].strip(" ,;–—-")
            if suffix:
                if not CLOSED.fullmatch(suffix):
                    raise ValueError(f"Unclear registration period for {year}")
                closed = True
            period = registration_dates(window)
            if dates and dates != period:
                raise ValueError(f"Conflicting dates for {year}")
            dates = period
        if dates or closed:
            windows[year] = (dates, closed)
        if closed:
            print(f"{year}: closed")
        elif year not in windows:
            if not rows or year == max(years) or not all(
                ranking.search(row) for row in rows
            ):
                raise ValueError(f"Missing registration period for {year}")
            print(f"{year}: no registration period listed")
    print(f"1 page, {len(years)} academic years, {len(windows)} windows")
    return windows
