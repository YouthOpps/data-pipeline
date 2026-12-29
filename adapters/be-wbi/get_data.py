"""Collect attributed noncommercial WBI funding opportunities."""
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
import re
import sys
import urllib.parse

SOURCE_ID = "be-wbi"
SOURCE_URL = "https://www.wbi.be/en/bourses"
WEBSITE_URL = "https://www.wbi.be/"
LANGUAGE = "fr"
PUBLISHER_COUNTRY = "BE"
PUBLISHER_TYPE = "government"
ATTRIBUTION = "Wallonie-Bruxelles International (WBI) – www.wbi.be"


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style", "noscript"):
            return ""
        parts = []
        for child in self.children:
            parts.append(child.text() if isinstance(child, Node) else child)
        return " ".join(" ".join(parts).split())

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


def content(root):
    return one(
        [
            n
            for n in nodes(root, "div", "field--name-body")
            if not nodes(n, "a", "printButton")
        ],
        "WBI factual article",
    )


_WBI_REMOVED_SLUG = (
    "offre-stage-centre-international-recherche-cancer-circ"
)
_WBI_REMOVED_URL = (
    "https://www.wbi.be/fr/actualites/"
    "offre-stage-centre-international-recherche-cancer-circ"
)
_WBI_TOURNESOL_URL = (
    "https://www.wbi.be/fr/aide-service/beneficier-dun-soutien-projets-"
    "cooperation-scientifique-france-programme-hubert-curien"
)
_WBI_DYNAMIC_ROOTS = (
    "https://www.wbi.be/en/bourses",
    "https://www.wbi.be/fr/appels-a-projets",
)
_WBI_MONTHS = {
    "janvier": 1, "février": 2, "mars": 3, "avril": 4,
    "mai": 5, "juin": 6, "juillet": 7, "août": 8,
    "septembre": 9, "octobre": 10, "novembre": 11, "décembre": 12,
}


def check_route(url):
    """Allow only public listing pages and direct article paths."""
    parts = urllib.parse.urlsplit(url)
    path = parts.path
    if (parts.scheme != "https" or parts.netloc != "www.wbi.be"
            or parts.fragment or "%" in path):
        raise AdapterError("Unsupported WBI route")
    if path in ("/en/bourses", "/fr/appels-a-projets"):
        if not parts.query or re.fullmatch(r"page=[0-9]+", parts.query):
            return
    elif not parts.query and (
        path in ("/robots.txt", "/fr/WBI-World", "/fr/rss-feeds")
        or re.fullmatch(r"/fr/(?:actualites|aide-service)/[\w-]+", path)
    ):
        if path.rsplit("/", 1)[-1].lower() != _WBI_REMOVED_SLUG:
            return
    raise AdapterError("Unsupported WBI route: " + path)


def wbi_canonical_url(base, href):
    """Resolve public source links without accepting alternate access paths."""
    url = urllib.parse.urljoin(base, href)
    if url != _WBI_REMOVED_URL:
        check_route(url)
    return url


def wbi_inventory_page(root, url, failures):
    """Return validated targets and record gaps for the end of the scan."""
    main = one(nodes(root, "main"), "WBI inventory main")
    view = one(nodes(main, "div", "view-page"), "WBI inventory view")
    path = urllib.parse.urlsplit(url).path
    if path == "/en/bourses":
        cards = nodes(view, "article", "search-result")
    elif path == "/fr/appels-a-projets":
        cards = nodes(view, "article", "article-item")
    else:
        raise AdapterError("Unverified WBI inventory scope")
    if not cards and not nodes(view, "div", "view-empty"):
        raise AdapterError("Unverified WBI inventory structure")
    candidates = set()
    for card in cards:
        links = set()
        for node in nodes(card, "a"):
            href = node.attrs.get("href")
            if not href or not (
                re.search(r"/(?:aide-service|actualites)/", href)
                or href == "/fr/WBI-World"
            ):
                continue
            try:
                links.add(wbi_canonical_url(url, href))
            except (AdapterError, ValueError):
                failures.append(f"Invalid WBI card link at {path}")
        if len(links) != 1:
            failures.append(f"Ambiguous WBI inventory card at {path}")
        candidates.update(links)
    targets = set()
    for nav in nodes(view, "nav", "pager"):
        links = set()
        for node in nodes(nav, "a"):
            href = node.attrs.get("href")
            if not href:
                failures.append(f"Incomplete WBI pager link at {path}")
                continue
            try:
                target = wbi_canonical_url(url, href)
                parsed = urllib.parse.urlsplit(target)
            except (AdapterError, ValueError):
                failures.append(f"Invalid WBI pager link at {path}")
                continue
            if parsed.path != path or (
                parsed.query and not re.fullmatch(
                    r"page=(?:0|[1-9][0-9]*)", parsed.query
                )
            ):
                failures.append(f"Unverified WBI pagination scope at {path}")
                continue
            if parsed.query in ("", "page=0"):
                target = parsed._replace(query="").geturl()
            links.add(target)
        if not links:
            failures.append(f"Empty WBI pagination control at {path}")
        if targets and targets != links:
            failures.append(f"Ambiguous WBI pager at {path}")
        targets.update(links)
    return sorted(candidates), sorted(targets)


