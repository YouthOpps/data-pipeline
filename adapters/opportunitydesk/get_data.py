"""Read the RSS window and the full archive advertised by Opportunity Desk."""

from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html
from html.parser import HTMLParser
import json
import re
import time
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

SOURCE = "opportunitydesk"
WEBSITE = "https://opportunitydesk.org/"
ENTRY = WEBSITE + "feed/"
API_REL = "https://api.w.org/"
EDITORIAL = {"our blog", "blog", "general tips", "how-to", "success stories",
             "young person of the month"}


def _text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def _url(value):
    if not value:
        raise ValueError("Missing publisher link")
    parts = urlsplit(urljoin(WEBSITE, value.strip()))
    if parts.netloc != urlsplit(WEBSITE).netloc or parts.scheme != "https":
        raise ValueError("Expected a public HTTPS link on Opportunity Desk")
    return parts._replace(fragment="").geturl()


def _rss(body):
    channel = ElementTree.fromstring(body).find("channel")
    if channel is None:
        raise ValueError("Unreadable Opportunity Desk feed")
    articles = {}
    for item in channel.findall("item"):
        url = _url(item.findtext("link"))
        articles[url.rstrip("/")] = {
            "url": url, "title": _text(item.findtext("title")),
            "tags": [_text(node.text) for node in item.findall("category") if node.text],
            "published": item.findtext("pubDate"),
        }
    print(f"RSS lists {len(articles)} distinct links", flush=True)
    return articles


class _Discovery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = None
        self.sitemaps = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "link" and API_REL in (values.get("rel") or "").split():
            self.root = values.get("href")
        if tag == "link" and "sitemap" in (values.get("rel") or "").split():
            self.sitemaps.append(values.get("href"))


def _api_header(headers):
    for value in headers.get_all("Link", []):
        for url, params in re.findall(r"<([^>]+)>([^,]*)", value):
            if re.search(r'\brel\s*=\s*["\']?https://api\.w\.org/["\']?(?:\s|;|$)', params, re.I):
                return url
    return None


def _discover(client, feed_headers, feed, sitemaps):
    root = _api_header(feed_headers)
    # WordPress exposes its REST index in the HTML head or the HTTP Link field.
    for url in (WEBSITE, next(iter(feed.values()))["url"] if feed else None):
        if root or not url:
            break
        body, headers = client.get(url)
        links = _Discovery()
        links.feed(body)
        sitemaps.extend(links.sitemaps)
        root = _api_header(headers) or links.root
    if not root:
        return {}
    root = _url(root)
    try:
        body, _ = client.get(root)
        index = json.loads(body)
        routes = index.get("routes", {}) if isinstance(index, dict) else {}
    except json.JSONDecodeError:
        return {}
    except RuntimeError as error:
        if str(error).startswith(("HTTP 404 ", "HTTP 410 ")):
            return {}
        raise
    endpoints = {}
    for name in ("posts", "categories"):
        path = "/wp/v2/" + name
        route = routes.get(path, {})
        if "GET" not in route.get("methods", ()):
            continue
        links = route.get("_links", {}).get("self", [])
        if links:
            endpoints[name] = _url(links[0]["href"])
        else:
            parts = urlsplit(root)
            if "rest_route" in dict(parse_qsl(parts.query)):
                endpoints[name] = parts._replace(query=urlencode({"rest_route": path})).geturl()
            elif not parts.query:
                endpoints[name] = root.rstrip("/") + path
    if "posts" not in endpoints:
        return {}
    print("Discovered public posts route " + urlsplit(endpoints["posts"]).path, flush=True)
    return endpoints


def _post_map(url):
    return re.search(r"/(?:posts?-sitemap(?:-?\d+)?|wp-sitemap-posts-post-\d+)\.xml(?:\.gz)?$",
                     urlsplit(url).path, re.I)


