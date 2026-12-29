"""Reconcile ONEK funding rounds and format the website records."""

from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import re
from zoneinfo import ZoneInfo

from .get_data import AdapterError, WEBSITE_URL, links, nodes, one

SOURCE_ID = "cy-onek-youth-funds"
SOURCE_URL = WEBSITE_URL + "services/youth-initiatives/"
ATTRIBUTION = (
    "Youth Board of Cyprus (ONEK), " + WEBSITE_URL
    + "; original factual summaries with canonical publisher links"
)
CYPRUS = ZoneInfo("Asia/Nicosia")
PROGRAMMES = {
    "youth-initiatives": "Support for youth activities in Cyprus.",
    "green-volunteering": "Grants for environmental volunteering.",
    "youth-and-world": (
        "Travel support for international activities. Apply before attending."
    ),
}


def utc_now():
    return datetime.now(timezone.utc).isoformat(
        timespec="milliseconds").replace("+00:00", "Z")


_MONTHS = {name.lower(): number for number, name in enumerate((
    "January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December"), 1)}

_DATE_PATTERN = (
    r"\b(?:20\d{2}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/(?:\d{4}|\d{2})|"
    r"\d{1,2}\s+(?:" + "|".join(_MONTHS) + r")\s+\d{4})\b"
)


def dates(text):
    found = []
    for match in re.finditer(_DATE_PATTERN, text, re.I):
        value = match[0]
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", value):
            year, month, day = map(int, value.split("-"))
        elif "/" in value:
            day, month, year = map(int, value.split("/"))
            if year < 100:
                year += 2000
        else:
            day, month, year = value.split()
            day, month, year = int(day), _MONTHS[month.lower()], int(year)
        try:
            found.append(datetime(year, month, day).date().isoformat())
        except ValueError:
            raise AdapterError("Invalid published date") from None
    return found


_NOTICE_MONTH = "(?:" + "|".join(_MONTHS) + ")"
_NOTICE_DAY = r"[0-9]{1,2}(?:st|nd|rd|th)?"
_NOTICE_DATE = (
    rf"\b(?:20[0-9]{{2}}-[0-9]{{2}}-[0-9]{{2}}|"
    rf"[0-9]{{1,2}}/[0-9]{{1,2}}/20[0-9]{{2}}|"
    rf"(?:{_NOTICE_DAY}\s+(?:of\s+)?{_NOTICE_MONTH}|"
    rf"{_NOTICE_MONTH}\s+{_NOTICE_DAY}),?\s+20[0-9]{{2}})\b"
)
_WEEKDAY = (r"(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|"
            r"Sunday),?\s+)?")
_APPLICATION_LABEL = (
    r"(?:application(?: submission)? deadline|"
    r"deadline for (?:the )?(?:submission of applications|"
    r"submitting applications|applications)|"
    r"closing date for applications|applications? (?:close|closes)|"
    r"(?:applications?|application forms?) "
    r"(?:(?:can|may|must|should|will) be (?:submitted|accepted) )?"
    r"(?:by|until|up to|no later than)|"
    r"applications remain open until|"
    r"application deadline (?:is )?extended until)"
)
_WINDOW_LABEL = (
    r"(?:applications?|application (?:submission )?(?:period|window)|"
    r"(?:period for (?:the )?)?submission of applications)"
    r"(?: (?:can|may|will) be (?:submitted|accepted)| (?:is|runs|opens))?"
)
_NOTICE_CLOSING = re.compile(
    rf"\b{_APPLICATION_LABEL}\s*:?\s*(?:(?:is|on|by|until)\s+)?"
    rf"{_WEEKDAY}({_NOTICE_DATE})", re.I
)
_NOTICE_WINDOW = re.compile(
    rf"\b{_WINDOW_LABEL}(?:\s*:\s*|\s+)(?:(?P<between>between)\s+|from\s+)?"
    rf"{_WEEKDAY}({_NOTICE_DATE})\s*(?(between)and|(?:to|until|through|[-–—]))"
    rf"\s*{_WEEKDAY}({_NOTICE_DATE})", re.I
)