def wbi_expiry_disposition(url, checked_at):
    """Exclude only the exact proven expired CIRC call, never ambiguous URLs."""
    if url != _WBI_REMOVED_URL:
        return None
    if checked_at[:10] <= "2026-11-14":
        raise AdapterError("CIRC expiry boundary not established")
    return "Expired CIRC SEE call, 2026-11-13"


def wbi_article(root, url):
    """Bind factual content to a single publisher-native article identity."""
    main = one(nodes(root, "main"), "WBI article main")
    article = one([
        node for node in nodes(main, "article", "node--view-mode-full")
        if node.attrs.get("data-history-node-id")
    ], "WBI full article")
    native = article.attrs["data-history-node-id"]
    if native == "25108":
        raise AdapterError("Excluded CIRC SEE article")
    if not re.fullmatch(r"[1-9][0-9]*", native):
        raise AdapterError("Invalid WBI native article identity")
    canonical = one([
        node.attrs.get("href") for node in nodes(root, "link")
        if node.attrs.get("rel") == "canonical"
    ], "WBI canonical article")
    shortlink = one([
        node.attrs.get("href") for node in nodes(root, "link")
        if node.attrs.get("rel") == "shortlink"
    ], "WBI native shortlink")
    if canonical != url or shortlink != WEBSITE_URL + "fr/node/" + native:
        raise AdapterError("Conflicting WBI article identity")
    title = one(nodes(main, "h1"), "WBI opportunity title").text()
    body = content(article)
    if not title or not body.text():
        raise AdapterError("Missing WBI current factual article")
    return native, title, body


def wbi_explicit_deadline(text):
    """Only explicit application dates with a published year are deadlines."""
    text = re.sub(r"[^\s]+@[^\s]+", "[email]", text)
    months = "|".join(_WBI_MONTHS)
    lead = (
        r"(?:candidatures?|dossier|demande)[^.!?]{0,120}?"
        r"(?:pour|avant|jusqu'au)|"
        r"date limite (?:de dépôt )?(?:des? candidatures?)?\s*:"
    )
    pattern = (
        r"(?:" + lead + r")\s+(?:le\s+)?"
        r"(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)\s+)?"
        r"(\d{1,2})\s+(" + months + r")\s+(20\d{2})"
    )
    matches = {
        datetime(int(year), _WBI_MONTHS[month], int(day)).date().isoformat()
        for day, month, year in re.findall(pattern, text.lower())
    }
    if len(matches) > 1:
        raise AdapterError("Multiple WBI application deadlines")
    return next(iter(matches), None)


def article_evidence(native):
    return "Publisher article node " + native


def wbi_record(native, title, url, category, kind, summary,
               *, slot=None, legacy_track=None, deadline=None):
    record = make_record(
        title, url, [category], kind=kind,
        method="official-structured-facts",
        evidence=[ATTRIBUTION, article_evidence(native)],
    )
    identity = "node:" + native
    if slot is not None:
        identity += "|" + slot
    if legacy_track is not None:
        identity = legacy_track
    record["id"] = hashlib.sha256(
        (SOURCE_ID + "|" + identity).encode()
    ).hexdigest()[:24]
    record["summary"] = summary
    record["deadline"] = deadline
    return record