def _sitemap_urls(client, sitemaps):
    """Follow advertised post maps only. Never infer numbered siblings."""
    roots = [_url(link) for link in sitemaps if link]
    pending = [link for link in roots if _post_map(link)] or roots
    seen = set()
    articles = {}
    while pending:
        url = pending.pop(0)
        if url in seen:
            continue
        seen.add(url)
        body, _ = client.get(url, inventory=True)
        root = ElementTree.fromstring(body)
        if root.tag.split("}")[-1] == "sitemapindex":
            children = [_url(node.text) for node in root.findall("./{*}sitemap/{*}loc")]
            posts = [link for link in children if _post_map(link)]
            if not posts:
                raise ValueError("Advertised sitemap index has no identifiable post maps")
            pending.extend(posts)
            continue
        if root.tag.split("}")[-1] != "urlset":
            raise ValueError("Unreadable publisher sitemap")
        urls = [_url(node.findtext("{*}loc")) for node in root.findall("./{*}url")]
        if not urls or (not _post_map(url) and not all(
                re.match(r"^/\d{4}/\d\d/\d\d/[^/]+/?$", urlsplit(link).path) for link in urls)):
            raise ValueError("Cannot establish a complete post archive from the sitemap")
        for link in urls:
            articles[link.rstrip("/")] = link
        budget = client.limiter
        print(f"Read {len(seen)} sitemaps, found {len(articles)} article URLs", flush=True)
        if not budget.quota_interval and not budget.explicit_delay:
            seconds = len(articles) * max(12.2, budget.robots_delay)
            if time.monotonic() + seconds > budget.collect_until:
                raise RuntimeError(f"At least {len(articles)} article reads cannot fit the "
                                   "remaining collection budget. RSS alone is incomplete")
    if not articles:
        raise ValueError("No advertised REST or post sitemap archive. RSS alone is incomplete")
    return articles.values()


def _pages(client, endpoint, label, fields):
    seen = set()
    page = 1
    while True:
        params = urlencode({"per_page": 100, "page": page, "orderby": "id",
                            "order": "asc", "_fields": fields})
        body, headers = client.get(endpoint + ("&" if "?" in endpoint else "?") + params,
                                   inventory=True)
        items = json.loads(body)
        total = int(headers["X-WP-Total"])
        pages = int(headers["X-WP-TotalPages"])
        if not isinstance(items, list) or total < 0 or pages != (total + 99) // 100:
            raise ValueError(f"Unusable {label} totals on page {page}")
        if len(items) != min(100, total - (page - 1) * 100):
            raise ValueError(f"Incomplete {label} page {page}")
        print(f"{label} page {page} of {pages}, {total} entries", flush=True)
        budget = client.limiter
        if not budget.quota_interval and not budget.explicit_delay:
            gap = max(30, budget.robots_delay)
            if time.monotonic() + (pages - page) * gap > budget.collect_until:
                raise RuntimeError(f"All {pages} {label} pages cannot fit at {gap}s intervals")
        for item in items:
            key = item["id"]
            if key not in seen:
                seen.add(key)
                yield item
        if page >= pages:
            if len(seen) != total:
                raise ValueError(f"Expected {total} distinct {label}, found {len(seen)}")
            return
        page += 1


class _Article(HTMLParser):
    """Keep block boundaries in the REST-rendered post body."""

    def __init__(self, value, full_page=False):
        super().__init__()
        self.parts = []
        self.depth = 0 if full_page else 1
        self.skip = 0
        self.title = None
        self.tags = []
        self.feed(value)
        self.close()
        self.blocks = [" ".join(line.split()) for line in "".join(self.parts).splitlines()
                       if line.strip()]

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            values = dict(attrs)
            name, content = values.get("property"), values.get("content")
            if content and name == "og:title":
                self.title = _text(content)
            if content and name in ("article:section", "article:tag"):
                self.tags.append(_text(content))
        classes = (dict(attrs).get("class") or "").split() if tag == "div" else ()
        if tag == "div" and (self.depth or "post-content" in classes):
            self.depth += 1
        if not self.depth:
            return
        if tag in ("script", "style", "noscript", "nav"):
            self.skip += 1
        if tag in ("br", "p", "h1", "h2", "h3", "h4", "li", "div", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "div":
            self.depth -= 1
        if tag in ("script", "style", "noscript", "nav"):
            self.skip = max(0, self.skip - 1)
        if tag in ("p", "h1", "h2", "h3", "h4", "li", "div", "tr"):
            self.parts.append("\n")

    def handle_data(self, data):
        if self.depth and not self.skip:
            self.parts.append(data.replace("\n", " "))


def _published(post, item):
    if post.get("date_gmt"):
        stamp = datetime.fromisoformat(post["date_gmt"])
        if not stamp.tzinfo:
            stamp = stamp.replace(tzinfo=timezone.utc)
    elif item.get("published"):
        stamp = parsedate_to_datetime(item["published"])
        if not stamp.tzinfo:
            return None
    else:
        return None
    return stamp.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
         r"Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?")
