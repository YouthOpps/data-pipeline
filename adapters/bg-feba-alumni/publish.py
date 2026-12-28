"""Format FEBA Alumni opportunities and publish a complete source pair."""

import datetime as dt
import hashlib
import html
import re
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from common import data_source

SOURCE_ID = "bg-feba-alumni"
SOURCE_URL = "https://febalumni.org/news/"
WEBSITE_URL = "https://febalumni.org/"
LANGUAGE = "bg/en"
PUBLISHER_COUNTRY = "BG"
PUBLISHER_TYPE = "unknown"
ATTRIBUTION = "FEBA Alumni"

_RELEVANT = re.compile(
    r"стипенд|scholarship|академи|обучени|certificate|"
    r"сертификат|training|стаж|internship|volunteer|добровол",
    re.I,
)
_EXCLUDE = re.compile(
    r"победител|наградени|резултатите от|приключи|връчени|awarded|"
    r"winners|отличи|партньори на представянето|проведе се|"
    r"(?<!ще )се проведе",
    re.I,
)
_CALL = re.compile(
    r"обявяват? конкурс|кра(?:ен|йният) срок|кандидатств|възможност за|"
    r"записван|обявяват? стипенд|стипендиантска програма|"
    r"прием на кандидатури|applications? open|apply now|open call",
    re.I,
)
_CATEGORIES = (
    ("scholarships", r"стипенд|scholarship"),
    ("training", r"академи|обучени|certificate|сертификат|training"),
    ("internships", r"стаж|internship"),
    ("volunteering", r"volunteer|добровол"),
)


