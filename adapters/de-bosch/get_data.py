"""Read Bosch student and graduate programme pages on the six official sites."""

from collections import deque
from datetime import datetime
from html.parser import HTMLParser
import re
from urllib.parse import parse_qs, urljoin, urlsplit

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
JMP = r"\b(?:junior managers?['’s]* (?:program(?:me)?|track)|JMP)\b"
INTERNSHIPS = r"\bintern(?:s|ships?)?\b"
PROGRAMMES = {
    "global": {"global-jmp": ("junior-managers-program", JMP)},
    "in": {
        "in-jmp": ("junior-managers-program", JMP),
        "in-tmt": ("technical-management-trainee-program", r"technical management trainee|\bTMT\b"),
        "in-cmt": ("commercial-management-trainee-program", r"commercial management trainee|\bCMT\b"),
        "in-ga": ("graduate-apprentice", r"graduate apprentice"),
        "in-iit": ("indian-institute-of-technology-recruitment",
                   r"indian institutes? of technology|\bIITs?\b"),
        "in-internship": ("internships", INTERNSHIPS),
    },
    "sg": {
        "sg-jmp": ("junior-managers-program", JMP),
        "sg-phd": ("phd", r"\bPh\.?\s?D\b|doctor(?:al|ate)"),
        "sg-internship": ("internships", INTERNSHIPS),
        "sg-thesis": ("final-thesis", r"\bthes[ie]s\b"),
        "students-bosch": ("students-bosch", r"students?\s*(?:@|at)\s*bosch"),
    },
    "us": {
        "us-rdp": (None, r"rotational development|\bRDP\b"),
        "us-internship": (None, INTERNSHIPS),
        "us-coop": (None, r"\bco[-\s]?op(?:erative education)?s?\b"),
    },
    "ca": {"ca-gsp": (None, r"graduate specialist|\bGSP\b")},
    "africa": {
        "africa-gep": (None, r"graduate experience|\bGEP\b"),
        "za-learnership": (None, r"\blearnerships?\b"),
    },
}
YOUTH = re.compile(
    r"\b(?:graduates?|students?|internships?|apprentice(?:ships?)?|trainees?|learnerships?|"
    r"phd|doctoral|thes[ie]s|co[- ]?op|scholarships?|junior managers?|early careers?)\b", re.I)
PROGRAMME = re.compile(
    r"\b(?:programmes?|programs?|internships?|apprenticeships?|learnerships?|"
    r"training|scholarships?|traineeships?|thes[ie]s|co[- ]?op)\b", re.I)
