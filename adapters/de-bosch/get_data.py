"""Read Bosch student and graduate programme pages on the six official sites."""

from collections import Counter, deque
from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from common.robots import Blocked

SOURCE = "de-bosch"
ENTRY = "https://www.bosch.com/careers/"
HUBS = {
    "global": [ENTRY, ENTRY + "career-opportunities/"],
    "in": ["https://www.bosch.in/careers/students-and-graduates/"],
    "sg": ["https://www.bosch.com.sg/careers/students-and-graduates/"],
    "us": ["https://www.bosch.us/careers/start-your-career/graduates/",
           "https://www.bosch.us/careers/start-your-career/students/"],
    "ca": ["https://www.bosch.ca/careers/students-and-graduates/"],
    "africa": ["https://www.bosch.africa/careers/students-and-graduates/"],
}

# Key names retain the original catalogue identities. Paths are public starting
# points for detail pages. The US, Canada and Africa also publish inline sections.
# Aliases are whole programme names, not keywords in a longer name.
JMP = r"junior managers?['’s]* (?:program(?:me)?|track)(?: \(jmp\))?|jmp"
INTERNSHIPS = r"(?:(?:student|university) )?internships?(?: program(?:me)?)?"
PROGRAMMES = {
    "global": {"global-jmp": ("junior-managers-program", JMP)},
    "in": {
        "in-jmp": ("junior-managers-program", JMP),
        "in-tmt": ("technical-management-trainee-program",
                   r"technical management trainee(?: program(?:me)?)?(?: \(tmt\))?|tmt"),
        "in-cmt": ("commercial-management-trainee-program",
                   r"commercial management trainee(?: program(?:me)?)?(?: \(cmt\))?|cmt"),
        "in-ga": ("graduate-apprentice", r"graduate apprentice(?:ship)?(?: program(?:me)?)?"),
        "in-iit": ("indian-institute-of-technology-recruitment",
                   r"indian institutes? of technology(?: recruitment)?|iits?(?: graduate)? recruitment|iits?"),
        "in-internship": ("internships", INTERNSHIPS),
    },
    "sg": {
        "sg-jmp": ("junior-managers-program", JMP),
        "sg-phd": ("phd", r"ph\.?\s?d\.?(?: research)?(?: program(?:me)?)?|"
                   r"doctoral research(?: program(?:me)?)?"),
        "sg-internship": ("internships", INTERNSHIPS),
        "sg-thesis": ("final-thesis", r"(?:final |bachelor(?:['’]s)? and master(?:['’]s)? )?thes[ie]s"
                     r"(?: program(?:me)?)?"),
        "students-bosch": ("students-bosch",
                           r"students?\s*(?:@|at|-)\s*bosch(?: program(?:me)?)?"),
    },
    "us": {
        "us-rdp": (None, r"rotational development(?: program(?:me)?)?(?: \(rdp\))?|rdp"),
        "us-internship": (None, INTERNSHIPS),
        "us-coop": (None, r"co[-\s]?op(?:erative education)?s?(?: program(?:me)?)?"),
    },
    "ca": {"ca-gsp": (None, r"graduate specialist(?: program(?:me)?)?(?: \(gsp\))?|gsp")},
    "africa": {
        "africa-gep": (None, r"graduate experience(?: program(?:me)?)?(?: \(gep\))?|gep"),
        "za-learnership": (None, r"(?:south african? )?learnerships?(?: program(?:me)?)?"
                          r"|learnerships in south africa"),
    },
}
YOUTH = re.compile(
    r"\b(?:graduates?|students?|internships?|apprentice(?:ships?)?|trainees?|learnerships?|"
    r"phd|doctoral|thes[ie]s|co[- ]?ops?|scholarships?|fellowships?|junior managers?|early careers?)\b",
    re.I)
PROGRAMME = re.compile(
    r"\b(?:programmes?|programs?|internships?|apprenticeships?|learnerships?|"
    r"training|scholarships?|fellowships?|traineeships?|thes[ie]s|co[- ]?ops?)\b", re.I)
EVIDENCE = re.compile(
    r"\b(?:train(?:ing)?|mentor\w*|assignments?|rotations?|projects?|practical|"
    r"universit\w+|workplace|degree|study|studies|research|applicants?|enrol\w*|"
    r"experience|learning|qualification\w*|months?|years?|eligible|GPA)\b", re.I)
EMPTY = re.compile(r"\bno (?:current |available )?(?:student |graduate )?program(?:me)?s? available\b", re.I)


def _clean(value):
    return " ".join(re.sub("[\u2010-\u2013]", "-", value.replace("\u00ad", "")).split())


class _Page(HTMLParser):
    """Keep ordered headings, non-navigation prose and public links."""

    def __init__(self, body, url):
        super().__init__()
        self.url = url
        self.blocks = []
        self.links = []
        self.navigation_hrefs = []
        self.parts = []
        self.heading = 0
        self.anchor_ids = {}
        self.section_ids = []
        self.ignore = 0
        self.main = False
        self.finished = False
        self.body_closed = False
        self.anchor = None
        self.feed(body)
        self.close()
        self._flush()
        if not (self.finished if self.main else self.body_closed):
            raise ValueError(f"Incomplete programme document at {urlsplit(url).path}")
        if self.anchor or self.heading:
            raise ValueError(f"Unfinished programme section at {urlsplit(url).path}")

    def _flush(self):
        value = _clean("".join(self.parts))
        if value:
            self.blocks.append((self.heading, value))
        self.parts.clear()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag in ("script", "style", "nav", "footer", "noscript", "svg"):
            self.ignore += 1
        if (tag == "a" and values.get("href")
                and (self.ignore or self.finished or not self.main)):
            self.navigation_hrefs.append(values["href"])
        if tag in ("a", "link") and "next" in (values.get("rel") or "").lower().split():
            self.links.append((values.get("href"), "", True))
        if self.ignore or self.finished:
            return
        if tag == "main":
            self.main = True
            self.parts.clear()
            self.blocks.clear()
            # Preserve only head pagination, not header navigation.
            self.links = [link for link in self.links if link[2]]
            self.anchor_ids.clear()
            self.section_ids.clear()
        if tag in ("article", "section"):
            self.section_ids.append(values.get("id"))
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush()
            self.heading = int(tag[1])
            self.anchor_ids[len(self.blocks)] = values.get("id") or (
                self.section_ids[-1] if self.section_ids else None)
        if tag in ("p", "li", "td", "br", "section", "div", "dt", "dd"):
            self._flush()
        if tag == "a" and values.get("href"):
            self.anchor = (values["href"], [], "next" in (values.get("rel") or "").lower().split())

    def handle_data(self, data):
        if not self.ignore and not self.finished:
            self.parts.append(data)
            if self.anchor:
                self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if tag == "body":
            self.body_closed = True
        if tag in ("script", "style", "nav", "footer", "noscript", "svg"):
            self.ignore = max(0, self.ignore - 1)
            return
        if self.ignore or self.finished:
            return
        if tag == "a" and self.anchor:
            href, label, following = self.anchor
            self.links.append((href, _clean("".join(label)), following))
            self.anchor = None
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._flush()
            self.heading = 0
        if tag in ("p", "li", "td", "section", "article", "div", "dt", "dd", "main"):
            self._flush()
        if tag in ("article", "section"):
            self.blocks.append((None, ""))
            if self.section_ids:
                self.section_ids.pop()
        if tag == "main":
            self.finished = True


def _title(value):
    """Normalize presentation boilerplate, without removing track-specific names."""
    value = _clean(value).casefold().strip(" :.!-")
    value = re.sub(r"^(?:our |the )", "", value)
    value = re.sub(r"^bosch(?: (?:india|singapore|usa|canada|africa))? ", "", value)
    return re.sub(r" (?:at|with) bosch$", "", value)


def _legacy_keys(title, market):
    name = _title(title)
    if market == "us" and re.fullmatch(
            INTERNSHIPS + r" (?:and|&) co[- ]?ops?(?: program(?:me)?s?)?", name):
        return {"us-internship", "us-coop"}
    return {key for key, (_, alias) in PROGRAMMES[market].items()
            if re.fullmatch(alias, name)}


def _support_heading(title):
    return bool(re.search(
        r"\b(?:benefits|advantages|duration|overview|requirements|qualifications|profile|"
        r"eligibility|application(?:s| process)?|apply|expect|offer|selection|mentoring|"
        r"prerequisites|recruitment process|what you bring|what awaits you|"
        r"what distinguishes you|who can apply|your tasks)\b", title, re.I))


def _related_heading(title):
    """A heading for related programme cards is not itself a programme."""
    return bool(re.fullmatch(
        r"(?:more|other|related) program(?:me)?s?"
        r"(?: for (?:students|graduates|students and graduates))?", _title(title)))


def _narrative_heading(title):
    """Distinguish the observed career story and student invitation prose."""
    name = _title(title).replace("’", "'")
    return bool(re.fullmatch(
        r"international career(?:\s*:\s*|\s+)from (?:an? )?internship"
        r"(?: in .+)? to head of (?:a )?department(?: in .+)?", name)
        or re.fullmatch(
            r"show us what (?:you're|you are) made of during your internship[.!]\s+"
            r".+\b(?:we'll|we will) invite you to join our student program(?:me)?", name))


def _named(title, market):
    """Recognize programme names, never a generic navigation or requirement heading."""
    name = _title(title)
    if _legacy_keys(name, market):
        return True
    if market != "sg" and re.fullmatch(PROGRAMMES["sg"]["students-bosch"][1], name):
        # The shared invitation programme has its canonical record in Singapore.
        return False
    return bool(YOUTH.search(name) and PROGRAMME.search(name)
                and not _support_heading(name)
                and not _related_heading(name)
                and not _narrative_heading(name)
                and not re.fullmatch(
                    r"(?:student|graduate|student and graduate|early career) program(?:me)?s?"
                    r"|program(?:me)?s? for (?:students|graduates|students and graduates)",
                    name)
                and not re.search(
                    r"[?]|\b(?:find|search|explore|all programmes|opportunities|"
                    r"career options|learn more|read more)\b", name, re.I))


def _reviewed_navigation(page, reviewed):
    """Retain actual anchors to reviewed routes even in page navigation."""
    links = set()
    for href in page.navigation_hrefs:
        if href.startswith("#"):
            continue
        try:
            target = urlsplit(urljoin(page.url, href))._replace(fragment="").geturl()
        except ValueError:
            continue
        if target in reviewed:
            links.add(target)
    return links


def _links(page, market, reviewed_navigation, seen, gaps):
    hubs = HUBS[market]
    origin = urlsplit(hubs[0]).netloc
    prefix = "/careers/start-your-career/" if market == "us" else urlsplit(hubs[0]).path
    links = page.links + [(target, "", False) for target in sorted(reviewed_navigation)]
    for href, label, following in links:
        if not href or href.startswith("#"):
            if following:
                gaps.append("Missing linked Bosch page")
            continue
        try:
            target = urlsplit(urljoin(page.url, href))._replace(fragment="")
        except ValueError:
            if following or _named(label, market):
                gaps.append(f"Malformed Bosch link at {urlsplit(page.url).path}")
            continue
        if target.scheme != "https" or target.netloc != origin:
            if following:
                gaps.append(f"Unexpected programme pagination origin at {origin}")
            continue
        name = target.path.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
        page_query = {"page", "p", "paged"}.intersection(parse_qs(target.query))
        if following or page_query or re.search(r"/page/\d+/?$", target.path):
            if following and not target.path.startswith(prefix):
                gaps.append(f"Invalid Bosch next page at {origin}")
                continue
            if following and target.geturl() in seen:
                gaps.append(f"Repeated Bosch next page at {urlsplit(page.url).path}")
                continue
            if target.path.startswith(prefix) or target.path == urlsplit(page.url).path:
                yield target.geturl(), True, True, None
            continue
        if not target.path.startswith(prefix) or re.search(
                r"/(?:jobs?|vacancies|job-search|professionals|job-offers)(?:/|$)", target.path):
            continue
        if _narrative_heading(name) and not _named(label, market):
            # A story destination is not an inventory page. A genuinely named
            # link still wins over a narrative-looking destination slug.
            continue
        if (target.geturl() in hubs or YOUTH.search(name + " " + label)) and not re.search(
                r"\.(?:pdf|zip|jpg|png)$", target.path, re.I):
            expected = name if _legacy_keys(name, market) else (
                label if _named(label, market) else name if _named(name, market) else None)
            yield target.geturl(), not expected, bool(expected), expected


def _canonical_detail(page, market, title):
    aliases = _legacy_keys(title, market)
    return any(slug and page.url == HUBS[market][-1] + slug + "/"
               for key, (slug, _) in PROGRAMMES[market].items() if key in aliases)


def _detail_intro(title):
    return bool(re.fullmatch(r"about (?:the |this |our )?program(?:me)?", _title(title)))


def _detail_boundary(title):
    """Exclude narrative and navigation sections from a dedicated H1's facts."""
    name = _title(title)
    return (_related_heading(title) or bool(re.search(
        r"\b(?:videos?|testimonials?|alumni|perspectives|faqs?)\b"
        r"|frequently asked questions", name)) or bool(re.fullmatch(
        r"(?:work #likeabosch\s*[-—]\s*)?apply now", name)))


def _context(page, index, market, dedicated=False):
    """Keep supporting headings within the named section, stop at another programme."""
    level, title = page.blocks[index]
    canonical_h1 = level == 1 and dedicated and _canonical_detail(page, market, title)
    lines = []
    boundary = False
    for rank, line in page.blocks[index + 1:]:
        if rank is None:
            boundary = True
            continue
        if rank and (rank <= level or _narrative_heading(line) or _named(line, market)):
            break
        if rank:
            if canonical_h1 and _detail_boundary(line):
                break
            if not _support_heading(line) and not (
                    canonical_h1 and rank == 2 and _detail_intro(line)):
                break
        if boundary and not rank and not dedicated:
            break
        boundary = False
        lines.append(line)
    return " ".join(lines)


def _has_evidence(facts):
    return bool(EVIDENCE.search(facts) or re.search(
        r"discontinued|no longer offered|applications (?:are|have) (?:now )?closed",
        facts, re.I))


def _global_jmp_features(page, index):
    """Read the explicitly scoped feature group on the global JMP detail page."""
    features = {
        "international assignment", "cross-divisional rotation",
        "cross-functional rotation", "personal mentor",
    }
    group_index = None
    evidence = False
    lines = []
    for position in range(index + 1, len(page.blocks)):
        rank, line = page.blocks[position]
        if rank == 1:
            break
        if rank == 2:
            if group_index is not None or _title(line) != "trainee program":
                # Only the observed first feature group is in scope. Trainee
                # perspectives, alumni stories and FAQs do not establish facts
                # about the general programme or its entry requirements.
                break
            group_index = position
            continue
        if group_index is None or rank != 3 or _title(line) not in features:
            continue
        facts = _context(page, position, "global", dedicated=True)
        if not facts:
            raise ValueError(f"Unreadable global JMP feature: {_title(line)}")
        evidence |= _has_evidence(facts)
        lines.extend((line, facts))
    # A feature label alone cannot establish substantive programme evidence.
    return (" ".join(lines) if evidence else ""), group_index


def _sections(page, market):
    """Collect exact legacy aliases and distinct named tracks with their own evidence."""
    sections = {}
    advertised = {}
    shared_requirements = []
    structural_headings = set()
    narrative_count = 0
    global_jmp_path = urlsplit(
        HUBS["global"][-1] + PROGRAMMES["global"]["global-jmp"][0]).path
    anchors = Counter(anchor for anchor in page.anchor_ids.values() if anchor)
    for index, (level, line) in enumerate(page.blocks):
        if index in structural_headings:
            continue
        if level and _narrative_heading(line):
            if narrative_count < 4:
                print(f"Skipping Bosch narrative heading: {_safe_heading(line)!r}", flush=True)
            narrative_count += 1
            continue
        title = line
        if (level and market == "us" and "/students/" in page.url
                and _support_heading(title)
                and re.search(r"\bintern(?:s|ships?)?\b", title, re.I)
                and re.search(r"\bco[- ]?ops?\b", title, re.I)):
            shared_requirements.append(_context(page, index, market))
        if not level:
            # Inline labels must name the programme explicitly; a casual mention
            # in another track's eligibility requirements is not a programme.
            parts = re.split(r"\s*:\s+|\s+-\s+", line, maxsplit=1)
            if len(parts) != 2 or not _named(parts[0], market):
                continue
            title, facts = parts
        else:
            if not _named(title, market):
                continue
            aliases = _legacy_keys(title, market)
            path = urlsplit(page.url).path.rstrip("/")
            detail = any(slug and path.endswith("/" + slug)
                         for key, (slug, _) in PROGRAMMES[market].items() if key in aliases)
            facts = _context(page, index, market, dedicated=detail)
            if (market == "global" and path == global_jmp_path and level == 1
                    and "global-jmp" in aliases):
                feature_facts, group_index = _global_jmp_features(page, index)
                facts = " ".join((facts, feature_facts))
                if group_index is not None:
                    # This exact H2 belongs to the verified H1; it is not
                    # another programme. Leave every other heading eligible
                    # for normal programme-name and evidence handling.
                    structural_headings.add(group_index)
        aliases = _legacy_keys(title, market)
        if aliases:
            identities = [(key, None) for key in aliases]
        else:
            name = re.sub(r"^bosch\s+", "", title, flags=re.I)
            anchor = page.anchor_ids.get(index) if level else None
            path = urlsplit(page.url).path.rstrip("/")
            identity = path + "#" + (
                anchor if anchor and anchors[anchor] == 1 else _title(name))
            identities = [(market + "|" + identity, name)]
        for key, name in identities:
            advertised[key] = name
            if not _has_evidence(facts):
                continue
            rank = (bool(level), len(identities) == 1, len(facts))
            if key not in sections or rank > sections[key][0]:
                sections[key] = rank, name, facts
    for key in ("us-internship", "us-coop"):
        if key in sections and shared_requirements:
            rank, name, facts = sections[key]
            sections[key] = rank, name, " ".join([facts] + shared_requirements)
    return {key: (name, facts) for key, (_, name, facts) in sections.items()}, advertised


def _safe_heading(line):
    # This is public heading text, not the response body. Never log
    # email addresses, URLs, credential assignments or opaque identifiers.
    if re.search(r"\b(?:password|secret|token|credential|authorization)\s*[:=]",
                 line, re.I):
        return "[redacted heading]"
    line = re.sub(r"https?://\S+|\S+@\S+|[A-Za-z0-9_=-]{24,}", "[redacted]", line)
    return line[:120]


def _log_missing_programme(page, market, key):
    """Distinguish a missing name from an unreadable named section in Actions."""
    alias = PROGRAMMES[market][key][1]
    headings = [(index, rank, line) for index, (rank, line) in enumerate(page.blocks)
                if rank]
    inline_mentions = sum(rank == 0 and bool(re.search(alias, line, re.I))
                          for rank, line in page.blocks)
    print(f"Required programme evidence missing: {key} at {urlsplit(page.url).path}; "
          f"{len(headings)} headings, {inline_mentions} inline name mentions", flush=True)

    # Include any likely programme-label variants and the leading hierarchy;
    # rank, exact alias and scoped evidence distinguish the parser's gates.
    selected = headings[:12]
    for item in headings[12:]:
        if re.search(alias, item[2], re.I):
            selected.append(item)
        if len(selected) == 20:
            break
    for index, rank, title in selected:
        exact = key in _legacy_keys(title, market)
        facts = _context(page, index, market,
                         dedicated=_canonical_detail(page, market, title))
        print(f"  h{rank} {_safe_heading(title)!r}; exact_alias={exact}, "
              f"support_heading={_support_heading(title)}, "
              f"context_chars={len(facts)}, scoped_evidence={_has_evidence(facts)}",
              flush=True)


def _log_learnership_scope(page):
    """Diagnose the missing inline learnership without logging its prose."""
    market, key = "africa", "za-learnership"
    _log_missing_programme(page, market, key)

    def indicators(facts):
        terms = {
            "study": r"\bstud(?:y|ies)\b",
            "college": r"\bcollege\b",
            "training": r"\btrain(?:ing)?\b",
            "workplace": r"\bworkplace\b",
            "learning": r"\blearning\b",
            "employment": r"\bemployment\b",
            "qualification": r"\bqualifications?\b",
        }
        return (f"chars={len(facts)}, evidence={_has_evidence(facts)}, "
                f"indicators={[name for name, pattern in terms.items() if re.search(pattern, facts, re.I)]}")

    candidates = 0
    for index, (rank, line) in enumerate(page.blocks):
        if rank is None:
            continue
        parts = re.split(r"\s*:\s+|\s+-\s+", line, maxsplit=1) if not rank else [line]
        title = parts[0]
        if key not in _legacy_keys(title, market):
            continue
        facts = (_context(page, index, market) if rank else
                 parts[1] if len(parts) == 2 else "")
        print(f"  Learnership {'h' + str(rank) if rank else 'inline'} label "
              f"{_safe_heading(title)!r}; exact_alias=True; {indicators(facts)}", flush=True)
        for following_rank, following_line in page.blocks[index + 1:index + 9]:
            if following_rank is None:
                print("    section boundary", flush=True)
            elif following_rank:
                print(f"    h{following_rank} {_safe_heading(following_line)!r}; "
                      f"same_or_higher_rank={bool(rank and following_rank <= rank)}, "
                      f"named={_named(following_line, market)}, "
                      f"support={_support_heading(following_line)}, "
                      f"narrative={_narrative_heading(following_line)}", flush=True)
            else:
                print(f"    prose {indicators(following_line)}", flush=True)
        candidates += 1
        if candidates == 4:
            break


def _window(text):
    """Only a closing statement scoped to the programme can date an overview."""
    closed = bool(re.search(
        r"\b(?:this (?:program(?:me)?|scheme)|the program(?:me)?) (?:is no longer offered|"
        r"has been discontinued|is discontinued)|\bapplications (?:are|have) (?:now )?closed\b"
        r"|\bno longer accepting applications\b",
        text, re.I))
    match = re.search(
        r"\b(?:application deadline|applications (?:will )?close|apply by)"
        r"\s*(?:is|on|:)?\s*(\d{4}-\d\d-\d\d(?:T\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d))?"
        r"|[A-Za-z]+ \d{1,2},? \d{4}|\d{1,2} [A-Za-z]+ \d{4})\b", text, re.I)
    if not match:
        return None, closed
    value = match[1].replace(",", "")
    if "T" in value and " " not in value:
        return datetime.fromisoformat(value).isoformat(), closed
    for fmt in ("%B %d %Y", "%d %B %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat(), closed
        except ValueError:
            continue
    return None, closed


def _row(key, market, page, context, name=None):
    deadline, closed = _window(context)
    accepting = bool(re.search(
        r"\b(?:applications are (?:currently |now )?open|(?:we are|bosch is) "
        r"(?:currently |now )?accepting applications|"
        r"applications are (?:currently |now )?being accepted)\b", context, re.I))
    return {"key": key, "market": market, "url": page.url, "context": context,
            "name": name, "deadline": deadline, "closed": closed, "open": accepting}


class IncompleteMarket(ValueError):
    """A coverage gap prevents publication but permits other markets to run."""


def read_response(client, url=None, inventory=False):
    """Classify local HTTP failures for robots and programme requests alike."""
    for attempt in range(2):
        try:
            if url is None:
                return client.check_access()
            return client.get(url, inventory=inventory)
        except Blocked:
            raise
        except RuntimeError as error:
            message = str(error)
            if (url is not None and not attempt
                    and re.match(r"HTTP (?:408|5\d\d) at ", message)):
                print(f"Retrying {message}", flush=True)
                continue
            # The client already retries transport errors. Leave cooldowns,
            # exhausted budgets and other publisher-wide failures untouched.
            if (re.match(r"HTTP (?!429)\d{3} at ", message)
                    or (error.__cause__ is not None
                        and " failed with " in message)
                    or message == "Publisher redirect limit exceeded"):
                raise IncompleteMarket(message) from error
            raise


def get_data(client, market):
    """Read one origin completely before the publisher budget moves to another."""
    hubs = HUBS[market]
    paths = {hubs[-1] + slug + "/": key
             for key, (slug, _) in PROGRAMMES[market].items() if slug}
    pending = deque((hub, True) for hub in hubs)
    pending.extend((url, False) for url in paths)
    records, page_records, named_records = {}, {}, {}
    seen, advertised, resolved, empty = set(), {}, set(), set()
    directories, expected_titles, navigation = {}, {}, {}
    reviewed = set(hubs) | set(paths)
    required = reviewed.copy()
    gaps, gone = [], {}
    while pending:
        url, inventory = pending.popleft()
        if url in seen:
            continue
        try:
            client.rules.check(url)
        except Blocked:
            if url in required:
                raise
            print(f"Skipping optional disallowed path {urlsplit(url).path}", flush=True)
            continue
        print(f"Reading {market} {urlsplit(url).path}", flush=True)
        try:
            body, _ = read_response(client, url, inventory)
            page = _Page(body, url)
        except Blocked as error:
            # Only a robots refusal on an optional linked redirect can be
            # skipped. An HTTP refusal or challenge must remain blocked.
            if url in required or not str(error).startswith("robots.txt disallows "):
                raise
            print(f"Skipping optional redirect: {error}", flush=True)
            continue
        except (ValueError, LookupError) as error:
            seen.add(url)
            path = urlsplit(url).path
            print(f"Could not read {path}: {error}", flush=True)
            if str(error) in (f"HTTP 404 at {path}", f"HTTP 410 at {path}"):
                gone[url] = str(error)
            else:
                gaps.append(f"{path}: {error}")
            continue
        seen.add(url)
        text = " ".join(line for _, line in page.blocks)
        if not text:
            gaps.append(f"No readable programme data at {urlsplit(url).path}")
            continue
        reviewed_navigation = _reviewed_navigation(page, reviewed)
        accessible = []
        for target, listing, mandatory, title in _links(
                page, market, reviewed_navigation, seen, gaps):
            if target == url:
                continue
            if mandatory:
                required.add(target)
            try:
                client.rules.check(target)
            except Blocked:
                if target in required:
                    raise
                print(f"Skipping optional disallowed path {urlsplit(target).path}", flush=True)
                continue
            if title:
                expected_titles.setdefault(target, set()).add(title)
            accessible.append(target)
            pending.append((target, listing))
        try:
            found, headings = _sections(page, market)
        except ValueError as error:
            gaps.append(f"{urlsplit(url).path}: {error}")
            continue
        advertised.update(headings)
        if (market == "africa" and url in hubs and "za-learnership" in headings
                and "za-learnership" not in found):
            _log_learnership_scope(page)
        if url in paths and paths[url] not in found and not EMPTY.search(text):
            _log_missing_programme(page, market, paths[url])
            gaps.append(f"No programme-specific evidence for {paths[url]}")
            continue
        page_records[url] = found
        for key, (name, context) in found.items():
            try:
                row = _row(key, market, page, context, name)
            except ValueError:
                gaps.append(f"Invalid programme deadline at {urlsplit(url).path}")
                continue
            if name:
                normalized = _title(name)
                old = named_records.get(normalized)
                if old is None or (url not in hubs, len(context)) > (
                        old["url"] not in hubs, len(old["context"])):
                    named_records[normalized] = row
            elif key not in records or paths.get(url) == key or (
                    records[key]["url"] not in paths
                    and len(context) > len(records[key]["context"])):
                records[key] = row
            resolved.add(url)
        if EMPTY.search(text):
            resolved.add(url)
            empty.add(url)
            if url in paths and paths[url] not in found:
                records.pop(paths[url], None)
        if inventory:
            directories[url] = {target for target in accessible
                                if urlsplit(target).path.startswith(urlsplit(url).path)}
            navigation[url] = reviewed_navigation

    # A later link can promote a previously optional URL to required.
    gaps.extend(reason for url, reason in gone.items() if url in required)
    if gaps:
        raise IncompleteMarket(
            f"{market}: {len(gaps)} unresolved pages, {gaps[0]}"
        )
    empty_keys = {paths[url] for url in empty if url in paths}
    missing = [key for key, name in advertised.items()
               if (name and _title(name) not in named_records)
               or (not name and key not in records and key not in empty_keys)]
    if missing:
        raise IncompleteMarket(
            "Unreadable Bosch programme sections: " + ", ".join(sorted(missing)))
    for url, titles in expected_titles.items():
        if url in empty:
            continue
        found = page_records.get(url, {})
        for title in titles:
            aliases = _legacy_keys(title, market)
            if aliases:
                verified = aliases.issubset(found)
            else:
                verified = any(name and _title(name) == _title(title)
                               for name, _ in found.values())
            if not verified:
                raise IncompleteMarket(
                    f"Unreadable linked Bosch programme at {urlsplit(url).path}: {title}")
    unresolved = directories.keys() - resolved
    while unresolved:
        verified = {url for url in unresolved if directories[url].intersection(resolved)}
        if not verified:
            for url in sorted(unresolved.intersection(reviewed))[:6]:
                # Only reviewed, fixed public paths appear in the diagnostic.
                targets = sorted(directories[url].intersection(reviewed))
                nav = sorted(navigation[url] - {url})
                print(f"Unresolved reviewed hub {urlsplit(url).path}; "
                      f"{len(directories[url])} descendant links, "
                      f"{len(directories[url].intersection(resolved))} verified; "
                      f"reviewed descendants: {[urlsplit(item).path for item in targets[:8]]}; "
                      f"reviewed navigation: {[urlsplit(item).path for item in nav[:8]]}",
                      flush=True)
            path = urlsplit(min(unresolved)).path
            raise IncompleteMarket(f"No verified programme inventory at {path}")
        resolved.update(verified)
        unresolved -= verified
    for row in named_records.values():
        records[row["key"]] = row
    print(f"Read {len(seen)} public pages at {client.host}, found {len(records)} programmes",
          flush=True)
    if market in ("global", "ca"):
        # Identify additional records without logging source prose or
        # unreviewed route components, even if a later market fails.
        for row in list(records.values())[:8]:
            name = _safe_heading(row["name"] or row["key"])
            route = (urlsplit(row["url"]).path if row["url"] in reviewed
                     else "discovered page")
            label = "Global" if market == "global" else "Canada"
            print(f"  {label} programme: {name!r} at {route}", flush=True)
    return list(records.values()), len(seen), list(gone)
