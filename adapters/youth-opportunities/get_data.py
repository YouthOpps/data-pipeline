"""Discover every Browse card and enrich its native ID via the public posts API."""

import html
from html.parser import HTMLParser
import json
import re
from urllib.parse import parse_qs, urljoin, urlsplit

SOURCE = "youth-opportunities"
WEBSITE = "https://www.youthop.com/"
BROWSE = WEBSITE + "search/"
API = WEBSITE + "wp-json/wp/v2/"


def text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


class BrowsePage(HTMLParser):
    def __init__(self, content):
        super().__init__()
        self.cards = {}
        self.last_page = 1
        self.current_page = None
        self.marker = None
        self.has_next = False
        self.card = None
        self.location_depth = 0
        self.feed(content)
        self.close()
        if self.card is not None or not re.search(r"</body\s*>", content, re.I):
            raise ValueError("Incomplete Browse response")

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        classes = (values.get("class") or "").split()
        if tag == "span" and ("current" in classes and "page-numbers" in classes
                              or values.get("aria-current") == "page"):
            self.marker = []
        if tag in ("a", "link"):
            target = urlsplit(urljoin(BROWSE, values.get("href") or ""))
            page = parse_qs(target.query).get("sf_paged", [""])[0]
            is_next = "next" in (values.get("rel") or "").lower().split()
            if (page.isdecimal() and target.scheme == "https"
                    and target.netloc == urlsplit(BROWSE).netloc
                    and target.path.rstrip("/") == "/search"):
                self.last_page = max(self.last_page, int(page))
                self.has_next |= is_next
            elif is_next:
                raise ValueError("Unreadable Browse next-page link")
        if tag == "article":
            if self.card is not None:
                raise ValueError("Missing end of a Browse card")
            match = re.fullmatch(r"post-([1-9][0-9]*)", values.get("id") or "")
            self.card = {
                "id": int(match[1]) if match else None,
                "slugs": [name[9:] for name in classes if name.startswith("category-")],
                "url": None, "location": "", "advertisement": False,
                "visible_deadline": None,
            }
        if self.card is None:
            return
        if tag == "ins" and "adsbygoogle" in classes:
            self.card["advertisement"] = True
        if tag == "a" and values.get("itemprop") == "url" and values.get("href"):
            self.card["url"] = urljoin(WEBSITE, values["href"])
        if values.get("itemprop") == "startDate":
            self.card["visible_deadline"] = values.get("content") or values.get("datetime")
        if tag == "span" and (self.location_depth or values.get("itemprop") == "location"):
            self.location_depth += 1

    def handle_data(self, value):
        if self.marker is not None:
            self.marker.append(value)
        if self.card and self.location_depth:
            self.card["location"] += value

    def handle_endtag(self, tag):
        if tag == "span" and self.marker is not None:
            current = "".join(self.marker).strip()
            self.marker = None
            if current.isdecimal():
                self.current_page = int(current)
                self.last_page = max(self.last_page, self.current_page)
        if tag == "span" and self.location_depth:
            self.location_depth -= 1
        if tag != "article" or self.card is None:
            return
        card, self.card = self.card, None
        self.location_depth = 0
        if not card["id"] and card["advertisement"]:
            return
        link = urlsplit(card["url"] or "")
        if (not card["id"] or link.scheme != "https"
                or link.netloc != urlsplit(WEBSITE).netloc or not link.path.strip("/")):
            raise ValueError("Browse card missing its native ID or public URL")
        card["location"] = text(card["location"]) or None
        if card["id"] in self.cards:
            raise ValueError("Repeated native ID on one Browse page")
        self.cards[card["id"]] = card


def _categories(client):
    names = {}
    page = 1
    while True:
        body, headers = client.get(
            API + f"categories?per_page=100&page={page}", inventory=True
        )
        entries = json.loads(body)
        for entry in entries:
            names[entry["slug"]] = text(entry["name"])
        if page >= int(headers.get("X-WP-TotalPages", "1")):
            return names
        if not entries:
            raise ValueError("Category pagination stopped early")
        page += 1


def _browse_pause(elapsed):
    pause = min(180, max(60, 3 * elapsed))
    print(f"Browse request took {elapsed:.1f}s; waiting at least {pause:.1f}s", flush=True)
    return pause


def get_data(client):
    """Traverse all announced pages, independent of any previous IDs or deadlines."""
    cards = {}
    page = last = 1
    page_size = None
    client.limiter.inventory_pause = _browse_pause
    while page <= last:
        url = BROWSE if page == 1 else BROWSE + f"?sf_paged={page}"
        print(f"Browse page {page}", flush=True)
        body, _ = client.get(url, inventory=True)
        listing = BrowsePage(body)
        if listing.current_page is not None and listing.current_page != page:
            raise ValueError(f"Expected page {page}, received {listing.current_page}")
        if page == 1:
            last, page_size = listing.last_page, len(listing.cards)
            # A full native page without navigation can be a broken page template.
            if last == 1 and page_size >= 15:
                raise ValueError("Full Browse page without pagination evidence")
        elif listing.last_page != last:
            raise ValueError(f"Browse pagination shifted while reading page {page}")
        if listing.has_next and page >= last:
            raise ValueError(f"Invalid next-page link on Browse page {page}")
        if not listing.cards:
            if page == last == 1 and re.search(
                r">\s*No (?:opportunities|results) found[.!]?\s*<", body, re.I
            ):
                return []
            raise ValueError(f"No usable Browse cards on page {page}")
        if page < last and len(listing.cards) != page_size:
            raise ValueError(f"Incomplete intermediate Browse page {page}")
        if listing.cards.keys() & cards.keys():
            raise ValueError(f"Overlapping Browse results on page {page}")
        cards.update(listing.cards)
        page += 1
    client.limiter.inventory_pause = None
    print(f"Scanned {last} Browse pages and found {len(cards)} announcements")

    names = _categories(client)
    rows = []
    ids = list(cards)
    for offset in range(0, len(ids), 100):
        batch = ids[offset:offset + 100]
        query = ",".join(map(str, batch))
        print(f"Posts batch {offset // 100 + 1}, {len(batch)} IDs", flush=True)
        body, _ = client.get(API + f"posts?include={query}&per_page=100", inventory=True)
        posts = {item["id"]: item for item in json.loads(body)}
        if not posts.keys() >= set(batch):
            raise ValueError("Requested announcements missing from posts API")
        for native_id in batch:
            card, post = cards[native_id], posts[native_id]
            tags = {names.get(slug, slug) for slug in card["slugs"]}
            if not tags and post.get("category"):
                tags.add(text(post["category"]["name"]))
            rows.append({**card, "tags": sorted(tags), "title": text(post["title"]),
                         "has_deadline": post.get("has-deadline"),
                         "deadline": post.get("deadline")})
    return rows