EVIDENCE = re.compile(
    r"\b(?:train(?:ing)?|mentor\w*|assignments?|rotations?|projects?|practical|"
    r"universit\w+|workplace|degree|study|studies|research|applicants?|apply|"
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
        if tag in ("a", "link") and "next" in (values.get("rel") or "").lower().split():
            self.links.append((values.get("href"), "", True))
        if self.ignore or self.finished:
            return
        if tag == "main":
            self.main = True
            self.parts.clear()
            self.blocks.clear()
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


def _links(page, market):
    hubs = HUBS[market]
    origin = urlsplit(hubs[0]).netloc
    prefix = "/careers/start-your-career/" if market == "us" else urlsplit(hubs[0]).path
    for href, label, following in page.links:
        if not href or href.startswith("#"):
            if following:
                raise ValueError("Missing linked Bosch page")
            continue
        target = urlsplit(urljoin(page.url, href))
        if target.scheme != "https" or target.netloc != origin:
            if following:
                raise ValueError(f"Unexpected programme pagination origin at {origin}")
            continue
        name = target.path.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
        page_query = {"page", "p", "paged"}.intersection(parse_qs(target.query))
        if following or page_query or re.search(r"/page/\d+/?$", target.path):
            if following and (not target.path.startswith(prefix)
                              or target._replace(fragment="").geturl() == page.url):
                raise ValueError(f"Invalid Bosch next page at {origin}")
            if target.path.startswith(prefix) or target.path == urlsplit(page.url).path:
                yield target._replace(fragment="").geturl(), True
            continue
        if not target.path.startswith(prefix) or re.search(
                r"/(?:jobs?|vacancies|job-search|professionals|job-offers)(?:/|$)", target.path):
            continue
        if (target.geturl() in hubs or YOUTH.search(name + " " + label)) and not re.search(
                r"\.(?:pdf|zip|jpg|png)$", target.path, re.I):
            yield target._replace(query="", fragment="").geturl(), False


def _context(page, index):
    """Stop at a section boundary, a sibling or a different named programme."""
    level, _ = page.blocks[index]
    lines = []
    for rank, line in page.blocks[index + 1:]:
        if rank is None or (rank and rank <= level):
            break
        if rank and (YOUTH.search(line) or PROGRAMME.search(line)):
            break
        if rank and not re.search(
                r"\b(?:benefits|advantages|duration|overview|requirements|qualifications|"
                r"profile|eligibility|applications?|apply|expect|offer|selection|mentoring)\b",
                line, re.I):
            break
        lines.append(line)
    return " ".join(lines)


def _sections(page, market):
    """Prefer a dedicated section. Inline statements support only their own facts."""
    available = PROGRAMMES[market]
    if market == "us":
        graduate = "/graduates/" in page.url
        available = {key: rule for key, rule in available.items() if (key == "us-rdp") == graduate}
    sections = {}
    advertised = set()
    for index, (level, line) in enumerate(page.blocks):
        matches = [key for key, (_, pattern) in available.items() if re.search(pattern, line, re.I)]
        if not matches:
            continue
        if level:
            advertised.update(matches)
        facts = _context(page, index) if level else line
        if not level and len(matches) > 1:
            continue
        for key in matches:
            evidence = re.sub(available[key][1], "", facts, flags=re.I)
            if not (EVIDENCE.search(evidence) or re.search(
                    r"discontinued|no longer offered|applications (?:are|have) (?:now )?closed",
                    evidence, re.I)):
                continue
            rank = (len(matches) == 1, bool(level), len(facts))
            if key not in sections or rank > sections[key][0]:
                sections[key] = rank, facts
    return {key: value for key, (_, value) in sections.items()}, advertised


def _additional(page, market):
    """Use native section IDs or the detail path for newly named programmes."""
    known = list(PROGRAMMES[market].values()) + [(None, JMP), PROGRAMMES["sg"]["students-bosch"]]
    names = {}
    for index, (heading, title) in enumerate(page.blocks):
        if not heading or not YOUTH.search(title) or not PROGRAMME.search(title):
            continue
        if any(re.search(pattern, title, re.I) for _, pattern in known):
            continue
        if re.search(r"[?]|\b(?:find|search|explore|overview|all programmes|opportunities|apply)\b", title, re.I):
            continue
        context = _context(page, index)
        if not EVIDENCE.search(context):
            continue
        name = re.sub(r"^bosch\s+", "", title, flags=re.I)
        names.setdefault(name.casefold(), (name, context, page.anchor_ids.get(index)))
    path = urlsplit(page.url).path.rstrip("/")
    for normalized, (name, context, anchor) in names.items():
        identity = path
        if anchor:
            identity += "#" + anchor
        elif page.url in HUBS[market] or len(names) > 1:
            identity += "#" + normalized
        yield market + "|" + identity, name, context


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


def get_data(client, market):
    """Read one origin completely before the publisher budget moves to another."""
    hubs = HUBS[market]
    paths = {hubs[-1] + slug + "/": key
             for key, (slug, _) in PROGRAMMES[market].items() if slug}
    pending = deque((hub, True) for hub in hubs)
    pending.extend((url, False) for url in paths)
    records, extra = {}, {}
    seen, advertised, resolved = set(), set(), set()
    directories = {}
    while pending:
        url, inventory = pending.popleft()
        if url in seen:
            continue
        seen.add(url)
        print(f"Reading {market} {urlsplit(url).path}", flush=True)
        body, _ = client.get(url, inventory=inventory)
        page = _Page(body, url)
        text = " ".join(line for _, line in page.blocks)
        if not text:
            raise ValueError(f"No readable programme information on {urlsplit(url).path}")
        links = [(target, listing) for target, listing in _links(page, market) if target != url]
        for href, _, following in page.links:
            if following and urljoin(url, href).split("#")[0] in seen:
                raise ValueError(f"Repeated Bosch next page at {urlsplit(url).path}")
        pending.extend(links)
        found, headings = _sections(page, market)
        if url in paths:
            key = paths[url]
            if key not in found:
                raise ValueError(f"No programme-specific evidence for {key}")
            records[key] = _row(key, market, page, found[key])
            resolved.add(url)
            continue

        advertised.update(headings)
        for key, context in found.items():
            records.setdefault(key, _row(key, market, page, context))
            resolved.add(url)
        for key, title, context in _additional(page, market):
            normalized = title.casefold()
            if normalized not in extra or extra[normalized]["url"] in hubs:
                extra[normalized] = _row(key, market, page, context, title)
            resolved.add(url)
        if EMPTY.search(text):
            resolved.add(url)
        if inventory:
            # A directory link counts only after its own target yielded a
            # programme or an explicit empty listing within this directory.
            directories[url] = {target for target, _ in links
                                if urlsplit(target).path.startswith(urlsplit(url).path)}

    missing = advertised - records.keys()
    if missing:
        raise ValueError("Unreadable Bosch programme sections: " + ", ".join(sorted(missing)))
    unresolved = directories.keys() - resolved
    while unresolved:
        verified = {url for url in unresolved if directories[url].intersection(resolved)}
        if not verified:
            path = urlsplit(min(unresolved)).path
            raise ValueError(f"No verified programme inventory at {path}")
        resolved.update(verified)
        unresolved -= verified
    for row in extra.values():
        records.setdefault(row["key"], row)
    print(f"Read {len(seen)} public pages at {client.host}, found {len(records)} programmes",
          flush=True)
    return list(records.values()), len(seen)