DAY = r"\d{1,2}(?:st|nd|rd|th)?"
DATE = re.compile(rf"\b(?:\d{{4}}-\d\d-\d\d|(?:{MONTH}\s+{DAY}|{DAY}\s+{MONTH}),?\s+\d{{4}})\b", re.I)
CLOCK = re.compile(
    r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\s*\(?"
    r"(UTC|GMT|ET|EST|EDT)\b(?:\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?)?", re.I)
LABEL = re.compile(
    r"\b(?:(?:(?:extended|revised|new)\s+(?:application\s+)?)?deadlines?"
    r"|extended\s+(?:to|until)|(?:applications?|submissions?|nominations?)\s+(?:will\s+)?clos(?:e|es|ing)"
    r"|apply by|(?:applications?|entries|proposals?) must be (?:submitted|received) by"
    r"|closing date|submit by)\b", re.I)
CLOSED = re.compile(
    r"\b(?:applications?|submissions?|nominations?|application (?:period|window)) "
    r"(?:(?:are|is|have|has|now|already|officially|been)\s+)*(?:closed|ended)\b"
    r"|\bdeadline\s*[:–-]?\s*(?:has\s+)?(?:passed|expired|closed)\b"
    r"|\bno longer (?:accepting applications|open for applications)\b", re.I)
ONGOING = re.compile(
    r"\b(?:rolling deadline|deadline:?\s+(?:rolling|ongoing|open until filled|none)"
    r"|(?:applications?|submissions?) (?:are )?(?:accepted|reviewed|considered)"
    r" (?:on a rolling basis|year[- ]round|throughout the year)"
    r"|(?:applications? )?open until filled|no fixed application deadline)\b", re.I)


def _day(raw):
    value = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", raw, flags=re.I)
    value = re.sub(r"\bSept\b", "Sep", value.replace(".", "").replace(",", ""), flags=re.I)
    for fmt in ("%B %d %Y", "%d %B %Y", "%b %d %Y", "%d %b %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    return None


def _instant(day, match):
    hour, minute, suffix, zone, sign, offset_h, offset_m = match.groups()
    if not (minute or suffix):
        return None
    hour = int(hour)
    if suffix:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if suffix.lower().startswith("p") else 0)
    try:
        if zone.upper() in ("UTC", "GMT"):
            offset = timedelta(hours=int(offset_h or 0), minutes=int(offset_m or 0))
            tz = timezone(-offset if sign == "-" else offset)
        else:
            tz = ZoneInfo("America/New_York")
        local = datetime(day.year, day.month, day.day, hour, int(minute or 0), tzinfo=tz)
        if local.replace(fold=1).utcoffset() != local.utcoffset():
            return None
        if zone.upper() in ("EST", "EDT") and local.tzname() != zone.upper():
            return None
        return local.astimezone(timezone.utc)
    except ValueError:
        return None


def _deadlines(blocks):
    """Keep distinct applicable dates. A labelled extension supersedes a prior date."""
    dates = {}
    extensions = {}
    partial = []
    for index, line in enumerate(blocks):
        labels = list(LABEL.finditer(line))
        for pos, label in enumerate(labels):
            end = labels[pos + 1].start() if pos + 1 < len(labels) else len(line)
            tail = line[label.end():end].strip(" :–-")
            if not tail and end == len(line) and index + 1 < len(blocks):
                tail = blocks[index + 1]
            tail = re.split(r"(?<=\d)[.!?]\s+", tail, maxsplit=1)[0]
            clock = CLOCK.search(tail)
            matches = list(DATE.finditer(tail))
            if not matches and clock:
                short = re.match(rf"({MONTH}\s+{DAY}|{DAY}\s+{MONTH})\s+at\b", tail, re.I)
                if short:
                    partial.append((short[1], clock))
            group = extensions if re.match(r"extended|revised|new", label[0], re.I) else dates
            if re.match(r"extended (to|until)", label[0], re.I) and not pos and not dates:
                continue
            for match in matches:
                day = _day(match[0])
                if day:
                    values = group.setdefault(day, set())
                    if clock and len(matches) == 1:
                        instant = _instant(day, clock)
                        if instant:
                            values.add(instant)
    choices = []
    for day, instants in (extensions or dates).items():
        for raw, clock in partial:
            if _day(f"{raw} {day.year}") == day:
                instant = _instant(day, clock)
                if instant:
                    instants.add(instant)
        if len(instants) == 1:
            choices.append(instants.pop().isoformat(timespec="milliseconds").replace("+00:00", "Z"))
        else:
            choices.append(day.isoformat())
    return choices, bool(extensions)


def _closed(title, blocks, extended):
    if re.match(r"^\s*[\[(]?closed\b", title, re.I):
        return True
    for line in blocks:
        for match in CLOSED.finditer(line):
            before = re.split(r"[.!?;]", line[:match.start()])[-1]
            if re.search(r"\b(?:previous|earlier|prior|former|last year|original)\b", before, re.I):
                continue
            if extended and re.search(r"passed|expired", match[0], re.I):
                continue
            return True
    return False


_COUNTRY_NAMES = {
    "Burundi": "BI",
    "Central African Republic": "CF",
    "Democratic Republic of the Congo": "CD",
    "Djibouti": "DJ",
    "Eritrea": "ER",
    "Ethiopia": "ET",
    "Kenya": "KE",
    "Republic of the Congo": "CG",
    "Rwanda": "RW",
    "Somalia": "SO",
    "South Sudan": "SS",
    "Sudan": "SD",
    "Tanzania": "TZ",
    "Uganda": "UG",
    "Denmark": "DK",
    "United States": "US",
}


def _countries(blocks):
    """Separate explicit citizenship lists from evidenced host locations."""
    eligible = []
    hosts = []
    location = None
    for block in blocks:
        match = re.search(
            r"citizens of one of the following countries:\s*(.+?)(?:[.—]|$)",
            block,
            re.I,
        )
        if match:
            # Consume the complete list, longest names first. Never substring
            # match Sudan inside South Sudan or Congo inside its two republics.
            names = re.split(r",\s*|\s+and\s+", match.group(1).strip())
            codes = [_COUNTRY_NAMES.get(name.strip()) for name in names]
            if names and all(codes):
                eligible.extend(codes)
    text = " ".join(blocks)
    if any(
        re.search(r"hosting institution|host institution", block, re.I)
        and re.search(r"period in Denmark", block, re.I)
        for block in blocks
    ):
        hosts.append("DK")
    if re.search(r"internships?", text, re.I) and re.search(
        r"in Washington, DC", text
    ):
        hosts.append("US")
        location = "Washington, DC, United States"
    if re.search(
        r"Fellows must be located in the NYC Metropolitan area or find "
        r"housing in the NYC Metropolitan area for the duration",
        text,
        re.I,
    ):
        hosts.append("US")
        location = "NYC Metropolitan area, United States"
    return sorted(set(eligible)), sorted(set(hosts)), location


def expired(deadline, now):
    if not deadline:
        return False
    if "T" in deadline:
        return datetime.fromisoformat(deadline) < now
    return deadline < now.astimezone(timezone(-timedelta(hours=12))).date().isoformat()


def _posts(client, routes, sitemaps):
    if "posts" in routes:
        fields = "id,link,date_gmt,title,content,categories"
        pages = _pages(client, routes["posts"], "posts", fields)
        try:
            first = next(pages, None)
        except (json.JSONDecodeError, KeyError, TypeError):
            print("No usable REST posts page, trying advertised sitemap", flush=True)
        except RuntimeError as error:
            if not str(error).startswith(("HTTP 404 ", "HTTP 410 ")):
                raise
        else:
            if first is not None:
                yield first
                yield from pages
            return
    for link in _sitemap_urls(client, sitemaps):
        yield {"link": link}


def get_data(client, robots_text):
    """Reconcile the RSS window with every distinct post in the public archive."""
    body, headers = client.get(ENTRY, inventory=True)
    feed = _rss(body)
    sitemaps = re.findall(r"(?im)^\s*sitemap\s*:\s*([^\s#]+)", robots_text)
    routes = _discover(client, headers, feed, sitemaps)
    names = {}
    if "categories" in routes:
        for term in _pages(client, routes["categories"], "categories", "id,name"):
            names[term["id"]] = _text(term["name"])

    rows = []
    visited = set()
    closed = unsupported = 0
    for post in _posts(client, routes, sitemaps):
        link = _url(post["link"])
        key = link.rstrip("/")
        if key in visited:
            continue
        visited.add(key)
        item = feed.get(key, {})
        tags = [names[i] for i in post.get("categories", []) if i in names]
        tags = list(dict.fromkeys(tags + item.get("tags", [])))
        title = _text(post.get("title", {}).get("rendered")) or item.get("title")
        content = post.get("content", {})
        if content.get("protected"):
            print(f"Skipping password-protected post {post['id']}", flush=True)
            continue
        blocks = _Article(content.get("rendered") or "").blocks
        if not blocks or not title:
            article, _ = client.get(link)
            detail = _Article(article, full_page=True)
            if not title:
                heading = re.search(r"<h1\b[^>]*>(.*?)</h1\s*>", article, re.I | re.S)
                title = _text(heading[1]) if heading else detail.title
            tags = list(dict.fromkeys(tags + detail.tags))
            blocks = blocks or detail.blocks
        if not title or not blocks:
            raise ValueError(f"Missing article content at {urlsplit(link).path}")
        text = " ".join(blocks)
        if not re.search(r"\b(?:eligibility|eligible|applications?|apply|applicants?|"
                         r"deadlines?|submissions?|nominations?)\b", text, re.I):
            continue
        if (re.search(r"\b(?:opportunities|scholarships|internships|jobs|grants|fellowships)\b",
                      title, re.I)
                and re.search(r"^(?:top\s+)?\d{1,3}\s+|\b(?:roundup|round-up|list of)\b", title, re.I)
                and sum(bool(re.match(r"^\d+[.)]\s+", line)) for line in blocks) >= 2):
            continue
        choices, extended = _deadlines(blocks)
        now = datetime.now(timezone.utc)
        if _closed(title, blocks, extended) or (choices and all(expired(d, now) for d in choices)):
            closed += 1
            continue
        ongoing = bool(ONGOING.search(text))
        if not choices and not item and not ongoing:
            unsupported += 1
            continue
        editorial = EDITORIAL.intersection(tag.casefold() for tag in tags)
        if (editorial or not (tags or post.get("categories"))) and not re.search(
                r"\b(?:how to apply|apply (?:now|here|by)|eligibility|applications? (?:are )?open"
                r"|call for|deadline(?=\s*:)|eligible (?:candidates|applicants))\b", text, re.I):
            continue
        eligible, hosts, location = _countries(blocks)
        rows.append({"title": title, "url": item.get("url", link), "tags": tags,
                     "published_at": _published(post, item), "deadlines": choices,
                     "ongoing": ongoing, "eligible": eligible, "hosts": hosts,
                     "location": location})
    missing = feed.keys() - visited
    if missing:
        raise ValueError(f"{len(missing)} RSS links absent from the archive")
    print(f"Scanned {len(visited)} post URLs, excluded {closed} closed or expired calls and "
          f"{unsupported} archive entries without availability evidence, "
          f"retained {len(rows)} individual announcements", flush=True)
    return rows
