"""Map native post identities and publish a complete source snapshot."""

import re
from datetime import date, datetime, timedelta, timezone

from common import data_source
from get_data import POSTS, SOURCE, WEBSITE, _TAXONOMY

PUBLISHER = "Opportunities for Youth"
TIMES = {
    "created_at",
    "updated_at",
    "first_seen_at",
    "last_seen_at",
    "last_checked_at",
}
LATEST_DAY = timezone(timedelta(hours=-12))
MONTHS = (
    "january february march april may june july august september october "
    "november december"
).split()
MONTH = "|".join(f"{name}|{name[:3]}" for name in MONTHS) + "|sept"
WEEKDAY = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)"
CLOSING = (
    r"\b(?:apply\s+by|(?:application|submission|registration)\s+deadlines?|"
    r"deadline|(?:applications?|registrations?|submissions?)\s+"
    r"(?:closes?|end|are due|must be submitted before|"
    r"(?:are |is )?(?:open|accepted) until)|submit\s+by)"
)
DEADLINE = re.compile(
    CLOSING
    + r"\s*[:\u2013-]?\s*(?:is\s+|on\s+|by\s+)?"
    r"(?:(?:has been |was )?confirmed (?:as|for)\s+)?"
    r"(?:(?P<extension>(?:now |has been |was )?"
    r"(?:extended|postponed|corrected|revised)\s+(?:to|until|as)\s+))?"
    rf"(?:{WEEKDAY},?\s+)?"
    r"(?P<day>\d{4}-\d{2}-\d{2}|\d{1,2}\.\d{1,2}\.\d{4}|"
    rf"\d{{1,2}}(?:\s*(?:st|nd|rd|th))?\s+(?:{MONTH})\.?\s*,?\s*\d{{4}}|"
    rf"(?:{MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?\s*,?\s*\d{{4}})"
    r"(?=\b|T\d)"
    r"(?:(?:T|\s*[,:\u2013-]\s*|\s+)(?:(?:at|by)\s+)?\(?"
    r"(?P<clock>\d{1,2}:\d{2}(?::\d{2})?|\d{1,2}(?=\s*[ap]\.?m)|"
    r"12\s+noon|noon|midday|midnight|\d{4}(?=\s+hrs?\b)|24h\b)"
    r"(?:\s*(?P<meridiem>[ap]\.?m\.?))?"
    r"(?:\s*(?:hrs?\s*)?\(?(?P<zone>(?:(?:UTC|GMT)\s*)?[+-]\d{1,2}(?::?\d{2})?"
    r"(?![\d:])|Z\b|(?:UTC|GMT)\b(?!\s*[+-])|EAT\b|"
    r"East Africa(?:n)? Time\b|EDT\b|EST\b|CEST\b|CET\b))?)?",
    re.I,
)


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def _calendar(value):
    if "-" in value:
        return date.fromisoformat(value)
    if re.fullmatch(r"\d{1,2}\.\d{1,2}\.\d{4}", value):
        day, month, year = map(int, value.split("."))
        return date(year, month, day)
    words = (
        re.sub(r"(?<=\d)\s*(?:st|nd|rd|th)\b", "", value.lower())
        .replace(".", "")
        .replace(",", " ")
        .split()
    )
    if words[0].isdigit():
        day, month, year = words
    else:
        month, day, year = words
    number = next(
        i for i, name in enumerate(MONTHS, 1) if name.startswith(month)
    )
    return date(int(year), number, int(day))