def wbi_unesco_records(native, title, body, url, root):
    """Use separately named attachment identities without fetching files."""
    attachments = {}
    for link in nodes(root, "a"):
        href = link.attrs.get("href", "")
        if href.startswith("/sites/default/files/"):
            attachments.setdefault(link.text(), set()).add(href)
    headings = [h.text() for h in nodes(body, "h3")]
    if headings.count("Financement") != 1:
        raise AdapterError("Missing WBI internship section boundary")
    named = headings[:headings.index("Financement")]
    if (
        len(named) < 2 or len(named) != len(set(named))
        or set(named) != set(attachments)
    ):
        raise AdapterError("Incomplete WBI named internship inventory")
    records = []
    for name in named:
        attachment = one(list(attachments[name]), "WBI internship attachment")
        records.append(wbi_record(
            native, title + " — " + name, url, "internships", "opportunity",
            "WBI publishes an internship call for this UNESCO unit.",
            slot=attachment, deadline=wbi_explicit_deadline(body.text()),
        ))
    return records


def wbi_world_records(native, title, body, url):
    """Extract each explicitly enumerated award type, preserving legacy IDs."""
    types = [
        node.text() for node in nodes(body, "li")
        if re.match(r"Bourses de (?:longue|courte) durée", node.text())
    ]
    records, seen = [], set()
    for label in types:
        lowered = label.lower()
        if "courte" in lowered:
            track, variant = "world-short", "Short research stay"
        elif "postdoctoral" in lowered:
            track, variant = "world-postdoctoral", "Postdoctoral research"
        elif "doctoral" in lowered:
            track, variant = "world-doctoral", "Doctoral research"
        else:
            raise AdapterError("Unclassified WBI WORLD award type")
        if track in seen:
            raise AdapterError("Duplicate WBI WORLD award type")
        seen.add(track)
        records.append(wbi_record(
            native, title + " — " + variant, url,
            "scholarships", "programme-overview",
            "WBI supports " + variant.lower() + " outside Belgium.",
            legacy_track=track,
            deadline=wbi_explicit_deadline(body.text()),
        ))
    if seen != {"world-short", "world-postdoctoral", "world-doctoral"}:
        raise AdapterError("Incomplete WBI WORLD award inventory")
    return records


def wbi_excellence_in_records(native, title, body, url):
    types = [
        node.text() for node in nodes(body, "li")
        if re.match(r"Bourses de (?:longue|courte) durée", node.text())
    ]
    records, seen = [], set()
    for label in types:
        if "postdoctoral" not in label.lower():
            raise AdapterError("Unclassified WBI IN award type")
        variant = "long" if "longue" in label.lower() else "short"
        if variant in seen:
            raise AdapterError("Duplicate WBI IN award type")
        seen.add(variant)
        record = wbi_record(
            native, title + " — " + variant + " postdoctoral stay",
            url, "scholarships", "programme-overview",
            "WBI supports a " + variant + " postdoctoral research stay "
            "at a higher education institution in Wallonia or Brussels.",
            legacy_track="excellence-in-" + variant,
            deadline=wbi_explicit_deadline(body.text()),
        )
        record["host_countries"] = ["BE"]
        records.append(record)
    if seen != {"long", "short"}:
        raise AdapterError("Incomplete WBI IN award inventory")
    return records


def wbi_mobility_records(native, title, body, url):
    descriptions = [
        node.text() for node in nodes(body, "p")
        if node.text().startswith("Soutien des membres")
    ]
    records, seen = [], set()
    for description in descriptions:
        if "en Belgique" in description:
            variant = "in"
            summary = (
                "Institutional support for visiting academic, scientific "
                "or administrative staff from Maghreb-Lebanon institutions."
            )
        elif "en Amérique latine" in description:
            variant = "out"
            summary = (
                "Institutional mobility support for FWB higher education "
                "staff collaborating with overseas partner institutions."
            )
        else:
            raise AdapterError("Unclassified WBI mobility route")
        if variant in seen:
            raise AdapterError("Duplicate WBI mobility route")
        seen.add(variant)
        record = wbi_record(
            native, title + " — " + {"in": "Incoming", "out": "Outgoing"}
            [variant], url, "grants", "institutional-grant", summary,
            legacy_track="mobility-" + variant,
            deadline=wbi_explicit_deadline(body.text()),
        )
        if variant == "in":
            record["host_countries"] = ["BE"]
        records.append(record)
    if seen != {"in", "out"}:
        raise AdapterError("Incomplete WBI mobility route inventory")
    return records


