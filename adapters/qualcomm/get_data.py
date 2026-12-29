"""Collect Qualcomm's explicitly labelled early-career opportunities."""

from collections import Counter
import gzip
import html
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request
import xml.etree.ElementTree as ET
import zlib

from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked
from common.timing import apply

SOURCE_ID = "qualcomm"
SOURCE_URL = ("https://careers.qualcomm.com/careers/sitemap_index.xml"
              "?domain=qualcomm.com")
WEBSITE_URL = ("https://www.qualcomm.com/company/careers/"
               "internships-and-early-in-career-opportunities/americas")
ATTRIBUTION = "Qualcomm official early-career job listings"
CAREERS_HOST = "careers.qualcomm.com"
SITEMAP_NAMESPACE = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
JOB_PATH = re.compile(r"/careers/job/([0-9]+)-([^/]+)")
INTERNSHIP = re.compile(r"\b(?:interns?|internships?|co[- ]?op)\b", re.I)
GRADUATE = re.compile(
    r"\b(?:(?:recent|new|college|university)[ -]grad(?:uates?)?|"
    r"early[ -]careers?|entry[ -]level|"
    r"graduates?[ -](?:programme?|engineer|trainee)|"
    r"apprentice(?:ships?)?|working[ -]students?)\b", re.I)


def youth_title(title):
    return bool(INTERNSHIP.search(title) or GRADUATE.search(title))


def sitemap_locations(root, tag, failures):
    """Keep known locations even when an entry has ambiguous structure."""
    for entry in root:
        locations = entry.findall(SITEMAP_NAMESPACE + "loc")
        if entry.tag != SITEMAP_NAMESPACE + tag or len(locations) != 1:
            failures.append(f"Malformed sitemap {tag} entry")
        for location in locations:
            yield (location.text or "").strip()


def youth_candidates(document, failures):
    """Read youth-labelled detail URLs before country validation."""
    root = ET.fromstring(document)
    if root.tag != SITEMAP_NAMESPACE + "urlset":
        raise ValueError("Expected a complete URL sitemap")
    candidates = {}
    seen = {}
    for full_url in sitemap_locations(root, "url", failures):
        if full_url == f"https://{CAREERS_HOST}/careers?domain=qualcomm.com":
            continue
        try:
            if re.search(r"[\s\x00-\x1f\x7f]", full_url):
                raise ValueError("Invalid whitespace in job URL")
            native_id, slug = detail_identity(full_url)
        except ValueError:
            failures.append("Invalid sitemap job URL")
            continue
        if native_id in seen:
            if seen[native_id] == full_url:
                continue
            failures.append(f"Conflicting URLs for job {native_id}")
        else:
            seen[native_id] = full_url
        if youth_title(unquote(slug).replace("_", " ")):
            candidates[full_url] = native_id
    if not seen:
        raise ValueError("Job sitemap contains no identifiable jobs")
    return candidates, set(seen)


def job_sitemap(index_document, failures):
    """Reject unclassified partitions that could contain jobs."""
    index = ET.fromstring(index_document)
    if index.tag != SITEMAP_NAMESPACE + "sitemapindex":
        raise ValueError("Expected a sitemap index")
    locations = set(sitemap_locations(index, "sitemap", failures))
    jobs = SOURCE_URL.replace("sitemap_index", "sitemap")
    categories = SOURCE_URL.replace("sitemap_index", "sitemap_cat")
    if jobs not in locations:
        raise ValueError("Missing job sitemap")
    if locations != {jobs, categories}:
        failures.append("The published sitemap partition inventory changed")
    return jobs


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate Qualcomm structured field")
        result[key] = value
    return result


