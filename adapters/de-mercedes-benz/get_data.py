"""Read Mercedes-Benz Group conditions and the public job inventory."""

from datetime import date, datetime, timezone
from html.parser import HTMLParser
import json
import re
import urllib.parse

from common import data_source
from common import rate_limit
from common import robots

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


class AccessRestriction(robots.Blocked):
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
        r"(?:verify|confirm|prove) (?:that )?"
        r"(?:you are|you're) (?:a )?human\b|"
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
        raise robots.Blocked("Mercedes-Benz access denied")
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
    if headers.get_content_type() not in (
        "text/html", "application/xhtml+xml"
    ):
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


def _variant(item, offset):
    try:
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
        return descriptor, material(descriptor)
    except (ValueError, KeyError, TypeError, AttributeError,
            OverflowError, RecursionError):
        raise ValueError(f"Invalid {field} at search item {offset}") from None


def _parse_page(result, first):
    """Validate all descriptors and the complete sorted pagination window."""
    field = "page counts"
    offset = first
    try:
        items = result["SearchResultItems"]
        total = result.get("SearchResultCountAll")
        if not isinstance(items, list):
            raise ValueError()
        positions, descriptors = [], []
        conflicts = set()
        issue = None
        if (
            type(total) is not int
            or total < 0
            or len(items) != min(100, max(0, total - first + 1))
            or type(result.get("SearchResultCount")) is not int
            or result["SearchResultCount"] != len(items)
        ):
            issue = f"Invalid page counts at FirstItem={first}"
            if type(total) is not int or total < 0:
                total = None
        for offset, item in enumerate(items, first):
            try:
                descriptor, facts = _variant(item, offset)
            except ValueError as error:
                issue = str(error)
                raw = item.get("MatchedObjectDescriptor") if isinstance(
                    item, dict
                ) else None
                if isinstance(raw, dict):
                    position = raw.get("PositionID")
                    if isinstance(position, str):
                        conflicts.add(position)
                continue
            positions.append(descriptor["PositionID"])
            descriptors.append((descriptor, facts))
        field = "PositionID order"
        if positions != sorted(positions):
            issue = f"Invalid {field} at search item {offset}"
        return total, descriptors, issue, conflicts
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


def _remember(result, observed, descriptors):
    for descriptor, facts in descriptors:
        identity = str(descriptor["ID"])
        position = descriptor["PositionID"]
        prior = observed.setdefault(identity, facts)
        if prior != facts:
            result["conflicts"].extend([position, prior["PositionID"]])
        result["rows"].setdefault(position, {})[identity] = descriptor


def _page(client, outcome, observed, first, window):
    """Retry an isolated response once, retaining a usable paging bound."""
    total = None
    partial = None
    for _ in range(2):
        window.check()
        try:
            body, headers = client.get(search_url(first), inventory=True)
            outcome["stats"]["pages"] += 1
            if headers.get_content_type() not in (
                "application/json", "text/json"
            ):
                raise ValueError("Expected official job-search JSON")
            result = json.loads(body)["SearchResult"]
            if not isinstance(result, dict):
                raise ValueError("Invalid SearchResult envelope")
            count = result.get("SearchResultCountAll")
            if type(count) is int and count >= 0:
                total = count
            page = _parse_page(result, first)
            _remember(outcome, observed, page[1])
            outcome["conflicts"].extend(page[3])
            if not page[2]:
                return page
            partial = page
            print(f"/search FirstItem={first}: {page[2]}", flush=True)
        except (robots.Blocked, rate_limit.CollectionStopped):
            raise
        except RuntimeError as error:
            if str(error).startswith("HTTP 429"):
                raise
            print(f"/search FirstItem={first}: {error}", flush=True)
            break
        except (KeyError, TypeError, RecursionError):
            print(f"/search FirstItem={first}: invalid envelope", flush=True)
        except ValueError as error:
            print(f"/search FirstItem={first}: {error}", flush=True)
    return partial or (total, None, None, set())


def _frontier(client, result, window, known_total, observed):
    """Scan all reachable windows and reject gaps or movement within a pass."""
    stats = result["stats"]
    seen = {}
    total = None
    scanned = 0
    first = 1
    overlap = []
    last_position = ""
    issue = None
    missing = []
    while True:
        count, descriptors, problem, _ = _page(
            client, result, observed, first, window
        )
        if problem:
            issue = problem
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
        if not issue and descriptors:
            # Only a bounded group proves all its language variants.
            positions = [row["PositionID"] for row, _ in descriptors]
            bounded = set(positions)
            if first != 1:
                bounded.discard(positions[0])
            if first + 100 <= count:
                bounded.discard(positions[-1])
            result["complete"].extend(sorted(bounded))
        if known_total is None or first + 100 > known_total:
            break
        overlap = [facts for _, facts in descriptors[-3:]]
        first += 97
    if missing:
        issue = f"Unresolved /search FirstItem offsets: {missing}"
    elif not issue and scanned != total:
        issue = "Incomplete youth vacancy inventory"
    if not issue:
        # A complete pass supersedes earlier observations, even if the
        # next confirmation pass is interrupted.
        result["rows"] = {}
        result["conflicts"] = []
        for identity, (descriptor, _) in seen.items():
            position = descriptor["PositionID"]
            result["rows"].setdefault(position, {})[identity] = descriptor
        result["complete"] = sorted(result["rows"])
    return known_total, seen, issue


def deadline(variants):
    """Use only an explicit application deadline, never a publication date."""
    deadlines = set()
    for row in variants:
        value = row.get("ApplicationDeadline")
        if value is None or value == "":
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            deadlines.add(date.fromisoformat(value).isoformat())
            continue
        instant = datetime.fromisoformat(value)
        if instant.tzinfo is None:
            raise ValueError("Ambiguous application closing instant")
        canonical = instant.isoformat()
        deadlines.add(canonical.replace("+00:00", "Z"))
    if len(deadlines) > 1:
        raise ValueError("Conflicting application deadlines")
    return next(iter(deadlines), None)


def closing(deadline):
    if not deadline:
        return None
    instant = datetime.fromisoformat(deadline)
    if instant.tzinfo is None:
        return datetime.combine(
            instant.date(), datetime.max.time(), data_source.LATEST_DAY
        )
    return instant


def application_variants(variants, now):
    """Separate explicitly closed and elapsed variants from active ones."""
    opened = [
        row for row in variants
        if row.get("ApplicationClosed") is not True
        and str(row.get("ApplicationStatus", "")).casefold() != "closed"
    ]
    active = []
    for row in opened:
        end = closing(deadline([row]))
        if end is None or end > now:
            active.append(row)
    return opened, active


def _reopens_or_extends(previous, current, now):
    """Accept a verified reopening or a later active deadline."""
    try:
        _, active = application_variants(current.values(), now)
        if not active:
            return False
        newer = closing(deadline(active))
        _, prior = application_variants(previous.values(), now)
        if not prior:
            return True
        if newer is None:
            return False
        older = closing(deadline(prior))
        return older is None or newer > older
    except (ValueError, TypeError, OverflowError):
        return False


def _merge_progress(result, current):
    """Preserve complete groups during an interrupted confirmation."""
    protected = set(result["complete"])
    verified = set(current["complete"]) - set(current["conflicts"])
    now = datetime.now(timezone.utc)
    for position, group in current["rows"].items():
        if position not in protected or (
            position in verified
            and _reopens_or_extends(result["rows"][position], group, now)
        ):
            result["rows"][position] = group
    result["complete"].extend(
        position for position in current["complete"]
        if position not in protected
    )
    result["conflicts"].extend(
        position for position in current["conflicts"]
        if position not in protected
    )


def get_data(api, result, window):
    """Require two consecutive matching complete inventories."""
    previous = None
    known_total = None
    for attempt in range(4):
        current = {
            "stats": result["stats"], "rows": {},
            "complete": [], "conflicts": [],
        }
        finished = False
        try:
            known_total, confirmed, issue = _frontier(
                api, current, window, known_total, {}
            )
            finished = not issue
        finally:
            if not finished:
                _merge_progress(result, current)
        if issue:
            print(f"Traversal {attempt + 1}: {issue}", flush=True)
            if attempt == 3:
                raise ValueError(issue)
            previous = None
            continue
        result.update(current)
        if previous is not None and previous.keys() == confirmed.keys():
            if all(
                facts == confirmed[key][1]
                for key, (_, facts) in previous.items()
            ):
                break
        if previous is not None:
            print("Job inventory changed between traversals", flush=True)
        previous = confirmed
    else:
        raise ValueError("No matching complete job inventories")