def wbi_specialisation_records(native, title, body, url):
    exemption = [
        node for node in nodes(body, "h2")
        if "Québec" in node.text() and "exemption" in node.text()
    ]
    one(exemption, "WBI separately named Quebec fee exemption")
    if not re.search(r"étudiants belges francophones", body.text()):
        raise AdapterError("Unverified WBI fee exemption eligibility")
    records = [wbi_record(
        native, title, url, "scholarships", "programme-overview",
        "WBI lists academic specialisation scholarships abroad; "
        "destination-specific requirements apply.",
        legacy_track="specialisation",
        deadline=wbi_explicit_deadline(body.text()),
    ), wbi_record(
        native, "Québec tuition fee exemption", url,
        "scholarships", "programme-overview",
        "A separately described tuition fee exemption for qualifying "
        "French-speaking Belgian students at Quebec universities.",
        legacy_track="quebec-exemption",
    )]
    records[1]["language"] = "en"
    records[1]["host_countries"] = ["CA"]
    records[1]["eligible_countries"] = ["BE"]
    return records


_WBI_LEGACY_SINGLE_TRACKS = {
    "734": "explort", "715": "language", "8277": "nearby",
    "24526": "hague", "1197": "assistants", "1195": "louisiana",
    "728": "oi", "24604": "circ-postdoc", "716": "research",
    "729": "company", "8641": "tournesol",
}


EARLY_CAREER = re.compile(
    r"\b(?:poste|offre|emploi|recrutement) (?:s’adresse|s'adresse|"
    r"est ouvert|est accessible|est destiné) (?:aussi bien )?"
    r"(?:à|aux) (?:un |une |des |la |l’)?"
    r"(?:profil(?:s)? en début de carrière|jeunes? diplômé[es]*|"
    r"débutant[es]*)\b"
    r"(?!\s+(?:exclus|non admis|non éligibles|refusés))", re.I
)


# Use the subject of the published call, independent of node IDs and editions.
PROGRAMME_SUMMARIES = (
    ("projet pilote", "recherche sur le cancer",
     "The pilot programme offers scholarships for cancer research."),
    ("frais de mobilité", "manifestation",
     "Funding helps participants cover travel costs for events."),
    ("auxiliaire de conversation", "bourse",
     "The scholarship supports conversation assistants."),
    ("auxiliaire de conversation", "étranger",
     "Assistants help learners practise speaking a language abroad."),
    ("droit international", "haye",
     "The training covers international law in The Hague."),
    ("séjour de recherche", "étranger",
     "The scholarship supports a research stay abroad."),
    ("enseignant", "louisiane",
     "This call recruits teachers for placements in Louisiana."),
    ("communication", "nations unies",
     "The role involves communications work for the United Nations."),
    ("langue étrangère", "perfectionner",
     "The programme supports learning a new language or improving "
     "existing foreign-language skills."),
    ("stage", "intergouvernementale",
     "The programme covers placements with international "
     "intergovernmental organisations."),
    ("tournesol", "coopération scientifique",
     "Tournesol supports collaborative scientific research projects."),
    ("stage", "entreprise",
     "Interns gain work experience in a company."),
    ("explort", "exportation",
     "EXPLORT introduces careers in exporting and international "
     "business development."),
)


def programme_summary(title, fallback):
    wording = title.lower()
    cycle = re.search(r"\bdoctin\s+(\d{4}-\d{4})\b", wording)
    if cycle:
        return f"WBI invites applications for DOCTIN funding in {cycle[1]}."
    for subject, context, summary in PROGRAMME_SUMMARIES:
        if subject in wording and context in wording:
            return summary
    return fallback