def notice_date(value):
    """Normalize explicit English dates and ONEK's existing day/month format."""
    if "/" in value or "-" in value:
        return dates(value)[0]
    parts = re.sub(
        r"(?<=\d)(?:st|nd|rd|th)\b|,|\bof\b", "", value.lower()
    ).split()
    if parts[0] in _MONTHS:
        parts[0], parts[1] = parts[1], parts[0]
    return dates(" ".join(parts))[0]


def explicit_application_window(content, url):
    """Read one labelled close or an ordered application range."""
    windows = {(notice_date(start), notice_date(end))
               for _, start, end in _NOTICE_WINDOW.findall(content)}
    deadlines = {notice_date(value)
                 for value in _NOTICE_CLOSING.findall(content)}
    deadlines.update(end for _, end in windows)
    if len(windows) > 1 or len(deadlines) > 1 or any(
            start > end for start, end in windows):
        raise AdapterError("Ambiguous application window: " + url)
    if not deadlines:
        return [], None
    return list(next(iter(windows), ())), deadlines.pop()


def programme_key(text, inventory=()):
    names = (("youth initiatives", "youth-initiatives"),
             ("green volunteering", "green-volunteering"),
             ("youth and the world", "youth-and-world"))
    matches = {key for name, key in (*names, *inventory)
               if name.casefold() in text.casefold()}
    if len(matches) == 1:
        return matches.pop()
    return None


def round_letter(title):
    """Resolve lettered and ordinal rounds without assuming a first call."""
    ordinal_names = (
        "first second third fourth fifth sixth seventh eighth ninth tenth "
        "eleventh twelfth thirteenth fourteenth fifteenth "
        "sixteenth seventeenth "
        "eighteenth nineteenth").split()
    ordinals = {name: index + 1 for index, name in enumerate(ordinal_names)}
    for tens, name in enumerate(
            ("twenty", "thirty", "forty", "fifty", "sixty", "seventy",
             "eighty", "ninety"), 2):
        ordinals[name[:-1] + "ieth"] = tens * 10
        for index, unit in enumerate(ordinal_names[:9], 1):
            ordinals[name + "-" + unit] = tens * 10 + index
    number = re.search(r"\b(\d+)(?:st|nd|rd|th)\s+call\b", title, re.I)
    value = int(number[1]) if number else None
    for name, ordinal in ordinals.items():
        if re.search(r"(?<![\w-])" + name.replace("-", "[- ]")
                     + r"\s+call\b", title, re.I):
            value = ordinal
    if value:
        letters = ""
        while value:
            value, remainder = divmod(value - 1, 26)
            letters = chr(ord("a") + remainder) + letters
        return letters or None
    label = re.search(
        r"\bCall\s+([A-Z]+|[ΑΒΓ])(?:['’]?\d+|['’]|\b)", title)
    if not label:
        label = re.search(r"\b([A-Z]+|[ΑΒΓ])(?:['’]?\d+)?\s+Calls?\b", title)
    return (label[1].translate(str.maketrans("ΑΒΓ", "ABC")).lower()
            if label else None)


def short_excerpt(text, limit):
    """Bound quoted plain text in UTF-16 units without splitting a character."""
    text = " ".join(text.split())
    if len(text.encode("utf-16-le")) // 2 <= limit:
        return text
    clipped = text.encode("utf-16-le")[:max(0, limit - 3) * 2].decode(
        "utf-16-le", "ignore")
    return clipped.rsplit(" ", 1)[0].rstrip(" ,;:") + "..."


def opportunity(key, title, url, deadline, category="grants"):
    identifier = hashlib.sha256(f"{SOURCE_ID}|{key}".encode()).hexdigest()[:24]
    return {
        "id": identifier,
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": "",
        "summary_language": "en",
        "tags": [],
        "location": None,
        "deadline": deadline,
        "language": "en",
        "category": category,
        "categories": [category],
        "kind": "opportunity",
        "host_countries": (["CY"] if key.startswith("youth-initiatives-")
                           else []),
        "eligible_countries": [],
        "publisher_country": "CY",
        "status": "unknown",
        "classification": {
            "method": "publisher-html",
            "status": "classified",
            "evidence": [ATTRIBUTION, "Publisher: " + url],
        },
    }