def _deadlines(text):
    """Return None for absent evidence and an empty tuple for unresolved dates."""
    # Put an explicit time before the date into the same order as other labels.
    text = re.sub(
        rf"({CLOSING}\s*[:\u2013-]?\s*(?:is\s+)?)"
        r"(\d{1,2}(?::\d{2})?\s*(?:[ap]\.?m\.?)?\s*"
        r"(?:\(?[A-Z]{2,5}\)?)?)(?:\s+on\s+|,\s*)"
        rf"((?:{WEEKDAY},?\s+)?(?:\d{{1,2}}\s+(?:{MONTH})|"
        rf"(?:{MONTH})\s+\d{{1,2}}),?\s+\d{{4}})\b",
        r"\1\3 at \2",
        text,
        flags=re.I,
    )
    dates = {}
    unresolved_times = set()
    provisional = False
    partial = set()
    has_label = False
    if re.search(
        r"\b(?:until filled|until further notice|no fixed (?:annual )?deadline|"
        r"applications? (?:are )?accepted throughout the year|"
        r"rolling (?:admissions?|applications?|deadline)|"
        r"applications? (?:are )?(?:accepted|open) on a rolling basis|"
        r"available on a rolling basis|rolling after training|"
        r"open year[- ]round|open until filled|"
        r"applications? (?:remain|stay) open (?:indefinitely|until filled)|"
        r"deadline (?:to be announced|"
        r"will be announced)|additional rounds? (?:to be|will be))\b",
        text,
        re.I,
    ):
        return ()
    for marker in re.finditer(CLOSING, text, re.I):
        start = marker.start()
        before = text[max(0, start - 100) : start]
        if re.search(
            r"\b(?:notification|decision|results?|payment|visa|travel|"
            r"acceptance|recommendation|reference|interview|confirmation|"
            r"enrollment|registration fee|documents?)\s*$",
            before,
            re.I,
        ):
            continue
        has_label = True
        label = DEADLINE.match(text, start)
        if not label:
            tail = text[marker.end() : marker.end() + 60]
            if re.match(
                r"\s*[:\u2013-]?\s*(?:is\s+)?(?:pending|unknown|"
                r"not yet (?:set|confirmed|announced|determined)|"
                r"(?:will be|to be|(?:has )?yet to be|has not been)\s+"
                r"(?:announced|confirmed|determined|decided|published|"
                r"finalized|finalised|set))\b",
                tail,
                re.I,
            ):
                return ()
            if re.match(r"\s*:\s*\d+\.\s+[A-Za-z]", tail):
                continue
            if re.match(
                rf"\s*(?:{MONTH})\s+\d{{4}}\s*[:\u2013\u2014-]?\s*"
                rf"(?:(?:{MONTH})\s+\d{{4}}\s*[:\u2013\u2014-]?\s*)?"
                r"(?:all applicants|applicants notified|results|notification|"
                r"selection|"
                r"interviews?|semi[-\u2013 ]finalists?|application assessment|"
                r"shortlist notifications?)",
                tail,
                re.I,
            ):
                continue
            short = re.match(
                rf"\s*[:\u2013-]?\s*(?:is\s+|on\s+|by\s+)?"
                rf"(?:(?:has been |was )?extended (?:to|until) )?"
                rf"(\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{MONTH})|"
                rf"(?:{MONTH})\s+\d{{1,2}}(?:st|nd|rd|th)?)\b",
                tail,
                re.I,
            )
            if short:
                try:
                    month_day = _calendar(short[1] + " 2000")
                except ValueError:
                    return ()
                partial.add((month_day.month, month_day.day))
                continue
            if re.match(
                r"\s+\d{1,2}:\d{2}\s*(?:[ap]\.?m\.?\s*)?"
                r"(?:[A-Z]{2,5}\s*)?application closing time\b",
                tail,
                re.I,
            ):
                continue
            if re.match(
                r"\s*[:\u2013-]?\s*(?:is\s+|on\s+|by\s+)?"
                r"(?:(?:has been |was )?extended (?:to|until) )?"
                r"(?:\d|rolling|ongoing|until|open|varies|TBA|TBD|"
                rf"(?:{MONTH})\.?\s+\d)",
                tail,
                re.I,
            ):
                return ()
            continue
        if re.search(
            r"\b(?:early(?:[- ]bird)?|priority|first|initial|"
            r"preliminary|internal)\s+(?:application|submission)?\s*$",
            before,
            re.I,
        ):
            provisional = True
            continue
        day = _closing_date(label, text)
        if not day:
            return ()
        if label["extension"] and len(dates) == 1 and not re.search(
            r"\b(?:tracks?|rounds?|phases?|categories|"
            r"international|domestic)\b",
            text,
            re.I,
        ):
            dates.clear()
            unresolved_times.clear()
        calendar = _calendar(label["day"])
        if label["clock"] and not label["zone"]:
            unresolved_times.add(calendar)
        # Keep each supported bound when clocks disagree. An unzoned clock
        # contributes the full local day, unlike a plain repeated date.
        bounds = dates.setdefault(calendar, set())
        if "T" in day:
            if calendar not in unresolved_times:
                bounds.discard(calendar.isoformat())
            bounds.add(day)
        elif calendar in unresolved_times or not bounds:
            bounds.add(day)
    if partial and (
        len(dates) != 1 or partial != {(d.month, d.day) for d in dates}
    ):
        return ()
    if provisional and not re.search(
        r"\b(?:(?:final|regular|extension) "
        r"(?:application |submission |decision )?deadline|"
        r"(?:applications?|submissions?|registrations?) closes?)\b",
        text,
        re.I,
    ):
        return ()
    if not has_label:
        return None
    return tuple(bound for bounds in dates.values() for bound in sorted(bounds))


def _closing_date(label, text):
    try:
        day = _calendar(label["day"])
        if label["clock"]:
            clock = label["clock"].lower()
            if clock in ("noon", "12 noon", "midday", "midnight"):
                if label["meridiem"]:
                    return None
                clock = "00:00" if clock == "midnight" else "12:00"
            if clock == "24h":
                clock = "24:00"
            if len(clock) == 4 and clock.isdigit():
                clock = clock[:2] + ":" + clock[2:]
            if ":" not in clock:
                clock += ":00"
            hours, minutes = clock.split(":", 1)
            hour = int(hours)
            if label["meridiem"]:
                if not 1 <= hour <= 12:
                    return None
                hour %= 12
                if label["meridiem"].lower().startswith("p"):
                    hour += 12
            if hour == 24 and minutes in ("00", "00:00"):
                day += timedelta(days=1)
                hour = 0
            if not label["zone"]:
                if re.match(
                    r"\s*(?:UTC|GMT)\s*[+-]", text[label.end() :], re.I
                ):
                    return None
                datetime.fromisoformat(f"{day}T{hour:02}:{minutes}")
                return day.isoformat()
            zone = label["zone"].upper()
            offset = re.fullmatch(
                r"(?:(?:UTC|GMT)\s*)?([+-])(\d{1,2})(?::?(\d{2}))?", zone
            )
            if offset:
                sign, offset_hours, offset_minutes = offset.groups()
                if int(offset_hours) > 14 or int(offset_minutes or 0) > 59:
                    return None
                zone = f"{sign}{int(offset_hours):02}:{offset_minutes or '00'}"
            elif zone in ("UTC", "GMT"):
                zone = "Z"
            elif zone in ("EAT", "EAST AFRICA TIME", "EAST AFRICAN TIME"):
                zone = "+03:00"
            elif zone in ("EST", "EDT", "CET", "CEST"):
                zone = {
                    "EST": "-05:00",
                    "EDT": "-04:00",
                    "CET": "+01:00",
                    "CEST": "+02:00",
                }[zone]
            instant = datetime.fromisoformat(f"{day}T{hour:02}:{minutes}{zone}")
            return instant.isoformat().replace("+00:00", "Z")
        tail = text[label.end() :]
        if re.match(
            r"\s+(?:\d{4}\s+[A-Za-z]|\d{1,2}\s+Available\b)", tail, re.I
        ) or re.match(
            rf"\s+\d{{1,2}}\s+(?:{MONTH})\s+\d{{4}}\b", tail, re.I
        ):
            return day.isoformat()
        if re.match(
            r"\s*(?:T\d|[,\u2013-]?\s*(?:\d(?!\d*\.\s+[A-Za-z])|"
            r"at\b|by\b|noon\b|midnight\b)|or\b)",
            text[label.end() :],
            re.I,
        ):
            return None
        return day.isoformat()
    except (ValueError, OverflowError):
        return None


def _expired(deadline, checked):
    if not deadline:
        return False
    if "T" in deadline:
        return checked >= datetime.fromisoformat(deadline)
    return checked.astimezone(LATEST_DAY).date() > date.fromisoformat(deadline)


def application_facts(text):
    """Resolve the publisher's evidence before discarding the article body."""
    is_open = re.search(
        r"\b(?:applications?|submissions?|registrations?) "
        r"(?:are |is )?(?:now |currently )?open\b",
        text,
        re.I,
    ) and not re.search(
        r"\b(?:applications?|submissions?|registrations?) "
        r"(?:are |is )?(?:not (?:yet )?open|no longer open|"
        r"(?:now |officially )?closed|will open|opens? on|"
        r"opening (?:on|soon))\b",
        text,
        re.I,
    )
    return {"deadlines": _deadlines(text), "open_evidence": bool(is_open)}


def _records(outcome, previous, checked):
    existing = {}
    for record in previous:
        native = record["id"]
        if not re.fullmatch(SOURCE + r"[-:][1-9][0-9]*", native):
            raise ValueError("Invalid previous WordPress post ID")
        key = native.replace(":", "-", 1)
        if (
            key in existing
            or record["source"] != SOURCE
            or record["source_url"] != POSTS
        ):
            raise ValueError("Duplicate or foreign prior record")
        existing[key] = record

    records = []
    instant = datetime.fromisoformat(checked)
    for native, reason in outcome["excluded"].items():
        old = existing.get(f"{SOURCE}-{native}")
        if old and reason == "gone-article":
            records.append({"id": old["id"], "status": "closed"})
    for row in outcome["rows"].values():
        try:
            record = _record(row, existing, checked, instant)
        except (KeyError, TypeError, ValueError, OverflowError) as error:
            if outcome["state"] in ("success", "partial"):
                outcome.update(
                    state="failed", stage="format", error=type(error).__name__,
                    cursor={},
                )
            print(f"Unresolved post formatting: {type(error).__name__}", flush=True)
            continue
        if record:
            old = existing.get(record["id"])
            if old and old["id"] != record["id"]:
                if (
                    record["status"] != "expired"
                    and data_source.near_deadline(record, instant, LATEST_DAY)
                ):
                    # Apply the verified deadline before the writer checks expiry.
                    record["id"] = old["id"]
                    records.append(record)
                    continue
                # Retire the exact legacy key without exposing a colon in a URL.
                records.append({"id": old["id"], "status": "closed"})
            records.append(record)
    records.sort(key=lambda record: record["id"])
    records.sort(key=lambda record: record.get("published_at", ""), reverse=True)
    return records


