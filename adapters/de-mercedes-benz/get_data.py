"""Read the Mercedes-Benz Group conditions and complete public job inventory."""

from datetime import datetime
from html.parser import HTMLParser
import json
import re
import urllib.parse

from common.robots import Blocked

SOURCE_ID = "de-mercedes-benz"
SOURCE_URL = "https://jobs.mercedes-benz.com/en"
API = "https://jobs.api.mercedes-benz.com"
GROUP = "https://group.mercedes-benz.com"
CRITERIA = (
    GROUP + "/karriere/schueler/duales-studium/bewerbung/",
    GROUP + "/karriere/studenten/werkstudenten/",
    GROUP + "/karriere/studenten/praktikum/",
    GROUP + "/karriere/studenten/abschlussarbeit/",
)
GROUP_PAGES = CRITERIA + (
    GROUP + "/provider/",
    GROUP + "/careers/general-terms-conditions.html",
)


class AccessRestriction(Blocked):
    """A continuing challenge or explicit prohibition."""


class UnavailableResource(RuntimeError):
    """A permitted document or search window could not be read completely."""


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        attrs = list(attrs)
        self.attrs = dict(attrs)
        self.children = []

    def text(self):
        if self.tag in ("script", "style"):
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
            or class_name in n.attrs.get("class", "").split()
        )
    ]


def challenge_text(node):
    """Inspect visible content outside scripts and unrelated navigation."""
    if node.tag in {"script", "style", "noscript", "nav", "footer", "aside"}:
        return ""
    marker = (
        node.attrs.get("id", "") + " " + node.attrs.get("class", "")
    ).casefold()
    if any(
        value in marker
        for value in (
            "cookie-banner",
            "cookie-notice",
            "cookie-consent",
            "onetrust",
            "usercentrics",
        )
    ):
        return ""
    return " ".join(
        challenge_text(child) if isinstance(child, Node) else child
        for child in node.children
    )


def check_challenge(text):
    """Recognize visible access interstitials before considering a retry."""
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    security_check = any(
        node.text().casefold() == "security check"
        for tag in ("title", "h1") for node in nodes(root, tag)
    )
    main = nodes(root, "main")
    bodies = nodes(root, "body")
    scope = (
        main[0] if len(main) == 1 else bodies[0] if len(bodies) == 1 else root
    )
    visible = " ".join(challenge_text(scope).split())
    title_challenge = re.match(
        r"just a moment|attention required.*cloudflare|"
        r"checking your browser|"
        r"verify you are human|captcha challenge|robot check",
        title,
    )
    body_challenge = re.search(
        r"(?:complete|solve|enter|pass) (?:the |a )?(?:security )?captcha\b|"
        r"(?:verify|confirm|prove) (?:that )?(?:you are|you're) (?:a )?human\b|"
        r"(?:log in|sign in|anmelden) (?:to continue|to access|um)\b|"
        r"enable (?:javascript|cookies)"
        r"(?: and (?:javascript|cookies))? to continue|"
        r"(?:bestätigen|beweisen) Sie.{0,60}(?:Mensch|kein Roboter)",
        visible,
        re.I,
    )
    body_denial = re.search(
        r"\b(?:access\s*denied|permission denied|zugriff verweigert|"
        r"zugang verweigert|anfrage blockiert)\b|"
        r"\b(?:your|this|the) request "
        r"(?:has been |was |is )?(?:blocked|denied)\b|"
        r"\byou (?:do not|don't) have permission to access\b|"
        r"\baccess to (?:this|the|requested) (?:page|resource|website|site) "
        r"(?:is |has been )?(?:denied|blocked)\b",
        visible,
        re.I,
    )
    if security_check or title_challenge or body_challenge:
        raise AccessRestriction("Mercedes-Benz publisher access challenge")
    if body_denial or title.startswith("access denied"):
        raise Blocked("Mercedes-Benz access denied")
    return root


def _document(text):
    root = check_challenge(text)
    if not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I
    ):
        raise ValueError("Incomplete Group HTML")
    return root


