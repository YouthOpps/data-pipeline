"""Collect ABB US Discovery requisitions from the public careers site."""

import gzip
import html
import html.parser
import http.client
import json
import re
import ssl
import time
import xml.etree.ElementTree as ET
import urllib.error
import urllib.parse
import urllib.request
import zlib

from common import http_access, rate_limit, robots

HOST = "careers.abb"
SOURCE_URL = f"https://{HOST}/us/en/sitemap_index.xml"
WEBSITE_URL = f"https://{HOST}/us/en/abb-discovery"


class AccessMessage(html.parser.HTMLParser):
    """Check visible publisher interstitials, ignoring templates and scripts."""

    def __init__(self):
        super().__init__()
        self.heading = False
        self.text = []

    def handle_starttag(self, tag, attrs):
        if tag in {"title", "h1"}:
            self.heading = True

    def handle_endtag(self, tag):
        if tag in {"title", "h1"}:
            self.heading = False

    def handle_data(self, data):
        if self.heading:
            self.text.append(data)


def challenge(body, status):
    if b"<" in body:
        message = AccessMessage()
        message.feed(body.decode("utf-8", errors="replace"))
        text = " ".join(message.text)
    else:
        text = body.decode("utf-8", errors="replace")
    if status == 429 or 500 <= status < 600:
        text += " " + re.sub(r"<[^>]*>", " ", re.sub(
            r"<(?:script|style|template)\b.*?</(?:script|style|template)>",
            "", body.decode("utf-8", errors="replace"), flags=re.I | re.S))
    return re.search(
        r"verify (?:that )?you are human|checking your browser|"
        r"enable cookies to continue|unusual traffic|"
        r"access denied|request blocked|just a moment\.\.\.|"
        r"complete the security check|human verification",
        text, re.I)


class Pacing(rate_limit.RateLimit):
    """Retain ABB's completion gaps even when additional quotas apply."""

    physical_gap = 12.2
    inventory_gap = 30
    inventory_at = 0

    def wait(self, inventory, timeout=90):
        self.robots_delay = max(self.robots_delay, self.physical_gap)
        if inventory:
            self.retry_at = max(self.retry_at, self.inventory_at)
        if len(self.starts) == 5:
            self.retry_at = max(
                self.retry_at, time.time() + self.starts[0] + 60
                - time.monotonic())
        super().wait(inventory, timeout)

    def complete(self, inventory, transport_error=False):
        super().complete(inventory, transport_error)
        now = time.time()
        gap = max(self.robots_delay, self.physical_gap)
        self.retry_at = max(self.retry_at, now + gap)
        if inventory:
            self.inventory_at = now + self.inventory_gap
        print("Completed", now, "next", self.retry_at, flush=True)


def noindex(headers):
    return re.search(r"\b(?:noindex|none)\b", headers.get("X-Robots-Tag", ""),
                     re.I)


class JobUnavailable(Exception):
    """A final job URL confirms an exclusion or withdrawal."""


def check_job_response(key, url, status, headers, body):
    """Verify the final job identity before interpreting any page state."""
    match = JOB_PATH.fullmatch(urllib.parse.urlsplit(url).path)
    if not match or match[1] != key:
        raise ValueError(f"Redirected to another ABB job for {key}")
    if status == 200:
        return
    if noindex(headers):
        raise JobUnavailable("noindex")
    parsed = RobotsMarkup()
    parsed.feed(body.decode("utf-8", errors="replace"))
    parsed.close()
    if parsed.noindex:
        raise JobUnavailable("noindex")
    if status == 410:
        raise JobUnavailable("closed")