def programme_rows(root, url):
    """Read call labels and both date ranges in the programme grid."""
    grids = [grid for grid in nodes(root, "div", "e-grid")
             if any(re.search(r"application submission deadline", h.text(),
                              re.I) for h in nodes(grid, "h5"))]
    if not grids:
        raise AdapterError("Missing programme application table: " + url)
    for grid in grids:
        cells = [cell.text() for cell in nodes(grid, "p")]
        if not cells or len(cells) % 3:
            raise AdapterError("Incomplete programme application grid: " + url)
        for index in range(0, len(cells), 3):
            label, activity, applications = cells[index:index + 3]
            periods = dates(activity), dates(applications)
            if (not re.match(r"Call\b", label, re.I)
                    or any(len(pair) != 2 or pair[0] > pair[1]
                           for pair in periods)):
                raise AdapterError("Ambiguous application window: " + url)
            code = round_letter(label)
            yield code, periods[0] + periods[1], " ".join(
                [label, activity, applications])


def programme_rounds(programmes, previous=()):
    rounds = {}
    prior = {record["id"]: record for record in previous}
    inventory = []
    for url, root in programmes.items():
        title = one(nodes(root, "h1"), "programme heading").text()
        programme = programme_key(title) or url
        inventory.append((title, programme))
        eligibility = re.search(
            r"\bBeneficiaries\s+(.+?)\s+Eligibility criteria\b", root.text(),
            re.I)
        if not eligibility:
            raise AdapterError("Missing applicant categories: " + url)
        applicants = eligibility[1]
        headings = [h.text() for h in nodes(root, "h3") if h.text()]
        for heading in headings:
            if applicants.startswith(heading):
                continue
            applicants = applicants.replace(" " + heading, ", " + heading)
        groups = defaultdict(list)
        for letter, window, row in programme_rows(root, url):
            start, end, opens, deadline = window
            groups[(end[:4], opens, deadline)].append((letter, start, end, row))
        calls = defaultdict(list)
        for (edition, opens, deadline), tracks in sorted(groups.items()):
            letters = {letter for letter, *_ in tracks if letter}
            for letter, start, end, row in tracks:
                if not letter:
                    letter = one(list(letters), "matching joint call")
                key = f"{programme}-{edition}-{letter}"
                calls[key].append((start, end, opens, deadline, row))
        for key, rows in sorted(calls.items()):
            # A shared window represents one call with several action tracks.
            windows = defaultdict(set)
            for start, end, opens, deadline, row in rows:
                windows[opens, deadline].add((start, end, row))
            base = opportunity(key, title, url, None)
            old = prior.get(base["id"], {})
            ordered = sorted(windows, key=lambda pair: (
                pair[1] != old.get("deadline"), min(windows[pair]), pair))
            for index, (opens, deadline) in enumerate(ordered):
                tracks = sorted(windows[opens, deadline])
                # Keep the original key on the known window. Distinguish
                # repeated labels by activity period, not the closing date.
                start, end, _ = tracks[0]
                identity = key if not index else f"{key}-{start}-{end}"
                if identity in rounds:
                    raise AdapterError("Ambiguous call identity: " + identity)
                record = opportunity(identity, title, url, deadline)
                record["_opens"] = opens
                record["_programme"] = programme
                record["_edition"], record["_letter"] = key.rsplit("-", 2)[1:]
                record["_periods"] = set()
                record["summary"] = (
                    f"Applications: {opens} to {deadline}. "
                    f"{PROGRAMMES.get(programme, title)} "
                    f"Eligible applicants: {applicants}.")
                rounds[identity] = record
                for start, end, row in tracks:
                    record["_periods"].add((start, end))
                    actions = re.search(r"\((Actions? [^)]+)\)", row, re.I)
                    label = actions[1] if actions else "Activity period"
                    record["summary"] += f" {label}: {start} to {end}."
                    record["classification"]["evidence"].append(
                        "Published application row: " + row)
                print(f"{identity}: {opens} to {deadline}")
    return rounds, inventory


def notice_window(content, url):
    # A deadline in an extension can be separated from its label by the
    # programme name or the activity dates. Only use the date after "until".
    closing = re.search(
        rf"(?:extended (?:until|to)|remain open until)\s+"
        rf"(?:midnight on\s+)?{_WEEKDAY}({_NOTICE_DATE})", content, re.I)
    if closing:
        window, deadline = [], notice_date(closing[1])
    else:
        window, deadline = explicit_application_window(content, url)
        closing = (_NOTICE_CLOSING.search(content)
                   or _NOTICE_WINDOW.search(content))
    if closing:
        # Keep a time only when it is attached to the closing date.
        clock = re.match(
            r"\s*(?:at\s+)?([0-2]\d:[0-5]\d(?::[0-5]\d)?)"
            r"\s*(?:Cyprus time|local time|EET|EEST)\b",
            content[closing.end():], re.I)
        if clock:
            local = datetime.fromisoformat(deadline + "T" + clock[1])
            deadline = local.replace(tzinfo=CYPRUS).isoformat()
    return window, deadline