def post_application_deadlines(title, body):
    """Keep confirmed dates unless an unresolved extension supersedes them."""
    months = {
        "януари": 1,
        "февруари": 2,
        "март": 3,
        "април": 4,
        "май": 5,
        "юни": 6,
        "юли": 7,
        "август": 8,
        "септември": 9,
        "октомври": 10,
        "ноември": 11,
        "декември": 12,
    }
    day = r"([0-9](?:\s*[0-9])?)"
    year = r"([0-9](?:\s*[0-9]){3})(?!\s*[0-9])"
    date = (
        day
        + r"\s*\.\s*"
        + day
        + r"\s*\.\s*"
        + year
        + "|"
        + day
        + r"\s+("
        + "|".join(months)
        + r")\s+"
        + year
    )
    markers = re.compile(
        r"кра(?:ен|йният|йния) срок\b|Срок и начин на кандидатстване\b|"
        r"Срокове за кандидатстване\b|Срокове Кандидатстване\b|"
        r"важни срокове:\s*(?=\d+\.\d+\.\d{4}\s*[-–]\s*"
        r"изпращане на документите за кандидатстване)|"
        r"срокът (?:за кандидатстване )?(?:е )?удължен\b|"
        r"удължаваме срока\b|(?:application )?deadline (?:has been |is )?"
        r"extended\b", re.I
    )
    dates = set()
    extensions = set()
    unresolved_extension = False
    for text in (title, body):
        for marker in markers.finditer(text):
            suffix = text[marker.end() :]
            label = marker.group(0).lower()
            extension = "удълж" in label or "extended" in label
            if label.startswith("кра"):
                prefix = (
                    r"\s*(?:срок\s+)?(?:за\s+(?:кандидатстване|"
                    r"подаване на документи|регистрация|записване)\s*)?"
                    r"[:–-]?\s*(?:е\s+)?(?:до\s*)?"
                )
                change = re.match(
                    r"\s*(?:за кандидатстване\s+)?(?:е\s+)?"
                    r"(?:удължен|се удължава|променен)\b", suffix, re.I
                )
                if change:
                    extension = True
                    suffix = suffix[change.end():]
            elif label.startswith("срок и"):
                prefix = r"\s*:\s*Документите подавайте[^;]{0,180}?\sдо\s+"
            elif label.startswith("важни"):
                prefix = ""
            else:
                prefix = r"\s*:\s*(?:от\s+[^;]{1,40}?\sдо\s+)?"
            if extension:
                prefix = r"\s*[:–-]?\s*(?:до|to)\s+"
            match = re.match(prefix + "(?:" + date + ")", suffix, re.I)
            if match is None:
                unresolved_extension |= extension
                continue
            d, month, y, word_d, word_month, word_y = match.groups()
            try:
                closing = dt.date(
                    int(re.sub(r"\s", "", y or word_y)),
                    (
                        int(re.sub(r"\s", "", month))
                        if month
                        else months[word_month.lower()]
                    ),
                    int(re.sub(r"\s", "", d or word_d)),
                )
            except ValueError:
                unresolved_extension |= extension
                continue
            dates.add(closing.isoformat())
            if extension:
                extensions.add(closing.isoformat())
    if unresolved_extension:
        return None
    if extensions and max(extensions) >= max(dates):
        return (max(extensions),)
    return tuple(sorted(dates)) if dates else None


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def format_records(posts, previous, checked):
    """Keep unknown deadlines and preserve the original URL-derived IDs."""
    today = checked.astimezone(ZoneInfo("Europe/Sofia")).date().isoformat()
    now = checked.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    old = {item["id"]: item for item in previous}
    records = {}
    expired = 0
    for post in posts:
        title = plain(post["title"]["rendered"])
        if not title:
            raise ValueError(f"Missing title for post {post['id']}")
        if not _RELEVANT.search(title) or not _CALL.search(title):
            continue
        if _EXCLUDE.search(title):
            continue
        body = plain(post["content"]["rendered"])
        if not body:
            raise ValueError(f"Missing call body for post {post['id']}")
        if re.search(
            r"(?:приемът|кандидатстването|регистрацията) приключи|"
            r"applications? (?:are|is) closed|no longer accepting applications",
            body, re.I
        ):
            continue
        editorial = re.search(r"(?:разговор с|интервю с)\s", body, re.I)
        if editorial and not re.search(
            r"обявяват? стипенд|кандидатств|прием на кандидат|записван|"
            r"краен срок|applications? open|apply now|open call", title, re.I
        ):
            continue
        dates = post_application_deadlines(title, body)
        if dates and max(dates) < today:
            expired += 1
            continue
        url = post["link"]
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc not in (
            "febalumni.org", "www.febalumni.org"
        ):
            raise ValueError(f"Invalid notice link for post {post['id']}")
        category = next(
            name for name, pattern in _CATEGORIES
            if re.search(pattern, title, re.I)
        )
        key = hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24]
        if key in records:
            raise ValueError("Duplicate FEBA notice URL")
        published = post.get("date_gmt")
        if published:
            stamp = dt.datetime.fromisoformat(published)
            published = stamp.replace(tzinfo=dt.timezone.utc).isoformat(
                timespec="milliseconds"
            ).replace("+00:00", "Z")
        record = {
            "id": key,
            "title": title,
            "url": url,
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "published_at": published,
            "summary": "",
            "tags": [category],
            "location": None,
            "deadline": dates[0] if dates and len(dates) == 1 else None,
            "language": LANGUAGE,
            "category": category,
            "categories": [category],
            "kind": "opportunity",
            "host_countries": ["BG"],
            "eligible_countries": [],
            "publisher_country": PUBLISHER_COUNTRY,
            "status": "unknown",
            "classification": {
                "method": "feba-publisher-api",
                "status": "classified",
                "evidence": [url],
            },
        }
        prior = old.get(key, {})
        unchanged = all(prior.get(k) == v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", now),
            first_seen_at=prior.get("first_seen_at", now),
            updated_at=prior.get("updated_at", now) if unchanged else now,
            last_seen_at=now,
            last_checked_at=now,
        )
        records[key] = record
    excluded = len(posts) - expired - len(records)
    print(f"Read {len(posts)}, expired {expired}, other exclusions {excluded}, "
          f"retained {len(records)}")
    return list(records.values())


def publish(baseline, records, metadata, state, message, timing):
    """Keep the previous pair on a failed or blocked collection."""
    success = state == "success"
    if not success and not metadata.get("last_success_at"):
        return
    now = dt.datetime.now(dt.timezone.utc).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    metadata.update(
        display_name=ATTRIBUTION,
        source=SOURCE_ID,
        source_url=SOURCE_URL,
        website_url=WEBSITE_URL,
        language=LANGUAGE,
        publisher_country=PUBLISHER_COUNTRY,
        publisher_type=PUBLISHER_TYPE,
        attribution=ATTRIBUTION,
        state=state,
        status="success" if success else "fail",
        last_attempt_at=now,
        message=message,
        error=None if success else message,
        record_count=len(records),
        timing=timing,
    )
    files = {"metadata.json": metadata}
    if success:
        metadata.update(last_success_at=now, last_checked_at=now)
        files["data.json"] = records
    revision = data_source.commit(SOURCE_ID, baseline, files)
    print(f"Published {state} at {revision}")