class JobPostingMarkup(HTMLParser):
    """Read JSON-LD script elements without executing publisher code."""

    # Treat raw text and scripting-enabled noscript as inert markup.
    CDATA_CONTENT_ELEMENTS = ("script", "style", "title", "noscript",
                              "textarea", "iframe", "xmp", "noembed")

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.fragments = None
        self.postings = []
        self.signatures = set()
        self.noindex = False
        self.template_depth = 0
        self.in_head = True
        self.canonical = None

    def handle_starttag(self, tag, attrs):
        if tag == "template":
            self.template_depth += 1
        if self.template_depth:
            return
        if tag not in {"html", "head", "base", "basefont", "bgsound",
                       "link", "meta", "title", "style", "script",
                       "noscript", "noframes"}:
            self.in_head = False
        fields = dict(attrs)
        if (self.in_head and tag == "link"
                and "canonical" in (fields.get("rel") or "").lower().split()):
            if self.canonical and self.canonical != fields.get("href"):
                raise ValueError("Conflicting canonical URLs")
            self.canonical = fields.get("href")
        name = (fields.get("name") or "").strip().casefold()
        if (self.in_head and tag == "meta"
                and name in {"robots", "youthoppsbot", "youthopps"}):
            content = (fields.get("content") or "").casefold()
            directives = re.split(r"[,\s]+", content)
            if {"none", "noindex"}.intersection(directives):
                self.noindex = True
        mime = (fields.get("type") or "").partition(";")[0].strip().lower()
        if tag == "script" and mime == "application/ld+json":
            self.fragments = []

    def handle_data(self, data):
        if self.fragments is not None:
            self.fragments.append(data)
        elif not self.template_depth and not self.cdata_elem:
            if data.strip(" \t\r\n\f"):
                self.in_head = False

    def handle_entityref(self, name):
        self.handle_data(html.unescape(f"&{name};"))

    def handle_charref(self, name):
        self.handle_data(html.unescape(f"&#{name};"))

    def handle_endtag(self, tag):
        if tag == "template" and self.template_depth:
            self.template_depth -= 1
        if self.template_depth:
            return
        if tag in {"head", "body", "html", "br"}:
            self.in_head = False
        if tag != "script" or self.fragments is None:
            return
        value = json.loads("".join(self.fragments),
                           object_pairs_hook=unique_fields)
        self.fragments = None
        queue = list(value) if isinstance(value, list) else [value]
        while queue:
            node = queue.pop()
            if not isinstance(node, dict):
                continue
            kinds = node.get("@type", [])
            if isinstance(kinds, str):
                kinds = [kinds]
            if not isinstance(kinds, list) or not all(
                    isinstance(kind, str) for kind in kinds):
                raise ValueError("Invalid Qualcomm structured type")
            if {"JobPosting", "https://schema.org/JobPosting",
                    "http://schema.org/JobPosting"}.intersection(kinds):
                signature = json.dumps(node, sort_keys=True, allow_nan=False)
                if signature not in self.signatures:
                    self.signatures.add(signature)
                    self.postings.append(node)
            if "@graph" in node:
                graph = node["@graph"]
                if not isinstance(graph, (list, dict)):
                    raise ValueError("Malformed Qualcomm JSON-LD graph")
                queue.extend(graph if isinstance(graph, list) else [graph])


def posting_countries(posting):
    """Read workplace countries from structured job locations."""
    locations = posting.get("jobLocation", [])
    if isinstance(locations, dict):
        locations = [locations]
    countries = set()
    empty_place = False
    for location in locations:
        address = (location.get("address")
                   if isinstance(location, dict) else None)
        if not isinstance(address, dict):
            raise ValueError("Missing job location address")
        country = address.get("addressCountry")
        if isinstance(country, dict):
            country = country.get("name")
        if country == "" and address == {
                "@type": "PostalAddress",
                "addressCountry": {"@type": "Country", "name": ""},
                "addressLocality": "", "addressRegion": ""}:
            empty_place = True
            continue
        if not isinstance(country, str) or not country.strip():
            raise ValueError("Missing job location country")
        countries.add(country.strip())
    if not countries:
        raise ValueError("Missing job locations")
    if empty_place:
        requirements = posting.get("applicantLocationRequirements")
        if (posting.get("jobLocationType") != "TELECOMMUTE"
                or not isinstance(requirements, list) or not requirements
                or any(not isinstance(rule, dict)
                       or rule.get("@type") != "Country"
                       or not isinstance(rule.get("name"), str)
                       or not re.fullmatch(r"[A-Z]{2}", rule["name"])
                       for rule in requirements)
                or {rule["name"] for rule in requirements} != countries):
            raise ValueError("Ambiguous workplace country in remote job")
    return countries


def detail_identity(url):
    """Match a path segment across UTF-8 URI and IRI representations."""
    native_id, _ = canonical_job(url)
    slug = JOB_PATH.fullmatch(urlsplit(url).path)[2]
    if re.search(r"%(?![0-9A-Fa-f]{2})", slug):
        raise ValueError("Malformed percent escape in Qualcomm job slug")
    # Only non-ASCII UTF-8 encoding can differ. Reserved ASCII delimiters,
    # other percent escapes, query parameters, and native IDs stay distinct.
    def decode_non_ascii(matched):
        raw = bytes.fromhex(matched[0].replace("%", ""))
        try:
            return raw.decode("utf-8", errors="strict")
        except UnicodeDecodeError as error:
            raise ValueError("Invalid UTF-8 in Qualcomm job slug") from error

    normalized = re.sub(r"(?:%[89A-Fa-f][0-9A-Fa-f])+", decode_non_ascii, slug)
    return native_id, normalized


