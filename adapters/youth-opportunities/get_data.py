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


class CoverageGap(RuntimeError):
    """The scan finished with unresolved pages or articles."""


class Unavailable(RuntimeError):
    """A single URL remains unavailable after any permitted retry."""


class Gone(RuntimeError):
    """The requested post endpoint explicitly returned HTTP 410."""


def text(value):
    plain = re.sub(r"<[^>]*>", " ", value or "")
    return " ".join(html.unescape(plain).split())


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


def inventory(client, endpoint, missing, window):
    posts = {}
    conflicts = set()
    seen_pages = set()
    entries = 0
    page = pages = 1
    total = None
    while page <= pages:
        window.check()
        try:
            body, headers = client.get(
                f"{endpoint}?per_page=100&page={page}", inventory=True
            )
        except (Unavailable, ValueError, LookupError) as error:
            missing.append(f"page {page}: {error}")
            # A second page can supply totals after a failed first request.
            if page == 1:
                pages = page + 1
            page += 1
            continue
        try:
            count = int(headers["X-WP-Total"])
            last = int(headers["X-WP-TotalPages"])
            if count < 0 or last != (count + 99) // 100:
                raise ValueError("Invalid archive totals")
            if total is None:
                total, pages = count, last
            batch = json.loads(body)
        except (ValueError, TypeError, KeyError, RecursionError):
            missing.append(f"Unreadable {endpoint} page {page}")
            if page == 1 and total is None:
                pages = page + 1
            page += 1
            continue
        if (count != total or last != pages or not isinstance(batch, list)
                or len(batch) != min(100, total - 100 * (page - 1))):
            missing.append(f"Inconsistent {endpoint} page {page}")
        pages = max(pages, last)
        if not isinstance(batch, list):
            page += 1
            continue
        entries += len(batch)
        page_ids = []
        for post in batch:
            native_id = post.get("id") if isinstance(post, dict) else None
            if type(native_id) is not int or native_id <= 0:
                missing.append(f"Invalid ID on {endpoint} page {page}")
                continue
            page_ids.append(native_id)
            if posts.setdefault(native_id, post) != post:
                conflicts.add(native_id)
                missing.append(f"Conflicting {endpoint} ID {native_id}")
        page_key = tuple(sorted(page_ids))
        if page_key and page_key in seen_pages:
            missing.append(f"Repeated {endpoint} page {page}")
        seen_pages.add(page_key)
        print(f"{endpoint}: {page}/{pages}, {len(batch)} entries", flush=True)
        page += 1
    if total is not None and entries != total:
        missing.append(f"Incomplete {endpoint} archive")
    for native_id in conflicts:
        del posts[native_id]
    return posts


def detail(client, post):
    native_id = post["id"]
    body, _ = client.get(f"{POSTS}/{native_id}")
    try:
        return validate_article(body, post)
    except (ValueError, TypeError, KeyError, AttributeError,
            OverflowError, OSError, RecursionError) as error:
        raise Unavailable(f"Invalid article {native_id}: {error}") from error


def validate_article(body, post):
    native_id = post["id"]
    article = json.loads(body)
    if not isinstance(article.get("link"), str) or re.search(
            r"[\s\x00-\x1f\\]", article["link"]):
        raise ValueError("Invalid article link")
    link = urlsplit(article["link"])
    if (type(article["id"]) is not int or article["id"] != native_id
            or article["status"] != "publish"
            or article["type"] != "post" or link.scheme != "https"
            or link.netloc != urlsplit(WEBSITE).netloc
            or not link.path.strip("/")
            or not text(article["title"]["rendered"])
            or not text(article["content"]["rendered"])):
        raise ValueError(f"Invalid public article {native_id}")
    if closing(article) != closing(post):
        raise ValueError(f"Deadline changed during scan for post {native_id}")
    return article


def get_data(client, window, result):
    """Keep complete articles in the caller's handoff as they arrive."""
    elapsed = result["elapsed"]
    missing = []
    posts = inventory(client, POSTS, missing, window)
    now = datetime.now(timezone.utc)
    candidates = []
    for post in posts.values():
        window.check()
        try:
            deadline = closing(post)
        except (ValueError, OverflowError, OSError) as error:
            missing.append(f"Invalid post {post['id']}: {error}")
            continue
        if deadline and deadline <= now:
            elapsed[str(post["id"])] = deadline.isoformat()
        else:
            candidates.append(post)
    print(f"Archive: {len(posts)} posts, {len(elapsed)} expired, "
          f"{len(candidates)} candidates", flush=True)
    taxonomy = {}
    if candidates:
        taxonomy = inventory(client, API + "categories", missing, window)
    for index, post in enumerate(candidates, 1):
        window.check()
        try:
            article = detail(client, post)
            keys = article["categories"]
            if not isinstance(keys, list) or any(
                    type(key) is not int or key <= 0 for key in keys):
                raise ValueError("Invalid category IDs")
            names = [text(taxonomy[key]["name"]) for key in keys]
            if not all(names):
                raise ValueError("Empty category name")
            article["category_names"] = names
            result["rows"].append(article)
        except Gone as error:
            result["removed"].append(post["id"])
            print(f"{error}, confirmed removal", flush=True)
        except (Unavailable, ValueError, LookupError, TypeError) as error:
            missing.append(f"Article {post['id']}: {error}")
        print(f"Article {index}/{len(candidates)}", flush=True)
    if missing:
        raise CoverageGap(f"{len(missing)} unresolved gaps: {missing[0]}")
