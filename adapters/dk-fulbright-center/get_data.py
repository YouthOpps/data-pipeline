"""Collect Fulbright Denmark programmes and their application tracks."""

from datetime import datetime, timezone
import gzip
import hashlib
import json
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError, URLError
from urllib.request import Request
import zlib
from zoneinfo import ZoneInfo

from common.http_access import Client, USER_AGENT
from common.rate_limit import _integer, _retry_delay
from common.robots import Blocked

SOURCE_ID = "dk-fulbright-center"
CLOSING_ZONE = ZoneInfo("Europe/Copenhagen")

SOURCE_URL = (
    "https://fulbrightcenter.dk/go-to-the-us/"
    "fulbright-grants-for-danish-students/apply/"
)

WEBSITE_URL = "https://fulbrightcenter.dk/"

LANGUAGE = "en"

PUBLISHER_COUNTRY = "DK"

PUBLISHER_TYPE = "government"

ATTRIBUTION = "Fulbright Denmark — Danish-American Fulbright Commission"


class QuotaExhausted(RuntimeError):
    """Stop the run with the recorded publisher reset."""


class GoneProgramme(RuntimeError):
    """A programme URL returned HTTP 404 or 410."""


class Publisher(Client):
    """Keep completion gaps even with explicit quota headers."""

    def __init__(self):
        super().__init__(WEBSITE_URL)
        self.limiter.physical_gap = 12.2
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        self.limiter.collect_until = float("inf")
        self.job_end = time.time() + 6 * 3600

    def observe(self, status, headers):
        limit = self.limiter
        now = time.time()
        previous = limit.quota_until
        interval = limit.quota_interval if previous > now else None
        limit.observe(status, headers)
        exhausted = False
        resets = [previous, limit.quota_until]
        for prefix in ("RateLimit-", "X-RateLimit-"):
            reset = _integer(headers.get(prefix + "Reset"))
            remaining = _integer(headers.get(prefix + "Remaining"))
            if not reset or remaining is None:
                continue
            until = reset if reset >= 1_000_000_000 else now + reset
            if until > now:
                resets.append(until)
                if remaining == 0:
                    exhausted = True
                    limit.retry_at = max(limit.retry_at, until)
        policy = headers.get("RateLimit-Policy") or headers.get(
            "RateLimit-Limit", ""
        )
        for span in re.findall(r";\s*w\s*=\s*(\d{1,9})", policy):
            resets.append(now + int(span))
        if interval:
            limit.quota_interval = max(interval, limit.quota_interval or 0)
        if limit.quota_interval:
            limit.quota_until = max(resets)
        if status == 429 and _retry_delay(headers.get("Retry-After")) is None:
            delay = 1800 * 2 ** min(limit.strikes - 1, 28)
            limit.retry_at = max(
                limit.retry_at, min(253402300798, now + delay)
            )
        return exhausted

    def _request(self, url, inventory):
        limit = self.limiter
        path = urllib.parse.urlsplit(url).path
        for attempt in range(2):
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            if limit.retry_at + 300 > self.job_end:
                raise RuntimeError(f"Wait exceeds job window at {path}")
            limit.wait(inventory)
            print("GET", path, "attempt", attempt + 1)
            try:
                try:
                    response = self.opener.open(
                        Request(url, headers={"User-Agent": USER_AGENT}),
                        timeout=90,
                    )
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = (error.reason if isinstance(error, URLError)
                              else error)
                    if attempt or isinstance(reason, ssl.SSLError):
                        raise RuntimeError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    exhausted = self.observe(status, headers)
                    if status == 429:
                        limit.physical_gap = max(
                            limit.physical_gap, min(30, limit.physical_gap * 2)
                        )
                        limit.inventory_gap = max(
                            limit.inventory_gap,
                            min(60, limit.inventory_gap * 2),
                        )
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (401, 451) or status == 403 and not exhausted:
                        raise Blocked(f"HTTP {status} at {path}")
                    quota_stop = status == 403 or (status == 429 and attempt == 1)
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError,
                            zlib.error) as error:
                        if quota_stop:
                            raise QuotaExhausted(
                                f"HTTP {status} quota at {path}"
                            ) from error
                        if not attempt and status == 200:
                            continue
                        raise RuntimeError(
                            f"HTTP {status} at {path}: {type(error).__name__}"
                        ) from error
                    if re.search(
                        rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|"
                        rb"request blocked|verify (?:that )?you are human|"
                        rb"checking your browser|just a moment|"
                        rb"attention required|captcha|sign in|log in)",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if status in (403, 429, 503) and re.search(
                        rb"verify (?:that )?you are human|"
                        rb"checking your browser|"
                        rb"complete (?:the )?captcha|human verification",
                        body, re.I,
                    ):
                        raise Blocked(f"Publisher challenge at {path}")
                    if quota_stop:
                        raise QuotaExhausted(f"HTTP {status} quota at {path}")
                    if status in (301, 302, 303, 307, 308) and re.search(
                        r"/(?:wp-login\.php|login|sign-in)(?:[/?]|$)",
                        headers.get("Location", ""), re.I,
                    ):
                        raise Blocked(f"Publisher login at {path}")
                    if status in (404, 410) and programme_path(url):
                        raise GoneProgramme(f"HTTP {status} at {path}")
                    if not attempt and status in (429, 500, 502, 503, 504):
                        continue
                    return status, headers, body
            finally:
                limit.complete(inventory)
                now = time.time()
                limit.retry_at = max(
                    limit.retry_at, now + limit.physical_gap,
                    now + limit.robots_delay,
                    now + (limit.quota_interval or 0),
                )
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap
                print("Completed", datetime.now(timezone.utc).isoformat(),
                      "next", limit.retry_at, "inventory", limit.inventory_at)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style", "noscript"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class PublisherHTML(HTMLParser):
    """Small structural parser retaining the publisher's content boundaries."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.article_closed = False
        self.feed(document)
        self.close()
        if not self.article_closed:
            raise ValueError("Incomplete publisher article")

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in (
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ):
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag != "article":
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                if tag == "article":
                    self.article_closed = True
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag=None, class_name=None):
    return [
        n
        for n in node.walk()
        if (tag is None or n.tag == tag)
        and (
            class_name is None
            or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise ValueError("Expected one " + description)
    return values[0]


def article(root):
    return one(nodes(root, "article"), "complete publisher article")


_LEGACY_KEYS = {
    "fulbright-grants-for-danish-students": "student-grant",
    "fulbright-co-funded": "arts-co-funded",
    "grants-for-scholars": "danish-scholar",
    "fulbright-for-students": "us-student",
    "scholar-grants-all-disciplines": "us-scholar-all-disciplines",
    "fulbright-distinguished-chair-in-american-studies": (
        "us-scholar-distinguished-american-studies"
    ),
    "scholar-grants-community-college": "us-scholar-community-college",
    "fulbright-inter-country-travel-grant": "intercountry-collaborative-visit",
    "book-en-fulbright-forsker": "book-scholar-institutional-lecture",
    "arctic-initiative-iii": "arctic-initiative-iii-2021",
}

_MONTHS = {
    name.lower(): index
    for index, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        1,
    )
}


def own_url(value, base=WEBSITE_URL):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, value))
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.hostname
        not in ("fulbrightcenter.dk", "www.fulbrightcenter.dk")
        or parsed.username
        or parsed.password
        or parsed.query
    ):
        return None
    target = "https://fulbrightcenter.dk" + parsed.path.rstrip("/") + "/"
    try:
        valid_port = parsed.port in (None, 443)
    except ValueError:
        valid_port = False
    if not valid_port or re.search(r"[\s\x00-\x1f\x7f]", parsed.path):
        if programme_path(target):
            raise ValueError("Invalid programme URL")
        return None
    return target


def programme_path(url):
    path = urllib.parse.urlsplit(url).path
    if not path.startswith(
        (
            "/go-to-the-us/",
            "/grantsforamericans/",
            "/scholars/arctic-initiative-iii/",
        )
    ):
        return path in ("/hosts/", "/book-en-fulbright-forsker/")
    if re.search(
        r"/(?:apply|application|alumni|students|other-grants)/$", path
    ):
        return False
    if re.search(
        r"/(?:current|previous)-[^/]*(?:fulbrighter|grantee|recipient)[^/]*/$",
        path,
    ):
        return False
    # Arctic IV requires external IIE material that forbid collection.
    return not re.search(r"/fulbright-arctic-initiative-", path)


def discover_urls(client, failures):
    """Read the entire public WordPress page collection."""
    urls, identifiers = set(), {}
    page, pages = 0, 1
    expected = None
    while page < pages:
        page += 1
        endpoint = WEBSITE_URL + f"wp-json/wp/v2/pages?per_page=100&page={page}"
        label = f"inventory page {page}"
        try:
            document, headers = client.get(endpoint, inventory=True)
            try:
                count = int(headers["X-WP-Total"])
                total = int(headers["X-WP-TotalPages"])
                if page == 1:
                    if not 1 <= total <= count:
                        raise ValueError("Invalid WordPress page totals")
                    expected = count, total
                    pages = total
                if (count, total) != expected:
                    raise ValueError("Changed WordPress page totals")
            except (ValueError, KeyError, TypeError):
                failures[label] = "Invalid or changed WordPress totals"
            items = json.loads(document)
            if not isinstance(items, list) or not items:
                raise ValueError("Incomplete WordPress page inventory")
            print("Inventory", page, "of", pages, len(items), "pages")
            for index, item in enumerate(items, 1):
                row = f"{label} row {index}"
                if not isinstance(item, dict):
                    failures[row] = "Invalid WordPress row"
                    continue
                try:
                    target = own_url(item.get("link"))
                except ValueError:
                    failures[row] = "Invalid WordPress link"
                    continue
                if target and programme_path(target):
                    urls.add(target)
                identifier = item.get("id")
                if not target or type(identifier) is not int or identifier <= 0:
                    failures[row] = "Invalid WordPress ID or link"
                elif identifiers.setdefault(identifier, target) != target:
                    failures[row] = "Conflicting WordPress page links"
        except (Blocked, QuotaExhausted):
            raise
        except (ValueError, RuntimeError, LookupError, OSError,
                HTTPException) as error:
            if client.limiter.retry_at + 300 > client.job_end:
                raise
            print("Unresolved", label, type(error).__name__)
            failures[label] = type(error).__name__
    if not failures and (len(identifiers) != expected[0] or not urls):
        failures["inventory"] = "Incomplete programme inventory"
    return urls


def content_sections(root):
    result = []
    heading, values = "Introduction", []
    for node in article(root).walk():
        if node.tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            if values or heading != "Introduction":
                result.append((heading, " ".join(dict.fromkeys(values))))
            heading, values = node.text(), []
            if re.search(
                r"related grants|read about previous|useful shortcuts|"
                r"explore the universities|meet the co-lead scholars",
                heading,
                re.I,
            ):
                return result
        elif node.tag in ("p", "li"):
            text = node.text()
            if text and "@" not in text:
                values.append(text)
    if values:
        result.append((heading, " ".join(dict.fromkeys(values))))
    return result


def deadline_value(text):
    """Return the normalized cutoff and whether the notice lacks dates."""
    months = "(?:" + "|".join(_MONTHS) + ")"
    matches = list(
        re.finditer(
            rf"\b({months})\s+(\d{{1,2}}),?\s+(20\d{{2}})\b|"
            rf"\b(\d{{1,2}})\s+({months})\s+(20\d{{2}})\b",
            text,
            re.I,
        )
    )
    dates = []
    for match in matches:
        month, day, year = match.group(1, 2, 3)
        if month is None:
            day, month, year = match.group(4, 5, 6)
        value = datetime(int(year), _MONTHS[month.lower()], int(day))
        tail = text[match.end() : match.end() + 65]
        if re.search(r"(?:noon|12[:.]00).*\bCET\b", tail, re.I):
            dates.append(
                value.replace(hour=11, tzinfo=timezone.utc)
                .isoformat(timespec="milliseconds")
                .replace("+00:00", "Z")
            )
        else:
            dates.append(value.date().isoformat())
    deadline = dates[0] if len(set(dates)) == 1 else None
    return deadline, not matches


def source_scope_closed(
    text, checked_at, academic_year
):
    """Require the programme's own closure, preserving unknown reopenings."""
    if not text:
        return False
    # A later or undated reopening announcement prevents a closure inference.
    if re.search(r"\b(?:is|are|now|currently) (?:re)?open\b", text, re.I):
        return False
    current_year = int(checked_at[:4])
    if re.search(
        r"\breopened\b|\bnow accepting\b|\baccepting applications\b",
        text,
        re.I,
    ):
        return False
    for announced in re.split(r"[.!?]", text):
        if not re.search(
            r"\b(?:will|reopens?|opens?|announced)\b", announced, re.I
        ):
            continue
        years = [int(value) for value in re.findall(r"\b20\d{2}\b", announced)]
        if not years or max(years) >= current_year:
            return False
    for sentence in re.split(r"[.!?]", text):
        if re.search(
            r"\b(?:competition|applications?|call) (?:is|are) closed\b",
            sentence,
            re.I,
        ):
            cycles = re.findall(r"20\d{2}/20\d{2}", sentence)
            return not cycles or bool(academic_year in cycles)
    passed = re.search(r"\bdeadline\b([^.!?]*?)\bhas passed\b", text, re.I)
    if not passed:
        return False
    # Do not apply a previous-cycle deadline to a different listed cycle.
    cycles = re.findall(r"20\d{2}/20\d{2}", passed[1])
    if cycles and (not academic_year or academic_year not in cycles):
        return False
    return True


def track_key(url, label):
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    value = label.lower()
    if slug == "fulbright-joint-grants":
        for word, key in (
            ("florida", "joint-florida-poly"),
            ("columbia", "joint-columbia-gsas"),
            ("new york", "joint-nyu-gsas"),
            ("chicago", "joint-chicago-physical-sciences"),
            ("pittsburgh", "joint-pittsburgh-gspia"),
        ):
            if word in value:
                return key
    if slug == "fulbright-schuman":
        prefix = (
            "schuman-incoming-"
            if "/grantsforamericans/" in url
            else "schuman-"
        )
        if "post" in value:
            return prefix + "postdoctoral"
        if "pre" in value or "student" in value:
            return prefix + "pre-doctoral"
        if "educator" in value:
            return prefix + "international-educators"
    if "crown-prince" in slug:
        if "mid-career" in value:
            return "crown-midcareer-mpa"
        if "full master" in value:
            return "crown-full-mpp-mpa"
    if slug == "thanks-to-scandinavia":
        if re.fullmatch(r"(?:\d+\s+)?victor borge music scholarships?", value):
            return "thanks-victor-borge-music"
        if re.fullmatch(
            r"(?:\d+\s+)?scholarships? for a master['’]s degree", value
        ):
            return "thanks-general-degree"
    if "inger-p-davis" in slug:
        country = (
            "danish"
            if "danish" in value
            else "us" if "u.s." in value else None
        )
        role = (
            "student"
            if "student" in value
            else "scholar" if "scholar" in value else None
        )
        if country and role:
            return "inger-" + country + "-" + role
    if slug == "hosts":
        if "digital transformation" in value:
            return "us-scholar-maritime-digital-transformation"
        if "maritime research" in value:
            return "us-scholar-maritime-research-education-development"
    if slug == "fulbright-specialist-grant-program":
        return (
            "specialist-individual-roster-assignment"
            if label == "Specialists"
            else "specialist-institutional-project"
        )
    return _LEGACY_KEYS.get(
        slug,
        url + ("#" + re.sub(r"\W+", "-", value).strip("-") if label else ""),
    )


def variants(url, root, blocks):
    """Discover awards from labelled grant sections."""
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    if (
        slug in ("fulbright-joint-grants", "thanks-to-scandinavia")
        or "inger-p-davis" in slug
    ):
        active, result = False, []
        for heading, text in blocks:
            if re.search(
                r"^Available (?:Grants|Scholarships)$", heading, re.I
            ):
                active = True
            elif heading == "How":
                active = False
            elif active and heading:
                result.append((heading, text))
        if slug == "thanks-to-scandinavia":
            labels = {heading for heading, _ in result}
            result = [
                (heading, "" if text.strip() in labels else text)
                for heading, text in result
            ]
        return result
    if "crown-prince" in slug:
        return [
            (heading, text)
            for heading, text in blocks
            if re.match(r"\d.*scholarship", heading, re.I)
        ]
    if slug == "fulbright-schuman":
        labels = []
        for node in article(root).walk():
            if node.tag not in ("a", "p"):
                continue
            title = node.text()
            if (
                re.fullmatch(
                    r"(?:Scholars|Students)\s*[–-].*Doctoral Research.*|"
                    r"International Educators",
                    title,
                    re.I,
                )
                and title not in labels
            ):
                labels.append(title)
        return [(label, "") for label in labels]
    if slug == "hosts":
        result = []
        for node in nodes(article(root), "p"):
            text = node.text()
            if "Maritime" in text and ":" in text:
                title, facts = text.split(":", 1)
                for label in title.split(" & Maritime"):
                    if label.startswith(" Research"):
                        label = "Maritime" + label
                    result.append((label, facts.strip()))
        return result
    if slug == "fulbright-specialist-grant-program":
        text = " ".join(value for _, value in blocks)
        result = [
            (
                "Host institutions",
                " ".join(
                    value
                    for heading, value in blocks
                    if "Project activities" == heading
                ),
            )
        ]
        eligibility = re.search(r"For specialists:.*?(?=For |$)", text)
        if eligibility:
            result.append(("Specialists", eligibility[0]))
        return result
    return [("", "")]


def parse_programme(url, root, pages, checked):
    blocks = content_sections(root)
    if not blocks:
        raise ValueError("Missing programme content: " + url)
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    if slug in (
        "go-to-the-us",
        "grantsforamericans",
        "fulbright-for-scholars",
    ):
        return []
    if not any(
        re.search(
            r"Academic year|Deadline|Eligibility|Available Grants|"
            r"Who can apply",
            key,
            re.I,
        )
        for key, _ in blocks
    ) and slug not in ("hosts", "book-en-fulbright-forsker"):
        raise ValueError(
            "Programme lacks recognizable award fields: " + url
        )
    page_titles = nodes(root, "title")
    title = page_titles[0].text() if page_titles else blocks[0][0]
    title = re.split(r"\s+[–|-]\s+Fulbright", title)[0].strip()
    if not title:
        raise ValueError("Programme title missing")
    fields = {heading: text for heading, text in blocks}
    deadlines = " ".join(value for key, value in blocks if "Deadline" in key)
    evidence = [ATTRIBUTION, url]
    # Follow shared application routes for dates.
    if re.search(
        r"follow.*deadline.*Core Fulbright Student Grant", deadlines, re.I
    ):
        # Some publisher links use an obsolete alias.
        candidates = [
            candidate
            for candidate in pages
            if track_key(candidate, "") == "student-grant"
        ]
        if not candidates:
            for link in nodes(article(root), "a"):
                if link.text() != "Core Fulbright Student Grant":
                    continue
                target = own_url(link.attrs.get("href", ""), url)
                if target:
                    candidates.append(target)
        if len(set(candidates)) != 1 or candidates[0] not in pages:
            raise ValueError("Missing linked student grant deadline")
        if candidates:
            target = candidates[0]
            parent = content_sections(pages[target])
            deadlines = " ".join(
                value for key, value in parent if "Deadline" in key
            )
            evidence.append(target)
    variants_found = variants(url, root, blocks)
    if not variants_found:
        raise ValueError("No funding tracks in programme: " + url)
    results = []
    for label, facts in variants_found:
        hosts = ["US"] if "/go-to-the-us/" in url else ["DK"]
        if (
            "arctic" in slug
            or "schuman" in slug
            and "/grantsforamericans/" in url
        ):
            hosts = []
        if "inger-p-davis" in slug:
            hosts = ["US"] if "Danish" in label else ["DK"]
        institutional = (
            slug == "fulbright-specialist-grant-program"
            and label == "Host institutions"
        )
        category = (
            "grants"
            if institutional or "inter-country" in slug
            else "scholarships"
        )
        kind = "institutional-grant" if institutional else "opportunity"
        if slug == "book-en-fulbright-forsker":
            category, kind = "training", "programme-overview"
        record = make_record(
            title + (" - " + label if label else ""),
            url,
            [category],
            checked,
            kind=kind,
            host_countries=hosts,
            method="publisher-html",
            evidence=evidence,
        )
        record["id"] = hashlib.sha256(
            f"{SOURCE_ID}|{track_key(url, label)}".encode()
        ).hexdigest()[:24]
        relevant_deadlines = deadlines
        if "inger-p-davis" in slug:
            relevant_deadlines = fields.get(
                (
                    "Deadline for Danes"
                    if "Danish" in label
                    else "Deadline for Americans"
                ),
                "",
            )
        record["deadline"], undated = deadline_value(relevant_deadlines)
        if record["deadline"]:
            deadline = record["deadline"]
            if len(deadline) > 10:
                record["status"] = "open" if deadline >= checked else "expired"
            else:
                today = datetime.fromisoformat(checked).astimezone(
                    CLOSING_ZONE
                ).date()
                if deadline < today.isoformat():
                    record["status"] = "expired"
        eligibility = " ".join(
            value.strip()
            for key, value in blocks
            if re.search(
                r"eligib|Requirements|Citizenship|Who can apply", key, re.I
            )
        ).strip().rstrip(".").strip()
        if institutional:
            own_eligibility = re.search(
                r"For host institutions:\s*(.*?)(?=For a complete|$)",
                eligibility, re.I,
            )
            eligibility = own_eligibility[1].strip() if own_eligibility else ""
        if label == "Specialists":
            eligibility = facts.removeprefix("For specialists:").strip()
            facts = ""
        if slug == "book-en-fulbright-forsker":
            record["language"] = "da"
        if slug == "hosts":
            record["summary_language"] = "da"
        incoming = (
            slug == "fulbright-schuman" and "/grantsforamericans/" in url
        )
        if incoming:
            audience = "students" if "Students" in label else "scholars"
            if re.fullmatch(
                r"American students and professionals\.?", eligibility
            ):
                eligibility = (
                    "American students" if audience == "students"
                    else "American professionals"
                )
        if not institutional:
            if re.search(r"\bDK Citizens\b", title, re.I) or re.search(
                r"must have Danish citizenship|"
                r"Students with Danish citizenship",
                eligibility,
                re.I,
            ):
                record["eligible_countries"] = ["DK"]
            elif re.search(
                r"(?:must be|be a|for) (?:U\.S\.|US|American) citizen",
                eligibility,
                re.I,
            ):
                record["eligible_countries"] = ["US"]
        pieces = []
        cycle = fields.get("Academic year")
        if cycle:
            years = re.findall(r"20[0-9]{2}", cycle)
            if years and max(years) < checked[:4]:
                pieces.append(
                    f"Historical terms ({cycle}). Current cycle unverified."
                )
            else:
                pieces.append("Academic year: " + cycle.rstrip(".") + ".")
        if facts:
            if "inger-p-davis" in slug:
                amount = re.match(r".*?DKK [0-9,.]+", facts)
                if amount:
                    facts = amount[0].rstrip(".")
            pieces.append("Award: " + excerpt(facts, 210))
        for heading in ("Amount", "Benefits", "Duration"):
            if heading in fields and not (facts and heading == "Amount"):
                value = fields[heading]
                if incoming:
                    value = schuman_terms(value, audience)
                    if not value:
                        continue
                elif slug == "fulbright-schuman" and heading == "Benefits":
                    if "Students" in label:
                        value = re.split(r"Scholars:", value)[0]
                    elif "Scholars" in label:
                        value = value.partition("Scholars:")[2] or value
                    else:
                        continue
                pieces.append(heading + ": " + excerpt(value, 170))
        if relevant_deadlines:
            pieces.append("Deadline: " + excerpt(relevant_deadlines, 130))
        if slug == "fulbright-for-students":
            # The audience precedes the general selection criteria.
            audience = re.match(r"U\.S\.\s+students\b", eligibility, re.I)
            if audience:
                eligibility = audience[0]
                if re.search(r"graduate and PhD-students", fields.get(
                    "Eligibility", ""
                ), re.I):
                    eligibility = "U.S. graduate and PhD students"
        if slug == "fulbright-grants-for-danish-students":
            eligibility = eligibility.removeprefix("Purpose ").strip()
            degree = re.search(
                r"study at (Master or Ph\.D\. level)", eligibility, re.I
            )
            if degree and "DK Citizens" in title:
                eligibility = (
                    "Danish citizenship required. Applicants must plan to "
                    f"study at {degree[1]}."
                )
        eligibility = re.sub(
            r"\s*\(see (?:eligibility )?below\)|\s*\(see eligibility\)",
            "", eligibility, flags=re.I,
        ).strip()
        eligibility = re.sub(
            r",\s*which is detailed here\s*(?=\.|$)", "", eligibility,
            flags=re.I,
        )
        if eligibility.strip(" ."):
            pieces.append("Eligibility: " + excerpt(eligibility, 180))
        if not pieces:
            pieces = [next((value for _, value in blocks if value), "")]
        record["summary"] = excerpt(" ".join(pieces), 590)
        if not record["summary"].strip("."):
            raise ValueError(f"Missing award description at {url}")
        if source_scope_closed(
            relevant_deadlines, checked, fields.get("Academic year", ""),
        ):
            record["status"] = "expired"
        results.append((record, undated))
    return results


def schuman_terms(value, audience):
    """Keep the named track and any shared travel allowance."""
    if not re.search(r"students?.*scholars?|scholars?.*students?", value, re.I):
        return value
    monthly = re.search(
        rf"(EUR\s*[\d,.]+)\s+for {audience}\b", value, re.I
    )
    if monthly:
        travel = re.search(r"\+\s*([^+]*travel stipend.*)", value, re.I)
        shared = " + " + travel[1] if travel else ""
        return "Monthly stipend of " + monthly[1] + shared
    period = re.search(
        rf"{audience}:\s*(.*?)(?=\s+(?:Students|Scholars):|$)",
        value, re.I,
    )
    return period[1] if period else ""


def excerpt(text, size):
    text = text.strip().rstrip(".")
    if len(text) > size:
        text = text[:size].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    if re.search(
        r"\b(?:for|to|and|or|the|of|with|in|may|cannot)…$", text, re.I
    ):
        # Keep the last complete sentence, skipping initials and abbreviations.
        boundaries = re.finditer(r"(?<!\b[A-Za-z])[.!?]\s+", text)
        end = max((match.start() for match in boundaries), default=-1)
        if end >= 0:
            return text[:end + 1]
    return text if text.endswith(("…", "!", "?")) else text + "."


def read_pages(client, urls, failures):
    pages, pending, gone = {}, sorted(urls), set()
    while pending:
        url = pending.pop(0)
        if url in pages or url in failures or url in gone:
            continue
        try:
            document, _ = client.get(url)
            root = PublisherHTML(document).root
            content = article(root)
            if not content.text():
                raise ValueError("Empty article")
        except (Blocked, QuotaExhausted):
            raise
        except GoneProgramme as error:
            if url in urls:
                failures[url] = str(error)
            else:
                print("Gone linked programme", url, error)
                gone.add(url)
            continue
        except (ValueError, RuntimeError, LookupError, OSError,
                HTTPException) as error:
            if client.limiter.retry_at + 300 > client.job_end:
                raise
            print("Unresolved", url, type(error).__name__)
            failures[url] = type(error).__name__
            continue
        pages[url] = root
        for link in nodes(content, "a"):
            try:
                target = own_url(link.attrs.get("href", ""), url)
            except ValueError:
                failures[url] = "Malformed article link"
                continue
            if target and programme_path(target) and target not in pages:
                pending.append(target)
    if failures:
        url, cause = next(iter(failures.items()))
        raise RuntimeError(f"Unresolved {url}: {cause}")
    return pages


def get_data(client):
    failures = {}
    urls = discover_urls(client, failures)
    return read_pages(client, urls, failures)


def make_record(
    title,
    url,
    categories,
    now,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    return {
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": LANGUAGE,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }
