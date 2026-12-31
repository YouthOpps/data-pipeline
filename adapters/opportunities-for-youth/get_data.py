"""Read the full public WordPress archive and identify individual calls."""

import html
import html.parser
import json
import re
import urllib.parse
from collections import Counter
from datetime import datetime

from common.rate_limit import CollectionStopped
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


class IncompleteCoverage(RuntimeError):
    """A rolling pass or unresolved gap prevented full coverage."""


def _page(client, endpoint, page, **fields):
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
    print(
        f"{endpoint.rsplit('/', 1)[-1]} page {page}/{pages}: "
        f"{len(entries)} of {total} entries",
        flush=True,
    )
    return entries, total, pages


def _taxonomy(client):
    """Keep usable names even when a category page is incomplete."""
    taxonomy = {}
    missing = []
    page = pages = 1
    while page <= pages:
        try:
            entries, total, pages = _page(client, CATEGORIES, page)
            if len(entries) != min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE):
                missing.append(page)
            for entry in entries:
                if not isinstance(entry, dict):
                    missing.append(page)
                    continue
                native = entry.get("id")
                name = entry.get("name")
                if (
                    type(native) is not int or native <= 0 or native in taxonomy
                    or not isinstance(name, str) or not name.strip()
                ):
                    missing.append(page)
                    continue
                taxonomy[native] = html.unescape(name)
        except (Blocked, CollectionStopped):
            raise
        except (RuntimeError, ValueError) as error:
            print(f"Categories page {page} unresolved: {error}", flush=True)
            missing.append(page)
        page += 1
    return taxonomy, not missing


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


def _post(client, entry, taxonomy):
    """Resolve one post before exposing it to partial publication."""
    from publish import application_facts

    native = entry["id"]
    content = entry.get("content")
    if not isinstance(content, dict):
        raise _IncompletePage("Unreadable WordPress post body")
    if content.get("protected"):
        return "protected-post"
    title = entry.get("title")
    rendered = title.get("rendered") if isinstance(title, dict) else None
    if not isinstance(rendered, str):
        raise _IncompletePage("Missing WordPress post title")
    title = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", rendered)).split())
    if not title:
        raise _IncompletePage("Missing WordPress post title")
    ids = entry.get("categories")
    if not isinstance(ids, list) or any(
        type(value) is not int or value not in taxonomy for value in ids
    ):
        raise _IncompletePage("Invalid WordPress category references")
    tags = [taxonomy[value] for value in ids]
    try:
        content = _article(client, entry)
    except RuntimeError as error:
        if str(error).startswith("HTTP 410 at "):
            path = urllib.parse.urlsplit(entry["link"]).path
            if str(error) == f"HTTP 410 at {path}":
                return "gone-article"
        raise
    facts = application_facts(title + " " + content.text)
    reason = exclusion_reason(title, content, facts)
    if reason and reason != "explicitly-closed":
        return reason
    date_gmt = entry.get("date_gmt")
    if not isinstance(date_gmt, str) or datetime.fromisoformat(date_gmt).tzinfo:
        raise _IncompletePage("Invalid WordPress post date")
    return {
        "native": native, "title": title, "url": entry["link"],
        "date_gmt": date_gmt, "tags": tags,
        "categories": _categories(tags, content.text),
        "explicitly_closed": reason == "explicitly-closed", **facts,
    }


def _post_facts(client, entries, taxonomy, scan, completed, window):
    """Keep good siblings and resume expensive article reads after a stop."""
    ids = []
    complete = True
    for entry in entries:
        window.check()
        native = entry.get("id") if isinstance(entry, dict) else None
        if type(native) is not int or native <= 0:
            complete = False
            continue
        if ids and native >= ids[-1]:
            complete = False
        ids.append(native)
        key = str(native)
        modified = entry.get("modified_gmt")
        if modified and completed.get(key) == modified:
            # This article was verified before a previous interruption.
            continue
        if key in scan["rows"] or key in scan["excluded"]:
            continue
        try:
            fact = _post(client, entry, taxonomy)
        except (Blocked, CollectionStopped):
            raise
        except (RuntimeError, ValueError, KeyError, TypeError) as error:
            print(f"Post {native} unresolved: {error}", flush=True)
            complete = False
            continue
        if isinstance(fact, str):
            scan["excluded"][key] = fact
        else:
            scan["rows"][key] = fact
        if modified and not entry["content"].get("rendered"):
            completed[key] = modified
    return ids, complete


def _verify(checked, total, pages):
    """Only a complete, ordered inventory in this run can advance success."""
    ids = [native for number in sorted(checked) for native in checked[number]]
    if total == pages == 0:
        return checked == {1: []}
    return (
        len(checked) == pages and len(ids) == total
        and ids == sorted(set(ids), reverse=True)
    )


def get_data(client, scan, window):
    """Revisit the newest IDs, then advance one rolling archive pass."""
    taxonomy, complete = _taxonomy(client)
    cursor = scan["cursor"]
    start = cursor.get("page", 1)
    pending = cursor.get("pending", [])
    if (
        type(start) is not int or start < 1 or not isinstance(pending, list)
        or any(type(page) is not int or page < 1 for page in pending)
    ):
        cursor.clear()
        start, pending = 1, []
    cursor.update(page=start, pending=pending)
    total = None
    pages = start
    checked = {}
    page = 1
    retries = None
    while page <= pages or pending:
        recovering = page > pages
        if recovering:
            if retries is None:
                retries = len(pending)
            if not retries:
                break
            page = pending[0]
            retries -= 1
        first_inventory = total is None
        try:
            entries, count, pages = _page(
                client, POSTS, page, orderby="id", order="desc",
                _fields="id,date_gmt,modified_gmt,link,title,content,categories",
            )
            if total is None:
                total = count
                pending[:] = [number for number in pending if number <= pages]
            elif count != total:
                complete = False
            completed = cursor.setdefault("articles", {}).setdefault(str(page), {})
            if completed:
                complete = False
            ids, valid = _post_facts(
                client, entries, taxonomy, scan, completed, window
            )
            cursor["articles"].pop(str(page))
            expected = min(PAGE_SIZE, count - (page - 1) * PAGE_SIZE)
            if valid and len(ids) == expected:
                checked[page] = ids
                if page in pending:
                    pending.remove(page)
            elif page not in pending:
                pending.append(page)
        except (Blocked, CollectionStopped):
            raise
        except (RuntimeError, ValueError) as error:
            print(f"Page {page} unresolved: {error}", flush=True)
            if page not in pending:
                pending.append(page)
        if recovering:
            if page in pending:
                pending.remove(page)
                pending.append(page)
            if first_inventory and total is not None and page == 1:
                page = max(2, start)
                cursor["page"] = page
            else:
                page = pages + 1
        else:
            page = max(2, start) if page == 1 else page + 1
            cursor["page"] = page
    print(
        f"Verified {len(checked)} of {pages} pages. "
        f"Exclusions: {dict(Counter(scan['excluded'].values()))}",
        flush=True,
    )
    cursor["page"] = 1
    if not complete or pending or not _verify(checked, total, pages):
        raise IncompleteCoverage("Incomplete WordPress coverage")
    cursor.clear()
