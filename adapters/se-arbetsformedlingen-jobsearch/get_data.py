"""Collect the complete Swedish JobSearch programme inventory."""

from http.client import HTTPException
import json
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError, URLError
from urllib.request import Request

from common.http_access import Client, USER_AGENT
from common.rate_limit import CollectionStopped, _retry_delay
from common.robots import Blocked

SOURCE_URL = "https://jobsearch.api.jobtechdev.se/"
HOST = "jobsearch.api.jobtechdev.se"
SWEDEN_CONCEPT = "i46j_HmG_v64"
QUERY_KINDS = ("trainee", "larling")
PAGE_SIZE = 100


class CoverageGap(RuntimeError):
    """One or more searches could not establish complete coverage."""


class JobSearch(Client):
    """Apply JobTech's physical and inventory floors even with rate headers."""

    def __init__(self):
        super().__init__(SOURCE_URL)
        # Carry forward the stronger gaps learned during host verification.
        self.limiter.physical_gap = 48.8
        self.limiter.inventory_gap = 120
        self.limiter.inventory_at = 0

    def check_robots(self, response):
        super().check_robots(response)
        limit = self.limiter
        limit.retry_at = max(limit.retry_at, time.time() + self.rules.delay)

    def get(self, url, inventory=False):
        self.target = urllib.parse.urlsplit(url)
        return super().get(url, inventory)

    def _request(self, url, inventory):
        limit = self.limiter
        parts = urllib.parse.urlsplit(url)
        path = parts.path
        if inventory and (path != self.target.path or
                          parts.query != self.target.query):
            raise ValueError("Redirect changed the JobSearch query")
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(
                    limit.retry_at, limit.inventory_at + limit.inventory_gap
                )
            limit.wait(inventory, timeout=90)
            print(f"GET {path} attempt {attempt + 1}")
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
            except (OSError, HTTPException) as error:
                reason = error.reason if isinstance(error, URLError) else error
                self._complete(inventory, True)
                if attempt or isinstance(reason, ssl.SSLError):
                    detail = type(reason).__name__
                    raise RuntimeError(f"{path} {detail}") from error
                continue
            status, headers = response.status, response.headers
            failed = True
            try:
                with response:
                    limit.observe(status, headers)
                    if (status == 429 and limit.strikes > 7 and
                            _retry_delay(headers.get("Retry-After")) is None):
                        delay = 1800 * 2 ** (limit.strikes - 1)
                        limit.retry_at = max(
                            limit.retry_at, time.time() + delay
                        )
                    for value in headers.get_all("Retry-After", []):
                        delay = _retry_delay(value)
                        if delay is not None:
                            limit.retry_at = max(
                                limit.retry_at, time.time() + delay
                            )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    read_error = None
                    try:
                        body = response.read()
                        if response.length:
                            read_error = HTTPException("Incomplete response")
                    except (OSError, HTTPException) as error:
                        read_error = error
                        body = getattr(error, "partial", b"")
                failed = read_error is not None or status >= 500 or status == 429
            finally:
                self._complete(inventory, failed)
            if re.search(
                rb"verify (?:that )?you are human|checking your browser|"
                rb"<(?:title|h1)[^>]*>\s*(?:access denied|request blocked|"
                rb"just a moment|captcha|sign in|log in)|"
                rb"<(?:form|iframe)[^>]+(?:captcha|challenge-platform)", body,
                re.I
            ):
                raise Blocked(f"Publisher challenge at {path}")
            if status in (429, 503) and re.search(
                rb"\b(?:access denied|request blocked|captcha required)\b",
                body, re.I
            ):
                raise Blocked(f"Publisher refusal at {path}")
            if read_error is not None:
                if attempt or isinstance(read_error, ssl.SSLError) or not (
                        status in (200, 429) or 500 <= status < 600):
                    raise RuntimeError(
                        f"HTTP {status} {path} read failed "
                        f"({type(read_error).__name__})"
                    ) from read_error
                continue
            if not attempt and (status == 429 or 500 <= status < 600):
                print(f"HTTP {status} {path}, retry after {limit.retry_at}")
                continue
            return status, headers, body

    def _complete(self, inventory, failed):
        limit = self.limiter
        limit.complete(inventory)
        now = time.time()
        if failed:
            for key in ("physical_gap", "inventory_gap"):
                gap = getattr(limit, key)
                setattr(limit, key, max(gap, min(120, gap * 2)))
        if inventory:
            limit.inventory_at = now
        gap = max(limit.physical_gap, limit.robots_delay)
        if limit.quota_until > now:
            gap = max(gap, limit.quota_interval)
        limit.retry_at = max(limit.retry_at, now + gap)
        if inventory:
            limit.retry_at = max(limit.retry_at, now + limit.inventory_gap)
        print(f"Completed {now} next {limit.retry_at}")


def canonical_ad(url):
    """Bind the agency's public link to its own immutable advertisement ID."""
    if not isinstance(url, str):
        raise ValueError("Agency advertisement link is not a string")
    parsed = urllib.parse.urlsplit(url)
    match = re.fullmatch(r"/platsbanken/annonser/([1-9][0-9]*)/?", parsed.path)
    if (parsed.scheme != "https" or parsed.netloc != "arbetsformedlingen.se" or
            parsed.username or parsed.password or parsed.query or
            parsed.fragment or not match):
        raise ValueError("Outside the documented agency advertisement links")
    return match[1], "https://arbetsformedlingen.se" + match[0].rstrip("/")