def wbi_single_record(native, title, body, url):
    """Classify current source wording, without projecting stale profiles."""
    wording = title.lower()
    facts = body.text().lower()
    recruitment = re.search(r"\brecrute\b|\bposte\b", facts)
    fixed_term = re.search(
        r"\bcdd\b|contrat à durée déterminée", facts
    )
    early_career = EARLY_CAREER.search(facts)
    if recruitment and early_career:
        category = "jobs"
    elif "stage" in wording:
        category = "internships"
    elif "bourse" in wording or (
        "doctin" in wording and "aide financière" in facts
    ) or ("langue étrangère" in wording and "bourse" in facts):
        category = "scholarships"
    elif re.search(r"enseignant|formateur|conversation", wording):
        category = "jobs"
    elif re.search(r"formation|apprendre|explort", wording):
        category = "training"
    elif re.search(r"soutien|fonds|appel.*projets", wording):
        category = "grants"
    else:
        category = "other"
    deadline = wbi_explicit_deadline(body.text())
    programme = "/aide-service/" in url
    kind = "programme-overview" if programme and not deadline else "opportunity"
    if (
        category == "grants" and (not programme or native == "8641")
        and re.search(
            r"opérateurs|établissements d’enseignement|associations", facts
        )
    ):
        kind = "institutional-grant"
    if category == "other":
        # A call for residency applications establishes the opportunity kind.
        residency_call = "/actualites/" in url and re.match(
            r"appel (?:de|à) candidatures?\s*[|:–—-]\s*résidence\b", wording
        )
        kind = "opportunity" if residency_call else "unknown"
    summaries = {
        "internships": (
            "WBI publishes internship support and application information."
        ),
        "scholarships": (
            "WBI publishes study or research funding and application "
            "information."
        ),
        "jobs": "WBI publishes teaching placement and application information.",
        "training": (
            "WBI publishes training support and application information."
        ),
        "grants": (
            "WBI publishes project or mobility support and application "
            "information."
        ),
        "other": (
            "WBI publishes this opportunity in its official catalogue or "
            "calls index."
        ),
    }
    if recruitment and early_career:
        summaries["jobs"] = "WBI lists a job open to early-career applicants."
    if recruitment and early_career and fixed_term:
        summaries["jobs"] = (
            "WBI lists a fixed-term job open to early-career applicants."
        )
    if recruitment and early_career and fixed_term and all(
        term in facts for term in (
            "bachelor minimum", "français et en allemand", "temps plein"
        )
    ):
        summaries["jobs"] = (
            "The project welcomes early-career applicants. The full-time "
            "role requires a relevant bachelor's degree or higher and "
            "strong French and German skills."
        )
    record = wbi_record(
        native, title, url, category, kind,
        programme_summary(title, summaries[category]),
        legacy_track=_WBI_LEGACY_SINGLE_TRACKS.get(native), deadline=deadline,
    )
    if recruitment and early_career:
        evidence = record["classification"]["evidence"]
        evidence.append(early_career.group())
        duration = re.search(r"\bcdd de \d+ mois\b", facts)
        if fixed_term:
            evidence.append((duration or fixed_term).group())
        if "bachelor minimum" in facts:
            evidence.append("Bachelor minimum")
        if "français et en allemand" in facts:
            evidence.append("Français et allemand")
    return record


def wbi_dynamic_records(root, url, article, closures):
    native, title, body = article
    parsers = {
        "665": wbi_world_records, "1271": wbi_excellence_in_records,
        "5214": wbi_mobility_records, "705": wbi_specialisation_records,
        "24910": lambda *args: wbi_unesco_records(*args, root),
    }
    if re.search(
        r"\b(?:candidatures?|appel) (?:sont |est )?"
        r"(?:clôturé[es]*|fermé[es]*|terminé[es]*)\b", body.text(), re.I
    ):
        print("Closed", native)
        # A shared article's date cannot identify an individual track.
        closures[article_evidence(native)] = (
            None if native in parsers else wbi_explicit_deadline(body.text())
        )
        return []
    if (re.match(r"emploi\b", title, re.I)
            and not EARLY_CAREER.search(body.text())
            and not re.search(
                r"(?:ouvert|accessible|destiné) aux (?:étudiants?|stagiaires?)",
                body.text(), re.I
            )):
        print("Excluded general recruitment", native)
        return []
    if native in parsers:
        return parsers[native](native, title, body, url)
    return [wbi_single_record(native, title, body, url)]


