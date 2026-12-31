"""Collect the complete public Youth for Europe inventory."""

from contextlib import contextmanager, suppress
import datetime
import gzip
import html
import html.parser
from http.client import HTTPException
import json
import math
import re
import time
from urllib.error import HTTPError
import urllib.parse
from urllib.request import Request
import zlib

from common.http_access import Client, USER_AGENT
from common import rate_limit
from common.robots import Blocked


SOURCE_ID = "youth-for-europe"
SOURCE_URL = "https://youthforeurope.eu/explore/?type=general&sort=latest"
WEBSITE_URL = "https://youthforeurope.eu/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = None
PUBLISHER_TYPE = "aggregator"
ATTRIBUTION = "Youth for Europe / Associazione Joint"


def utc_now():
    return (datetime.datetime.now(datetime.timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z"))


def make_record(
    title,
    url,
    categories,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    """Build the public record envelope with factual source provenance."""
    now = utc_now()
    return {
        "id": None,
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "attribution": ATTRIBUTION,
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


PHYSICAL_GAP = 12.2
INVENTORY_GAP = 30


@contextmanager
def closing_response(response):
    """Keep the response decision even if closing the connection fails."""
    try:
        yield
    finally:
        with suppress(OSError, HTTPException):
            response.close()


class Publisher(Client):
    """Retry transient requests within the publisher budget."""

    def __init__(self, website):
        super().__init__(website)
        self.limiter.physical_gap = PHYSICAL_GAP
        self.limiter.inventory_gap = INVENTORY_GAP
        self.limiter.inventory_at = 0
        self.first_status = None

    def get(self, url, inventory=False):
        self.first_status = None
        return super().get(url, inventory)

    def _request(self, url, inventory):
        request = Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(2):
            if inventory:
                self.limiter.retry_at = max(
                    self.limiter.retry_at, self.limiter.inventory_at)
            self.limiter.wait(inventory, timeout=90)
            response = None
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                with closing_response(response):
                    if self.first_status is None:
                        self.first_status = response.status
                    previous_reset = self.limiter.quota_until
                    self.limiter.observe(response.status, response.headers)
                    self.limiter.quota_until = max(previous_reset, self.limiter.quota_until)
                    if response.status == 429:
                        retry = response.headers.get("Retry-After")
                        if rate_limit._retry_delay(retry) is None:
                            # Saturate only at the largest representable UTC date.
                            ceiling = datetime.datetime.max.replace(
                                tzinfo=datetime.timezone.utc, microsecond=0).timestamp()
                            exponent = min(self.limiter.strikes - 1,
                                           math.ceil(math.log2(ceiling / 1800)))
                            delay = 1800 * 2 ** exponent
                            self.limiter.retry_at = max(
                                self.limiter.retry_at, min(ceiling, time.time() + delay))
                        if self.limiter.physical_gap < 64 * PHYSICAL_GAP:
                            self.limiter.physical_gap = min(
                                64 * PHYSICAL_GAP, self.limiter.physical_gap * 2)
                        if self.limiter.inventory_gap < 64 * INVENTORY_GAP:
                            self.limiter.inventory_gap = min(
                                64 * INVENTORY_GAP, self.limiter.inventory_gap * 2)
                    if response.headers.get("cf-mitigated") == "challenge":
                        raise Blocked("Publisher challenge at " + urllib.parse.urlsplit(url).path)
                    if response.status in (401, 403, 451):
                        return response.status, response.headers, b""
                    data = response.read()
                    if (data.startswith(b"\x1f\x8b")
                            or response.headers.get("Content-Encoding") == "gzip"):
                        try:
                            data = gzip.decompress(data)
                        except zlib.error as error:
                            raise gzip.BadGzipFile("Invalid gzip stream") from error
                    if re.search(
                            rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request blocked|"
                            rb"verify (?:that )?you are human|checking your browser|"
                            rb"just a moment|log in|login|sign in)\b", data, re.I):
                        raise Blocked("Publisher challenge at " + urllib.parse.urlsplit(url).path)
                    if (not attempt and response.status in (500, 502, 503, 504)
                            and not re.search(rb"access denied|verify you are human", data, re.I)):
                        continue
                    return response.status, response.headers, data
            except (OSError, HTTPException, EOFError) as error:
                if response is not None and response.status == 429:
                    return response.status, response.headers, b""
                if attempt or (response is not None and response.status not in (
                        200, 500, 502, 503, 504)):
                    raise RuntimeError(
                        f"{urllib.parse.urlsplit(url).path}: {type(error).__name__}"
                    ) from error
            finally:
                self.limiter.complete(inventory)
                gap = max(self.limiter.physical_gap, self.limiter.robots_delay,
                          self.limiter.quota_interval or 0)
                now = time.time()
                if inventory:
                    self.limiter.inventory_at = now + self.limiter.inventory_gap
                self.limiter.retry_at = max(self.limiter.retry_at, now + gap)


class Element:
    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []

    def text(self):
        return " ".join(
            child.text() if isinstance(child, Element) else child
            for child in self.children)

    def find(self, predicate):
        result = [self] if predicate(self) else []
        for child in self.children:
            if isinstance(child, Element):
                result.extend(child.find(predicate))
        return result


class PublicHtml(html.parser.HTMLParser):
    """Parse publisher markup without executing JavaScript or loading assets."""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.root = Element("root")
        self.stack = [self.root]
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in ("area", "base", "br", "col", "embed", "hr", "img",
                       "input", "link", "meta", "param", "source",
                       "track", "wbr"):
            self.stack.append(node)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def clean_text(value):
    return " ".join(html.unescape(value).split())


def explore_page(client, page, errors, window):
    """Read a native server-rendered browse page and its inventory counts."""
    kind = "general"
    query = urllib.parse.urlencode({"type": kind, "sort": "latest", "pg": page})
    url = WEBSITE_URL + "explore/?" + query
    document, _ = client.get(url, inventory=True)
    window.check()
    tree = PublicHtml(document).root
    scripts = tree.find(
        lambda node: node.tag == "script" and
        node.attrs.get("id") == "case27-explore-configuration")
    if not scripts:
        # Some templates omit the script ID but still embed the native results.
        scripts = tree.find(lambda node: node.tag == "script" and
                            "prefetched_results" in node.text() and
                            "ListingTypes" in node.text())
    if len(scripts) != 1:
        raise ValueError(f"Missing or ambiguous Explore inventory on page {page}")
    config = json.loads(scripts[0].text())
    types = config.get("ListingTypes") if isinstance(config, dict) else None
    listing = types.get(kind) if isinstance(types, dict) else None
    filters = listing.get("filters") if isinstance(listing, dict) else None
    if (not isinstance(filters, dict) or config.get("ActiveListingType") != kind
            or filters.get("page") != page - 1):
        raise ValueError("Publisher did not honor native browse pagination")
    if listing.get("is_global") is not True:
        raise ValueError(
            "Native browse no longer covers all opportunity types")
    result = listing.get("prefetched_results")
    if not isinstance(result, dict):
        raise ValueError("Native browse did not provide complete results")
    for field in ("found_posts", "max_num_pages", "posts_per_page"):
        if type(result.get(field)) is not int or result[field] < 0:
            raise ValueError("Missing or invalid native inventory count")
    if not result["posts_per_page"]:
        raise ValueError("Invalid native inventory page size")
    markup = result.get("html")
    if not isinstance(markup, str):
        errors.append(f"Explore page {page}: missing card markup")
        return result, {}
    cards = PublicHtml(markup).root.find(
        lambda node: "listing-preview" in (node.attrs.get("class") or "").split())
    if not cards and not result["found_posts"] and not re.search(
            r"no (?:results|listings|opportunities|projects)", result.get("html", ""), re.I):
        errors.append(f"Explore page {page}: unconfirmed empty inventory")
    if (type(result.get("page_post_count")) is not int
            or len(cards) != result["page_post_count"]):
        errors.append(f"Explore page {page}: card count mismatch")
    parsed = {}
    for card in cards:
        window.check()
        match = re.fullmatch(r"listing-id-(\d+)", card.attrs.get("data-id") or "")
        titles = card.find(lambda node: "listing-preview-title" in
                           (node.attrs.get("class") or "").split())
        links = card.find(lambda node: node.tag == "a" and
                          (node.attrs.get("href") or "").startswith(
                              WEBSITE_URL + "project/"))
        if not match or len(titles) != 1 or not links:
            errors.append(f"Explore page {page}: incomplete opportunity card")
            if match:
                parsed[match[1]] = None
            continue
        identifier = match[1]
        title = clean_text(titles[0].text())
        url = links[0].attrs["href"]
        kinds = [value[5:] for value in card.attrs.get("class", "").split()
                 if value.startswith("type-")]
        if identifier in parsed:
            parsed[identifier] = None
            errors.append(f"Explore page {page}: duplicate ID {identifier}")
            continue
        if (not title or len(kinds) != 1 or
                any(link.attrs["href"] != url for link in links)):
            errors.append(f"Explore page {page}: inconsistent card {identifier}")
            parsed[identifier] = None
            continue
        parsed[identifier] = {"title": title, "url": url, "type": kinds[0]}
    return result, parsed


def verified_badge_image(node):
    """Recognize a verification image without loading its asset."""
    return (isinstance(node, Element) and node.tag == "img"
            and "verified-listing" in node.attrs.get("class", "").split()
            and node.attrs.get("alt") == "Verified listing")


def verified_heading_badge(node):
    """Recognize the publisher's decorative verification control."""
    if (not isinstance(node, Element) or node.tag != "span"
            or not {"verified-badge", "tooltip-element"} <=
                set(node.attrs.get("class", "").split())):
        return False
    children = [child for child in node.children
                if isinstance(child, Element) or child.strip()]
    if len(children) not in (2, 3) or not all(isinstance(child, Element) for child in children):
        return False
    image, *fallback, tooltip = children
    if (not verified_badge_image(image) or tooltip.tag != "span"
            or "tooltip-container" not in tooltip.attrs.get("class", "").split()
            or clean_text(tooltip.text()) != "Verified listing"):
        return False
    if not fallback:
        return True
    noscript = fallback[0]
    if noscript.tag != "noscript":
        return False
    content = [child for child in noscript.children
               if isinstance(child, Element) or child.strip()]
    lazy_source = image.attrs.get("data-lazy-src")
    return (len(content) == 1 and verified_badge_image(content[0])
            and bool(lazy_source)
            and (image.attrs.get("src") or "").startswith("data:image/")
            and content[0].attrs.get("src") == lazy_source)


def detail_heading_text(heading, body_classes):
    """Include all heading text except one corroborated verification badge."""
    badges = [child for child in heading.children if verified_heading_badge(child)]
    if "c27-verified" not in body_classes or len(badges) != 1:
        return clean_text(heading.text())
    return clean_text(" ".join(
        child.text() if isinstance(child, Element) else child
        for child in heading.children if child is not badges[0]
    ))


def detail_record(identifier, card, document):
    """Normalize factual labeled fields from the actual publisher detail."""
    tree = PublicHtml(document).root
    bodies = tree.find(lambda node: node.tag == "body")
    if len(bodies) != 1:
        raise ValueError("Opportunity detail identity/type mismatch")
    body_classes = bodies[0].attrs.get("class", "").split()
    if ("postid-" + identifier not in body_classes
            or "type-" + card["type"] not in body_classes):
        raise ValueError("Opportunity detail identity/type mismatch")
    headings = tree.find(lambda node: node.tag == "h1" and
                         "case27-primary-text" in
                         node.attrs.get("class", "").split())
    if len(headings) != 1 or detail_heading_text(headings[0], body_classes) != card["title"]:
        raise ValueError("Opportunity detail title differs from native card")
    links = tree.find(lambda node: node.tag == "link" and
                     node.attrs.get("rel") == "canonical")
    if len(links) != 1 or links[0].attrs.get("href") != card["url"]:
        raise ValueError("Opportunity canonical URL changed")
    blocks = tree.find(lambda node: any(
        value.startswith("block-field-")
        for value in node.attrs.get("class", "").split()))
    fields = {}
    for block in blocks:
        names = [value.removeprefix("block-field-") for value in
                 block.attrs.get("class", "").split()
                 if value.startswith("block-field-")]
        for name in names:
            if name in fields:
                if name == "job_description":
                    continue
                raise ValueError("Duplicate labeled opportunity field")
            fields[name] = block
    if "job_description" not in fields:
        raise ValueError("Opportunity detail has no description field")
    categories = {
        "evs-project": "volunteering",
        "volunteering-try": "volunteering",
        "stage": "internships",
        "youth-exchange": "training",
        "training-course": "training",
        "job": "jobs",
        "au-pair": "jobs",
    }
    category = categories.get(card["type"], "other")
    description = clean_text(fields["job_description"].text())
    teaching = re.search(r"\bvolunteer English teaching\b", description, re.I)
    internship = re.search(r"\binternship\b", card["title"], re.I)
    if internship:
        category = "internships"
    record = make_record(card["title"], card["url"], [category],
                         method="publisher-native-listing-type",
                         evidence=["Native listing type: " + card["type"],
                                   "Publisher detail: " + card["url"]])
    record["id"] = SOURCE_ID + "-" + identifier
    if internship:
        record["classification"]["evidence"].append("Internship in publisher title")
        if teaching:
            record["categories"].append("volunteering")
    scripts = tree.find(lambda node: node.tag == "script" and
                        node.attrs.get("type") == "application/ld+json")
    pages = []
    for script in scripts:
        try:
            data = json.loads(script.text())
        except json.JSONDecodeError:
            continue
        if not isinstance(data, dict):
            continue
        pages.extend(value for value in data.get("@graph", [])
                     if isinstance(value, dict) and value.get("@type") == "WebPage" and
                     value.get("url") == card["url"])
    if len(pages) == 1:
        record["published_at"] = pages[0].get("datePublished")
    closing = fields.get("application-closing-date")
    if closing:
        dates = closing.find(lambda node: node.tag == "span")
        values = list(dict.fromkeys(clean_text(node.text()) for node in dates
                                   if clean_text(node.text())))
        # Multiple dates/ranges or unzoned times are ambiguous, not expired.
        if len(values) == 1 and re.fullmatch(r"\d{2}/\d{2}/\d{4}", values[0]):
            try:
                date = datetime.datetime.strptime(values[0], "%d/%m/%Y").date()
            except ValueError as error:
                raise ValueError(
                    "Invalid publisher application closing date") from error
            record["deadline"] = date.isoformat()
            record["classification"]["evidence"].append(
                "Application Closing Date (day/month/year): " + values[0])
        elif len(values) == 1 and re.fullmatch(
                r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?"
                r"(?:Z|[+-]\d{2}:\d{2})", values[0]):
            instant = datetime.datetime.fromisoformat(values[0])
            record["deadline"] = instant.isoformat()
            record["classification"]["evidence"].append(
                "Application Closing Date: " + values[0])
    location = fields.get("job_location")
    if location:
        addresses = location.find(lambda node: node.tag == "p")
        values = list(dict.fromkeys(
            clean_text(node.text()) for node in addresses
            if clean_text(node.text())))
        if values:
            record["location"] = "; ".join(values)
            # Match explicit country names in labeled locations only.
            countries = {
                "argentina": "AR", "india": "IN", "indonesia": "ID", "greece": "GR",
                "united kingdom": "GB", "polynésie française": "PF",
                "french polynesia": "PF", "italy": "IT", "france": "FR",
                "germany": "DE", "spain": "ES", "portugal": "PT",
            }
            if not re.search(r"\bremote\b", card["title"], re.I):
                record["host_countries"] = sorted({
                    code for address in values
                    for country, code in countries.items()
                    if re.search(r"(?:^|,)\s*" + re.escape(country) + r"\s*$",
                                 address, re.I)})
    summary = []
    if teaching and re.search(r"\bSpanish (?:language|study|classes)\b", description, re.I):
        summary.append("The placement combines volunteer English teaching with Spanish study.")
    if record["location"]:
        summary.append(f"Location: {record['location']}.")
    for label, field in (("Starts", "starting-date"), ("Ends", "ending-date")):
        if field in fields:
            value = re.search(r"\b\d{2}/\d{2}/\d{4}\b", fields[field].text())
            if value:
                date = datetime.datetime.strptime(value.group(), "%d/%m/%Y").date()
                summary.append(f"{label} {date.isoformat()}.")
    if record["deadline"]:
        summary.append(f"Applications close {record['deadline']}.")
    record["summary"] = " ".join(summary)
    profile = fields.get("volunteer-profile") or fields.get("job-profile")
    if profile and re.search(
            r"\b(?:must be|require[ds]?)\b[^.]{0,80}\bEU citizen(?:ship)?\b",
            clean_text(profile.text()), re.I):
        record["eligible_countries"] = [
            "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI",
            "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT", "LU",
            "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"]
        record["classification"]["evidence"].append(
            "Volunteer Profile explicitly requires EU Citizen (EU-27)")
    return record


def check_scan_error(error):
    if (isinstance(error, (Blocked, rate_limit.CollectionStopped))
            or str(error).startswith("HTTP 429")):
        raise error


def browse_inventory(client, errors, window):
    cards = {}
    expected = None
    page = pages = 1
    while page <= pages:
        window.check()
        try:
            try:
                result, more = explore_page(client, page, errors, window)
            except ValueError as error:
                if not str(error).startswith(
                        "Missing or ambiguous Explore inventory"):
                    raise
                result, more = explore_page(client, page, errors, window)
            total = result["found_posts"]
            size = result["posts_per_page"]
            count = result["max_num_pages"]
            if count != (total + size - 1) // size:
                errors.append("Inconsistent Explore pagination")
            if page == 1:
                expected = total, size, count
                pages = count
            if expected != (total, size, count):
                errors.append("Explore totals changed during pagination")
            for identifier, card in more.items():
                if identifier in cards:
                    errors.append(f"Explore page {page}: duplicate ID {identifier}")
                    card = None
                cards[identifier] = card
            print(f"Explore page {page}/{pages}: {len(more)} cards", flush=True)
        except (ValueError, RuntimeError, LookupError, TypeError,
                OverflowError, RecursionError) as error:
            check_scan_error(error)
            errors.append(f"Explore page {page}: {error}")
        page += 1
    if expected and len(cards) != expected[0]:
        errors.append("Incomplete Explore inventory")
    return cards


def get_data(client, previous, window, records, errors):
    """Keep verified details in the caller's accumulator on interruption."""
    prior = {row["id"]: row for row in previous}
    cards = browse_inventory(client, errors, window)
    for identifier, card in cards.items():
        window.check()
        if card is None:
            continue
        key = SOURCE_ID + "-" + identifier
        try:
            document, _ = client.get(card["url"])
            window.check()
            records[key] = detail_record(identifier, card, document)
        except (ValueError, RuntimeError, LookupError, TypeError,
                OverflowError, RecursionError) as error:
            check_scan_error(error)
            path = urllib.parse.urlsplit(card["url"]).path
            if (client.first_status == 410
                    and str(error) == f"HTTP 410 at {path}"):
                print(f"Removed project {identifier}: {error}", flush=True)
                old = prior.get(key)
                if old:
                    if (old.get("url") == card["url"]
                            and old.get("title") == card["title"]):
                        records[key] = {"id": key, "status": "closed"}
                    else:
                        errors.append(f"{identifier}: conflicting closure")
                continue
            print(f"Project {identifier}: {error}", flush=True)
            errors.append(f"{identifier} at {path}: {error}")
    if errors:
        return
    closing = browse_inventory(client, errors, window)
    if closing != cards:
        errors.append("Explore inventory changed during collection")
        for identifier, card in closing.items():
            window.check()
            if identifier in cards and cards[identifier] != card:
                records.pop(SOURCE_ID + "-" + identifier, None)
    window.check()