def check_group_page(url, body, headers):
    """Check primary content for an applicable collection prohibition."""
    if headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
        raise ValueError("Expected Group HTML")
    root = _document(body)
    main = nodes(root, "main") or nodes(root, "body")
    if len(main) != 1 or not main[0].text():
        raise ValueError("Missing or ambiguous Group content")
    text = main[0].text()
    # Match a prohibition of data collection itself, not unrelated automated
    # applicant processing, rights notices or links to terms.
    if re.search(
        r"\b(?:(?:web )?scraping|crawling|(?:automated|automatic) "
        r"(?:requests|data collection|data extraction|extraction of data|"
        r"access|scraping|crawling))"
        r"(?: (?:of|to) (?:this|our|the) (?:site|website|portal))?"
        r" (?:is|are) (?:strictly )?(?:prohibited|forbidden|not permitted|"
        r"not allowed)\b|\b(?:do not|must not|may not) "
        r"(?:scrape|crawl) (?:this|our|the) (?:site|website|portal)\b|"
        r"\b(?:scraping|crawling) (?:this|our|the) (?:site|website|portal)"
        r" is (?:strictly )?(?:prohibited|forbidden|not permitted|"
        r"not allowed)\b|"
        r"\bwe prohibit (?:automated requests|web scraping|"
        r"automated access|scraping|crawling)\b|"
        r"(?:^|[.!?]\s+)no (?:automated requests|web scraping|"
        r"automated access|scraping|crawling)(?=$|[.!?](?:\s|$))|"
        r"\b(?:das automatisierte Auslesen|die automatisierte Datenerfassung)"
        r" (?:dieser Website )?ist (?:untersagt|verboten)\b",
        text, re.I,
    ):
        raise AccessRestriction(
            f"Explicit automated collection restriction at {url}"
        )


def search_url(first):
    """Keep the original EN search, stable ordering and youth career levels."""
    query = {
        "LanguageCode": "EN",
        "SearchParameters": {
            "FirstItem": first,
            "CountItem": 100,
            "Sort": [{"Criterion": "PositionID", "Direction": "ASC"}],
        },
        "SearchCriteria": [{
            "CriterionName": "CareerLevel.Code",
            "CriterionValue": list(range(19, 28)),
        }],
    }
    encoded = urllib.parse.urlencode({
        "data": json.dumps(query, separators=(",", ":")),
    })
    return f"{API}/search?{encoded}"


def _parse_page(result, first):
    """Validate all descriptors and the complete sorted pagination window."""
    field = "page counts"
    offset = first
    try:
        items = result["SearchResultItems"]
        total = result["SearchResultCountAll"]
        if (
            type(total) is not int
            or total < 0
            or not isinstance(items, list)
            or len(items) != min(100, max(0, total - first + 1))
            or type(result["SearchResultCount"]) is not int
            or result["SearchResultCount"] != len(items)
        ):
            raise ValueError()
        positions, descriptors = [], []
        for offset, item in enumerate(items, first):
            field = "variant identity"
            descriptor = item["MatchedObjectDescriptor"]
            identity = str(descriptor["ID"])
            position = descriptor["PositionID"]
            if (
                str(item["MatchedObjectId"]) != identity
                or not identity.strip()
                or type(descriptor["ID"]) not in (int, str)
                or type(item["MatchedObjectId"]) not in (int, str)
                or not re.fullmatch(r"[a-z0-9]+", position)
            ):
                raise ValueError()
            positions.append(position)
            for key in ["PositionTitle", "PositionURI"]:
                field = key
                if (
                    not isinstance(descriptor[key], str)
                    or not descriptor[key].strip()
                ):
                    raise ValueError()
            field = "PositionURI"
            uri = urllib.parse.urlsplit(descriptor["PositionURI"])
            if (
                uri.scheme != "https"
                or uri.netloc != "jobs.mercedes-benz.com"
                or uri.username
                or uri.password
            ):
                raise ValueError()
            field = "CareerLevel"
            levels = descriptor["CareerLevel"]
            if (
                not isinstance(levels, list)
                or not levels
                or any(
                    str(level["Code"]) not in {str(x) for x in range(19, 28)}
                    or not isinstance(level["Name"], str)
                    or not level["Name"].strip()
                    for level in levels
                )
            ):
                raise ValueError()
            field = "PublicationLanguage"
            if descriptor.get(field) is None:
                descriptor[field] = {}
            if not isinstance(descriptor[field], dict):
                raise ValueError()
            field = "PositionLocation"
            locations = descriptor["PositionLocation"]
            if (
                not isinstance(locations, list)
                or not locations
                or any(
                    not re.fullmatch(r"[A-Z]{2}", x["CountryCode"])
                    or (x.get("CityName") is not None
                        and not isinstance(x["CityName"], str))
                    for x in locations
                )
            ):
                raise ValueError()
            for location in locations:
                if location.get("CityName") is None:
                    location["CityName"] = ""
            field = "PositionFormattedDescription"
            blocks = descriptor[field]
            if (
                not isinstance(blocks, list)
                or any(
                    not isinstance(block, dict)
                    or any(
                        block.get(key) is not None
                        and not isinstance(block[key], str)
                        for key in ("Tasks", "Qualifications")
                    )
                    for block in blocks
                )
            ):
                raise ValueError()
            for key in [
                "PositionStartDate",
                "PublicationStartDate",
                "PublicationEndDate",
            ]:
                field = key
                value = descriptor.get(key)
                if value not in (None, ""):
                    datetime.fromisoformat(value.replace("Z", "+00:00"))
            field = "description links"
            descriptors.append((descriptor, material(descriptor)))
        field = "PositionID order"
        if positions != sorted(positions):
            raise ValueError()
        return total, descriptors
    except (ValueError, KeyError, TypeError, AttributeError):
        raise ValueError(f"Invalid {field} at search item {offset}") from None