def classify_detail(native_id, original_url, document, headers):
    """Check identity and indexing controls before eligibility."""
    parser = JobPostingMarkup()
    parser.feed(document)
    parser.close()
    identity = detail_identity(original_url)
    if parser.canonical and detail_identity(
            urljoin(original_url, parser.canonical)) != identity:
        raise ValueError(f"Canonical mismatch for {native_id}")
    exclusion = "head-noindex" if parser.noindex else None
    if header_noindex(headers):
        exclusion = "header-noindex"
    if not parser.postings and parser.canonical and exclusion:
        return None, exclusion
    if len(parser.postings) != 1:
        raise ValueError(
            f"Job {native_id} has {len(parser.postings)} distinct postings")
    job = parser.postings[0]
    if (not isinstance(job.get("url"), str)
            or detail_identity(job["url"]) != identity
            or identity[0] != native_id):
        raise ValueError("Detail and sitemap job identities differ")
    if exclusion:
        return None, exclusion
    if job.get("hiringOrganization", {}).get("name") != "Qualcomm":
        raise ValueError("Unexpected employer")
    countries = posting_countries(job)
    if not countries.intersection(
            {"US", "USA", "United States", "United States of America"}):
        return None, "outside-us"
    title = job.get("title")
    if not isinstance(title, str) or not youth_title(title):
        return None, "no-confirmed-youth-role"
    description = job.get("description")
    if not isinstance(description, str) or not description.strip():
        raise ValueError("Missing role and application terms")
    text = html.unescape(re.sub(r"<[^>]*>", " ", description))
    plain = " ".join(text.split())
    if re.search(
            r"\b(?:applications (?:are )?closed|no longer accepting "
            r"applications|this position has been filled)\b", plain, re.I):
        return None, "closed"
    interest = re.search(
        r"expressing interest|not a job posting for a specific project|"
        r"talent (?:community|pool)|future opportunities", plain, re.I)
    program = (
        re.search(r"\b(?:spring|summer|fall|autumn|winter) 20\d\d\b",
                  title, re.I)
        and re.search(r"by applying here|from this application", plain, re.I)
        and re.search(r"currently enrolled|must be available", plain, re.I))
    if interest and not program:
        return None, "potential-registration-only"
    kind = "program-application" if interest else "individual-opening"
    sponsorship = bool(re.search(
        r"not eligible for (?:Qualcomm )?immigration sponsorship", plain, re.I))
    citizenship = bool(re.search(
        r"U\.?S\.? citizenship required|must be (?:a )?U\.?S\.? citizen",
        title + " " + plain, re.I))
    return {"job": job, "kind": kind, "no_sponsorship": sponsorship,
            "us_citizenship_required": citizenship}, kind


def canonical_job(url):
    parts = urlsplit(url)
    if (parts.scheme, parts.netloc, parts.query, parts.fragment) != (
            "https", CAREERS_HOST, "domain=qualcomm.com", ""):
        raise ValueError("Unexpected job URL")
    match = JOB_PATH.fullmatch(urlsplit(url).path)
    if not match:
        raise ValueError("Qualcomm job identity missing")
    return match[1], url


def header_noindex(headers):
    for value in headers.get_all("X-Robots-Tag", []):
        applies = True
        for part in value.lower().split(","):
            agent, colon, content = part.partition(":")
            if colon:
                applies = agent.strip() in ("youthoppsbot", "youthopps", "*")
            if applies and (content if colon else part).strip() in (
                    "none", "noindex"):
                return True
    return False