def notice_key(title, url, programme, deadline):
    year = re.search(r"\b20\d{2}\b", title)
    letter = round_letter(title)
    if letter and (year or deadline):
        edition = year[0] if year else deadline[:4]
        return f"{programme}-{edition}-{letter}"
    if url == WEBSITE_URL + "business-financing-loans/":
        return "youth-and-world-2025-a"
    return url


def event_record(title, body, url):
    content = body.text()
    if not re.search(r"\binvites you\b|\bRSVP\b", content, re.I):
        return None
    closing = re.search(rf"RSVP by\s+({_NOTICE_DATE})", content, re.I)
    deadline = notice_date(closing[1]) if closing else None
    key = url
    if url.endswith("/41-tropoi-gia-na-kaneis-tin-idea-sou-praxi-"
                    "parousiasi-ton-chrimatodotikon-programmaton-"
                    "tou-organismou-neolaias/"):
        key = "funding-presentation-2024"
    record = opportunity(key, title, url, deadline, "training")
    record["summary"] = "Presentation of Youth Board funding programmes."
    event = re.search(rf"presentation.*?on\s+({_NOTICE_DATE})", content, re.I)
    if event:
        record["_event_end"] = notice_date(event[1])
    return record


def match_round(rounds, programme, title, body, url, published, deadline,
                change):
    """Match evidence before applying changes to a particular funding call."""
    content = body.text()
    year = re.search(r"\b20\d{2}\b", title)
    letter = round_letter(title) or round_letter(content)
    if not year:
        year = re.search(r"\b(?:call|programme|edition)\s+(?:for\s+)?"
                         r"20\d{2}\b", content, re.I)
    edition = year[0][-4:] if year else None
    matches = {
        key: record for key, record in rounds.items()
        if "_programme" in record and record["_programme"] == programme
        and (not letter or record.get("_letter") == letter)
        and (not edition or record.get("_edition") == edition)
    }
    # Linked calls and activity periods disambiguate repeated round letters.
    linked = {target.rstrip("/") for _, target in links(body, url)}
    references = [key for key, record in matches.items()
                  if record["url"].rstrip("/") in linked
                  and "/services/" not in record["url"]]
    if references:
        return one(references, "referenced call")
    activity = dates(content)
    periods = [key for key, record in matches.items()
               if any(start in activity and end in activity
                      for start, end in record.get("_periods", ()))]
    if periods:
        return one(periods, "matching activity period")
    if change and not (edition and letter):
        # A change without an edition can apply only to a round that had
        # opened by the announcement date. A later call is a different cohort.
        matches = {key: record for key, record in matches.items()
                   if record.get("_published", "") <= published
                   and (not record.get("_opens")
                        or record["_opens"] <= published[:10])
                   and (not record["deadline"] or
                        record["deadline"][:10] >= published[:10])}
    elif not change and deadline:
        matching = [key for key, record in matches.items()
                    if record["deadline"] == deadline]
        if matching:
            return one(matching, "matching application deadline")
        if not edition:
            matches = {key: record for key, record in matches.items()
                       if record["deadline"]
                       and record["deadline"][:4] == deadline[:4]}
    if matches and (change or letter or edition or deadline):
        return one(list(matches), "matching programme round")
    return notice_key(title, url, programme or url, deadline)