def material(descriptor):
    """Compare vacancy facts and relevant links, ignoring HTML presentation."""
    facts = {
        key: descriptor.get(key)
        for key in (
            "ID", "PositionID", "PositionTitle", "PositionURI",
            "OrganizationName", "PublicationLanguage", "CareerLevel",
            "PositionLocation", "PositionStartDate", "PublicationStartDate",
            "PublicationEndDate", "ApplicationDeadline", "ApplicationClosed",
            "ApplicationStatus", "ApplyURI", "TargetGroup", "PositionSchedule",
            "PositionOfferingType", "RemunerationDescription",
            "PositionBenefits", "PublicationChannel", "DepartmentName",
        )
    }
    links = set()
    descriptions = []
    for block in descriptor["PositionFormattedDescription"]:
        for field in ("Tasks", "Qualifications"):
            root = PublisherHTML(block.get(field) or "").root
            descriptions.append(root.text())
            for node in nodes(root, "a"):
                href = node.attrs.get("href")
                if href:
                    url = urllib.parse.urljoin(descriptor["PositionURI"], href)
                    if url in CRITERIA:
                        links.add(url)
    facts["descriptions"] = descriptions
    facts["criteria"] = sorted(links)
    return facts


def _page(client, stats, first):
    """Retry an isolated response once, retaining a usable paging bound."""
    total = None
    for _ in range(2):
        try:
            body, headers = client.get(search_url(first), inventory=True)
            stats["pages"] += 1
            if headers.get_content_type() not in ("application/json", "text/json"):
                raise ValueError("Expected official job-search JSON")
            result = json.loads(body)["SearchResult"]
            count = result["SearchResultCountAll"]
            if type(count) is int and count >= 0:
                total = count
            return _parse_page(result, first)
        except UnavailableResource as error:
            print(f"/search FirstItem={first}: {error}", flush=True)
            break
        except (KeyError, TypeError):
            print(f"/search FirstItem={first}: invalid envelope", flush=True)
        except ValueError as error:
            print(f"/search FirstItem={first}: {error}", flush=True)
    return total, None


def _frontier(client, stats, known_total):
    """Scan all reachable windows and reject gaps or movement within a pass."""
    seen = {}
    total = None
    scanned = 0
    first = 1
    overlap = []
    last_position = ""
    issue = None
    missing = []
    while True:
        count, descriptors = _page(client, stats, first)
        if count is not None:
            if total is None:
                print(f"API inventory: {count} variants", flush=True)
                total = count
            elif count != total:
                issue = f"Job total changed at FirstItem={first}"
                total = max(total, count)
            known_total = total
        if descriptors is None:
            missing.append(first)
            if known_total is None or first + 100 > known_total:
                break
            overlap = []
            first += 97
            continue
        boundary = [facts for _, facts in descriptors[:len(overlap)]]
        if boundary != overlap:
            issue = f"Job overlap changed at FirstItem={first}"
        for descriptor, facts in descriptors[len(overlap):]:
            identity = str(descriptor["ID"])
            position = descriptor["PositionID"]
            if position < last_position:
                issue = f"Unstable order at FirstItem={first}"
            if identity in seen and seen[identity][1] != facts:
                issue = f"Conflicting variant at FirstItem={first}"
            seen.setdefault(identity, (descriptor, facts))
            scanned += 1
            stats["records_read"] += 1
            last_position = position
        if first + 100 > total:
            break
        overlap = [facts for _, facts in descriptors[-3:]]
        first += 97
    if missing:
        issue = f"Unresolved /search FirstItem offsets: {missing}"
    elif not issue and scanned != total:
        issue = "Incomplete youth vacancy inventory"
    return known_total, seen, issue


def get_data(api, stats):
    """Require two consecutive complete, matching inventories after rotation."""
    previous = None
    known_total = None
    for attempt in range(4):
        known_total, confirmed, issue = _frontier(api, stats, known_total)
        if issue:
            print(f"Traversal {attempt + 1}: {issue}", flush=True)
            if attempt == 3:
                raise ValueError(issue)
            previous = None
            continue
        if previous is not None and previous.keys() == confirmed.keys() and all(
            facts == confirmed[key][1]
            for key, (_, facts) in previous.items()
        ):
            break
        if previous is not None:
            print("Job inventory changed between traversals", flush=True)
        previous = confirmed
    else:
        raise ValueError("No matching complete job inventories")
    by_position = {}
    for descriptor, _ in confirmed.values():
        by_position.setdefault(descriptor["PositionID"], []).append(descriptor)
    return [
        sorted(variants, key=lambda row: str(row["ID"]))
        for _, variants in sorted(by_position.items())
    ]
