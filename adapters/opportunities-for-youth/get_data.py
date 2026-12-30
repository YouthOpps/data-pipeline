"""Read the full public WordPress archive and identify individual calls."""

import html
import html.parser
import json
import re
import urllib.parse
from collections import Counter

from common.robots import Blocked

SOURCE = "opportunities-for-youth"
WEBSITE = "https://opportunitiesforyouth.org/"
API = WEBSITE + "wp-json/wp/v2/"
POSTS = API + "posts"
CATEGORIES = API + "categories"
PAGE_SIZE = 100

_TAXONOMY = {
    "Scholarships": "scholarships",
    "Internships": "internships",
    "Volunteering": "volunteering",
    "Fellowship": "fellowships",
    "Short Courses": "training",
    "training": "training",
    "Competition": "competitions",
    "Awards": "competitions",
    "Grants": "grants",
    "Jobs": "jobs",
}


class Content(html.parser.HTMLParser):
    """Extract publisher content without scripts, styles or HTML markup."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.links = []
        self.headings = []
        self.heading = None
        self.blocks = []
        self.block_stack = []
        self.skip = 0
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "strong"):
            self.block_stack.append({"tag": tag, "parts": [], "links": []})
        if tag in ("script", "style"):
            self.skip += 1
        if tag in ("h2", "h3", "h4") and not self.skip:
            self.heading = []
        if tag == "a" and not self.skip:
            href = dict(attrs).get("href", "")
            if href:
                try:
                    href = urllib.parse.urljoin(WEBSITE, href)
                    urllib.parse.urlsplit(href).hostname
                except ValueError:
                    return
                self.links.append(href)
                for block in self.block_stack:
                    block["links"].append(href)

    def handle_endtag(self, tag):
        if self.block_stack and self.block_stack[-1]["tag"] == tag:
            block = self.block_stack.pop()
            text = " ".join(" ".join(block["parts"]).split())
            if text:
                self.blocks.append((block["tag"], text, block["links"]))
        if tag in ("h2", "h3", "h4") and self.heading is not None:
            self.headings.append(" ".join(self.heading))
            self.heading = None
        if tag in ("script", "style"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, value):
        if not self.skip:
            self.parts.append(value)
            for block in self.block_stack:
                block["parts"].append(value)
            if self.heading is not None:
                self.heading.append(value)

    @property
    def text(self):
        return " ".join(" ".join(self.parts).split())


class CanonicalContent(Content):
    """Read the identified article body, excluding menus and sharing widgets."""

    def __init__(self, document, post_id):
        self.post_id = post_id
        self.in_article = False
        self.found_body = False
        self.complete = False
        self.depth = 0
        self.sharing_depth = 0
        self.newsletter = False
        super().__init__(document)

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "article":
            self.in_article = attributes.get("id") == f"post-{self.post_id}"
        if not self.in_article:
            return
        if tag == "div":
            classes = attributes.get("class", "").split()
            if self.depth:
                self.depth += 1
            elif "entry-content" in classes:
                self.found_body = True
                self.depth = 1
            if self.sharing_depth:
                self.sharing_depth += 1
            elif self.depth and any(
                value in classes
                for value in (
                    "the_champ_sharing_container",
                    "sharedaddy",
                    "jp-relatedposts",
                )
            ):
                self.sharing_depth = 1
        if self.depth and not self.sharing_depth and not self.newsletter:
            super().handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if self.depth and not self.sharing_depth and not self.newsletter:
            super().handle_endtag(tag)
        if tag == "div":
            self.sharing_depth = max(0, self.sharing_depth - 1)
            self.depth = max(0, self.depth - 1)
        if tag == "article" and self.in_article:
            if self.depth:
                raise ValueError("Unclosed canonical WordPress article body")
            self.complete = self.found_body
            self.in_article = False

    def handle_data(self, value):
        if value.strip().startswith(
            "Discover more from Opportunities for Youth"
        ):
            self.newsletter = True
        if self.depth and not self.sharing_depth and not self.newsletter:
            super().handle_data(value)


_CALL_WORDS = (
    r"\b(?:scholarships?|fellowships?|internships?|opportunities|jobs?|"
    r"grants?|prizes?|awards?|courses?|competitions?|challenges?|"
    r"universit(?:y|ies)|colleges?|programmes?|programs?|masters?|PhD|"
    r"assistantships?|ambassadors?|officers?|traineeships?)\b"
)
_PARTICIPATION = (
    r"\b(?:apply|application|applicants|eligibility|eligible|deadline|"
    r"register|registration|enrol|enroll|enrolment|enrollment|submit|submitted|"
    r"submissions?|proposal|nominate|nomination|nominations|due date|"
    r"sign[- ]up|start learning|self[- ]paced|"
    r"fill out (?:this |the |a )?form|"
    r"join (?:the |a )?(?:course|programme|program|event)|"
    r"rsvp|participate|participation|(?:secure|book) (?:your |a )?spot)\b"
)


def material_roundup(title, content):
    """Require collection framing and distinct linked calls in content."""
    explicit_list = re.search(
        r"\b(?:(?:list|roundup|round-up) of|database|directory)\b",
        title,
        re.I,
    )
    numbered_list = (
        re.search(
            r"^\W*(?:top\s+)?\d{1,3}\b(?![,\d]).{0,80}"
            r"\b(?:scholarships|opportunities|internships|fellowships|jobs|"
            r"grants|courses|awards|competitions)\b",
            title,
            re.I,
        )
        and not re.search(
            r"\b(?:programme|program|scheme)\b",
            title,
            re.I,
        )
        and not re.search(
            r"\b(?:the|this|a)\s+[^.!]{0,80}"
            r"\b(?:programme|program|scheme|fellowship|scholarship)\b",
            content.text[:400],
            re.I,
        )
    )
    collection_title = explicit_list or numbered_list
    collection_intro = re.search(
        r"\b(?:curated (?:a )?(?:list|selection) of.{0,100} |"
        r"edition of Opportunities for Youth|explore the options below|"
        r"following (?:scholarships|opportunities|internships|fellowships))\b",
        content.text[:1000],
        re.I,
    )
    references = set()
    for link in content.links:
        parsed = urllib.parse.urlsplit(link)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            continue
        if parsed.hostname == "opportunitiesforyouth.org" and (
            parsed.path == "/" or parsed.path.startswith("/category/")
        ):
            continue
        query = urllib.parse.urlencode(
            [
                (key, value)
                for key, value in urllib.parse.parse_qsl(parsed.query)
                if not key.startswith("utm_") and key != "fbclid"
            ]
        )
        references.add(
            urllib.parse.urlunsplit(
                (
                    parsed.scheme,
                    parsed.netloc,
                    parsed.path,
                    query,
                    "",
                )
            )
        )
    named = set()
    labelled_calls = set()
    for tag, text, links in content.blocks:
        has_call_word = re.search(_CALL_WORDS, text[:200], re.I)
        if not has_call_word and not links:
            continue
        if re.search(
            r"^(?:scholarship|fellowship|internship|programme|program)?\s*"
            r"(?:benefits|eligibility|requirements|application|deadline|"
            r"how to|selection|funding|overview|coverage|timeline)\b",
            text,
            re.I,
        ):
            continue
        key = text.casefold()[:100]
        if len(text) <= 350 and (links or re.match(r"^[✅👉]", text)):
            named.add(key)
        if (
            tag in ("h1", "h2", "h3", "h4", "h5", "h6", "strong")
            and (has_call_word and len(text) <= 150)
            and not re.search(
                r"\b(?:about|benefits|eligibility|coverage|"
                r"application|deadline|"
                r"requirements|future|dedicated|selection|overview)\b",
                text,
                re.I,
            )
        ):
            labelled_calls.add(key)
    framed = collection_title or collection_intro
    article_entries = {}
    sections = []
    active = None
    for tag, text, links in content.blocks:
        specific_heading = (
            tag in ("h1", "h2", "h3", "h4", "h5", "h6")
            and len(text) <= 150
            and re.search(_CALL_WORDS, text, re.I)
            and not re.search(
                r"\b(?:about|benefits|eligibility|coverage|"
                r"application|deadline|"
                r"requirements|future|dedicated|selection|overview|timeline|"
                r"sessions|stages|rounds|schedule|intakes)\b",
                text,
                re.I,
            )
        )
        if specific_heading:
            active = {"name": text.casefold(), "links": set(), "closing": False}
            sections.append(active)
        if active is not None:
            active["links"].update(links)
            if re.match(r"^deadlines?\s*:", text, re.I):
                active["closing"] = True
        if (
            len(text) <= 350
            and re.search(_CALL_WORDS, text, re.I)
            and re.search(r"\bapply (?:here|now)\b", text, re.I)
            and 0 <= content.text.find(text) < 800
        ):
            for link in links:
                parsed = urllib.parse.urlsplit(link)
                if parsed.hostname == "opportunitiesforyouth.org" and re.match(
                    r"^/\d{4}/\d{2}/\d{2}/", parsed.path
                ):
                    article_entries.setdefault(
                        parsed.path, text.casefold()[:100]
                    )
    closed_sections = [
        section
        for section in sections
        if section["closing"] and section["links"]
    ]
    distinct_sections = re.search(
        r"\b(?:scholarships|opportunities|internships|fellowships|jobs|grants|"
        r"courses|awards|competitions)\b",
        title,
        re.I,
    ) and any(
        left["name"] != right["name"]
        and left["links"].isdisjoint(right["links"])
        for index, left in enumerate(closed_sections)
        for right in closed_sections[index + 1 :]
    )
    return bool(
        (framed and len(references) >= 3)
        or (framed and len(named) >= 2 and len(references) >= 2)
        or (explicit_list and len(labelled_calls) >= 3)
        or len(set(article_entries.values())) >= 2
        or distinct_sections
    )


def editorial_guidance(title, text):
    """Distinguish advice about applying from a call to participate."""
    guidance = re.search(
        r"\b(?:tips?|how to (?:write|structure|prepare)|"
        r"steps to a winning|winning research proposal)\b",
        title,
        re.I,
    )
    actual_call = re.search(
        r"\b(?:applications? (?:are |is )?(?:now |currently )?open"
        r"(?!\s+on\b)|apply (?:now|here)|who can apply)\b|"
        r"\bapplication deadline\s*:",
        text,
        re.I,
    )
    return bool(guidance and not actual_call)


def exclusion_reason(title, content, facts):
    """Return an evidenced exclusion without requiring outbound links."""
    if not title or not content.text:
        return "no-publisher-opportunity-content"
    if (
        not facts["open_evidence"]
        and facts["deadlines"] is None
        and re.fullmatch(
            r"(?:(?:scholarship|internship|grant|programme|program) "
            r"(?:application )?|application |"
            r".+ (?:committee|foundation|association|university|organisation|"
            r"organization|company)(?: [A-Z]{2,3})? )?"
            r"(?:privacy (?:policy|notice)|terms of (?:use|service)|"
            r"terms and conditions)[.!]?",
            title,
            re.I,
        )
        and not re.search(
            r"\b(?:(?:apply|register|submit|enrol|enroll) (?:by|before|now|here)|"
            r"how to (?:apply|register)|call for (?:papers|applications))\b",
            title + " " + content.text,
            re.I,
        )
    ):
        return "standalone-policy"
    closed = (
        r"\b(?:applications?|submissions?|registrations?) "
        r"(?:are |is |has |have )?(?:now |officially )?closed\b"
    )
    if re.search(closed, title, re.I) or any(
        re.fullmatch(closed + r"[.!]?", text, re.I)
        for _, text, _ in content.blocks
    ):
        return "explicitly-closed"
    if editorial_guidance(title, content.text):
        return "editorial-guidance"
    if material_roundup(title, content):
        return "multi-opportunity-roundup"
    if not re.search(_PARTICIPATION, content.text, re.I):
        return "no-application-or-participation-evidence"
    return None


class _IncompletePage(RuntimeError):
    """A local inventory gap that leaves other known pages accessible."""


def _page(client, endpoint, page, previous_total, **fields):
    """Check the advertised boundaries before processing a page."""
    query = urllib.parse.urlencode({"per_page": PAGE_SIZE, **fields})
    url = f"{endpoint}?{query}&page={page}"
    try:
        text, headers = client.get(url, inventory=True)
    except UnicodeError as error:
        raise _IncompletePage("Unreadable WordPress response encoding") from error
    try:
        entries = json.loads(text)
    except ValueError as error:
        raise _IncompletePage("Unreadable WordPress JSON") from error
    try:
        total = int(headers["X-WP-Total"])
        pages = int(headers["X-WP-TotalPages"])
    except (TypeError, ValueError, KeyError) as error:
        raise _IncompletePage("Invalid WordPress pagination headers") from error
    if (
        total < 0
        or (not total and previous_total)
        or (endpoint == CATEGORIES and total < previous_total)
        or pages != (total + PAGE_SIZE - 1) // PAGE_SIZE
        or page > max(1, pages)
        or not isinstance(entries, list)
    ):
        raise _IncompletePage(
            f"Invalid WordPress page {page}/{pages} with {total} entries"
        )
    expected = min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE)
    if endpoint == POSTS and len(entries) > expected:
        # Only surplus copies can be removed without hiding a missing ID.
        unique = []
        seen = {}
        for entry in entries:
            if isinstance(entry, dict) and type(entry.get("id")) is int:
                native = entry["id"]
                if seen.get(native) == entry:
                    continue
                seen[native] = entry
            unique.append(entry)
        entries = unique
    if endpoint == CATEGORIES and len(entries) != expected:
        raise _IncompletePage("Incomplete WordPress category page")
    print(
        f"{endpoint.rsplit('/', 1)[-1]} page {page}/{pages}: "
        f"{len(entries)} of {total} entries",
        flush=True,
    )
    return entries, total, pages


def _taxonomy(client):
    taxonomy = {}
    gaps = []
    page = 1
    total = 0
    pages = 1
    while page <= pages:
        try:
            entries, total, pages = _page(client, CATEGORIES, page, total)
        except Blocked:
            raise
        except RuntimeError as error:
            if not total or not _recoverable(error):
                raise
            print(f"Categories page {page} unresolved: {error}", flush=True)
            gaps.append(page)
            page += 1
            continue
        for entry in entries:
            native = entry["id"]
            name = html.unescape(entry["name"])
            if type(native) is not int or native <= 0 or native in taxonomy:
                raise ValueError("Invalid or duplicate WordPress category")
            if not name.strip():
                raise ValueError("Missing WordPress category name")
            taxonomy[native] = name
        page += 1
    if gaps:
        raise RuntimeError(f"Unresolved WordPress category pages: {gaps}")
    return taxonomy


def _article(client, entry):
    url = entry.get("link")
    if (
        not isinstance(url, str)
        or re.search(r"[\s\x00-\x1f\x7f\\]|%(?![\da-fA-F]{2})", url)
    ):
        raise _IncompletePage("Invalid publisher article URL")
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError as error:
        raise _IncompletePage("Invalid publisher article URL") from error
    if parts.scheme != "https" or parts.netloc != "opportunitiesforyouth.org":
        raise _IncompletePage("Unexpected publisher article URL")
    rendered = entry["content"].get("rendered")
    if not isinstance(rendered, str):
        raise _IncompletePage("Unreadable WordPress post body")
    content = Content(rendered)
    if content.text:
        return content
    try:
        document, _ = client.get(url)
        content = CanonicalContent(document, entry["id"])
    except ValueError as error:
        raise _IncompletePage("Invalid canonical article or redirect") from error
    if not content.complete:
        raise _IncompletePage("Incomplete canonical WordPress article body")
    return content


def _categories(tags, text):
    categories = list(
        dict.fromkeys(_TAXONOMY[tag] for tag in tags if tag in _TAXONOMY)
    )
    if (
        any(tag in ("Bachelor", "Master", "PhD") for tag in tags)
        and re.search(
            r"\b(?:scholarship|studentship|fully funded|tuition waiver)\b",
            text,
            re.I,
        )
        and "scholarships" not in categories
    ):
        categories.append("scholarships")
    return categories or ["other"]


def _recoverable(error):
    if isinstance(error, _IncompletePage):
        return True
    return bool(re.match(r"^HTTP (?:404|410|5[0-9]{2}) at ", str(error))) or (
        " failed with " in str(error)
    )


def _post_facts(client, entries, taxonomy):
    """Keep the current page private until every article is resolved."""
    from publish import application_facts

    rows = []
    exclusions = {}
    pending = None
    last_id = 0
    for entry in entries:
        if not isinstance(entry, dict) or type(entry.get("id")) is not int:
            pending = _IncompletePage("Invalid WordPress post ID")
            continue
        if entry["id"] <= last_id:
            pending = _IncompletePage("WordPress posts are out of order")
            continue
        last_id = entry["id"]
        if not isinstance(entry.get("content"), dict):
            pending = _IncompletePage("Unreadable WordPress post body")
            continue
        if entry["content"].get("protected"):
            exclusions[last_id] = "protected-post"
            continue
        title = entry.get("title")
        rendered = title.get("rendered") if isinstance(title, dict) else None
        if not isinstance(rendered, str):
            pending = _IncompletePage("Missing WordPress post title")
            continue
        title = html.unescape(re.sub(r"<[^>]*>", " ", rendered))
        title = " ".join(title.split())
        if not title:
            pending = _IncompletePage("Missing WordPress post title")
            continue
        ids = entry.get("categories")
        if not isinstance(ids, list) or any(
            type(value) is not int or value not in taxonomy for value in ids
        ):
            pending = _IncompletePage("Invalid WordPress category references")
            continue
        tags = [taxonomy[value] for value in ids]
        try:
            content = _article(client, entry)
        except Blocked:
            raise
        except RuntimeError as error:
            if not _recoverable(error):
                raise
            if str(error).startswith("HTTP 410 at "):
                path = urllib.parse.urlsplit(entry["link"]).path
                if str(error) == f"HTTP 410 at {path}":
                    exclusions[last_id] = "gone-article"
                    continue
            print(f"Post {last_id} pending recovery: {error}", flush=True)
            pending = error
            continue
        facts = application_facts(title + " " + content.text)
        reason = exclusion_reason(title, content, facts)
        if reason and reason != "explicitly-closed":
            exclusions[last_id] = reason
            continue
        if not isinstance(entry.get("date_gmt"), str):
            pending = _IncompletePage("Missing WordPress post date")
            continue
        rows.append(
            {
                "native": last_id,
                "title": title,
                "url": entry["link"],
                "date_gmt": entry["date_gmt"],
                "tags": tags,
                "categories": _categories(tags, content.text),
                "explicitly_closed": reason == "explicitly-closed",
                **facts,
            }
        )
    if pending:
        raise pending
    return rows, exclusions


def _reconcile(scan, page, total):
    """Keep the incoming page and revisit only potentially shifted boundaries."""
    previous = scan["total"]
    if total < previous:
        # A removal can shift every offset. Recheck the old prefix after
        # reading the remaining pages, without replaying the incoming page.
        print(f"Posts decreased from {previous} to {total}; rechecking offsets.")
        scan.update(
            ids=[None] * ((page - 1) * PAGE_SIZE),
            rows=[], excluded={}, gaps=list(range(1, page)),
            failed_gaps=0, last_id=0, next_page=page,
        )
    elif total > previous and len(scan["ids"]) == previous and previous % PAGE_SIZE:
        # A recovery response can extend an already visited partial last page.
        last = scan["next_page"] - 1
        offset = (last - 1) * PAGE_SIZE
        removed = set(scan["ids"][offset:])
        scan["rows"] = [
            row for row in scan["rows"] if row["native"] not in removed
        ]
        for native in removed:
            scan["excluded"].pop(native, None)
            scan["excluded"].pop(str(native), None)
        if last not in scan["gaps"]:
            scan["gaps"].append(last)
        scan["ids"][offset:] = [None] * min(PAGE_SIZE, total - offset)
        scan["last_id"] = max(
            (i for i in scan["ids"] if i is not None), default=0
        )
    scan["total"] = total


def get_data(client, scan):
    """Read contiguous pages, then retry gaps once before accepting coverage."""
    if scan["taxonomy"] is None:
        scan["taxonomy"] = _taxonomy(client)
    taxonomy = {int(key): name for key, name in scan["taxonomy"].items()}
    pages = (scan["total"] + PAGE_SIZE - 1) // PAGE_SIZE
    while scan["next_page"] <= max(pages, 1) or scan["gaps"]:
        recovering = scan["next_page"] > max(pages, 1)
        if recovering:
            # Keep exhausted gaps visible across handoffs while trying later ones.
            index = scan["failed_gaps"]
            if index == len(scan["gaps"]):
                raise RuntimeError(f"Unresolved WordPress pages: {scan['gaps']}")
            page = scan["gaps"][index]
        else:
            page = scan["next_page"]
        total = scan["total"]
        try:
            entries, total, pages = _page(
                client, POSTS, page, scan["total"],
                orderby="id", order="asc",
                _fields="id,date_gmt,link,title,content,categories",
            )
            rows, excluded = _post_facts(client, entries, taxonomy)
            if len(entries) != min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE):
                raise _IncompletePage("Incomplete WordPress posts page")
            _reconcile(scan, page, total)
            recovering = page < scan["next_page"]
            ids = [entry["id"] for entry in entries]
            offset = (page - 1) * PAGE_SIZE
            before = scan["ids"][:offset]
            after = scan["ids"][offset + PAGE_SIZE:]
            if ids and (
                ids[0] <= max((i for i in before if i is not None), default=0)
                or ids[-1] >= min(
                    (i for i in after if i is not None), default=ids[-1] + 1
                )
            ):
                raise _IncompletePage("Overlapping WordPress post IDs")
        except Blocked:
            raise
        except RuntimeError as error:
            if not total or not _recoverable(error):
                raise
            total = max(total, scan["total"])
            if total > scan["total"]:
                _reconcile(scan, page, total)
            pages = (total + PAGE_SIZE - 1) // PAGE_SIZE
            if recovering:
                print(f"Page {page} unresolved: {error}", flush=True)
                scan["failed_gaps"] += 1
                continue
            print(f"Page {page} pending recovery: {error}", flush=True)
            scan["gaps"].append(page)
            scan["ids"].extend(
                [None] * min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE)
            )
            scan["next_page"] += 1
            continue

        if recovering:
            scan["gaps"].pop(index)
            scan["ids"][offset : offset + len(ids)] = ids
        else:
            scan["ids"].extend(ids)
            scan["next_page"] += 1
        scan["rows"].extend(rows)
        scan["excluded"].update(excluded)
        scan["last_id"] = max(scan["last_id"], ids[-1] if ids else 0)
    print(
        f"Read {len(scan['ids'])} posts. "
        f"Exclusions: {dict(Counter(scan['excluded'].values()))}",
        flush=True,
    )
