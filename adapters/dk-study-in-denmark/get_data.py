"""Discover Danish ministry funding articles and their named programmes."""

from collections import deque
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
from urllib.parse import urldefrag, urljoin, urlsplit
from xml.etree import ElementTree

SOURCE = "dk-study-in-denmark"
WEBSITE = "https://studyindenmark.dk/"
ENTRY = WEBSITE + "study-options/scholarships"
PHD = WEBSITE + "study-options/what-can-i-study/phd-and-research"
MAP = WEBSITE + "sitemap.xml.gz"

# These keys preserve already published IDs across variations in section titles.
NAMES = {
    "government": r"\bDanish government scholarships?\b",
    "nordplus": r"\bNordplus\b",
    "erasmus-mundus": r"\bErasmus\s+Mundus\b",
    "erasmus": r"\bErasmus(?!\s+Mundus)\b",
    "fulbright": r"\bFulbright\b",
    "su": r"\b(?:Danish )?State Educational Support\b|\(SU\)",
    "industrial-phd": r"\bIndustrial\s+Ph\.?\s*D\.?\b",
}
FUNDING = re.compile(r"\b(?:scholarships?|grants?|fellowships?|stipends?)\b", re.I)


def _read(client, url, gaps, *, inventory=False, retry=None):
    """Defer only URL failures. Access restrictions and budget stops propagate."""
    try:
        body, _ = client.get(url, inventory=inventory)
        return body
    except ValueError as error:
        # A bad redirect or response encoding affects only this route.
        gaps.append(f"Invalid response at {urlsplit(url).path}: {type(error).__name__}")
        return None
    except RuntimeError as error:
        if re.fullmatch(r"HTTP (?:404|410|5\d\d) at /.*", str(error)):
            if retry is not None:
                retry.append(url)
                return None
        elif (str(error) != "Publisher redirect limit exceeded"
              and not isinstance(error.__cause__, (OSError, HTTPException))):
            raise
        # The client already handles bounded transport retries and redirects.
        gaps.append(str(error))
        return None


def _article_urls(client, gaps):
    """Follow all sitemap indexes, regardless of child count or filename."""
    queue = [MAP]
    visited, articles = set(), {ENTRY, PHD}
    while queue:
        url = queue.pop()
        if url in visited:
            continue
        visited.add(url)
        body = _read(client, url, gaps, inventory=True)
        if body is None:
            continue
        path = urlsplit(url).path
        try:
            root = ElementTree.fromstring(body)
        except ElementTree.ParseError as error:
            gaps.append(f"Invalid sitemap at {path}: {error}")
            continue
        kind = root.tag.split("}")[-1]
        if kind not in ("sitemapindex", "urlset"):
            gaps.append(f"Unrecognized sitemap at {path}")
            continue
        for item in root:
            if item.tag.split("}")[-1] not in ("sitemap", "url"):
                continue
            location = item.findtext("{*}loc", "").strip()
            if not location:
                gaps.append(f"Missing sitemap location at {path}")
                continue
            try:
                target = urlsplit(location)
                if not (target.path or target.netloc or target.query):
                    raise ValueError("Invalid sitemap location")
                address = urldefrag(urljoin(url, location)).url
                parts = urlsplit(address)
            except ValueError:
                gaps.append(f"Invalid sitemap location at {path}")
                continue
            local = parts.scheme == "https" and parts.netloc == "studyindenmark.dk"
            if kind == "urlset" and not (
                parts.path.startswith("/study-options/")
                and re.search(r"scholar|grant|stipend|fund|fellowship|phd", parts.path, re.I)
                and not re.search(r"\.[a-z0-9]{2,5}$", parts.path, re.I)
            ):
                continue
            if kind == "urlset" and not local and target.netloc:
                continue
            if ((target.scheme and not target.netloc)
                    or re.search(r"[\s\x00-\x1f\x7f\\]|%(?![0-9a-fA-F]{2})", location)):
                gaps.append(f"Invalid sitemap location at {path}")
                continue
            if kind == "sitemapindex":
                if local:
                    queue.append(address)
                else:
                    gaps.append(f"Off-origin child sitemap at {path}")
            elif local:
                articles.add(address.rstrip("/"))
    print(f"Visited {len(visited)} sitemap routes, found {len(articles)} funding article routes")
    return [ENTRY, PHD, *sorted(articles - {ENTRY, PHD})]


class Article(HTMLParser):
    """Keep the rendered article, removing unrelated site navigation and scripts."""

    VOID = {"img", "br", "hr", "input", "source", "area", "base", "meta", "link",
            "wbr", "embed", "track", "col", "param"}

    def __init__(self, content, fragment=False):
        super().__init__()
        self.parts = []
        self.depth = int(fragment)
        self.heading = False
        self.skip = 0
        self.feed(content)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "nav", "footer", "aside"):
            self.skip += 1
        if self.skip or tag in self.VOID:
            return
        if self.depth or dict(attrs).get("id") == "view":
            self.depth += 1
        if self.depth and tag in ("p", "li", "tr", "dd") and self.parts:
            self.parts[-1][1].append("\n")
        if self.depth and tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.parts.append(("", []))
            self.heading = True

    def handle_data(self, data):
        if not self.depth or self.skip or not data.strip():
            return
        if not self.parts:
            self.parts.append(("", []))
        heading, body = self.parts[-1]
        if self.heading:
            self.parts[-1] = (heading + " " + data.strip(), body)
        else:
            body.append(data.strip())

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        if tag in ("script", "style", "noscript", "nav", "footer", "aside"):
            self.skip = max(0, self.skip - 1)
        elif self.depth and not self.skip:
            self.depth -= 1
            if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
                self.heading = False