def reconcile(programmes, notices, previous=()):
    rounds, inventory = programme_rounds(programmes, previous)
    closed_rounds = {}
    changes = []
    deadlines = defaultdict(set)
    original_deadlines = {}
    for url, (title, body, labels, published) in sorted(
            notices.items(), key=lambda pair: pair[1][3]):
        content = body.text()
        if "events" in labels:
            record = event_record(title, body, url)
            if record:
                rounds[url] = record
            continue
        if "results" in labels or re.search(
                r"\b(?:to|for) beneficiaries\b", title, re.I):
            continue
        closed = re.search(
            r"\b(?:applications?|call(?: for applications)?|"
            r"application period|submission of applications)\s+"
            r"(?:has |have |is |are |was |were )?(?:been |now )?"
            r"(?:closed|cancelled|withdrawn|terminated)\b|"
            r"\b(?:closure|cancellation|withdrawal) of (?:the )?"
            r"(?:call|application period)\b|"
            r"\bno longer accepting applications\b",
            title + " " + content, re.I)
        extension = "extensions" in labels or re.search(
            r"\b(?:applications?|application deadline|submission period)\b"
            r".{0,90}\bextended (?:until|to)\b", content, re.I)
        if not (closed or extension or "calls" in labels):
            continue
        programme = programme_key(title, inventory)
        if not programme:
            programme = programme_key(content, inventory)
        if not programme:
            linked = {programme_key(one(nodes(root, "h1"), "heading").text(),
                                    inventory)
                      for source, root in programmes.items()
                      if any(target.rstrip("/") == source.rstrip("/")
                             for _, target in links(body, url))}
            if len(linked) == 1:
                programme = linked.pop()
        if closed or extension:
            changes.append((published, url, title, body, programme, closed))
            continue
        window, deadline = notice_window(content, url)
        key = match_round(rounds, programme, title, body, url, published,
                          deadline, False)
        if key in rounds:
            record = rounds[key]
            if record["deadline"]:
                deadlines[key].add(record["deadline"])
            if deadline:
                deadlines[key].add(deadline)
                if not record["deadline"]:
                    record["deadline"] = deadline
            record["classification"]["evidence"].insert(
                0, "Publisher: " + url)
            record.update(title=title, url=url)
            record["classification"]["method"] = "publisher-api-and-html"
        else:
            record = opportunity(key, title, url, deadline)
            record["_programme"] = programme
            record["_letter"] = round_letter(title)
            record["_edition"] = key.removeprefix((programme or "") + "-")[:4]
            record["classification"]["method"] = "publisher-api"
            record["summary"] = PROGRAMMES.get(programme, title)
            if window:
                record["_opens"] = window[0]
                record["summary"] += (
                    f" Applications: {window[0]} to {window[1]}.")
            elif deadline:
                record["summary"] += f" Application deadline: {deadline}."
            rounds[key] = record
        record.setdefault("_published", published)
        print(f"Call: {key} {deadline or 'unknown'}")
    for published, url, title, body, programme, closed in changes:
        deadline = None if closed else notice_window(body.text(), url)[1]
        if not programme or (not closed and not deadline):
            raise AdapterError("Unresolved programme change: " + url)
        key = match_round(rounds, programme, title, body, url, published,
                          deadline, True)
        if key not in rounds:
            if closed:
                raise AdapterError("Unmatched closure: " + url)
            if url.endswith("/anakoinosi-gia-to-programma-"
                            "prasinos-ethelontismos/"):
                key = "green-volunteering-2024-b"
            rounds[key] = opportunity(key, title, url, deadline)
            rounds[key]["summary"] = f"Application deadline: {deadline}."
        record = rounds[key]
        if closed:
            print(f"Closed: {key} on {published[:10]}")
            record["status"] = "expired"
            closed_rounds[key] = rounds.pop(key)
            continue
        # Match later notices against the extended window, keeping the
        # original deadline for the final conflict and summary checks.
        effective = deadline
        if key in original_deadlines or "_periods" in record:
            effective = max(deadline, record["deadline"] or deadline)
        original_deadlines.setdefault(key, record["deadline"])
        record["deadline"] = effective
        record["classification"]["evidence"].append(
            f"Deadline change on {published[:10]} to {deadline}: {url}")
    for key, record in closed_rounds.items():
        rounds.setdefault(key, record)
    for key, record in rounds.items():
        original = original_deadlines.get(key, record["deadline"])
        values = deadlines[key]
        if original:
            values.add(original)
        if key not in original_deadlines:
            if len(values) > 1:
                raise AdapterError(
                    "Conflicting programme/notice deadlines: " + key)
            continue
        latest = record["deadline"]
        if any(value > latest for value in values):
            raise AdapterError("Conflicting programme/notice deadlines: " + key)
        if original and original != latest:
            record["summary"] = record["summary"].replace(original, latest)
        print(f"Reconciled deadline: {key} {latest}")
    return rounds


