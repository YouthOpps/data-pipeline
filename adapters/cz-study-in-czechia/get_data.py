"""Collect Study in Czechia catalogue pages and official programme details."""

from datetime import datetime, timedelta, timezone
import hashlib
from html.parser import HTMLParser
import json
import re
import sys
import urllib.parse

from common.robots import Blocked
from .placements import (
    application_dates, interest_deadline, placement_end, prose_deadline,
)
from .publisher import DetailGone, DetailUnavailable

SOURCE_ID = "cz-study-in-czechia"
SOURCE_URL = "https://studyin.gov.cz/scholarships/"
WEBSITE_URL = "https://studyin.gov.cz/"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "CZ"
PUBLISHER_TYPE = "government"
ATTRIBUTION = (
    "Study in Czechia — Czech National Agency for International Education "
    "and Research (DZS); official programme portal"
)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).replace("\u2060", "").split())

    def walk(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.walk()


class PublisherHTML(HTMLParser):
    """Small structural parser retaining the publisher's content boundaries."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.root = Node()
        self.stack = [self.root]
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in (
            "area",
            "base",
            "br",
            "col",
            "embed",
            "hr",
            "img",
            "input",
            "link",
            "meta",
            "param",
            "source",
            "track",
            "wbr",
        ):
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def nodes(node, tag=None, class_name=None):
    return [
        n
        for n in node.walk()
        if (tag is None or n.tag == tag)
        and (
            class_name is None
            or class_name in (n.attrs.get("class") or "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description)
    return values[0]


class AdapterError(ValueError):
    """An incomplete or ambiguous publisher response."""


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def public_url(value):
    """Restrict collection to the official portal and public navigation."""
    parsed = urllib.parse.urlsplit(value)
    allowed = {"studyin.gov.cz", "studujnavs.gov.cz"}
    if (parsed.hostname not in allowed or parsed.username or parsed.password
            or parsed.port or parsed.scheme != "https"):
        raise AdapterError("Unreviewed public source origin")
    if re.search((
        "/(?:ucet|login|register|account|prihlasit|registrovat)(?:/|$)"
    ),
                 parsed.path, re.I):
        raise AdapterError("Private application route is excluded")
    return urllib.parse.urlunsplit(parsed._replace(fragment=""))


def document_root(text, complete=True):
    if complete and not re.search(
            r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$",
            text, re.I):
        raise AdapterError("Incomplete public HTML")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(r"just a moment|access denied|attention required|"
                r"checking your browser|verify you are human", title):
        raise Blocked("Publisher access challenge")
    return root


def read_public_page(publisher, url, inventory=False):
    text = publisher.get(url, inventory)
    if urllib.parse.urlsplit(url).path.startswith("/ajax/"):
        items = json.loads(text)["data"]
        item = one([row for row in items if row.get("targetBlock") ==
                    "#scholarshipSearchListContainer"], "catalogue fragment")
        return document_root(item["content"], complete=False)
    return document_root(text)


DETAIL_PATH = "/scholarships/scholarship-detail/"


def programme_id(url):
    parsed = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qs(parsed.query)
    if (parsed.hostname != "studyin.gov.cz"
            or parsed.path.removeprefix("/en") != DETAIL_PATH
            or set(query) != {"id"} or len(query["id"]) != 1
            or not re.fullmatch(r"[1-9][0-9]*", query["id"][0])):
        raise AdapterError("Invalid programme identity")
    return int(query["id"][0])


def catalogue_fields(root, anchor):
    """Read labelled card facts without inferring countries from prose."""
    parents = {id(child): parent for parent in nodes(root)
               for child in parent.children if isinstance(child, Node)}
    card = anchor
    while id(card) in parents:
        if "group/scholarship" in (card.attrs.get("class") or "").split():
            break
        card = parents[id(card)]
    else:
        raise AdapterError("Programme card boundary missing")
    hosts = []
    fields = []
    for node in nodes(card):
        if "icon-marker" in (node.attrs.get("class") or "").split():
            value = parents[id(node)].text()
            if not re.fullmatch(r"[A-Z]{2}(?:\s*,\s*[A-Z]{2})*", value):
                raise AdapterError(
                    "Unrecognized catalogue host country", "parse"
                )
            hosts.extend(re.findall(r"[A-Z]{2}", value))
        if node.attrs.get("role") == "tooltip" and node.text() in (
            "Scholarship type", "Academic year", "Length of stay",
            "Field of study",
        ):
            label = node.text()
            parent = node
            while id(parent) in parents and parent is not card:
                parent = parents[id(parent)]
                text = parent.text()
                if text != label:
                    if not text.startswith(label) or len(text) > 500:
                        raise AdapterError("Invalid catalogue field")
                    fields.append(label + ":" + text[len(label):])
                    break
    statuses = {n.text().casefold() for n in nodes(card, "span")
                if n.text().casefold() in {
                    "applications open", "will open soon", "applications closed"
                }}
    return {"hosts": sorted(set(hosts)), "fields": fields,
            "application_status": sorted(statuses)}


def discover_programmes(publisher):
    """Follow public pagers and reconcile each scope's live advertised total."""
    inventory = {}
    failures = []
    for scope, query in (
        ("incoming", "outgoing=false"),
        ("outgoing", "outgoing=true"),
        ("compatriots", "compatriots=true"),
    ):
        try:
            discover_scope(publisher, inventory, scope, query)
        except (ValueError, KeyError, DetailUnavailable) as error:
            print(f"{scope} catalogue: {error}")
            failures.append(scope)
    return inventory, failures


def catalogue_links(root, url, scope, page, pending):
    """Queue forward AJAX links advertised for this exact scope."""
    outgoing = "false" if scope == "incoming" else "true"
    compatriots = "true" if scope == "compatriots" else "false"
    failed = False
    for anchor in nodes(root, "a"):
        ajax = anchor.attrs.get("data-ajax") or ""
        try:
            parsed = urllib.parse.urlsplit(ajax)
            if parsed.path != "/ajax/scholarshipsearch/switchpage":
                continue
            params = urllib.parse.parse_qs(
                parsed.query, keep_blank_values=True
            )
            number = params.get("page", [])
            if (params.get("isOutgoing") != [outgoing]
                    or params.get("compatriots") != [compatriots]
                    or params.get("language") != ["en"]
                    or len(number) != 1
                    or not re.fullmatch(r"[1-9][0-9]*", number[0])):
                raise AdapterError("Invalid catalogue navigation")
            if int(number[0]) > page:
                link = public_url(urllib.parse.urljoin(url, ajax))
                if pending.setdefault(int(number[0]), link) != link:
                    raise AdapterError("Ambiguous catalogue navigation")
        except ValueError as error:
            print(f"{scope} page {page}: {error}")
            failed = True
    return failed


def discover_scope(publisher, inventory, scope, query):
    pending = {1: SOURCE_URL + "?" + query}
    seen = set()
    total = None
    failed = False
    while pending:
        page = min(pending)
        url = pending.pop(page)
        try:
            root = read_public_page(publisher, url, inventory=True)
        except (ValueError, KeyError, DetailUnavailable) as error:
            print(f"{scope} page {page}: {error}")
            failed = True
            continue
        current = [n.text() for n in nodes(root)
                   if n.attrs.get("aria-current") == "page"
                   and n.text().isdigit()]
        if current and current != [str(page)]:
            print(f"{scope} page {page}: catalogue page mismatch")
            failed = True
            continue
        totals = re.findall(r"Results found:\s*(\d+)", root.text(), re.I)
        if len(totals) == 1:
            total = int(totals[0])
        elif not totals and (
            "No scholarships found for the given criteria" in root.text()
        ):
            total = 0
        else:
            print(f"{scope} page {page}: catalogue total missing")
            failed = True

        page_ids = set()
        for anchor in nodes(root, "a"):
            href = anchor.attrs.get("href") or ""
            try:
                target = urllib.parse.urljoin(url, href)
                path = urllib.parse.urlsplit(target).path
            except ValueError:
                if DETAIL_PATH in href:
                    print(f"{scope} page {page}: malformed programme link")
                    failed = True
                continue
            if path.removeprefix("/en") != DETAIL_PATH:
                continue
            try:
                target = public_url(target)
                identity = programme_id(target)
                facts = catalogue_fields(root, anchor)
                entry = inventory.setdefault(
                    identity, {"url": target, "scopes": [], **facts}
                )
                if any(entry[key] != facts[key] for key in facts):
                    raise AdapterError("Conflicting catalogue cards")
                page_ids.add(identity)
                if identity not in seen:
                    seen.add(identity)
                    entry["scopes"].append(scope)
            except ValueError as error:
                print(f"{scope} page {page}: {error}")
                failed = True
        print(f"{scope} page {page}: {len(page_ids)} of {total}")
        if catalogue_links(root, url, scope, page, pending):
            failed = True
        if pending and page + 1 not in pending:
            failed = True
        if total is not None and (
            len(seen) > total or (total and not page_ids)
        ):
            failed = True
    if failed or len(seen) != total:
        raise AdapterError(f"Incomplete catalogue: {len(seen)} of {total}")
    print(
        f"{scope}: {len(seen)} programmes across {page} pages",
        file=sys.stderr,
    )


def portal_date(text):
    """Keep portal date-only calendars without guessing a closing timezone."""
    if not text.strip():
        return None
    match = re.fullmatch(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", text)
    if not match:
        raise AdapterError("Unrecognized portal call date")
    try:
        return datetime(
            int(match[3]), int(match[2]), int(match[1])
        ).date().isoformat()
    except ValueError:
        raise AdapterError("Invalid portal call date") from None


def programme_calls(root, identity, language="en"):
    """Read all advertised annual calendars, including historical calls."""
    if language == "cs":
        expected = [
            "ID výzvy", "Název", "Akademický rok", "Žádat od", "Žádat do"
        ]
        origin = "https://studujnavs.gov.cz/"
        path = "/prehled-stipendii/detail-stipendia/detail-vyzvy/"
    else:
        expected = [
            "Call ID", "Name", "Academic year", "Submit from", "Submit to"
        ]
        origin = WEBSITE_URL
        path = "/scholarships/scholarship-detail/call-detail/"
    calls = {}
    for table in nodes(root, "table"):
        headers = [n.text() for n in nodes(table, "th")]
        if expected[0] not in headers:
            continue
        if headers not in (expected, expected + [""]):
            raise AdapterError("Call table columns changed")
        for row in nodes(table, "tr"):
            cells = nodes(row, "td")
            if not cells:
                continue
            if len(cells) < 5 or not cells[0].text().isdigit():
                raise AdapterError("Malformed call row")
            call_id = int(cells[0].text())
            anchors = nodes(cells[0], "a")
            link = urllib.parse.urljoin(
                origin, one(anchors, "call link").attrs.get("href", "")
            )
            parsed = urllib.parse.urlsplit(public_url(link))
            if (parsed.hostname != urllib.parse.urlsplit(origin).hostname
                    or parsed.path.removeprefix("/en") != path
                    or urllib.parse.parse_qs(parsed.query) != {
                        "id": [str(identity)], "callId": [str(call_id)]}):
                raise AdapterError("Call identity mismatch")
            call = {"id": call_id, "url": link, "year": cells[2].text(),
                    "opening": portal_date(cells[3].text()),
                    "deadline": portal_date(cells[4].text())}
            if call_id in calls and calls[call_id] != call:
                raise AdapterError("Conflicting duplicated call")
            calls[call_id] = call
    return list(calls.values())


def portal_day():
    """Use Prague's local day, including on Windows without zoneinfo data."""
    now = datetime.now(timezone.utc)
    year = now.year
    def transition(month):
        day = datetime(year, month, 31, 1, tzinfo=timezone.utc)
        return day - timedelta(days=(day.weekday() + 1) % 7)

    hours = 2 if transition(3) <= now < transition(10) else 1
    return (now + timedelta(hours=hours)).date()


def selected_call(calls, today):
    valid = [c for c in calls if (c["opening"] or c["deadline"])
             and not calendar_conflict(c)]
    current = [c for c in valid if c["opening"] and c["deadline"]
               and c["opening"] <= today <= c["deadline"]]
    future = [c for c in valid
              if (c["opening"] and today < c["opening"])
              or (c["deadline"] and today <= c["deadline"])]
    if current:
        return min(current, key=lambda c: (c["deadline"], c["id"]))
    if future:
        return min(future, key=lambda c: (
            c["opening"] if c["opening"] and today < c["opening"]
            else c["deadline"], c["id"],
        ))
    return max(valid, key=lambda c: (
        c["deadline"] or c["opening"], c["id"]
    ), default=None)


def calendar_conflict(call):
    """Missing endpoints are unknown, not inverted publisher calendars."""
    return bool(call["opening"] and call["deadline"]
                and call["opening"] > call["deadline"])


def bounded_excerpt(value, limit=360):
    """Keep a bounded factual excerpt and visibly mark truncation."""
    value = " ".join(value.split())
    if (re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", value)
            or re.search(
                r"\b(?:phone|telephone|telefon|kontaktní informace)\s*:",
                value, re.I)):
        return None
    if len(value.encode("utf-16-le")) // 2 > limit:
        value = value.encode("utf-16-le")[:(limit - 3) * 2].decode(
            "utf-16-le", errors="ignore"
        ).rsplit(" ", 1)[0] + "..."
    return value or None


def factual_excerpt(root, heading):
    """Read a bounded section excerpt including its factual list entries."""
    parents = {id(child): parent for parent in nodes(root)
               for child in parent.children if isinstance(child, Node)}
    label = heading.rstrip(":").casefold()
    headings = [n for n in nodes(root) if n.tag in ("h2", "h3")
                and n.text().rstrip(":").casefold() == label]
    if not headings:
        return None
    node = one(headings, heading)
    level = int(node.tag[1])
    while id(node) in parents:
        parent = parents[id(node)]
        following = parent.children[parent.children.index(node) + 1:]
        parts = []
        for sibling in following:
            if isinstance(sibling, Node):
                if any(n.tag in ("h1", "h2", "h3")
                       and int(n.tag[1]) <= level for n in nodes(sibling)):
                    break
                parts.append(sibling.text())
            else:
                parts.append(sibling)
        text = " ".join(" ".join(parts).split())
        if text:
            return bounded_excerpt(text)
        if parent is root or parent.tag == "section":
            return None
        node = parent
    return None


def programme_description(main):
    """Find prose without treating empty-call messages or headings as offers."""
    for paragraph in nodes(main, "p"):
        text = paragraph.text()
        if (not text or text.endswith((":", "?"))
                or text.startswith(("There are currently no",
                                    "Pro aktivitu nejsou aktuálně"))):
            continue
        excerpt = bounded_excerpt(text)
        if excerpt:
            return excerpt
    list_heading = False
    for node in nodes(main):
        if node.tag in ("h2", "h3"):
            list_heading = node.text().rstrip(":").casefold() in {
                "intended for", "scholarship information", "description",
                "eligibility", "určeno pro", "upřesnění",
                "informace o stipendiu", "popis",
            }
        if list_heading and node.tag == "li":
            excerpt = bounded_excerpt(node.text())
            if excerpt:
                return excerpt
    return None


def native_programme_url(root, identity):
    """Follow only an advertised Czech translation of this same programme."""
    links = set()
    for anchor in nodes(root, "a"):
        if anchor.attrs.get("lang") != "cs":
            continue
        target = public_url(urllib.parse.urljoin(
            SOURCE_URL, anchor.attrs.get("href", "")
        ))
        parsed = urllib.parse.urlsplit(target)
        if (parsed.hostname != "studujnavs.gov.cz"
                or parsed.path.rstrip("/") != (
                    "/prehled-stipendii/detail-stipendia")
                or urllib.parse.parse_qs(parsed.query) != {
                    "id": [str(identity)]}):
            raise AdapterError("Native programme identity mismatch")
        links.add(target)
    if len(links) > 1:
        raise AdapterError("Ambiguous native programme link")
    return next(iter(links), None)


def programme_fields(main):
    """Retain populated structured facts, including amounts and frequency."""
    prefixes = (
        "As part of the programme:", "Education level:",
        "Relationship to the institution:", "Minimum length of stay",
        "Maximum length of stay", "Amount:", "Payment method:",
        "Payment period:", "Reimbursed:", "Reimbursed by institution:",
        "V rámci programu:", "Úroveň vzdělání:", "Vztah k instituci:",
        "Minimální délka pobytu", "Maximální délka pobytu", "Částka:",
        "Výše stipendia:", "Platební metoda:", "Perioda vyplacení:",
        "Propláceno:", "Hradí škola:",
    )
    fields = []
    for span in nodes(main, "span"):
        value = span.text()
        if (value.startswith(prefixes) and value.partition(":")[2].strip()
                and value not in fields):
            fields.append(value)
    return fields


def material_fields(fields):
    """Distinguish offer terms from title, affiliation and calendar metadata."""
    prefixes = (
        "Minimum length of stay", "Maximum length of stay", "Amount:",
        "Payment method:", "Payment period:", "Reimbursed:",
        "Reimbursed by institution:", "Minimální délka pobytu",
        "Maximální délka pobytu", "Částka:", "Výše stipendia:",
        "Platební metoda:", "Perioda vyplacení:", "Propláceno:",
        "Hradí škola:",
    )
    return [value for value in fields if value.startswith(prefixes)]


# Historical nomination-channel identity equivalences, not source facts.
_IDENTITY_GROUPS = {
    8: 7,
    9: 7,
    11: 10,
    12: 10,
    13: 10,
    15: 14,
    22: 21,
    71: 70,
    76: 75,
    81: 80,
    83: 82,
    95: 87,
}


def citizenship_requirement(page):
    """Read explicit citizenship restrictions and required skills only."""
    restriction = "Praktická stáž může být umožněna pouze občanům ČR."
    if restriction in page.text():
        return restriction
    for node in nodes(page):
        if node.tag not in ("p", "li"):
            continue
        label, _, skills = node.text().partition(":")
        if not label.strip().casefold().startswith(
                "požadované jazykové znalosti"):
            continue
        for skill in re.split(r"[,;]", skills):
            if skill.strip().rstrip(".").casefold() == "české státní občanství":
                return skill.strip().rstrip(".")
    return None


def parse_programme(identity, info, root, native_root=None, native_url=None):
    main = one(nodes(root, "main"), "programme main content")
    title = one(nodes(main, "h1"), "programme title").text()
    if not title:
        raise AdapterError("Empty programme title")
    detail_fields = programme_fields(main)
    english_terms = material_fields(detail_fields)
    description = programme_description(main)
    content = main
    language = "en"
    native_calls = []
    document_pages = [(main, info["url"])]
    if native_root is not None:
        if not native_url:
            raise AdapterError("Native programme provenance missing")
        native_main = one(nodes(native_root, "main"), "native main content")
        document_pages.append((native_main, native_url))
        if not one(nodes(native_main, "h1"), "native programme title").text():
            raise AdapterError("Empty native programme title")
        detail_fields.extend(value for value in programme_fields(native_main)
                             if value not in detail_fields)
        native_calls = programme_calls(native_main, identity, "cs")
        native_description = programme_description(native_main)
        if not description and (native_description or not english_terms):
            content, language = native_main, "cs"
            description = native_description
    terms = material_fields(detail_fields)
    if not description and not terms and not any(
            factual_excerpt(page, label)
            for page, _ in document_pages
            for label in ("Intended for", "Určeno pro", "Informace o stipendiu",
                          "Scholarship information", "Upřesnění")):
        print(
            f"Programme {identity}: excluded; "
            "no description or substantive offer terms in official details",
            file=sys.stderr,
        )
        return None
    fields = list(info.get("fields", [])) + detail_fields
    calls = programme_calls(main, identity)
    by_id = {call["id"]: call for call in calls}
    for call in native_calls:
        previous = by_id.get(call["id"])
        if previous:
            for key in ("opening", "deadline"):
                if previous[key] and call[key] and previous[key] != call[key]:
                    raise AdapterError(
                        "Conflicting translated call dates", "parse"
                    )
                if previous[key] is None:
                    previous[key] = call[key]
        else:
            calls.append(call)
            by_id[call["id"]] = call
    today = portal_day()
    chosen = selected_call(calls, today.isoformat())
    evidence = [ATTRIBUTION, "Programme portal: " + info["url"],
                "Portal programme overview; external documents and "
                "call-specific conditions are not collected. "
                "Eligibility and funding are incomplete."]
    evidence.extend(fields)
    if native_url:
        evidence.append("Official Czech programme detail: " + native_url)
    if description:
        evidence.append(
            "Portal description excerpt (incomplete): " + description
        )
    excerpts = {}
    headings = (
        (("Určeno pro:", "Intended for:"),
         ("Upřesnění:", "Eligibility details"),
         ("Informace o stipendiu", "Scholarship information"),
         ("Cestovné", "Travel costs"))
        if language == "cs" else
        (("Intended for:", "Intended for:"),
         ("Scholarship information", "Scholarship information"),
         ("Travel costs", "Travel costs"))
    )
    for heading, label in headings:
        excerpt = factual_excerpt(content, heading)
        if excerpt:
            excerpts[label] = excerpt
            label = label.rstrip(":").lower()
            evidence.append(
                f"Portal {label} excerpt ({language}, incomplete): {excerpt}"
            )
    placement = ""
    notes = []
    cutoffs = []
    submission = ""
    description_cs = None
    for page, _ in document_pages:
        for paragraph in nodes(page, "p"):
            if deadline := prose_deadline(paragraph.text()):
                cutoffs.append(deadline)
    for deadline in sorted(set(cutoffs)):
        evidence.append("Application deadline: " + deadline.isoformat())
    for paragraph in nodes(document_pages[-1][0]):
        if paragraph.tag not in ("p", "li"):
            continue
        value = re.sub(r"\s+:", ":", paragraph.text())
        if value.startswith("Stručný popis náplně stáže:"):
            description_cs = bounded_excerpt(value.partition(":")[2])
        if value.startswith("Konečný termín pro podání přihlášek"):
            submission = value.partition(":")[2].strip()
            cutoffs.extend(application_dates(submission))
            excerpt = bounded_excerpt(value)
            if excerpt:
                evidence.append("Placement application terms (cs): " + excerpt)

        if value.startswith((
            "Termín a délka stáže:", "Možnost bezplatného ubytování:",
            "Požadované jazykové znalosti", "Specifická dokumentace",
            "Další poznámky:", "Počet požadovaných stážistů",
            "Požadovaná dokumentace k přihlášce",
        )):
            if value.startswith("Termín a délka stáže:"):
                placement = value.partition(":")[2].strip()
            else:
                notes.append(value)
            excerpt = bounded_excerpt(value)
            if excerpt:
                evidence.append("Placement terms excerpt (cs): " + excerpt)
    evidence.append(
        "Catalogue host-country labels: " + ", ".join(info.get("hosts", []))
    )
    evidence.append("Portal application status: " + ", ".join(
        info.get("application_status", [])
    ))
    documents = set()
    for page, url in document_pages:
        for anchor in nodes(page, "a"):
            target = urllib.parse.urljoin(url, anchor.attrs.get("href", ""))
            parsed = urllib.parse.urlsplit(target)
            if (parsed.scheme in ("http", "https") and parsed.hostname
                    and not parsed.username and not parsed.password
                    and parsed.path.lower().endswith((".pdf", ".xlsx"))):
                documents.add(target)
    evidence.extend(
        "Linked document (not fetched; contents unverified): " + document
        for document in sorted(documents)
    )
    evidence.extend("Czech portal calendar: " + call["url"]
                    for call in native_calls)
    for call in sorted(calls, key=lambda c: c["id"]):
        evidence.append(
            f"Call {call['id']}: {call['url']}; academic year {call['year']}; "
            f"applications {call['opening'] or 'unknown'} "
            f"to {call['deadline'] or 'unknown'} (date only)."
            + (" Publisher calendar conflict: closing precedes opening."
               if calendar_conflict(call) else "")
        )
    # Classification uses current explicit programme vocabulary, not an ID map.
    words = (title + " " + " ".join(
        field for field in fields if field.startswith("Scholarship type:")
    )).lower()
    if re.search(r"\b(internships?|traineeships?|placements?)\b", words):
        categories = ["internships"]
    elif re.search(
        r"\b(courses?|seminars?|summer schools?|summer colleges?)\b", words
    ):
        categories = ["training"]
    elif re.search(r"\b(research|teaching|academic staff|fellowship)\b", words):
        categories = ["fellowships"]
    elif re.search(r"\b(scholarship|scholarships|study|students)\b", words):
        categories = ["scholarships"]
    else:
        categories = ["other"]
    record = make_record(title, info["url"], categories,
                         kind="opportunity" if chosen else "programme-overview",
                         method="publisher-fields",
                         host_countries=info.get("hosts"), evidence=evidence)
    record["id"] = hashlib.sha256(
        f"{SOURCE_ID}|programme-{identity}".encode()
    ).hexdigest()[:24]
    record["language"] = "en"
    record["summary_language"] = "cs" if placement else language
    citizenship = next((
        requirement for page, _ in document_pages
        if (requirement := citizenship_requirement(page))
    ), None)
    if citizenship:
        record["eligible_countries"] = ["CZ"]
        evidence.append("Explicit citizenship requirement (cs): " + citizenship)
    parts = []
    amount = next((value for value in detail_fields if value.startswith(
        ("Amount:", "Částka:", "Výše stipendia:")
    )), None)
    if amount:
        parts.append(amount + ".")
        period_label = ("Payment period:" if amount.startswith("Amount:")
                        else "Perioda vyplacení:")
        period = next((value for value in detail_fields
                       if value.startswith(period_label)), None)
        if period:
            parts.append(period + ".")
    if placement:
        parts.append("Termín a délka stáže: " + placement)
        if submission:
            parts.append("Přihlášky: " + submission)
        if description_cs:
            parts.append(description_cs)
        parts.extend(note for note in notes if not note.endswith("N/A"))
    if description and not placement:
        parts.append(description)
        for paragraph in nodes(content, "p"):
            value = paragraph.text()
            if re.match(r"Tuition fees apply|Annual tuition|Tuition fee:",
                        value, re.I):
                parts.append(value)
                evidence.append("Portal tuition: " + value)
    audience = excerpts.get("Intended for:") or excerpts.get(
        "Eligibility details"
    )
    if audience and audience != description:
        parts.append("Intended for: " + audience)
    funding = excerpts.get("Scholarship information")
    if funding and funding not in parts:
        parts.append(funding)
    if not parts:
        parts = terms + [value for value in fields if value not in terms]
    record["summary"] = " ".join(
        text for part in parts if (text := bounded_excerpt(part))
    )
    record["summary"] = bounded_excerpt(record["summary"], 560) or title
    record["tags"] = [field.split(":", 1)[1].strip() for field in fields
                      if field.startswith("Scholarship type:")]
    if chosen:
        record["deadline"] = chosen["deadline"]
        evidence.append("Selected portal calendar: " + chosen["url"])
        # This status describes only the dated portal application channel.
        if (chosen["deadline"] and today.isoformat() > chosen["deadline"]
                and all(call["deadline"] and not calendar_conflict(call)
                        for call in calls)):
            record["status"] = "expired"
        elif (chosen["opening"] and chosen["deadline"]
              and chosen["opening"] <= today.isoformat() < chosen["deadline"]
              and info.get("application_status") == ["applications open"]):
            record["status"] = "open"
    latest = max((call["opening"] for call in calls
                  if call["opening"] and not calendar_conflict(call)),
                 default="")
    interest = interest_deadline(" ".join([placement, *notes]))
    if interest:
        cutoffs.append(interest)
        evidence.append("Expression of interest by " + interest.isoformat())
    opening = chosen["opening"] if chosen else None
    if opening:
        cutoffs = [day for day in cutoffs if day.isoformat() >= opening]
    if cutoffs and not re.search(
            r"průběžně|celého roku|orientační|lze jej .*upravit",
            submission, re.I):
        future = [day for day in cutoffs if day >= today]
        cutoff = min(future) if future else max(cutoffs)
        remainder = re.sub(
            r"\d{1,2}\.\s*\d{1,2}\s*\.\s*20\d{2}", "", submission
        )
        if future and record["status"] == "expired":
            record["status"] = "unknown"
            record["deadline"] = None
        if not future and not re.search(r"\b20\d{2}\b", remainder):
            record["status"] = "expired"
        if not record["deadline"] or cutoff.isoformat() < record["deadline"]:
            record["deadline"] = cutoff.isoformat()
    end = placement_end(placement, " ".join(notes))
    if end and latest <= end.isoformat() and end < today:
        record["status"] = "expired"
        print(f"Programme {identity}: elapsed placement {end}")
    if (record["deadline"] and record["deadline"] < today.isoformat()
            and record["status"] != "expired"):
        record["deadline"] = None
    if (info["application_status"] == ["applications closed"]
            and latest <= today.isoformat()
            and not any(day >= today for day in cutoffs)):
        record["status"] = "expired"
    return record


def make_record(
    title,
    url,
    categories,
    kind="opportunity",
    published_at=None,
    tags=None,
    host_countries=None,
    method="editorial-review",
    evidence=None,
):
    now = utc_now()
    return {
        "id": hashlib.sha256(f"{SOURCE_ID}|{url}".encode()).hexdigest()[:24],
        "title": title,
        "url": url,
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": published_at,
        "summary": "",
        "tags": tags or [],
        "location": None,
        "deadline": None,
        "language": LANGUAGE,
        "category": categories[0],
        "categories": categories,
        "kind": kind,
        "host_countries": host_countries or [],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "created_at": now,
        "updated_at": now,
        "first_seen_at": now,
        "last_seen_at": now,
        "last_checked_at": now,
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }



def read_programme(publisher, identity, info):
    try:
        root = read_public_page(publisher, info["url"])
    except DetailGone as error:
        primary = urllib.parse.urldefrag(info["url"])
        if urllib.parse.urldefrag(error.url) != primary:
            raise
        print(f"Programme {identity}: removed (HTTP 410)")
        return None
    main = one(nodes(root, "main"), "programme main content")
    calls = programme_calls(main, identity)
    native_url = None
    native_root = None
    if (not programme_description(main)
            or not factual_excerpt(main, "Intended for")
            or not calls or any(not call["deadline"] for call in calls)):
        native_url = native_programme_url(root, identity)
        if native_url:
            native_root = read_public_page(publisher, native_url)
    return parse_programme(identity, info, root, native_root, native_url)


def get_data(publisher):
    """Account for each distinct programme before formatting channels."""
    inventory, missing_scopes = discover_programmes(publisher)
    records = {}
    failures = []
    for identity, info in sorted(inventory.items()):
        try:
            record = read_programme(publisher, identity, info)
        except Blocked:
            raise
        except (ValueError, KeyError, DetailUnavailable) as error:
            reason = str(error) if isinstance(
                error, (AdapterError, DetailUnavailable)
            ) else type(error).__name__
            print(f"Programme {identity}: {reason}")
            failures.append(identity)
            continue
        if record:
            records[identity] = record
    if missing_scopes:
        raise AdapterError(
            f"Incomplete catalogue: {missing_scopes}; failed details: {failures}"
        )
    if failures:
        raise AdapterError(f"Incomplete details: {failures}")
    print(f"Read {len(inventory)} programmes, {len(records)} with offer terms")
    return records