def _sections(body):
    # The public Plone page may supply the article as rich text in window.__data.
    state = re.search(r"window\.__data\s*=\s*(\{.*?\})\s*;?\s*</script>", body, re.S)
    if state:
        try:
            article = json.loads(state[1])["content"]["data"]["text"]["data"]
            if isinstance(article, str) and article.strip():
                return Article(article, fragment=True).parts
        except (ValueError, KeyError, TypeError):
            pass
    if not re.search(r"</body\s*>", body, re.I):
        raise ValueError("Incomplete article document")
    return Article(body).parts


def _funding_window(context):
    """Only award application windows attached to one programme are relevant."""
    award = r"(?:scholarship|grant|fellowship|stipend)"
    window = {}
    if re.search(rf"\b{award} applications (?:are|have) (?:now )?closed\b",
                 context, re.I):
        window["closed"] = True
    dates = re.findall(
        rf"\b{award} application deadline\s*(?::|is)\s*"
        r"(\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d))?"
        r"|\d{1,2}\s+[A-Za-z]+\s+\d{4})(?![T\d]|\s+\d\d?:)",
        context, re.I)
    if len(set(dates)) == 1:
        window["deadline"] = dates[0]
    return window


def _matches(value):
    return {key: match[0] for key, pattern in NAMES.items()
            if (match := re.search(pattern, value, re.I))}


def _prefer(records, candidate):
    """A primary, directly dated section wins over passing or undated mentions."""
    def priority(item):
        window = bool(item.get("closed") or item.get("deadline"))
        primary = item["url"] == (PHD if item["track"] == "industrial-phd" else ENTRY)
        return window, primary, item["in_heading"], len(item["context"])

    key = candidate["track"]
    if key not in records or priority(candidate) > priority(records[key]):
        records[key] = candidate


def _programmes(url, sections):
    results = {}
    content = []
    for raw, words in sections:
        heading = " ".join(raw.split())
        if heading.casefold() == "find your study programme":
            break
        paragraphs = [" ".join(p.split()) for p in " ".join(words).splitlines() if p.strip()]
        body = " ".join(paragraphs)
        content.extend((heading, body))
        if not body:
            continue
        tracks = _matches(heading)
        if (not tracks and FUNDING.search(heading) and len(heading.split()) > 1
                and not re.search(r"tuition fees|how to|overview|available|other |find |\?", heading, re.I)
                and re.search(r"applicants?|apply|eligible|awarded|funded", body, re.I)):
            tracks = {"programme-" + heading.casefold(): heading}

        # Associate unlabelled continuations with the most recent single programme.
        # A paragraph listing several names must not close all of them.
        blocks = {key: [] for key in tracks}
        labels = {key: heading for key in tracks}
        active = next(iter(tracks)) if len(tracks) == 1 else None
        for paragraph in paragraphs:
            mentions = _matches(paragraph)
            if mentions:
                active = next(iter(mentions)) if len(mentions) == 1 else None
                for key, name in mentions.items():
                    if url == (PHD if key == "industrial-phd" else ENTRY):
                        labels.setdefault(key, name)
                        blocks.setdefault(key, [])
            if active in blocks:
                blocks[active].append(paragraph)
        for key, words_for_track in blocks.items():
            context = " ".join([labels[key], *words_for_track])
            if key == "industrial-phd" and not re.search(r"grant|funding", context, re.I):
                continue
            _prefer(results, {"track": key, "heading": labels[key], "url": url,
                              "in_heading": key in tracks, "context": context,
                              **_funding_window(context)})

    if url in (ENTRY, PHD) and not results and not re.search(
        r"\bno (?:current )?(?:scholarships|funding programmes|grants) (?:are )?available\b",
        " ".join(content), re.I
    ):
        raise ValueError(f"No interpretable programme inventory at {url}")
    return results


def get_data(client):
    records = {}
    gaps = []
    pending = deque(_article_urls(client, gaps))
    deferred = set()
    scanned = 0
    while pending:
        url = pending.popleft()
        body = _read(client, url, gaps, retry=None if url in deferred else pending)
        if body is None:
            deferred.add(url)
            continue
        try:
            programmes = _programmes(url, _sections(body))
        except ValueError as error:
            gaps.append(f"Invalid article at {urlsplit(url).path}: {error}")
            continue
        for candidate in programmes.values():
            _prefer(records, candidate)
        scanned += 1
    if gaps:
        raise RuntimeError(f"Unresolved collection gaps ({len(gaps)}): {gaps[0]}")
    print(f"Scanned {scanned} articles and found {len(records)} named programmes")
    return list(records.values())