def wbi_complete_records(pages, closures):
    """Reconcile only publisher-linked calls with equal explicit deadlines."""
    parsed = {}
    for url, root in pages.items():
        article = wbi_article(root, url)
        native = article[0]
        if native in parsed:
            raise AdapterError("Duplicate WBI canonical article")
        try:
            records = wbi_dynamic_records(root, url, article, closures)
            parsed[native] = (url, root, records)
        except AdapterError as error:
            raise AdapterError(
                f"{urllib.parse.urlsplit(url).path}: {error}"
            ) from error
    programmes = {
        url: (native, records[0])
        for native, (url, _, records) in parsed.items()
        if "/aide-service/" in url and len(records) == 1
    }
    aliases = {}
    for native, (url, root, records) in parsed.items():
        if "/actualites/" not in url or len(records) != 1:
            continue
        deadline = records[0]["deadline"]
        if deadline is None:
            continue
        links = set()
        for link in nodes(content(root), "a"):
            href = urllib.parse.urlsplit(link.attrs.get("href", ""))
            if (
                href.scheme == "https"
                and href.hostname in {"wbi.be", "www.wbi.be"}
                and not href.query and not href.fragment
                and not href.username and not href.password and not href.port
            ):
                links.add("https://www.wbi.be" + href.path)
        matches = [
            programmes[target] for target in links
            if target in programmes
            and programmes[target][1]["deadline"] == deadline
        ]
        if len(matches) > 1:
            raise AdapterError("Ambiguous WBI programme identity")
        if not matches:
            # A distinct cycle or an unknown programme date proves no alias.
            continue
        programme_native, programme = matches[0]
        if programme_native in aliases:
            raise AdapterError("Multiple WBI calls claim one identity")
        aliases[programme_native] = native
        records[0]["id"] = programme["id"]
    records = [
        record for native, (_, _, group) in parsed.items()
        if native not in aliases for record in group
    ]
    return records


class AdapterError(RuntimeError):
    """The publisher inventory cannot be safely reconciled."""


class PageError(RuntimeError):
    """A required page failed independently of publisher access or pacing."""


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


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
    return {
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
        "status": "unknown",
        "classification": {
            "method": method,
            "status": "unknown" if categories == ["other"] else "classified",
            "evidence": evidence or [],
        },
    }


def get_data(client, pages=None, *, closures=None):
    """Walk complete public index pagination, then fetch all detail evidence."""
    if pages is None:
        pages = {}
    if closures is None:
        closures = {}
    pending = list(_WBI_DYNAMIC_ROOTS)
    attempted = set()
    visited, seen_pages, candidates = set(), set(), set()
    failures = []
    while pending:
        url = pending.pop(0)
        if url in attempted:
            continue
        attempted.add(url)
        try:
            root = client.page(url, True)
            details, following = wbi_inventory_page(root, url, failures)
        except (PageError, AdapterError) as error:
            path = urllib.parse.urlsplit(url).path
            failures.append(f"Inventory {path}: {error}")
            continue
        print(url, len(details), following)
        candidates.update(details)
        pending.extend(
            target for target in following if target not in attempted
        )
        page_key = (urllib.parse.urlsplit(url).path, tuple(details))
        if page_key in seen_pages:
            failures.append(f"Repeated WBI inventory page: {page_key[0]}")
            continue
        seen_pages.add(page_key)
        visited.add(url)
    for root_url in _WBI_DYNAMIC_ROOTS:
        path = urllib.parse.urlsplit(root_url).path
        indices = {
            urllib.parse.urlsplit(url).query or "page=0"
            for url in visited if urllib.parse.urlsplit(url).path == path
        }
        if not indices or indices != {
            f"page={index}" for index in range(len(indices))
        }:
            failures.append(f"Incomplete WBI page sequence: {path}")
    # Tournesol remains an actual public programme outside the bourses filter.
    candidates.add(_WBI_TOURNESOL_URL)
    dispositions = []
    checked_at = utc_now()
    for url in sorted(candidates):
        expired = wbi_expiry_disposition(url, checked_at)
        if expired is not None:
            dispositions.append(expired)
        else:
            try:
                pages[url] = client.page(url)
            except PageError as error:
                failures.append(f"Detail: {error}")
    if failures:
        raise AdapterError("Incomplete WBI scan: " + ", ".join(failures))

    records = wbi_complete_records(pages, closures)
    print(json.dumps({
        "event": "dynamic_inventory_complete",
        "inventory_pages": len(visited), "candidates": len(candidates),
        "detail_pages": len(pages), "expired_exclusions": dispositions,
        "records": len(records),
    }), file=sys.stderr)
    return records
