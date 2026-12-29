"""Collect public WordPress posts and inspect potentially current calls."""

from datetime import datetime, timezone
import html
import json
import re
from urllib.parse import urlsplit

SOURCE = "youth-opportunities"
WEBSITE = "https://www.youthop.com/"
API = WEBSITE + "wp-json/wp/v2/"
POSTS = API + "posts"


class Unavailable(RuntimeError):
    """A single URL remains unavailable after any permitted retry."""


class Gone(RuntimeError):
    """The requested post endpoint explicitly returned HTTP 410."""


def text(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def closing(post):
    flag = post.get("has-deadline")
    epoch = post.get("deadline")
    if flag in (None, False, 0, "0", ""):
        return None
    if flag not in (True, 1, "1"):
        raise ValueError(f"Unknown deadline flag for post {post['id']}")
    if epoch in (None, False, 0, "0", ""):
        return None
    if not str(epoch).isascii() or not str(epoch).isdecimal():
        raise ValueError(f"Invalid deadline for post {post['id']}")
    return datetime.fromtimestamp(int(epoch), timezone.utc)


def inventory(client, endpoint, missing):
    posts = {}
    gaps = []
    seen_pages = set()
    entries = 0
    page = pages = 1
    total = None
    while page <= pages:
        try:
            body, headers = client.get(
                f"{endpoint}?per_page=100&page={page}", inventory=True
            )
        except Unavailable as error:
            gaps.append(f"page {page}: {error}")
            page += 1
            continue
        try:
            count = int(headers["X-WP-Total"])
            last = int(headers["X-WP-TotalPages"])
            if page == 1:
                total, pages = count, last
            batch = json.loads(body)
        except (ValueError, TypeError, KeyError):
            gaps.append(f"Unreadable {endpoint} page {page}")
            page += 1
            continue
        if (count != total or last != pages or not isinstance(batch, list)
                or len(batch) != min(100, total - 100 * (page - 1))):
            gaps.append(f"Inconsistent {endpoint} page {page}")
        if not isinstance(batch, list):
            page += 1
            continue
        entries += len(batch)
        page_ids = []
        for post in batch:
            native_id = post.get("id") if isinstance(post, dict) else None
            if type(native_id) is not int or native_id <= 0:
                gaps.append(f"Invalid ID on {endpoint} page {page}")
                continue
            page_ids.append(native_id)
            if posts.setdefault(native_id, post) != post:
                gaps.append(f"Conflicting {endpoint} ID {native_id}")
        page_key = tuple(sorted(page_ids))
        if page_key and page_key in seen_pages:
            gaps.append(f"Repeated {endpoint} page {page}")
        seen_pages.add(page_key)
        print(f"{endpoint}: {page}/{pages}, {len(batch)} entries", flush=True)
        page += 1
    if entries != total and not gaps:
        gaps.append(f"Incomplete {endpoint} archive")
    missing.extend(gaps)
    return posts


def add_categories(client, rows, missing):
    taxonomy = inventory(client, API + "categories", missing)
    if missing:
        return
    for row in rows:
        row["category_names"] = [
            text(taxonomy[key]["name"]) for key in row["categories"]
        ]


def detail(client, post):
    native_id = post["id"]
    body, _ = client.get(f"{POSTS}/{native_id}")
    try:
        return validate_article(body, post)
    except (ValueError, TypeError, KeyError, AttributeError,
            OverflowError, OSError) as error:
        raise Unavailable(f"Invalid article {native_id}: {error}") from error


def validate_article(body, post):
    native_id = post["id"]
    article = json.loads(body)
    if not isinstance(article.get("link"), str) or re.search(
            r"[\s\x00-\x1f\\]", article["link"]):
        raise ValueError("Invalid article link")
    link = urlsplit(article["link"])
    if (article["id"] != native_id or article["status"] != "publish"
            or article["type"] != "post" or link.scheme != "https"
            or link.netloc != urlsplit(WEBSITE).netloc
            or not link.path.strip("/")
            or not text(article["title"]["rendered"])
            or not text(article["content"]["rendered"])):
        raise ValueError(f"Invalid public article {native_id}")
    if closing(article) != closing(post):
        raise ValueError(f"Deadline changed during scan for post {native_id}")
    return article


def get_data(client):
    missing = []
    posts = inventory(client, POSTS, missing)
    now = datetime.now(timezone.utc)
    candidates = []
    elapsed = {}
    for post in posts.values():
        try:
            deadline = closing(post)
        except (ValueError, OverflowError, OSError) as error:
            missing.append(f"Invalid post {post['id']}: {error}")
            continue
        if deadline and deadline < now:
            elapsed[str(post["id"])] = deadline.isoformat()
        else:
            candidates.append(post)
    print(f"Archive: {len(posts)} posts, {len(elapsed)} expired, "
          f"{len(candidates)} candidates", flush=True)
    rows = []
    for index, post in enumerate(candidates, 1):
        try:
            rows.append(detail(client, post))
        except Gone as error:
            print(f"{error}, skipping removed post", flush=True)
        except Unavailable as error:
            missing.append(str(error))
        print(f"Article {index}/{len(candidates)}", flush=True)
    if rows:
        add_categories(client, rows, missing)
    if missing:
        raise RuntimeError(f"{len(missing)} unresolved gaps: {missing[0]}")
    return rows, elapsed