def search_url(kind, offset):
    if kind not in QUERY_KINDS or not 0 <= offset <= 2000:
        raise ValueError("Unsupported documented JobSearch page")
    return "https://" + HOST + "/search?" + urllib.parse.urlencode(
        [(kind, "true"), ("country", SWEDEN_CONCEPT), ("limit", str(PAGE_SIZE)),
         ("offset", str(offset)), ("sort", "id"), ("resdet", "full")])


def parse_page(text):
    try:
        page = json.loads(text)
    except (ValueError, TypeError) as error:
        raise ValueError("JobSearch returned invalid JSON") from error
    total = page.get("total") if isinstance(page, dict) else None
    hits = page.get("hits") if isinstance(page, dict) else None
    if (not isinstance(total, dict) or type(total.get("value")) is not int or
            total["value"] < 0 or
            any(key in page
                for key in ("error", "errors", "message", "detail", "cause"))):
        raise ValueError("JobSearch count/hit envelope changed")
    return total["value"], hits


def validate_ad(hit):
    if (not isinstance(hit, dict) or not isinstance(hit.get("id"), str) or
            not re.fullmatch(r"[1-9][0-9]*", hit["id"]) or
            not isinstance(hit.get("headline"), str) or
            not hit["headline"].strip() or
            not isinstance(hit.get("description"), dict) or
            not isinstance(hit["description"].get("text"), str) or
            not isinstance(hit.get("employer"), dict) or
            hit["employer"].get("name") is not None and
            not isinstance(hit["employer"]["name"], str) or
            hit.get("removed") is not None and
            type(hit["removed"]) is not bool or
            canonical_ad(hit.get("webpage_url"))[0] != hit["id"]):
        raise ValueError("Malformed full JobSearch advertisement")


def advertisement_facts(ad):
    # Relevance belongs to a search, rather than to the advertisement itself.
    return {key: value for key, value in ad.items() if key != "relevance"}


def _scan(client, window, candidates, conflicts):
    gaps = []
    for kind in QUERY_KINDS:
        offset, total, seen = 0, None, set()
        while offset <= 2000 and (total is None or offset < total):
            window.check()
            url = search_url(kind, offset)
            try:
                text, _ = client.get(url, inventory=True)
                count, hits = parse_page(text)
            except (Blocked, CollectionStopped):
                raise
            except (RuntimeError, ValueError, OSError, HTTPException,
                    LookupError) as error:
                detail = str(error) if type(error) is RuntimeError else (
                    type(error).__name__
                )
                gap = f"{kind} offset {offset} ({detail})"
                print(f"JobSearch page failed: {gap}")
                gaps.append(gap)
                if total is None:
                    break
                offset += PAGE_SIZE
                continue
            page = f"{kind} offset {offset}"
            if total is None:
                total = count
            elif count != total:
                gaps.append(f"{page} changed total")
                total = max(total, count)
            if not isinstance(hits, list):
                gaps.append(f"{page} missing hits")
                offset += PAGE_SIZE
                continue
            if len(hits) != min(PAGE_SIZE, max(0, count - offset)):
                gaps.append(f"{page} incomplete hits")
            print(kind, offset, len(hits), count)
            for ad in hits:
                window.check()
                try:
                    validate_ad(ad)
                except (ValueError, TypeError, KeyError):
                    gaps.append(f"{page} malformed advertisement")
                    continue
                identity = ad["id"]
                seen.add(identity)
                if identity in conflicts:
                    continue
                facts = advertisement_facts(ad)
                item = candidates.setdefault(identity, {
                    "facts": facts,
                    "documents": set(),
                    "queries": set()
                })
                if item["facts"] != facts:
                    gaps.append(f"{page} conflicting advertisement {identity}")
                    conflicts.add(identity)
                    del candidates[identity]
                    continue
                item["documents"].add(url)
                item["queries"].add(kind)
            offset += PAGE_SIZE
        if total is not None and total > 2000 + PAGE_SIZE:
            gaps.append(f"{kind} exceeds the documented offset window")
        if total is not None and len(seen) != total:
            gaps.append(f"{kind} retrieved {len(seen)} unique ads of {total}")
    if gaps:
        raise CoverageGap(
            f"{len(gaps)} JobSearch coverage issues, first {gaps[0]}"
        )


def get_data(client, window, candidates):
    """Retain independently verified ads even if reconciliation stops."""
    conflicts = set()
    _scan(client, window, candidates, conflicts)
    second = {}
    try:
        _scan(client, window, second, conflicts)
        if candidates != second:
            raise CoverageGap(
                "JobSearch candidates changed during reconciliation"
            )
    finally:
        for identity, item in second.items():
            prior = candidates.setdefault(identity, item)
            if prior["facts"] != item["facts"]:
                conflicts.add(identity)
            else:
                prior["documents"].update(item["documents"])
        for identity in conflicts:
            candidates.pop(identity, None)
    return candidates
