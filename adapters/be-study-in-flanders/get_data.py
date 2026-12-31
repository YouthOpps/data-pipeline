"""Collect the public Study in Flanders scholarship directory."""

import gzip
from html.parser import HTMLParser
from http.client import HTTPException
import re
import time
import zlib
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import CollectionStopped, _retry_delay
from common.robots import Blocked

WEBSITE = "https://www.studyinflanders.be/"
HUB = WEBSITE + "scholarships"
MASTER = HUB + "/master-mind-scholarships"
US = HUB + "/us-citizens"
HOSTS = MASTER + "/host-institutions"
APPLY = MASTER + "/how-to-apply"
POLICIES = (
    WEBSITE + "privacy",
    WEBSITE + "cookie-policy",
    WEBSITE + "news/student-mobility-following-russian-invasion-in-ukraine",
)


class CoverageGap(ValueError):
    """The available pages do not establish complete coverage."""


class Publisher(Client):
    """Retain the publisher's completion gaps even under explicit quotas."""

    def __init__(self):
        super().__init__(WEBSITE)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0

    def check_robots(self, response):
        super().check_robots(response)
        self.limiter.physical_gap = max(
            self.limiter.physical_gap, self.rules.delay
        )
        self.limiter.retry_at = max(
            self.limiter.retry_at, time.time() + self.rules.delay
        )

    def _request(self, url, inventory):
        limit = self.limiter
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(4):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.wait(inventory, timeout=60)
            print(f"GET {path} (attempt {attempt + 1})", flush=True)
            status = None
            reason = None
            try:
                try:
                    response = self.opener.open(request, timeout=60)
                except HTTPError as error:
                    response = error
                with response:
                    status, headers = response.status, response.headers
                    strikes = limit.strikes
                    limit.observe(status, headers)
                    if status == 429:
                        if _retry_delay(headers.get("Retry-After")) is None:
                            limit.retry_at = max(
                                limit.retry_at,
                                time.time() + 1800 * 2 ** strikes,
                            )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    body = response.read()
                    encoding = headers.get("Content-Encoding", "").lower()
                    if body.startswith(b"\x1f\x8b") or encoding == "gzip":
                        if not body:
                            raise EOFError("Empty gzip response")
                        body = gzip.decompress(body)
                    if re.search(
                        rb"challenge-platform/|<form[^>]+(?:captcha|challenge)"
                        rb"|<(?:title|h1)[^>]*>\s*(?:access denied|forbidden|"
                        rb"verify (?:that )?you are human|just a moment|"
                        rb"checking your browser|request blocked|sign in|"
                        rb"log[ -]?in)|<input[^>]+type=[\"']password",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                if status == 429:
                    if not attempt:
                        continue
                    raise RuntimeError(f"HTTP 429 at {path}, cooldown")
                if not 500 <= status < 600:
                    return status, headers, body
                reason = f"HTTP {status}"
            except (OSError, HTTPException, EOFError, zlib.error) as error:
                if status == 429:
                    raise RuntimeError(
                        f"HTTP 429 at {path}, cooldown"
                    ) from error
                reason = type(error).__name__
            finally:
                limit.complete(inventory)
                if reason or status == 429:
                    limit.physical_gap = max(
                        limit.physical_gap, min(600, limit.physical_gap * 2)
                    )
                    limit.inventory_gap = max(
                        limit.inventory_gap, min(900, limit.inventory_gap * 2)
                    )
                now = time.time()
                gap = max(limit.physical_gap, limit.robots_delay)
                if limit.quota_until > now:
                    gap = max(gap, limit.quota_interval)
                limit.retry_at = max(limit.retry_at, now + gap)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap
            if attempt == 3:
                raise RuntimeError(f"{path}: {reason}")
            print(f"{path}: {reason}, retry pending", flush=True)


class Article(HTMLParser):
    """Keep the main article's text, headings and link destinations."""

    def __init__(self, url, document):
        super().__init__()
        self.url = url
        self.canonical = None
        self.main = self.finished = False
        self.ignore = None
        self.notice = []
        self.parts = []
        self.links = []
        self.incomplete = False
        self.headings = []
        self.starts = []
        self.heading = None
        self.feed(document)
        self.close()
        if not self.finished or not self.parts or self.canonical != url:
            self.incomplete = True
        self.text = " ".join(" ".join(self.parts).split())
        visible = " ".join(" ".join(self.notice).split())
        if re.search(
            r"(?:prohibit(?:ed|s)?|forbid(?:den|s)?|no |do not allow )"
            r".{0,35}(?:scraping|automated access|data extraction)|"
            r"(?:scraping|automated access|data extraction).{0,40}"
            r"(?:prohibited|forbidden|not permitted|prior permission)",
            visible, re.I,
        ):
            raise Blocked(f"Publisher restriction at {url}")

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            try:
                self.canonical = urljoin(self.url, attrs["href"])
            except (KeyError, TypeError, ValueError):
                self.incomplete = True
        if (tag == "meta"
                and (attrs.get("name") or "").lower()
                in ("robots", "youthoppsbot")
                and re.search(r"\b(?:noindex|none)\b",
                              attrs.get("content") or "", re.I)):
            raise Blocked(f"Indexing prohibited at {self.url}")
        if tag in ("link", "a") and "next" in (attrs.get("rel") or "").split():
            self.incomplete = True
        if tag == "main":
            self.main = True
        if self.ignore:
            return
        if tag in ("script", "style", "template", "nav"):
            self.ignore = tag
        if not self.main:
            return
        if tag in ("h1", "h2", "h3", "h4"):
            self.heading = len(self.parts)
        if tag == "a" and attrs.get("href"):
            try:
                target = urljoin(self.url, attrs["href"]).split("#")[0]
                _ = urlsplit(target).port  # Validate the port before queuing.
            except ValueError:
                self.incomplete = True
            else:
                self.links.append((target, len(self.parts)))
        if tag == "form" or (
            tag == "button" and re.search(
                r"load more|show more|next page",
                attrs.get("aria-label") or "", re.I,
            )
        ):
            self.incomplete = True

    def handle_endtag(self, tag):
        if tag == self.ignore:
            self.ignore = None
        if tag == "main":
            self.main = False
            self.finished = True
        if self.heading is not None and tag in ("h1", "h2", "h3", "h4"):
            self.headings.append(" ".join(self.parts[self.heading:]))
            self.starts.append(self.heading)
            self.heading = None

    def handle_data(self, data):
        if not self.ignore and data.strip():
            self.notice.append(data.strip())
            if self.main:
                self.parts.append(data.strip())

    def sections(self):
        """Associate each heading with its own text and links."""
        for index, heading in enumerate(self.headings):
            start = self.starts[index]
            end = self.starts[index + 1] if index + 1 < len(self.starts) else (
                len(self.parts)
            )
            parts = self.parts[start:end]
            links = [(url, position - start) for url, position in self.links
                     if start <= position < end]
            yield heading, parts, links


def get_data(client, window, articles):
    """Read the directory and its linked programme and policy pages."""
    failures = []
    execution_error = False
    failed_urls = set()
    pending = [HUB, *POLICIES]
    while pending:
        url = pending.pop(0)
        if url in articles:
            continue
        try:
            window.check()
            inventory = url == HUB or url.rsplit("/", 1)[0] == HUB
            strikes = client.limiter.strikes
            body, headers = client.get(url, inventory)
            if re.search(
                r"\b(?:noindex|none)\b", headers.get("X-Robots-Tag", ""),
                re.I,
            ):
                raise Blocked(f"Indexing prohibited at {url}")
            article = Article(url, body)
        except Blocked:
            raise
        except CollectionStopped as error:
            if execution_error:
                raise RuntimeError(f"{error}; " + ", ".join(failures)) from error
            raise
        except (RuntimeError, ValueError, LookupError) as error:
            reason = str(error) if isinstance(error, RuntimeError) else (
                type(error).__name__
            )
            if not reason.startswith(("HTTP 404 at ", "HTTP 410 at ")):
                execution_error = True
            path = urlsplit(url).path
            reason = reason.removeprefix(f"{path}: ")
            failures.append(f"{path}: {reason}")
            failed_urls.add(url)
            if client.limiter.strikes > strikes:
                raise
            continue
        if article.incomplete:
            failures.append(f"{urlsplit(url).path}: incomplete article")
            failed_urls.add(url)
        else:
            articles[url] = article
        print(f"Read {urlsplit(url).path}, {len(article.links)} links")
        if article.canonical != url:
            continue
        for target, _ in article.links:
            if (target.startswith(HUB + "/") and target not in articles
                    and target not in pending and target not in failed_urls):
                pending.append(target)
    if failures:
        message = "Incomplete collection: " + ", ".join(failures)
        if execution_error:
            raise RuntimeError(message)
        raise CoverageGap(message)
    window.check()