def _record(row, existing, checked, instant):
    native = row["native"]
    if type(native) is not int or native <= 0:
        raise ValueError("Invalid WordPress post ID")
    published = datetime.fromisoformat(row["date_gmt"])
    if published.tzinfo is not None:
        raise ValueError("Unexpected timezone in WordPress date_gmt")
    published = published.isoformat(timespec="milliseconds") + "Z"
    deadlines = row["deadlines"] or ()
    deadline = deadlines[0] if len(deadlines) == 1 else None
    record_id = f"{SOURCE}-{native}"
    old = existing.get(record_id, {})
    closed = row["explicitly_closed"]
    if closed or (
        deadlines and all(_expired(day, instant) for day in deadlines)
    ):
        if not old:
            return None
        status = "expired"
    else:
        if not old and len(deadlines) > 1 and all(
            data_source.near_deadline({"deadline": day}, instant, LATEST_DAY)
            for day in deadlines
        ):
            return None
        status = "open" if deadline and row["open_evidence"] else "unknown"
    url = row["url"]
    terms = [tag for tag in row["tags"] if tag in _TAXONOMY]
    summary = ", ".join(dict.fromkeys(terms))
    if deadline:
        closing = f"Deadline: {deadline}"
        summary = f"{summary}. {closing}" if summary else closing
    if not summary:
        labels = [
            tag for tag in row["tags"]
            if tag in ("Bachelor", "Master", "PhD", "Conferences")
        ]
        summary = f"Published by {PUBLISHER} on {published[:10]}"
        if labels:
            summary = f"{', '.join(dict.fromkeys(labels))}. {summary}"
    record = {
        "id": record_id,
        "title": row["title"],
        "url": url,
        "source": SOURCE,
        "source_url": POSTS,
        "published_at": published,
        "summary": summary,
        "tags": row["tags"],
        "location": None,
        "deadline": deadline,
        "language": "en",
        "category": row["categories"][0],
        "categories": row["categories"],
        "kind": "opportunity",
        "host_countries": [],
        "eligible_countries": [],
        "publisher_country": None,
        "status": status,
        "classification": {
            "method": "publisher-taxonomy-and-full-content",
            "status": "classified",
            "evidence": [url],
        },
    }
    same = record == {
        key: value for key, value in old.items() if key not in TIMES
    }
    if old:
        record.update(
            created_at=old["created_at"],
            first_seen_at=old["first_seen_at"],
            updated_at=old["updated_at"] if same else checked,
        )
    else:
        record.update(
            created_at=checked, first_seen_at=checked, updated_at=checked
        )
    record.update(last_seen_at=checked, last_checked_at=checked)
    return record


def _files(outcome, previous, checked):
    """Format the verified subset and preserve the last full success."""
    old = outcome["previous"]
    if old and old["record_count"] != len(previous):
        raise ValueError("The previous source pair disagrees")
    records = _records(outcome, previous, checked)
    success = outcome["state"] == "success"
    metadata = {
        "source": SOURCE,
        "display_name": PUBLISHER,
        "source_url": POSTS,
        "website_url": WEBSITE,
        "language": "en",
        "publisher_type": "aggregator",
        "publisher_country": None,
        "attribution": PUBLISHER,
        "inventory_scope": "complete-public-wordpress-post-archive",
        "state": outcome["state"],
        "status": "success" if success else "fail",
        "record_count": len(records),
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
        "message": f"Verified {len(records)} calls" if success else (
            f"Partial refresh with {len(records)} verified calls"
        ),
        "error": outcome.get("error"),
        "retry_at": outcome["retry_at"],
        "rate_limit_strikes": outcome["rate_limit_strikes"],
        "physical_gap_seconds": outcome["physical_gap_seconds"],
        "quota_until": outcome["quota_until"],
        "quota_interval": outcome["quota_interval"],
    }
    if not success:
        metadata.update(failure_stage=outcome["stage"], cursor=outcome["cursor"])
        if outcome.get("publisher_refusal"):
            metadata["publisher_refusal"] = outcome["publisher_refusal"]
    return {"data.json": records, "metadata.json": metadata}


def publish(outcome):
    baseline = outcome["baseline"]
    previous = data_source.read(SOURCE, baseline, "data.json", [])
    files = _files(outcome, previous, utc_now())
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=LATEST_DAY,
        partial=outcome["state"] != "success",
    )
    if revision:
        print(
            f"Stored {files['metadata.json']['record_count']} records "
            f"at data-source revision {revision}", flush=True,
        )
    else:
        print("No prior snapshot or verified records to publish.", flush=True)