class Careers(Client):
    """Retain the final URL and inspect error bodies before a paced retry."""

    def _request(self, url, inventory):
        path = urlsplit(url).path
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            limit = self.limiter
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            limit.wait(inventory)
            try:
                try:
                    response = self.opener.open(request, timeout=30)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    if attempt or isinstance(
                            getattr(error, "reason", error), ssl.SSLError):
                        raise
                    continue
                with response:
                    status = response.status
                    headers = response.headers
                    reset = limit.quota_until
                    limit.observe(status, headers)
                    if limit.quota_interval:
                        resets = [reset, limit.quota_until]
                        for prefix in ("RateLimit-", "X-RateLimit-"):
                            value = _integer(headers.get(prefix + "Reset"))
                            if value:
                                resets.append(value if value >= 1_000_000_000
                                              else time.time() + value)
                        policy = headers.get("RateLimit-Policy") or headers.get(
                            "RateLimit-Limit", "")
                        spans = re.findall(r";\s*w\s*=\s*(\d{1,9})", policy)
                        for span in spans:
                            resets.append(time.time() + int(span))
                        limit.quota_until = max(resets)
                    if status == 429:
                        if _retry_delay(headers.get("Retry-After")) is None:
                            wait = 1800 * 2 ** min(limit.strikes - 1, 28)
                            limit.retry_at = max(
                                limit.retry_at,
                                min(253402300798, time.time() + wait))
                        limit.physical_gap = max(limit.physical_gap, 24.4)
                        limit.inventory_gap = max(limit.inventory_gap, 60)
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (401, 403, 451):
                        return status, headers, b""
                    try:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b") or (
                                headers.get("Content-Encoding", "").lower()
                                == "gzip"):
                            body = gzip.decompress(body)
                    except (EOFError, OSError, HTTPException, zlib.error):
                        if status in (429, 404, 410):
                            return status, headers, b""
                        raise
                    if re.search(
                            rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                            rb"verify (?:that )?you are human|"
                            rb"request blocked|"
                            rb"just a moment|checking your browser|"
                            rb"complete (?:the )?captcha)|"
                            rb"<(?:form|div)\b[^>]*\b(?:g-recaptcha|"
                            rb"h-captcha|cf-turnstile)\b",
                            body, re.I):
                        raise Blocked(f"Publisher challenge at {path}")
                    if status == 200:
                        self.final_url = url
                    if attempt or not (status == 429 or 500 <= status < 600):
                        return status, headers, body
                    print(f"HTTP {status}, paced retry")
            finally:
                limit.complete(inventory)
                self.completed = time.time()
                if inventory:
                    limit.inventory_at = self.completed + limit.inventory_gap
                limit.retry_at = max(
                    limit.retry_at, self.completed + max(
                        limit.physical_gap, limit.robots_delay,
                        limit.quota_interval or 0))


def inventory(client, failures):
    client.stage = "inventory /careers/sitemap_index.xml"
    index, _ = client.get(SOURCE_URL, inventory=True)
    client.stage = "inventory /careers/sitemap.xml"
    jobs, _ = client.get(job_sitemap(index, failures), inventory=True)
    candidates, seen = youth_candidates(jobs, failures)
    print(f"Jobs {len(seen)}, candidates {len(candidates)}, "
          f"other titles {len(seen) - len(set(candidates.values()))}")
    return candidates, seen


def get_data(client):
    client.stage = "HTTP access /robots.txt"
    policy = client.check_access()
    client.stage = "robots /robots.txt"
    client.check_robots(policy)
    limit = client.limiter
    limit.retry_at = max(limit.retry_at, client.completed + limit.robots_delay)
    print("Robots delay", limit.robots_delay)
    gaps = []
    candidates, seen = inventory(client, gaps)
    records = []
    counts = Counter()
    other_titles = len(seen) - len(set(candidates.values()))
    if other_titles:
        counts["other titles"] = other_titles
    failures = []
    for url, native_id in candidates.items():
        try:
            client.stage = f"detail /careers/job/{native_id}"
            document, headers = client.get(url)
            if detail_identity(client.final_url) != detail_identity(url):
                raise ValueError("Final URL mismatch")
            parsed, reason = classify_detail(native_id, url, document, headers)
            if parsed:
                records.append((native_id, url, parsed))
            else:
                counts[reason] += 1
            print(native_id, reason)
        except Blocked:
            raise
        except (ValueError, KeyError, TypeError, RuntimeError, OSError,
                HTTPException, EOFError, zlib.error) as error:
            if (str(error).startswith("HTTP 429")
                    or str(error).startswith("Publisher requests deferred")):
                raise
            print(native_id, type(error).__name__, str(error)[:100])
            failures.append(f"{native_id} {type(error).__name__}")
    print(dict(counts))
    closing, closing_ids = inventory(client, gaps)
    if gaps:
        client.stage = "inventory /careers/sitemap.xml"
        raise RuntimeError(f"Unresolved sitemap entries {len(gaps)}. {gaps[0]}")
    if closing != candidates or closing_ids != seen:
        raise ValueError("Job inventory changed during collection")
    if failures:
        client.stage = f"detail /careers/job/{failures[0]}"
        raise RuntimeError(f"Unresolved details {len(failures)}")
    return records, counts


def make_client(*timings):
    client = Careers(SOURCE_URL)
    limit = client.limiter
    limit.physical_gap = 12.2
    limit.inventory_gap = 30
    limit.inventory_at = 0
    apply(limit, *timings)
    limit.collect_until = time.monotonic() + 6 * 3600
    return client
