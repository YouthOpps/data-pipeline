"""Read the RSS window and the full archive advertised by Opportunity Desk."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import html
from html.parser import HTMLParser
import json
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit
from xml.etree import ElementTree
from zoneinfo import ZoneInfo

SOURCE = "opportunitydesk"
WEBSITE = "https://opportunitydesk.org/"
ENTRY = WEBSITE + "feed/"
API_REL = "https://api.w.org/"
EDITORIAL = {"our blog", "blog", "general tips", "how-to", "success stories",
             "young person of the month", "uncategorized"}


def _text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def _url(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Missing publisher link")
    value = value.strip()
    if re.search(r"[\s\\\x00-\x1f\x7f]|%(?![0-9a-fA-F]{2})", value):
        raise ValueError("Malformed publisher link")
    raw = urlsplit(value)
    if (raw.scheme and not raw.netloc) or value.startswith("///"):
        raise ValueError("Malformed publisher link")
    parts = urlsplit(urljoin(WEBSITE, value))
    if parts.netloc != urlsplit(WEBSITE).netloc or parts.scheme != "https":
        raise ValueError("Expected a public HTTPS link on Opportunity Desk")
    if not parts.path.strip("/") and not parts.query:
        raise ValueError("Missing publisher resource")
    return parts._replace(fragment="").geturl()


def _rss(body, failures):
    channel = ElementTree.fromstring(body).find("channel")
    if channel is None:
        failures.append("Unreadable Opportunity Desk feed")
        return {}
    articles = {}
    for index, item in enumerate(channel.findall("item"), 1):
        try:
            url = _url(item.findtext("link"))
        except ValueError:
            failures.append(f"Invalid RSS link at item {index}")
            continue
        key = url.rstrip("/")
        entry = {
            "url": url, "title": _text(item.findtext("title")),
            "tags": [_text(node.text) for node in item.findall("category")
                     if node.text],
            "published": item.findtext("pubDate"),
        }
        if key in articles:
            entry["url"] = articles[key]["url"]
            if articles[key] != entry:
                failures.append(f"Conflicting RSS item {index}")
            continue
        articles[key] = entry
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
            if re.search(r'\brel\s*=\s*["\']?https://api\.w\.org/'
                         r'["\']?(?:\s|;|$)',
                         params, re.I):
                return url
    return None


def _discover(client, feed_headers, feed, sitemaps, failures):
    root = _api_header(feed_headers) if feed_headers is not None else None
    # WordPress exposes its REST index in the HTML head or the HTTP Link field.
    for url in (WEBSITE, next(iter(feed.values()))["url"] if feed else None):
        if root:
            try:
                root = _url(root)
                break
            except ValueError:
                print("Invalid advertised REST index link", flush=True)
                root = None
        if not url:
            break
        try:
            body, headers = client.get(url)
        except RuntimeError as error:
            if not _gap(error):
                raise
            print(str(error), flush=True)
            continue
        links = _Discovery()
        links.feed(body)
        sitemaps.extend(links.sitemaps)
        root = _api_header(headers) or links.root
    if not root:
        return {}
    try:
        root = _url(root)
    except ValueError:
        return {}
    try:
        body, _ = client.get(root)
        index = json.loads(body)
        routes = index.get("routes", {}) if isinstance(index, dict) else {}
    except json.JSONDecodeError:
        return {}
    except RuntimeError as error:
        if _gap(error):
            print(str(error), flush=True)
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
            try:
                endpoints[name] = _url(links[0].get("href"))
            except ValueError:
                failures.append(f"Invalid advertised {name} collection link")
        else:
            parts = urlsplit(root)
            if "rest_route" in dict(parse_qsl(parts.query)):
                endpoints[name] = parts._replace(
                    query=urlencode({"rest_route": path})).geturl()
            elif not parts.query:
                endpoints[name] = root.rstrip("/") + path
    if "posts" not in endpoints:
        return {}
    print("Discovered public posts route " + urlsplit(endpoints["posts"]).path,
          flush=True)
    return endpoints


def _post_map(url):
    return re.search(r"/(?:posts?-sitemap(?:-?\d+)?"
                     r"|wp-sitemap-posts-post-\d+)\.xml(?:\.gz)?$",
                     urlsplit(url).path, re.I)


class _SitemapGap(ValueError):
    """A required map is unavailable after permitted retries."""


def _read_sitemap(client, url):
    """Retry a missing or malformed map through the paced inventory client."""
    for attempt in range(2):
        try:
            body, _ = client.get(url, inventory=True)
            return ElementTree.fromstring(body)
        except RuntimeError as error:
            if not _gap(error):
                raise
            reason = str(error)
            if not reason.startswith(("HTTP 404 ", "HTTP 410 ")):
                break
        except ElementTree.ParseError as error:
            reason = f"Invalid sitemap XML at {urlsplit(url).path}: {error}"
        print(f"Sitemap attempt {attempt + 1}: {reason}", flush=True)
    raise _SitemapGap(reason)


def _map_links(values, gaps, source):
    for index, value in enumerate(values, 1):
        try:
            yield _url(value)
        except ValueError:
            gaps.append(f"Invalid sitemap link {index} in {source}")


def _sitemap_urls(client, sitemaps, failures):
    """Follow advertised post maps only. Never infer numbered siblings."""
    gaps = []
    roots = list(_map_links(sitemaps, gaps, "advertised maps"))
    pending = [link for link in roots if _post_map(link)] or roots
    seen = set()
    articles = {}
    while pending:
        url = pending.pop(0)
        if url in seen:
            continue
        seen.add(url)
        try:
            root = _read_sitemap(client, url)
        except _SitemapGap as error:
            print(str(error), flush=True)
            gaps.append(str(error))
            continue
        if root.tag.split("}")[-1] == "sitemapindex":
            children = _map_links(
                (node.findtext("{*}loc") for node in root.findall("./{*}sitemap")),
                gaps, urlsplit(url).path)
            posts = [link for link in children if _post_map(link)]
            if not posts:
                gaps.append(f"No post maps in {urlsplit(url).path}")
            pending.extend(posts)
            continue
        if root.tag.split("}")[-1] != "urlset":
            gaps.append(f"Unreadable sitemap at {urlsplit(url).path}")
            continue
        urls = list(_map_links(
            (node.findtext("{*}loc") for node in root.findall("./{*}url")),
            gaps, urlsplit(url).path))
        if not urls:
            gaps.append(f"Unverified post coverage at {urlsplit(url).path}")
            continue
        for link in urls:
            if not _post_map(url) and not re.match(
                    r"^/\d{4}/\d\d/\d\d/[^/]+/?$", urlsplit(link).path):
                gaps.append(f"Unverified post coverage at {urlsplit(url).path}")
                continue
            articles[link.rstrip("/")] = link
        print(f"Read {len(seen)} sitemaps, found {len(articles)} article URLs",
              flush=True)
    if gaps:
        failures.append(f"{len(gaps)} unresolved sitemaps. {gaps[0]}")
    elif not articles:
        raise ValueError("No advertised REST archive or post sitemap")
    return articles.values()


def _gap(error):
    # DeskClient already retries transient server and transport failures.
    # Refusals, challenges, cooldowns and time limits must propagate.
    return re.match(r"HTTP (?:400|404|408|410|5\d\d) at |/[^ ]* failed with |"
                    r"Publisher redirect limit exceeded",
                    str(error))


def _article_page(client, link):
    for attempt in range(2):
        try:
            return client.get(link)[0]
        except RuntimeError as error:
            if attempt or not str(error).startswith(("HTTP 404 ", "HTTP 410 ")):
                raise
            print(f"{error}, pacing retry", flush=True)


def _read_page(client, endpoint, label, fields, page):
    params = urlencode({"per_page": 100, "page": page, "orderby": "id",
                        "order": "asc", "_fields": fields})
    url = endpoint + ("&" if "?" in endpoint else "?") + params
    for attempt in range(2):
        try:
            body, headers = client.get(url, inventory=True)
            items = json.loads(body)
            total = int(headers["X-WP-Total"])
            pages = int(headers["X-WP-TotalPages"])
            if (not isinstance(items, list) or total < 0
                    or pages != (total + 99) // 100):
                raise ValueError("Inconsistent page size or totals")
            unique = {}
            for item in items:
                key = item["id"]
                if type(key) is not int or key <= 0:
                    raise ValueError("Expected a positive integer ID")
                if key in unique and item != unique[key]:
                    raise ValueError("Conflicting records for one ID")
                unique[key] = item
            items = list(unique.values())
            if len(items) != max(0, min(100, total - (page - 1) * 100)):
                raise ValueError("Incomplete page after deduplication")
            ids = list(unique)
            if any(a >= b for a, b in zip(ids, ids[1:])):
                raise ValueError("Expected strictly increasing IDs")
            print(f"{label} page {page} of {pages}, {total} entries", flush=True)
            return items, total
        except RuntimeError as error:
            if not _gap(error) and not str(error).startswith("HTTP 400 "):
                raise
            if not str(error).startswith(("HTTP 400 ", "HTTP 404 ", "HTTP 410 ")):
                print(f"{label} page {page}: {error}", flush=True)
                return None, None
            reason = str(error)
        except (ValueError, KeyError, TypeError) as error:
            reason = str(error)
        print(f"{label} page {page} attempt {attempt + 1}: {reason}", flush=True)
    return None, None


class _InventoryGap(ValueError):
    """The collection could not establish complete coverage."""


class _UnavailableArchive(_InventoryGap):
    """The first collection page could not establish an archive."""


def _matches_page(items, seen, page):
    expected = sorted(key for key, index in seen.items() if index == page)
    return items is not None and [item["id"] for item in items] == expected


def _scan(client, endpoint, label, fields, seen):
    """Stream distinct IDs and report whether page offsets need reconciliation."""
    page = 1
    pages = 1
    total = None
    page_limit = None
    changed = False
    last_id = 0
    gaps = {}
    while page <= pages:
        items, count = _read_page(client, endpoint, label, fields, page)
        if items is None:
            if page == 1:
                # The next page may still supply the current terminal count.
                pages = 2
            gaps[page] = last_id
            page += 1
            continue
        if total is not None and count != total and not changed:
            # Growth can hide a deletion that shifted the next page forward.
            if count < total or page - 1 in gaps:
                changed = True
            else:
                prior, confirmed = _read_page(
                    client, endpoint, label, "id", page - 1)
                # Later appends can appear on the next page, except when
                # this was already the terminal page.
                changed = (confirmed is None or confirmed < count
                           or (confirmed > count and page * 100 >= count)
                           or not _matches_page(prior, seen, page - 1))
                if not changed:
                    count = confirmed
        total = count
        pages = (total + 99) // 100
        if page_limit is None:
            page_limit = pages + 2
        if pages > page_limit:
            raise _InventoryGap(f"{label} grew beyond the pagination retry budget")
        if items and items[-1]["id"] <= last_id:
            raise _InventoryGap(f"Repeated {label} page {page} without progress")
        for item in items:
            key = item["id"]
            if key <= last_id:
                if key not in seen:
                    raise _InventoryGap(f"Out-of-order {label} ID on page {page}")
                changed = True
                continue
            last_id = key
            seen[key] = page
            if fields != "id":
                yield item
        page += 1
    if total is None:
        raise _UnavailableArchive(f"No readable initial {label} page")
    # A missing page can be retried after its neighbours establish bounds.
    for gap, lower in gaps.items():
        items, count = _read_page(client, endpoint, label, fields, gap)
        if items is None or count != total:
            changed = True
            continue
        upper = min((key for key, index in seen.items() if index > gap),
                    default=None)
        for item in items:
            key = item["id"]
            if key <= lower or (upper is not None and key >= upper):
                changed = True
                continue
            seen[key] = gap
            if fields != "id":
                yield item
    return changed or len(seen) != total


def _pages(client, endpoint, label, fields, live):
    seen = {}
    changed = yield from _scan(client, endpoint, label, fields, seen)
    if not changed:
        live.update(seen)
        return

    # A deletion can shift an unseen ID behind the next offset. A matching
    # count alone cannot distinguish that gap from an unrelated addition.
    print(f"Reconciling {label} against a fresh ID inventory", flush=True)
    current = {}
    unstable = yield from _scan(client, endpoint, label, "id", current)
    if unstable:
        raise _InventoryGap(f"Unresolved {label} gaps or changes during ID scan")
    missing = current.keys() - seen.keys()
    print(f"{label}: {len(missing)} missing IDs, "
          f"{len(seen.keys() - current.keys())} removed IDs", flush=True)
    for page in sorted({current[key] for key in missing}):
        items, total = _read_page(client, endpoint, label, fields, page)
        if total != len(current) or not _matches_page(items, current, page):
            print(f"Unresolved {label} repair page {page}", flush=True)
            continue
        for item in items:
            if item["id"] in missing:
                missing.remove(item["id"])
                yield item
    if missing:
        raise _InventoryGap(f"Unresolved {label} IDs: {len(missing)}")
    live.update(current)


class _Article(HTMLParser):
    """Keep block boundaries in the REST-rendered post body."""

    def __init__(self, value, full_page=False):
        super().__init__()
        self.parts = []
        self.links = []
        self.anchor = None
        self.section = 0
        self.item = False
        self.headings = set()
        self.depth = 0 if full_page else 1
        self.skip = 0
        self.title = None
        self.tags = []
        self.feed(value)
        self.close()
        self.blocks = [" ".join(line.split())
                       for line in "".join(self.parts).splitlines()
                       if line.strip()]

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            values = dict(attrs)
            name, content = values.get("property"), values.get("content")
            if content and name == "og:title":
                self.title = _text(content)
            if content and name in ("article:section", "article:tag"):
                self.tags.append(_text(content))
        classes = ()
        if tag == "div":
            classes = (dict(attrs).get("class") or "").split()
        if tag == "div" and (self.depth or "post-content" in classes):
            self.depth += 1
        if not self.depth:
            return
        if tag in ("script", "style", "noscript", "nav"):
            self.skip += 1
        if tag in ("li", "h1", "h2", "h3", "h4"):
            self.item = True
            self.heading_start = len(self.parts)
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "br"):
            self.section += 1
        if tag == "a" and not self.skip:
            self.anchor = (dict(attrs).get("href"), len(self.parts))
        if tag in ("br", "p", "h1", "h2", "h3", "h4", "li", "div", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if not self.depth:
            return
        if tag == "a" and self.anchor:
            href, start = self.anchor
            label = " ".join("".join(self.parts[start:]).split())
            if href and label:
                self.links.append((href, label, self.section, self.item))
            self.anchor = None
        if tag in ("li", "h1", "h2", "h3", "h4") and self.item:
            heading = " ".join("".join(self.parts[self.heading_start:]).split())
            self.headings.add(heading)
            self.item = False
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
    return (stamp.astimezone(timezone.utc).isoformat(timespec="milliseconds")
        .replace("+00:00", "Z"))


MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?"
         r"|May|Jun(?:e)?|Jul(?:y)?|"
         r"Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|"
         r"Dec(?:ember)?)\.?")
DAY = r"\d{1,2}(?:st|nd|rd|th)?"
DATE = re.compile(rf"\b(?:\d{{4}}-\d\d-\d\d"
    rf"|(?:{MONTH}\s+{DAY}|{DAY}\s+{MONTH}),?\s+\d{{4}})\b", re.I)
CLOCK = re.compile(
    r"\b(\d{1,2})(?:[:.](\d{2}))?\s*(a\.?m\.?|p\.?m\.?)?\s*\(?"
    r"(UTC|GMT|ET|EST|EDT)\b(?:\s*([+-])\s*(\d{1,2})(?::?(\d{2}))?)?", re.I)
LABEL = re.compile(
    r"\b(?:(?:(?:extended|revised|new)\s+(?:application\s+)?)?deadlines?"
    r"|extended\s+(?:to|until)"
    r"|(?:applications?|submissions?|nominations?)\s+"
    r"(?:will\s+)?clos(?:e|es|ing)"
    r"|apply by|(?:applications?|entries|proposals?)"
    r" must be (?:submitted|received) by"
    r"|closing date|submit by)\b", re.I)
CLOSED = re.compile(
    r"\b(?:applications?|submissions?|nominations?"
    r"|application (?:period|window)) "
    r"(?:(?:are|is|have|has|now|already|officially|been)\s+)*(?:closed|ended)\b"
    r"|\bdeadline\s*[:–-]?\s*(?:has\s+)?(?:passed|expired|closed)\b"
    r"|\bno longer (?:accepting applications|open for applications)\b", re.I)
ONGOING = re.compile(
    r"\b(?:rolling deadline|deadline:?\s+(?:rolling|ongoing"
    r"|open until filled)"
    r"|(?:applications?|submissions?) (?:are )?(?:accepted|reviewed|considered)"
    r" (?:on a rolling basis|year[- ]round|throughout the year)"
    r"|(?:applications? )?open until filled)\b", re.I)
NO_FIXED_DEADLINE = re.compile(
    r"\b(?:deadline:?\s+none|no fixed application deadline)\b", re.I)
REOPENED = re.compile(
    r"\b(?:applications?|submissions?|nominations?|application (?:period|window)) "
    r"(?:(?:have|has|are|is|now|been)\s+)*reopened\b", re.I)
APPLICATION_STATE = re.compile(f"{CLOSED.pattern}|{REOPENED.pattern}", re.I)
INVITATION = re.compile(
    r"\b(?:applications?|submissions?|nominations?) (?:are )?(?:now )?"
    r"(?:open|invited|being accepted|being sought)\b"
    r"|\b(?:invites?|inviting|seeking|accepting) (?:applications?|submissions?"
    r"|nominations?|applicants?)\b"
    r"|\b(?:apply now|apply here|apply by|call for (?:applications?|proposals?"
    r"|submissions?|nominations?))\b"
    r"|\b(?:submit|send|email|upload) (?:your |their |a )?"
    r"(?:cv|résumé|resume|application|proposal|nomination|portfolio)\b"
    r"|\bhow to apply\b.{0,160}\b(?:application (?:form|portal)|submit|complete"
    r"|send|register|email|upload)\b", re.I)


def _day(raw):
    value = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", raw, flags=re.I)
    value = re.sub(r"\bSept\b", "Sep", value.replace(".", "").replace(",", ""),
                   flags=re.I)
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
            offset = timedelta(hours=int(offset_h or 0),
                               minutes=int(offset_m or 0))
            tz = timezone(-offset if sign == "-" else offset)
        else:
            tz = ZoneInfo("America/New_York")
        local = datetime(day.year, day.month, day.day, hour,
                         int(minute or 0), tzinfo=tz)
        if local.replace(fold=1).utcoffset() != local.utcoffset():
            return None
        if zone.upper() in ("EST", "EDT") and local.tzname() != zone.upper():
            return None
        return local
    except ValueError:
        return None


def _historical(line, start):
    before = re.split(r"[.!?;]", line[:start])[-1]
    return re.search(r"\b(?:previous|earlier|prior|former|last year|original)\b",
                     before, re.I)


def _application_states(line):
    for match in APPLICATION_STATE.finditer(line):
        if not _historical(line, match.start()):
            yield match


def _current_period(blocks):
    """Separate the reopening announcement from the current period."""
    for index in range(len(blocks) - 1, -1, -1):
        openings = [match for match in _application_states(blocks[index])
                    if REOPENED.fullmatch(match[0])]
        if not openings:
            continue
        opening = openings[-1]
        after = [blocks[index][opening.end():], *blocks[index + 1:]]
        before = [*blocks[:index], blocks[index][:opening.start()]]
        for pos in range(index, -1, -1):
            states = list(_application_states(before[pos]))
            if states:
                before = [before[pos][states[-1].end():], *before[pos + 1:]]
                break
        return before, after
    return [], blocks


def _deadlines(blocks):
    """Keep distinct dates and prefer labelled extensions."""
    before, after = _current_period(blocks)
    blocks = before + after
    seen_deadline = False
    dates = {}
    extensions = {}
    partial = []
    for index, line in enumerate(blocks):
        labels = list(LABEL.finditer(line))
        for pos, label in enumerate(labels):
            start = labels[pos - 1].end() if pos else 0
            historical = _historical(line[start:], label.start() - start)
            end = len(line)
            if pos + 1 < len(labels):
                end = labels[pos + 1].start()
            tail = line[label.end():end].strip(" :–-")
            if not tail and end == len(line) and index + 1 < len(blocks):
                tail = blocks[index + 1]
            tail = re.split(r"(?<=\d)[.!?]\s+", tail, maxsplit=1)[0]
            clock = CLOCK.search(tail)
            matches = list(DATE.finditer(tail))
            revised = re.match(r"extended|revised|new", label[0], re.I)
            if historical or (index < len(before) and not revised):
                # An earlier date can establish an extension without being
                # a deadline for the reopened call.
                seen_deadline |= any(_day(match[0]) for match in matches)
                continue
            if (re.match(r"extended (to|until)", label[0], re.I)
                    and not seen_deadline):
                continue
            if not matches and clock:
                short = re.match(rf"({MONTH}\s+{DAY}|{DAY}\s+{MONTH})\s+at\b",
                                 tail, re.I)
                if short:
                    partial.append((short[1], clock))
            group = extensions if revised else dates
            for match in matches:
                day = _day(match[0])
                if day:
                    seen_deadline = True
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
            choices.append(instants.pop().isoformat(timespec="milliseconds")
                .replace("+00:00", "Z"))
        else:
            choices.append(day.isoformat())
    return choices, bool(extensions)


EVENT_DATE = re.compile(
    r"\b(?:event|conference|workcamp|workshop|summit|festival)"
    r"(?: dates?| (?:will |is scheduled to )?(?:take place|be held)"
    r"| taking place)\s*:?\s*(?:on |from )?",
    re.I,
)
EVENT_RANGE = re.compile(
    rf"({MONTH})\s+({DAY})\s*[-–—]\s*({DAY}),?\s+(\d{{4}})\b",
    re.I,
)
SEASON = re.compile(
    r"dates for (?:spring|summer|autumn|fall|winter) (\d{4}):?",
    re.I,
)


_PLACEMENT_TYPE = r"(?:internship|fellowship|placement)"
_PLACEMENT_SUFFIX = r"(?: (?:program(?:me)?|period))?"
_PLACEMENT = _PLACEMENT_TYPE + _PLACEMENT_SUFFIX
_TERM = re.compile(
    rf"\b(?:(spring|summer|autumn|fall|winter) (?:{_PLACEMENT} )?(20\d\d)"
    r"|(20\d\d) (spring|summer|autumn|fall|winter))\b", re.I)
_LATER_INTAKE = re.compile(
    r"\b(?:next|new|future|later|upcoming|additional|another|multiple|yearly"
    r"|annual|recurring|subsequent|other) (?:application |intake )?"
    rf"(?:rounds?|cycles?|cohorts?|intakes?|sessions?|terms?|seasons?|{_PLACEMENT_TYPE}s?)\b"
    r"|\b(?:year[- ]round|throughout the year|every (?:year|season|semester"
    r"|spring|summer|autumn|fall|winter)|thereafter|each (?:spring|summer"
    r"|autumn|fall|winter|year|semester|season)"
    r"|reopen(?:ed|ing|s)?|renewed|rolling intake|ongoing intake"
    r"|applications? (?:remain|are still) open|until further notice"
    r"|applications? (?:open|reopen|are accepted|are invited) annually)\b", re.I)


def _past_placement(title, blocks, now, recurring, diagnostics):
    """Require the article to tie the advertised placement to one past term."""
    terms = list(_TERM.finditer(title))
    kinds = set(re.findall(rf"\b{_PLACEMENT_TYPE}\b", title.lower()))
    if len(terms) != 1 or len(kinds) != 1:
        return False
    placement = kinds.pop() + _PLACEMENT_SUFFIX
    term = terms[0]
    season = (term[1] or term[4]).lower()
    year = int(term[2] or term[3])
    # Winter may cross a calendar boundary. Leave the current year open.
    if season == "winter" or year >= now.year:
        return False
    text = " ".join(blocks)
    if _LATER_INTAKE.search(text) or any(
            int(value) > year for value in re.findall(r"\b20\d\d\b", text)):
        diagnostics["other intake or year"] = 1
        return False
    period = rf"(?:{season} {year}|{year} {season})"
    if any((match[1] or match[4]).lower() != season
           or int(match[2] or match[3]) != year for match in _TERM.finditer(text)):
        return False
    # Another advertised season can be explicit even without a year.
    seasons = r"(?:spring|summer|autumn|fall|winter)"
    for match in re.finditer(
            rf"\b(?:({seasons}) {placement}|{placement}(?: is| will run"
            rf"| takes place| runs)? (?:in|for|during) (?:the )?({seasons}))\b",
            text, re.I):
        if (match[1] or match[2]).lower() != season:
            return False
    # A scoped statement need not match the general rolling-intake wording.
    scoped = re.compile(
        rf"applications? for (?:the )?(?:{period} {placement}"
        rf"|{season} {placement} {year}) (?:are |were )?"
        r"(?:accepted|reviewed|considered) on a rolling basis[.]?", re.I)
    statements = re.split(r"(?<=[.!?])\s+", text)
    limited = sum(bool(scoped.fullmatch(sentence)) for sentence in statements)
    if recurring or limited:
        other = sum(bool(ONGOING.search(sentence) or INVITATION.search(sentence)
                         or re.search(r"\b(?:applications?|intake) for\b", sentence, re.I))
                    for sentence in statements if not scoped.fullmatch(sentence))
        diagnostics.update(intake=limited + other, scoped=limited)
        return limited > 0 and not other
    # A season mentioned in a biography or an earlier edition is insufficient.
    schedule = re.compile(
        rf"(?:the )?(?:applications? (?:are (?:open|invited|being accepted) )?"
        rf"for (?:the )?(?:{period} {placement}|{season} {placement} {year})"
        rf"|{placement}(?: dates?)?(?:\s*:\s*| "
        rf"(?:(?:is|runs|takes place|will (?:run|take place|be held|begin|start)"
        rf"|is scheduled) )?(?:in|during|for) ){period})[.:]?", re.I)
    # Check complete statements so a qualifying clause cannot be discarded.
    # Other sentences in the same paragraph can describe unrelated details.
    return any(schedule.fullmatch(sentence)
               for line in blocks for sentence in re.split(r"(?<=[.!?])\s+", line))


def _past_event(title, blocks, now):
    """Require one consistent, elapsed schedule for the advertised event."""
    schedules = set()
    for index, line in enumerate(blocks):
        season = SEASON.fullmatch(line)
        if season and index + 1 < len(blocks):
            year = season[1]
            session = blocks[index + 1]
            if (year in title and re.search(r"\bworkcamp\b", title, re.I)
                    and re.match(rf"workcamp \d+:\s*{DAY} {MONTH}", session,
                                 re.I)):
                dates = []
                for block in blocks[index + 1:]:
                    if not re.match(r"workcamp \d+:", block, re.I):
                        break
                    span = re.fullmatch(
                        rf"workcamp \d+:\s*({DAY} {MONTH})\s*[-–—]\s*"
                        rf"({DAY} {MONTH})", block, re.I
                    )
                    if not span:
                        return False
                    start, end = (_day(f"{part} {year}")
                                  for part in span.groups())
                    if not start or not end or start > end:
                        return False
                    dates.append(end)
                if not expired(max(dates).isoformat(), now):
                    return False
                schedules.add(tuple(dates))
        match = EVENT_DATE.search(line)
        if not match:
            continue
        event = match[0].split()[0]
        if not re.search(rf"\b{event}\b", title, re.I):
            continue
        schedule = line[match.end():].strip().removesuffix(".")
        span = EVENT_RANGE.match(schedule)
        if span:
            month, start, end, year = span.groups()
            days = (_day(f"{month} {start} {year}"),
                    _day(f"{month} {end} {year}"))
            # A venue may follow the range. Other schedule text is unresolved.
            remainder = schedule[span.end():]
            if remainder:
                venue = re.fullmatch(r",?\s+at\s+[\w .,'’&-]+", remainder, re.I)
                if not venue or re.search(
                    rf"\d|{MONTH}|\b(?:session|TBC|TBD|pending)\b",
                    remainder, re.I
                ):
                    return False
        else:
            dates = list(DATE.finditer(schedule))
            if not dates or len(dates) > 2:
                return False
            if dates[0].start() or dates[-1].end() != len(schedule):
                return False
            if len(dates) == 2:
                between = schedule[dates[0].end():dates[1].start()].strip()
                if between.lower() not in ("to", "through", "-", "–", "—"):
                    return False
            days = tuple(_day(date[0]) for date in dates)
        if not all(days) or days[0] > days[-1]:
            return False
        if not expired(days[-1].isoformat(), now):
            return False
        schedules.add(days)
    return len(schedules) == 1


_COLLECTION = re.compile(
    r"(?:^|:\s*)(?:top\s+)?(?P<count>[2-9]|[1-9]\d{1,2})\s+"
    r"(?:[\w’'&-]+,?\s+){0,6}"
    r"(?:opportunities|scholarships|internships?|jobs?|grants|fellowships"
    r"|awards|events|conferences|summits|openings)\b|\b(?:round-?up|list of)\b",
    re.I,
)
_ITEM = re.compile(
    r"\b(?:jobs?|internships?|positions?|vacancies|scholarships?|grants?"
    r"|fellowships?|awards?|opportunities|conferences?|summits?|events?)\b",
    re.I,
)


_ROLE = re.compile(
    r"\b(?:manager|officer|director|coordinator|assistant|specialist|advisor"
    r"|adviser|analyst|consultant|engineer|researcher|intern|associate"
    r"|administrator|editor|developer|accountant|lead|expert)\b", re.I)
_HOST = re.compile(
    r"\b(?:at|with) ((?:[A-Z][\w&.-]*)(?:\s+(?:of|and|the|[A-Z][\w&.-]*))*)")
_MULTI_EMPLOYER = re.compile(
    r"\b(?:at|across) (?:[\w-]+ ){0,3}(?:organi[sz]ations|companies"
    r"|institutions|universities|employers)\b", re.I)
_DIGEST = re.compile(
    r"\b(?:international|global) job opportunities\b"
    r"|\bscholarships (?:to study in|for (?:undergraduate|graduate|master(?:'s|s)?|phd)\b)"
    r"|\binternships (?:and|&) jobs for\b"
    r"|\b(?:global|international) opportunities (?:for|exclusive to)\b"
    r"|\bopportunities\b.*\b(?:currently|still) open\b"
    r"|\bjob openings\b.*\bworldwide\b"
    r"|\b(?:jobs|job opportunities|internships|fellowships|scholarships"
    r"|scholarship opportunities)\b.*\b(?:currently open|worldwide"
    r"|around the world|across the world|roundup|digest)\b"
    r"|\b(?:jobs|job opportunities|internships|fellowships|scholarships)\b"
    rf".*[-–—]\s+{MONTH}\s+{DAY},?\s+\d{{4}}\b", re.I)


def _role_host(heading):
    host = _HOST.search(heading)
    if host and _ROLE.search(heading[:host.start()]):
        return host[1].casefold()
    return None


def _numbered_collection(title, article, count, targets, labels, diagnostics):
    """Corroborate a collection title with its advertised numbered entries."""
    # A single employer may list several roles under one recruitment call.
    if re.search(r"\b(?:at|with)\s+(?!.*\b(?:organi[sz]ations|companies"
                 r"|institutions|universities|employers)\b)", title, re.I):
        return False, "single employer"
    shared_target = len(targets) == 1 and sum(targets.values()) >= 2
    entries = {}
    lead = []
    current = None
    for line in article.blocks:
        # WordPress sometimes flattens several numbered paragraphs together.
        parts = re.split(r"(?:^|\s)(\d{1,3})[.)]\s+", line)
        if current is not None:
            entries[current].append(parts[0])
        elif not entries:
            lead.append(parts[0])
        for index in range(1, len(parts), 2):
            number = int(parts[index])
            current = number if 1 <= number <= count else None
            if current is not None:
                entries[current] = [parts[index + 1]]
    # Each entry must carry its own application instruction or identify
    # its own provider. A matching count of documents or steps is insufficient.
    applications = set()
    providers = set()
    linked = set()
    named = set()
    listings = set()
    programmes = set()
    hosted = 0
    for lines in entries.values():
        label = lines[0].strip()
        if not label:
            continue
        instruction = r"\b(?:click here to apply|apply here|apply now|how to apply)\b"
        heading = re.split(instruction, label, maxsplit=1, flags=re.I)[0].strip()
        if (not (_ITEM.search(heading) or _ROLE.search(heading))
                or re.search(r"\b(?:eligibility|guidelines?|instructions?"
                             r"|requirements?|documents?|forms?|steps?)\b",
                             heading, re.I)
                or re.match(r"^(?:read|check|review|submit|apply|complete"
                            r"|follow|upload|download|visit|see)\b", heading, re.I)):
            continue
        named.add(heading.casefold())
        # A collection needs actual offer names, not repeated category labels.
        if (_ROLE.search(heading) and len(heading.split()) >= 2
                and not re.search(r"\b(?:tracks?|themes?|benefits?|criteria"
                                  r"|conditions|funding|places?|slots?|streams?"
                                  r"|categories|options|components)\b", heading, re.I)):
            listings.add(heading.casefold())
        programme = re.search(
            r"\b(?:[A-Z][\w-]* ){2,}(?:Fellowship|Scholarship|Grant|Award)\b",
            heading)
        if programme and not re.search(
                r"\b(?:tracks?|themes?|categories|streams?|levels?)\b", heading, re.I):
            programmes.add(programme[0].casefold())
        if re.search(instruction, " ".join(lines), re.I):
            applications.add(heading.casefold())
        provider = re.search(
            r"\b(?:(?:offered|awarded|provided|hosted|administered) by "
            r"|(?:Employer|Provider|Host institution):\s*)"
            r"([A-Z][\w&.-]*(?:\s+[A-Z][\w&.-]*)+)", label)
        if provider and _ITEM.search(label):
            providers.add(provider[1].strip().casefold())
        # A named role at a named organisation identifies a listing even
        # when the heading omits the word "job".
        host = _role_host(heading)
        if host:
            providers.add(host)
            hosted += 1
        if not host and heading.casefold() in labels:
            linked.add(labels[heading.casefold()])
    diagnostics.update(entries=len(entries), named=len(named), hosts=len(providers),
                       linked=len(linked), instructions=len(applications),
                       listings=len(listings), programmes=len(programmes))
    if len(linked) >= 2 and not shared_target and len(named) >= 2:
        return True, None
    if len(providers) >= 2 or (len(applications) >= 2 and not shared_target):
        return True, None
    if shared_target:
        return False, "repeated application target"
    if len(entries) == count and not targets:
        # Recruitment verbs within one numbered entry say nothing about the
        # other entries. Only the lead can supply that group-level context.
        if re.search(r"\b(?:is|are) (?:hiring|recruiting)\b"
                     r"|\b(?:submit|send) (?:your|their) cv\b"
                     r"|\bapply once\b"
                     r"|\b(?:single|one|same|shared|common) (?:application|deadline"
                     r"|employer|programme|program)\b", " ".join(lead), re.I):
            return False, "recruitment in lead"
        if len(providers) == 1 and hosted >= 2:
            return False, "single employer"
        if _MULTI_EMPLOYER.search(title) and len(listings) >= 2:
            return True, None
        if _DIGEST.search(title) and (len(listings) >= 2 or len(programmes) >= 2):
            return True, None
        if _DIGEST.search(title) and len(programmes) == 1:
            return False, "one named programme"
        if not (_DIGEST.search(title) or _MULTI_EMPLOYER.search(title)):
            return False, "no compilation framing"
    if len(entries) < 2:
        return False, "fewer than two numbered entries"
    if len(entries) != count:
        return False, "incomplete numbering"
    return False, "numbered entries without independent evidence"


def _roundup(title, article, link, diagnostics):
    """Require distinct listings or application paths within a collection."""
    collection = _COLLECTION.search(title)
    pair = collection and collection["count"] == "2"
    group = r"(?:roles|positions|tracks|jobs|places|programs|opportunities|internships|events)"
    awards = re.search(r"\b(?:fellowships|scholarships|grants|awards)\b", title, re.I)
    if awards:
        group = r"(?:fellowships|scholarships|grants|awards)"
    common_terms = (
        rf"{group} (?:share|use) "
        r"(?:(?:the )?same |a single |one |a common |a shared |an? )?"
        r"(?:application(?: form| process| portal)?|deadline|recruitment process"
        r"|selection process|closing date)\b")
    shared = any(re.search(
        r"\b(?:(?:single|one|common|shared) application (?:form )?|deadline )"
        r"for all (?:listed |these |of the )?"
        rf"{group}\b"
        rf"|\bapply once for all (?:listed )?{group}\b"
        rf"|\b(?:all|the) {common_terms}",
        line, re.I) for line in article.blocks)
    events = _event_roundup(title, article.blocks)
    if not collection and not events:
        return None, None
    source = urlsplit(link)
    names = set()
    applications = []
    labels = {}
    role_hosts = {}
    for href, label, section, item in article.links:
        try:
            target = urlsplit(urljoin(link, href))
        except ValueError:
            continue
        if target.scheme not in ("http", "https") or not target.netloc:
            continue
        destination = (target.netloc.lower(), target.path.rstrip("/"))
        if destination == (source.netloc, source.path.rstrip("/")):
            continue
        labels[re.sub(r"^\d+[.)]\s+", "", label).casefold()] = destination
        host = _role_host(label)
        if host:
            role_hosts[label.casefold()] = host
        if re.fullmatch(r"(?:click here to apply|apply(?: here| now| online)?"
                        r"|submit (?:your )?application)[.!]?", label, re.I):
            job_ids = tuple(sorted(
                value for key, value in parse_qsl(target.query)
                if key.casefold() in {"jobid", "job_id", "job-id"}
            ))
            applications.append((destination, job_ids, section))
        elif (target.netloc == source.netloc
              and re.match(r"^/\d{4}/\d\d/\d\d/[^/]+", target.path)
              and (_ITEM.search(label) or (item and len(label.split()) >= 3))
              and not re.search(r"\b(?:eligibility|guidelines?|instructions?"
                                r"|requirements?|faq|how to apply)\b", label, re.I)):
            names.add((destination, label.casefold(), section))
    targets = Counter(entry[:2] for entry in applications)
    sections = {entry[2] for entry in applications}
    diagnostics.update(targets=len(targets))
    if len(targets) >= 2 and len(sections) >= 2:
        return "separate applications", None
    if awards and collection and collection["count"]:
        # A track note within one award is local. A standalone instruction
        # after the final numbered award can govern the entire programme.
        last = re.compile(rf"^{collection['count']}[.)]\s+")
        closing = False
        for line in article.blocks:
            if re.match(r"^\d+[.)]\s+", line):
                closing = bool(last.match(line))
            elif closing and re.fullmatch(
                    r"(?:submit )?(?:one|single|shared|common) application"
                    r"(?: form)? for all (?:listed )?tracks[.!]?", line, re.I):
                shared = True
    # A group's shared terms may follow the list. A statement within one
    # listing cannot override distinct application destinations elsewhere.
    if shared:
        return None, "shared terms"
    if events:
        return "independently dated events", None
    if pair and any(re.search(
            r"\b(?:(?:one application (?:form )?|apply once) for (?:both|either)"
            rf"|hiring for both) (?:listed )?{group}\b"
            rf"|\bboth {common_terms}",
            line, re.I) for line in article.blocks):
        return None, "shared terms for both entries"
    # Links to roles at one employer do not establish independent calls.
    # Other listings, item deadlines and providers still need examination.
    if len(role_hosts) >= 2 and len(set(role_hosts.values())) == 1:
        names = {entry for entry in names if entry[1] not in role_hosts}
    if (len({entry[0] for entry in names}) >= 2
            and len({entry[1] for entry in names}) >= 2
            and len({entry[2] for entry in names}) >= 2):
        return "linked items", None
    # One application link may belong to just one listing. Only explicit
    # shared terms above override independent item deadlines.
    items = {}
    current = None
    for line in article.blocks:
        numbered = re.match(r"^\d+[.)]\s+", line)
        listing = _ITEM.search(line)
        # A subsection such as Benefits does not end the current listing.
        if (numbered or (line in article.headings and listing)) and not re.match(
                r"^(?:how to apply|eligibility|deadline)\b", line, re.I):
            current = line.casefold() if listing else None
        if current:
            items.setdefault(current, []).append(line)
    deadlines = set()
    for lines in items.values():
        dates, _ = _deadlines(lines)
        if len(dates) == 1:
            deadlines.add(dates[0])
    if len(deadlines) >= 2:
        return "items with separate deadlines", None
    if not collection["count"]:
        return None, "uncounted collection wording"
    matched, evidence = _numbered_collection(
        title, article, int(collection["count"]), targets, labels, diagnostics)
    if matched:
        return "numbered listings", None
    return None, evidence


def _event_roundup(title, blocks):
    """Identify distinct event listings with their own advertised dates."""
    if not re.search(r"\b(?:events|conferences|summits)\b", title, re.I):
        return False
    listings = {
        line.split("(", 1)[0].strip()
        for line in blocks
        if re.match(
            rf"^.{{1,120}}\b(?:conference|summit|congress|event)\b"
            rf".{{0,100}}\({MONTH}\s+{DAY}", line, re.I
        )
    }
    return len(listings) > 1


def _closed(title, blocks, extended):
    closed = bool(re.match(r"^\s*[\[(]?closed\b", title, re.I))
    for line in blocks:
        for match in _application_states(line):
            if extended and re.search(r"passed|expired", match[0], re.I):
                continue
            closed = not REOPENED.fullmatch(match[0])
    return closed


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
    if int(deadline[:4]) > 2100:
        return False
    if "T" in deadline:
        return datetime.fromisoformat(deadline) <= now
    return (deadline < now.astimezone(timezone(-timedelta(hours=12)))
        .date().isoformat())


def _posts(client, routes, sitemaps, live, failures):
    if "posts" in routes:
        fields = "id,link,date_gmt,title,content,categories"
        pages = _pages(client, routes["posts"], "posts", fields, live)
        try:
            first = next(pages, None)
        except _UnavailableArchive:
            if not sitemaps:
                raise
            print("No usable REST posts page, trying advertised sitemap",
                  flush=True)
        else:
            if first is not None:
                yield first
                yield from pages
            return
    links = _sitemap_urls(client, sitemaps, failures)
    for link in links:
        yield {"link": link}


def get_data(client, robots_text, records, rows, window):
    """Reconcile the RSS window against the complete archive."""
    failures = []
    feed, headers = {}, None
    try:
        body, headers = client.get(ENTRY, inventory=True)
        feed = _rss(body, failures)
    except ElementTree.ParseError:
        failures.append("Invalid RSS XML at /feed/")
    except RuntimeError as error:
        if not _gap(error):
            raise
        print(str(error), flush=True)
        failures.append(str(error))
    sitemaps = re.findall(r"(?im)^\s*sitemap\s*:\s*([^\s#]+)", robots_text)
    routes = _discover(client, headers, feed, sitemaps, failures)
    names = {}
    if "categories" in routes:
        terms = set()
        try:
            for term in _pages(client, routes["categories"],
                               "categories", "id,name", terms):
                window.check()
                name = term.get("name")
                names[term["id"]] = _text(name) if isinstance(name, str) else ""
            names = {key: names[key] for key in terms}
            if not all(names.values()):
                raise _InventoryGap("Missing category labels")
        except _InventoryGap as error:
            print(str(error), flush=True)
            failures.append(str(error))

    previous = {record["url"].rstrip("/"): record["id"] for record in records}
    visited = {}
    owners = {}
    live = set()
    gaps = {}
    closed = unsupported = 0
    placements = 0
    roundups = Counter()
    retained_evidence = {}
    diagnostics = {}
    protected = no_application = insufficient = 0
    for post in _posts(client, routes, sitemaps, live, failures):
        window.check()
        try:
            link = _url(post.get("link"))
        except ValueError:
            gaps[post["id"]] = f"Invalid link for post {post['id']}"
            print(gaps[post["id"]], flush=True)
            continue
        key = link.rstrip("/")
        identity = post.get("id", key)
        visited[identity] = key
        if "id" not in post:
            live.add(identity)
        if key in owners:
            rows.pop(owners[key], None)
            gaps[identity] = "Repeated article URL for distinct archive IDs"
            continue
        owners[key] = identity
        item = feed.get(key, {})
        category_ids = post.get("categories", [])
        if (not isinstance(category_ids, list)
                or any(type(i) is not int for i in category_ids)):
            gaps[identity] = f"Invalid categories for post {post['id']}"
            category_ids = []
        if ("categories" in routes and "id" in post
                and any(i not in names for i in category_ids)):
            gaps[identity] = f"Unresolved category for post {post['id']}"
        tags = [names[i] for i in category_ids if i in names]
        tags = list(dict.fromkeys(tags + item.get("tags", [])))
        heading = post.get("title", {})
        content = post.get("content", {})
        if (not isinstance(heading, dict) or not isinstance(content, dict)
                or not isinstance(heading.get("rendered", ""), str)
                or not isinstance(content.get("rendered", ""), str)):
            gaps[identity] = f"Invalid article fields for post {post['id']}"
            continue
        title = _text(heading.get("rendered")) or item.get("title")
        if content.get("protected"):
            protected += 1
            print(f"Skipping password-protected post {post['id']}", flush=True)
            continue
        try:
            parsed = _Article(content.get("rendered") or "")
            blocks = parsed.blocks
            if not blocks or not title:
                try:
                    article = _article_page(client, link)
                except RuntimeError as error:
                    if not _gap(error):
                        raise
                    print(str(error), flush=True)
                    gaps[identity] = str(error)
                    continue
                detail = _Article(article, full_page=True)
                if not title:
                    heading = re.search(r"<h1\b[^>]*>(.*?)</h1\s*>",
                                        article, re.I | re.S)
                    title = _text(heading[1]) if heading else detail.title
                tags = list(dict.fromkeys(tags + detail.tags))
                if not blocks:
                    parsed = detail
                    blocks = parsed.blocks
            if not title or not blocks:
                gaps[identity] = f"Missing article content at {urlsplit(link).path}"
                print(gaps[identity], flush=True)
                continue
            text = " ".join(blocks)
            reopened = any(REOPENED.fullmatch(match[0])
                           for line in blocks for match in _application_states(line))
            invitation = reopened or bool(INVITATION.search(text))
            application = invitation or NO_FIXED_DEADLINE.search(text) or re.search(
                r"\b(?:eligibility|eligible|applications?|apply|applicants?"
                r"|deadlines?|submissions?|nominations?)\b", text, re.I)
            if not application and key not in previous:
                no_application += 1
                continue
            structure = {}
            reason, evidence = _roundup(title, parsed, link, structure)
            if reason:
                roundups[reason] += 1
                continue
            choices, extended = _deadlines(blocks)
            explicitly_closed = _closed(title, blocks, extended)
            if not application and not explicitly_closed:
                no_application += 1
                continue
            now = datetime.now(timezone.utc)
            elapsed = choices and all(expired(d, now) for d in choices)
            if explicitly_closed or elapsed:
                if key in previous:
                    rows[identity] = {"url": link, "closed": True}
                closed += 1
                continue
            recurring = bool(ONGOING.search(text))
            ongoing = recurring or bool(NO_FIXED_DEADLINE.search(text))
            if (not choices and not reopened and _past_placement(
                    title, blocks, now, recurring, structure)):
                if key in previous:
                    rows[identity] = {"url": link, "closed": True}
                placements += 1
                continue
            if not choices and not reopened and _past_event(title, blocks, now):
                if key in previous:
                    rows[identity] = {"url": link, "closed": True}
                closed += 1
                continue
            if (not choices and not item and not ongoing and not reopened
                    and key not in previous):
                unsupported += 1
                continue
            # Feed membership and prior publication cannot turn advice into a call.
            editorial = EDITORIAL.intersection(tag.casefold() for tag in tags)
            uncategorized = not (tags or category_ids)
            if (not recurring and not invitation
                    and (editorial or uncategorized or not (choices or ongoing))):
                insufficient += 1
                continue
            if identity in gaps:
                continue
            eligible, hosts, location = _countries(blocks)
            try:
                published = _published(post, item)
            except (ValueError, TypeError, OverflowError):
                gaps[identity] = f"Invalid publication date at {urlsplit(link).path}"
                continue
            if evidence and _COLLECTION.search(title):
                retained_evidence[identity] = evidence
                diagnostics[identity] = (evidence, structure)
            elif not choices and _TERM.search(title):
                diagnostics[identity] = (
                    "rolling intake" if recurring else "placement not confirmed",
                    structure)
            rows[identity] = {
                "title": title, "url": item.get("url", link), "tags": tags,
                "published_at": published, "deadlines": choices,
                "closed": False, "ongoing": ongoing,
                "eligible": eligible, "hosts": hosts,
                "location": location,
            }
        except (ValueError, TypeError, OverflowError, KeyError, IndexError,
                RecursionError) as error:
            gaps[identity] = (f"Invalid article at {urlsplit(link).path}: "
                              f"{type(error).__name__}")
    window.check()
    for identity in rows.keys() - live:
        del rows[identity]
    unresolved = gaps.keys() & live
    if unresolved:
        failures.append(f"{len(unresolved)} unresolved articles. "
                        f"{gaps[next(iter(unresolved))]}")
    links = {visited[key] for key in live if key in visited}
    if len(links) != len(live & visited.keys()):
        failures.append("Repeated article URL for distinct archive IDs")
    missing = feed.keys() - links
    if missing and missing <= set(visited.values()) - links:
        body, _ = client.get(ENTRY, inventory=True)
        missing &= _rss(body, failures).keys()
    if missing:
        failures.append(f"{len(missing)} RSS links absent from the archive")
    window.check()
    if failures:
        raise _InventoryGap(" ".join(failures))
    candidates = Counter(retained_evidence[key] for key in live
                         if key in retained_evidence)
    print(f"Roundup evidence {dict(roundups)}. "
          f"Retained {sum(candidates.values())} calls with collection-like titles "
          f"{dict(candidates)}", flush=True)
    samples = [(previous[visited[key]], reason, counts)
               for key, (reason, counts) in diagnostics.items()
               if key in live and visited[key] in previous]
    for record_id, reason, counts in sorted(samples, key=lambda row: row[0])[:120]:
        if not re.fullmatch(r"[a-f0-9]{24}", record_id):
            continue
        print(f"Retained {record_id[:12]} {reason} {counts}", flush=True)
    print(f"Scanned {len(visited)} post URLs, {len(links)} in final inventory, "
          f"excluded {closed} "
          f"closed or expired calls, {placements} concluded placements, "
          f"{sum(roundups.values())} roundups, "
          f"{protected} protected posts, "
          f"{no_application} posts without application language, "
          f"{insufficient} posts with insufficient invitation evidence, "
          f"{unsupported} archive entries without availability evidence, "
          f"retained {sum(not row['closed'] for row in rows.values())} "
          "individual announcements", flush=True)