class Careers(http_access.Client):
    """Inspect error bodies before retrying only safe, completed responses."""

    def __init__(self):
        super().__init__(WEBSITE_URL)
        self.requested_job = None
        self.limiter = Pacing()

    def check_robots(self, response):
        super().check_robots(response)
        self.limiter.physical_gap = max(
            self.limiter.physical_gap, self.rules.delay)
        self.limiter.retry_at = max(
            self.limiter.retry_at, time.time() + self.rules.delay)

    def get(self, url, inventory=False):
        # The shared client calls _request for each redirect hop.
        self.requested_job = None if inventory else canonical_job(url)[0]
        try:
            return super().get(url, inventory)
        finally:
            self.requested_job = None

    def _request(self, url, inventory):
        path = urllib.parse.urlsplit(url).path
        if re.search(r"/(?:login|sign-in|apply|account)(?:/|$)", path, re.I):
            raise robots.Blocked("ABB requires login or an application route")
        request = urllib.request.Request(
            url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(2):
            self.limiter.wait(inventory)
            print("GET", path, attempt + 1, flush=True)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except urllib.error.HTTPError as error:
                    response = error
                except (OSError, http.client.HTTPException) as error:
                    self.limiter.physical_gap = max(
                        self.limiter.physical_gap,
                        min(60, self.limiter.physical_gap * 2))
                    reason = getattr(error, "reason", error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"Connection failed at {path}") from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    self.limiter.observe(status, headers)
                    if status == 429:
                        self.limiter.physical_gap = max(
                            self.limiter.physical_gap,
                            min(60, self.limiter.physical_gap * 2))
                        self.limiter.inventory_gap = max(
                            self.limiter.inventory_gap,
                            min(120, self.limiter.inventory_gap * 2))
                        fallback = 1800 * 2 ** (self.limiter.strikes - 1)
                        self.limiter.retry_at = max(
                            self.limiter.retry_at, time.time() + fallback)
                    print("HTTP", status, path, flush=True)
                    mitigated = headers.get("cf-mitigated", "").lower()
                    if status in (401, 403, 451) or mitigated == "challenge":
                        raise robots.Blocked(
                            f"Publisher refused {path} (HTTP {status})")
                    body = response.read()
                    if headers.get("Content-Length") and len(body) != int(
                            headers["Content-Length"]):
                        raise RuntimeError(f"Truncated response at {path}")
                    if headers.get("Content-Encoding", "").lower() == "gzip":
                        try:
                            body = gzip.decompress(body)
                        except (EOFError, zlib.error) as error:
                            raise ValueError(
                                f"Invalid gzip at {path}") from error
                    if challenge(body, status):
                        raise robots.Blocked(f"Publisher challenge at {path}")
                    if self.requested_job and status in (200, 404, 410):
                        check_job_response(
                            self.requested_job, url, status, headers, body)
                if attempt or not (status == 429 or 500 <= status < 600):
                    return status, headers, body
            finally:
                self.limiter.complete(inventory)


NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JOB_PATH = re.compile(r"/us/en/job/((?:JR)?[0-9]+)/([^/?#]+)")
PARTITION_PATH = re.compile(r"/us/en/sitemap[1-9][0-9]*\.xml")


def locations(document, root_name, entry_name, errors):
    try:
        root = ET.fromstring(document)
    except (ET.ParseError, ValueError):
        errors.append("Malformed ABB sitemap XML")
        return
    if root.tag != NS + root_name:
        errors.append("Unexpected ABB sitemap format")
        return
    for entry in root:
        locs = entry.findall(NS + "loc")
        if (entry.tag != NS + entry_name or len(locs) != 1
                or len(locs[0]) or not (locs[0].text or "").strip()):
            errors.append("Malformed ABB sitemap location")
            continue
        yield locs[0].text.strip()


def collect_catalog(client, index, errors):
    partitions = {}
    origin = f"https://{HOST}"
    for url in locations(index, "sitemapindex", "sitemap", errors):
        path = url.removeprefix(origin)
        if path == url or not PARTITION_PATH.fullmatch(path):
            errors.append("Unexpected ABB sitemap partition")
            continue
        partitions[path] = (url,)
    if not partitions:
        errors.append("Missing ABB sitemap partitions")
    return fetch_documents(client, partitions, errors, inventory=True)


def canonical_job(url):
    if not isinstance(url, str) or re.search(
            r"[\x00-\x1f\x7f?#\\]|%(?![0-9a-fA-F]{2})", url):
        raise ValueError("Unexpected ABB job URL")
    route = urllib.parse.urlsplit(url)
    match = JOB_PATH.fullmatch(route.path)
    if (route.scheme != "https" or route.netloc != HOST or not match
            or route.query or route.fragment):
        raise ValueError("Unexpected ABB job URL")
    return match[1], urllib.parse.quote(url, safe="/%:@!$&'()*+,;=-._~")


def discovery(value):
    slug = urllib.parse.unquote(value).replace("_", " ")
    return bool(re.search(r"\bdiscovery\b", slug, re.I))


def inventory(documents, errors):
    jobs = {}
    urls = set()
    for page, (document, _) in documents.items():
        entries = list(locations(document, "urlset", "url", errors))
        print(page, len(entries), "URLs")
        if not entries:
            errors.append(f"Empty ABB sitemap partition {page}")
        for url in entries:
            urls.add(url)
            try:
                route = urllib.parse.urlsplit(url)
                if not route.scheme or not route.hostname:
                    raise ValueError("Invalid ABB sitemap URL")
                if not route.path.startswith("/us/en/job/"):
                    continue
                native, address = canonical_job(url)
            except ValueError:
                errors.append(f"Invalid ABB URL in {page}")
                continue
            jobs.setdefault(native, set()).add(address)
    if not jobs:
        errors.append("No jobs in ABB sitemap")
    print(len(urls), "unique URLs", len(jobs), "jobs")
    return jobs


def candidate_jobs(jobs, previous=()):
    candidates = {}
    known = {row["id"].removeprefix("abb-") for row in previous}
    for key, addresses in jobs.items():
        preferred = None
        for address in sorted(addresses):
            path = urllib.parse.urlsplit(address).path
            slug = urllib.parse.unquote(path).replace("_", " ")
            if key in known or discovery(slug) or re.search(
                    r"\b(?:rotation\w*|graduate|trainee|cohort|early-career|"
                    r"early-talent|track)\b", slug, re.I):
                if preferred is None or discovery(slug):
                    preferred = address
        if preferred:
            candidates[key] = (preferred, *sorted(addresses - {preferred}))
    return candidates


def fetch_documents(client, candidates, errors, inventory=False,
                    documents=None, window=None, all_aliases=True):
    if documents is None:
        documents = {}
    for key, urls in candidates.items():
        if window is not None:
            window.check()
        gone = 0
        for url in urls:
            try:
                response = client.get(url, inventory=inventory)
                documents[key] = response if inventory else parse_detail(
                    key, *response)
                break
            except JobUnavailable as error:
                if str(error) == "noindex":
                    documents[key] = (None, "noindex")
                    break
                gone += 1
            except (robots.Blocked, rate_limit.CollectionStopped):
                raise
            except (OSError, http.client.HTTPException, RuntimeError,
                    ValueError, TypeError, AttributeError,
                    OverflowError, RecursionError, LookupError) as error:
                print(urllib.parse.urlsplit(url).path, type(error).__name__)
        else:
            if all_aliases and gone == len(urls):
                documents[key] = ({"closed": True}, "closed")
            else:
                errors.append(f"Unavailable ABB document {key}")
    return documents


class RobotsMarkup(html.parser.HTMLParser):
    """Read HTML indexing directives without requiring valid job data."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.noindex = False

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "meta" and (values.get("name") or "").casefold() in {
                "robots", "youthoppsbot", "youthopps"
        }:
            content = values.get("content")
            if not content or not content.strip():
                raise ValueError("Missing ABB robots directive")
            directives = re.split("[,;\\s]+", content.casefold())
            self.noindex |= bool({"noindex", "none"}.intersection(directives))


class PostingMarkup(RobotsMarkup):
    """Read canonical links, robots directives and JSON-LD."""

    def __init__(self):
        super().__init__()
        self.parts = None
        self.postings = []
        self.canonicals = []
        self.closed = False

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            super().handle_starttag(tag, attrs)
            return
        values = dict(attrs)
        if values.get("ph-page-state") == "expired":
            self.closed |= "hide" not in (values.get("class") or "").split()
        if tag == "script" and (values.get(
                "type") or "").casefold() == "application/ld+json":
            self.parts = []
        elif (tag == "link"
              and "canonical" in (values.get("rel") or "").casefold().split()):
            self.canonicals.append(values.get("href"))

    def handle_data(self, value):
        if self.parts is not None:
            self.parts.append(value)

    def handle_endtag(self, tag):
        if tag != "script" or self.parts is None:
            return
        value = json.loads("".join(self.parts))
        self.parts = None
        queue = list(value) if isinstance(value, list) else [value]
        while queue:
            node = queue.pop()
            if isinstance(node, dict):
                types = node.get("@type", [])
                if "JobPosting" in ([types]
                                    if isinstance(types, str) else types):
                    self.postings.append(node)
                if isinstance(node.get("@graph"), list):
                    queue.extend(node["@graph"])


def parse_detail(key, document, headers):
    if noindex(headers):
        return None, "noindex"
    parsed = PostingMarkup()
    parsed.feed(document)
    parsed.close()
    if parsed.noindex:
        return None, "noindex"
    closed = parsed.closed
    # ABB also exposes the current requisition state in its page data.
    marker = re.search(r"\bphApp\.ddo\s*=\s*", document)
    if marker:
        data, _ = json.JSONDecoder().raw_decode(document, marker.end())
        job = data["jobDetail"]["data"]["job"]
        if job["jobId"] != key:
            raise ValueError(f"Embedded job identity differs for {key}")
        status = job.get("Job Status", "").upper()
        closed |= status in {"CLOSED", "EXPIRED", "FILLED", "CANCELLED"}
    if len(parsed.postings) != 1 or len(parsed.canonicals) != 1:
        if closed:
            return {"closed": True}, "closed"
        raise ValueError(f"Missing or ambiguous posting for {key}")
    posting = parsed.postings[0]
    employer = posting["hiringOrganization"]
    native, canonical = canonical_job(parsed.canonicals[0])
    if (native != key
            or (employer.get("url") and canonical_job(employer["url"])
                != (key, canonical))
            or posting["identifier"]["value"] != key
            or employer["name"] != "ABB"):
        raise ValueError(f"Posting identity mismatch for {key}")
    title = posting["title"].strip()
    if not title:
        raise ValueError(f"Missing title for {key}")
    text = " ".join(html.unescape(re.sub(
        r"<[^>]*>", " ", html.unescape(posting["description"]))).split())
    if not text:
        raise ValueError(f"Missing description for {key}")
    if closed or re.search(
            r"applications (?:are closed|have closed)|"
            r"(?:role|position) (?:has been filled|is no longer open)",
            text, re.I):
        return {"closed": True}, "closed"
    deadlines = set(re.findall(
        r"\b(?:apply by|application deadline|applications close|"
        r"closing date)\s*:?\s*(\d{4}-\d{2}-\d{2}"
        r"(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?"
        r"(?:Z|[+-]\d{2}:\d{2}))?)\b",
        text, re.I))
    if len(deadlines) > 1:
        raise ValueError(f"Conflicting ABB deadlines for {key}")
    deadline = next(iter(deadlines), None)
    if deadline:
        posting["deadline"] = deadline
    if not discovery(title) and not re.search(
            r"\b(?:ABB Discovery|discovery (?:early talent |graduate )?"
            r"(?:program|track|rotation))\b",
            text, re.I):
        return None, "outside programme"
    if re.search(r"(?:role|position) (?:is )?not currently open|"
                 r"express your interest.{0,100}future opportunities|"
                 r"register your interest|talent pool", title + " " + text,
                 re.I):
        return None, "future interest"
    places = posting["jobLocation"]
    locations = set()
    for place in places if isinstance(places, list) else [places]:
        address = place["address"]
        country = address["addressCountry"]
        if isinstance(country, dict):
            country = country["name"]
        if country.casefold() in {"us", "usa", "united states",
                                  "united states of america"}:
            parts = [address.get("addressLocality"),
                     address.get("addressRegion"), "United States"]
            locations.add(", ".join(part for part in parts if part))
        elif country.casefold() in {"", "unknown", "not location specific",
                                    "not specified"}:
            raise ValueError(f"Unclear location for {key}")
    if not places:
        raise ValueError(f"Missing workplace for {key}")
    if not locations:
        return None, "outside US"
    return dict(posting, closed=False, title=title, text=text, url=canonical,
                location="; ".join(sorted(locations))), "US opening"


def reconcile(documents):
    postings = {}
    for key, (posting, reason) in documents.items():
        print(key, reason)
        if reason in {"closed", "noindex", "US opening"}:
            postings[key] = posting
    return postings


def check_inventory(candidates, confirmed, documents, errors):
    """Allow only confirmed withdrawals to disappear between passes."""
    expected = {key: urls for key, urls in candidates.items()
                if key in confirmed or key not in documents
                or documents[key][1] not in {"closed", "noindex"}}
    if expected != confirmed:
        errors.append("Discovery inventory changed during collection")
    return {key: urls for key, urls in candidates.items()
            if key not in documents and confirmed.get(key) == urls}


def get_data(client, previous=(), *, documents=None, window=None):
    if documents is None:
        documents = {}
    if window is not None:
        window.check()
    client.check_robots(client.check_access())
    errors = []
    pages = collect_catalog(client, client.get(SOURCE_URL, True)[0], errors)
    candidates = candidate_jobs(inventory(pages, errors), previous)
    # A missing partition can hide another live alias of a 410 URL.
    fetch_documents(client, candidates, [], documents=documents,
                    window=window, all_aliases=not errors)
    if window is not None:
        window.check()
    closing = collect_catalog(client, client.get(SOURCE_URL, True)[0], errors)
    if pages.keys() != closing.keys():
        errors.append("ABB sitemap partitions changed")
    confirmed = candidate_jobs(inventory(closing, errors), previous)
    retry = check_inventory(candidates, confirmed, documents, errors)
    for key in documents.keys() & confirmed.keys():
        if candidates[key] != confirmed[key]:
            del documents[key]
    fetch_documents(client, retry, errors, documents=documents,
                    window=window, all_aliases=not errors)
    # A missing sitemap entry alone cannot establish withdrawal.
    missing = {}
    for row in previous:
        key = row["id"].removeprefix("abb-")
        if key in candidates or key in confirmed:
            continue
        try:
            native, url = canonical_job(row["url"])
            if native != key:
                raise ValueError("Stored ABB identity mismatch")
        except (KeyError, ValueError):
            errors.append(f"Invalid stored ABB URL for {key}")
            continue
        missing[key] = (url,)
    fetch_documents(client, missing, errors, documents=documents,
                    window=window, all_aliases=not errors)
    if errors:
        raise RuntimeError(f"Incomplete ABB scan ({len(errors)}): {errors[0]}")
    return reconcile(documents)