def calendar_event(url, root):
    text = root.text()
    if "Δοκιμαστική περιγραφή" in text:
        return None
    title = one(nodes(root, "h1"), "calendar event heading").text()
    closing = re.search(
        rf"(?:Application deadline|Registration deadline|"
        rf"Προθεσμία (?:εγγραφής|εγγραφών|αιτήσεων))\s*:?\s*"
        rf"({_NOTICE_DATE})", text, re.I)
    deadline = notice_date(closing[1]) if closing else None
    schedule = re.search(
        r"Date And Time\s+(.+?)(?=Τοποθεσία|Location|Θεματολογία|"
        r"Event Type|Share With Friends|$)", text, re.I)
    if not schedule or not dates(schedule[1]):
        raise AdapterError("Calendar event lacks a dated schedule: " + url)
    record = opportunity(url, title, url, deadline, "training")
    record["summary"] = "Event schedule: " + schedule[1].strip()
    record["_event_end"] = max(dates(schedule[1]))
    location = re.search(
        r"(?:Τοποθεσία|Location)\s+(.+?)(?=Θεματολογία|Event Type|"
        r"Πόλη|Share With Friends|$)", text)
    if location:
        record["location"] = location[1].strip()
    if re.search("[Α-ω]", title):
        record.update(language="el", summary_language="el")
        record["summary"] = record["summary"].replace(
            "Event schedule:", "Πρόγραμμα:")
    return record


def format_records(data, previous, attempt, checked):
    """Forward dated expiries for known IDs and preserve unchanged timestamps."""
    programmes, notices, events = data
    rounds = reconcile(programmes, notices, previous)
    for url, root in events.items():
        record = calendar_event(url, root)
        if record:
            rounds[url] = record
    now = datetime.now(CYPRUS)
    today = now.date().isoformat()
    prior = {record["id"]: record for record in previous}
    records = []
    for key, record in rounds.items():
        deadline = record["deadline"]
        event_end = record.pop("_event_end", None)
        elapsed = deadline and (deadline < today or (
            "T" in deadline and datetime.fromisoformat(deadline) <= now))
        if elapsed or record["status"] == "expired":
            old = prior.get(record["id"])
            if not old:
                continue
            if not deadline:
                # Only a matched closure can reach here without a date.
                deadline = old.get("deadline")
                if not deadline:
                    continue
                record = old.copy()
            record["status"] = "expired"
            print(f"Expired: {key} {deadline}")
        elif event_end and event_end < today:
            print(f"Elapsed event: {key} {event_end}")
            continue
        opens = record.pop("_opens", None)
        for field in ("_programme", "_edition", "_letter", "_periods",
                      "_published"):
            record.pop(field, None)
        if (record["status"] != "expired" and deadline and today < deadline
                and (not opens or today >= opens)):
            record["status"] = "open"
        record["summary"] = short_excerpt(record["summary"], 600)
        records.append(record)
    fresh_records(records, prior, attempt, checked)
    return records


def fresh_records(records, prior, attempt, checked):
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        before = prior.get(record["id"], {})
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])


def write_snapshot(result):
    """Commit the complete pair or update only last-good metadata on failure."""
    from common import data_source

    state = result["state"]
    success = state == "success"
    baseline = result["baseline"]
    if not success and not result["previous"].get("last_success_at"):
        return
    records = result["records"]
    previous = result["previous"]
    metadata = {
        "display_name": "Youth Board of Cyprus",
        "source": SOURCE_ID,
        "name": "ONEK — youth funding rounds and information session",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": "en",
        "publisher_country": "CY",
        "publisher_type": "government",
        "attribution": ATTRIBUTION,
        "state": state,
        "status": "success" if success else "fail",
        "last_attempt_at": result["attempt"],
        "last_success_at": (result["attempt"] if success
                            else previous["last_success_at"]),
        "last_checked_at": result["checked"],
        "record_count": len(records),
        "message": result["message"],
        "error": None if success else result["message"],
        "timing": result["timing"],
    }
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = records
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=CYPRUS if success else None)
    count = files["metadata.json"]["record_count"]
    print(f"{state}: {count} records at {revision}")
