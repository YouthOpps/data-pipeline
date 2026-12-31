"""Format FEBA Alumni opportunities and publish verified source results."""

import datetime as dt
import hashlib
import html
import re
import urllib.parse
import zoneinfo

from common import data_source

SOURCE_ID = "bg-feba-alumni"
SOURCE_URL = "https://febalumni.org/news/"
WEBSITE_URL = "https://febalumni.org/"
LANGUAGE = "bg/en"
PUBLISHER_COUNTRY = "BG"
PUBLISHER_TYPE = "unknown"
ATTRIBUTION = "FEBA Alumni"
CLOSING_ZONE = zoneinfo.ZoneInfo("Europe/Sofia")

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
    year = r"([0-9](?:\s*[0-9]){3})(?![0-9]|\s+[0-9](?![0-9]?[:.][0-9]{2}))"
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
    scope = (
        r"(?:за\s+(?:кандидатстване|подаване на документи|"
        r"регистрация|записване)\s*)?"
    )
    markers = re.compile(
        r"(?:application )?deadline(?! (?:has been |is )?extended)\b|"
        r"кра(?:ен|йният|йния) срок\b|Срок и начин на кандидатстване\b|"
        r"Срокове за кандидатстване\b|Срокове Кандидатстване\b|"
        r"важни срокове:\s*(?=\d+\.\d+\.\d{4}\s*[-–]\s*"
        r"изпращане на документите за кандидатстване)|"
        rf"срокът\s+{scope}(?:е\s+)?удължен\b|"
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
            if label.endswith("deadline"):
                prefix = r"\s*[:–-]?\s*(?:is\s+)?"
            elif label.startswith("кра"):
                prefix = (
                    rf"\s*(?:срок\s+)?{scope}[:–-]?\s*(?:е\s+)?(?:до\s*)?"
                )
                change = re.match(
                    rf"\s*{scope}(?:е\s+)?"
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
            value = closing.isoformat()
            clock = re.match(
                r"\s*(?:г\.\s*)?(?:,\s*)?(?:в|до|at|–|-)?\s*"
                r"(\d{1,2})[:.](\d{2})(?!\d)\s*(?:ч\.?|h\b)?"
                r"\s*(?:(UTC|GMT)\s*)?(Z\b|[+-]\d{2}:?\d{2})?",
                suffix[match.end():], re.I
            )
            if clock:
                hour, minute, prefix, offset = clock.groups()
                zone = CLOSING_ZONE
                if prefix or offset:
                    zone = dt.timezone.utc
                if offset and offset[0] in "+-":
                    zone = dt.datetime.fromisoformat(
                        f"{value}T00:00{offset}"
                    ).tzinfo
                value = dt.datetime.combine(
                    closing, dt.time(int(hour), int(minute)), zone
                ).isoformat()
            dates.add(value)
            if extension:
                extensions.add(value)
    if unresolved_extension:
        return None
    # A clock refines a repeated calendar date within the same notice.
    timed_days = {value[:10] for value in dates if "T" in value}
    dates.difference_update(timed_days)
    extensions.difference_update(timed_days)
    if extensions:
        latest = max(extensions, key=closing_time)
        if closing_time(latest) >= max(map(closing_time, dates)):
            return (latest,)
    return tuple(sorted(dates, key=closing_time)) if dates else None


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def closing_time(value):
    """Compare a Sofia calendar day with an explicit closing instant."""
    stamp = dt.datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=CLOSING_ZONE) + dt.timedelta(days=1)
    return stamp.astimezone(dt.timezone.utc)


def format_post(post, old, now):
    title = plain(post["title"]["rendered"])
    if not title:
        raise ValueError(f"Missing title for post {post['id']}")
    if not _RELEVANT.search(title):
        return None
    url = post["link"]
    key = hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24]
    prior = old.get(key, {})
    if not prior and (not _CALL.search(title) or _EXCLUDE.search(title)):
        return None
    body = plain(post["content"]["rendered"])
    if not body:
        raise ValueError(f"Missing call body for post {post['id']}")
    text = f"{title} {body}"
    changes = re.finditer(
        r"(?P<closed>(?:приемът|кандидатстването|регистрацията) приключи|"
        r"applications? (?:are|is) closed|no longer accepting applications)|"
        r"възобновен|отново отворен|reopen(?:ed|ing)?|"
        r"удължен|удължаваме|deadline (?:has been |is )?extended",
        text, re.I
    )
    latest = None
    for change in changes:
        latest = change
    closed = latest is not None and latest.lastgroup == "closed"
    if latest is None and (
        not _CALL.search(title) or _EXCLUDE.search(title)
    ):
        return None
    editorial = re.search(r"(?:разговор с|интервю с)\s", body, re.I)
    if editorial and not re.search(
        r"обявяват? стипенд|кандидатств|прием на кандидат|записван|"
        r"краен срок|applications? open|apply now|open call", title, re.I
    ):
        return None
    dates = post_application_deadlines(title, body)
    deadline = dates[-1] if dates else None
    earlier = prior.get("deadline")
    if (
        earlier and deadline and earlier != deadline[:10]
        and closing_time(earlier) > closing_time(deadline)
    ):
        raise ValueError("Earlier deadline conflicts with prior extension")
    if closed:
        if not prior:
            return None
        if earlier and not deadline:
            raise ValueError("Closure lacks a matching application period")
        return {"id": key, "status": "closed"}
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.netloc not in (
        "febalumni.org", "www.febalumni.org"
    ):
        raise ValueError(f"Invalid notice link for post {post['id']}")
    category = next(
        name for name, pattern in _CATEGORIES
        if re.search(pattern, title, re.I)
    )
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
        "deadline": deadline,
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
    unchanged = all(prior.get(k) == v for k, v in record.items())
    record.update(
        created_at=prior.get("created_at", now),
        first_seen_at=prior.get("first_seen_at", now),
        updated_at=prior.get("updated_at", now) if unchanged else now,
        last_seen_at=now,
        last_checked_at=now,
    )
    return record


def format_records(posts, previous, checked, records=None, failures=None):
    """Keep independently verified calls when another notice is unreadable."""
    now = checked.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    old = {item["id"]: item for item in previous}
    if records is None:
        records = {}
    errors = [] if failures is None else failures
    conflicts = set()
    count = 0
    for post in posts:
        count += 1
        try:
            record = format_post(post, old, now)
        except (ValueError, KeyError, TypeError, OverflowError) as error:
            errors.append(f"Post {post['id']}: {type(error).__name__}")
            continue
        if record is None:
            continue
        key = record["id"]
        if key in conflicts:
            continue
        if key in records:
            del records[key]
            conflicts.add(key)
            errors.append(f"Duplicate FEBA notice URL for post {post['id']}")
            continue
        records[key] = record
    print(f"Read {count}, excluded {count - len(records)}, "
          f"submitted {len(records)}")
    if failures is None and errors:
        raise RuntimeError("; ".join(errors))
    return list(records.values())


def publish(baseline, records, metadata, state, message, timing):
    """Submit verified calls and let the shared writer clean every attempt."""
    success = state == "success"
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
    files = {"metadata.json": metadata, "data.json": records}
    if success:
        metadata.update(last_success_at=now, last_checked_at=now)
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=CLOSING_ZONE,
        partial=not success,
    )
    if revision is None:
        print("No prior snapshot or eligible records")
        return
    print(f"Published {state} at {revision}, "
          f"stored {files['metadata.json']['record_count']} records")
