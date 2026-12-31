"""Eurodesk Last Minute Markt inventory."""

from datetime import datetime, timezone
import gzip
import hashlib
from html.parser import HTMLParser
from http.client import HTTPException
import re
import ssl
import time
import urllib.parse
from urllib.error import HTTPError
from urllib.request import Request
import zlib

from common import rate_limit, timing
from common.http_access import Client, USER_AGENT
from common.robots import Blocked


SOURCE_ID = "de-rausvonzuhaus"
SOURCE_URL = "https://www.rausvonzuhaus.de/lastminute"
WEBSITE_URL = "https://www.rausvonzuhaus.de/"
LANGUAGE = "de"
PUBLISHER_COUNTRY = "DE"
PUBLISHER_TYPE = "youth-information-service"
ATTRIBUTION = "rausvonzuhaus.de / Eurodesk Deutschland (IJAB)"
_COUNTRIES = dict(
    zip(
        "Frankreich|USA|Deutschland|Südkorea|Island|Österreich|Togo|Ecuador|"
        "Indien|Uganda|Tansania|Thailand|Kambodscha|Kolumbien|"
        "Serbien|Georgien|"
        "Peru|Ghana|Südafrika|Ruanda|Großbritannien|Australien|"
        "Irland|Norwegen|"
        "Belgien|Kanada|Spanien|Rumänien|Costa Rica|Portugal|Estland|Finnland|"
        "Neuseeland|Polen|Schweiz|Kirgisistan|Dänemark|Namibia|"
        "Botswana|Vietnam|"
        "Israel|Fidschi|Dominikanische Republik|Malawi|Tschechien|Chile|"
        "Griechenland|Niederlande|Nepal|Kenia|Philippinen|Indonesien|Litauen|"
        "Italien|Kasachstan|Albanien|Brasilien|Bolivien|Mosambik|Kosovo|"
        "Bosnien und Herzegowina|Lesotho|Ungarn|Argentinien|Guatemala|Mexiko|"
        "Schweden|Japan|Sambia|Bulgarien|Madagaskar|China|Hongkong".split("|"),
        "FR US DE KR IS AT TG EC IN UG TZ TH KH CO RS GE PE GH ZA RW GB AU IE "
        "NO BE CA ES RO CR PT EE FI NZ PL CH KG DK NA BW VN IL FJ DO MW CZ CL "
        "GR NL NP KE PH ID LT IT KZ AL BR BO MZ XK BA LS "
        "HU AR GT MX SE JP ZM BG MG CN HK".split(),
        strict=True,
    )
)


class VacancyCards(HTMLParser):
    """Capture factual card elements, omitting images and copyright credits."""

    def __init__(self, document, url=SOURCE_URL, window=None, on_card=None):
        super().__init__(convert_charrefs=True)
        self.on_card = on_card
        self.window = window
        self.url = url
        self.pages = set()
        self.next_pages = set()
        self.error = None
        self.cards = []
        self.detail_links = set()
        self.card = None
        self.capture = None
        self.document_complete = False
        self.feed(document)
        self.close()
        if (
            self.card is not None
            or not self.cards
            or not self.document_complete
            or self.detail_links != {card["url"] for card in self.cards}
        ):
            self.error = self.error or "Incomplete or empty vacancy listing"

    def handle_starttag(self, tag, attributes):
        if self.window is not None:
            self.window.check()
        attributes = dict(attributes)
        classes = (attributes.get("class") or "").split()
        href = attributes.get("href") or ""
        if tag in ("a", "link"):
            relations = (attributes.get("rel") or "").lower().split()
            self.check_page(href, "next" in relations)
        if tag == "a" and "/lastminute/detail/" in href:
            self.detail_links.add(href)
        if tag == "a" and "lmm-item" in classes:
            if self.card is not None:
                self.error = "Nested vacancy card"
                self.capture = None
            self.card = {
                "url": href,
                "title": " ".join((attributes.get("data-title") or "").split()),
                "paragraphs": [],
                "programme": "",
            }
        if self.card is not None:
            if tag == "p":
                self.capture = (tag, "paragraphs", [])
            elif tag == "span" and "text-meta-head" in classes:
                self.capture = (tag, "programme", [])

    def check_page(self, href, forward):
        href = href.strip()
        if not href and not forward:
            return
        try:
            target = urllib.parse.urlsplit(urllib.parse.urljoin(self.url, href))
        except ValueError:
            if forward:
                self.error = "Unreadable vacancy next page"
            return
        path = target.path.rstrip("/")
        supported = (
            target.scheme == "https"
            and target.netloc == "www.rausvonzuhaus.de"
            and re.fullmatch(
                r"/lastminute(?:/(?:page/|seite-)?[0-9]+)?", path
            )
        )
        url = target._replace(fragment="").geturl()
        if not supported:
            if forward:
                self.error = "Unsupported vacancy next page"
            return
        query = urllib.parse.parse_qs(target.query)
        numbered = any(
            re.search(r"(?:^|\[)(?:p|page|currentpage|offset)\]?$",
                      key, re.I)
            and values[0].isdigit()
            for key, values in query.items()
        )
        if not (forward or numbered or path != "/lastminute"):
            return
        if not href or re.search(r"\s|%(?![0-9a-fA-F]{2})", href):
            self.error = "Unreadable vacancy page link"
        elif forward:
            self.next_pages.add(url)
        else:
            self.pages.add(url)

    def handle_data(self, value):
        if self.capture is not None:
            self.capture[2].append(value)

    def handle_endtag(self, tag):
        if tag == "html":
            self.document_complete = True
        if self.capture is not None and tag == self.capture[0]:
            _, field, parts = self.capture
            value = " ".join(" ".join(parts).split())
            if field == "paragraphs":
                self.card[field].append(value)
            else:
                self.card[field] = value
            self.capture = None
        if tag == "a" and self.card is not None:
            self.cards.append(self.card)
            if self.on_card is not None:
                self.on_card(self.card)
            self.card = None
            self.capture = None


def calendar_date(value):
    """Parse an explicit publisher calendar date without inventing a clock."""
    try:
        return datetime.strptime(value, "%d.%m.%Y").date()
    except ValueError as error:
        raise ValueError("Invalid vacancy calendar date") from error


def card_record(card, today):
    """Normalize a genuine vacancy, preserving reported application dates."""
    url = urllib.parse.urljoin(SOURCE_URL, card["url"])
    parsed = urllib.parse.urlsplit(url)
    identity = re.fullmatch(r"/lastminute/detail/(\d+)", parsed.path)
    paragraphs = card["paragraphs"]
    if (
        parsed.scheme != "https"
        or parsed.netloc != "www.rausvonzuhaus.de"
        or parsed.query
        or parsed.fragment
        or identity is None
        or len(paragraphs) not in (4, 5, 6)
        or not card["title"]
        or paragraphs[0] != card["title"]
        or not card["programme"]
    ):
        raise ValueError("Vacancy card structure changed")
    age = re.fullmatch(r"(\d+)-(\d+) Jahre", paragraphs[1])
    period = re.fullmatch(
        r"(\d{2}\.\d{2}\.\d{4}) bis (\d{2}\.\d{2}\.\d{4})",
        paragraphs[3],
    )
    closing = paragraphs[4] if len(paragraphs) >= 5 else ""
    deadline = None
    if closing:
        match = re.fullmatch(
            r"Bewerbungsschluss: (\d{2}\.\d{2}\.\d{4})", closing
        )
        if not match:
            raise ValueError("Unsupported application deadline")
        deadline = calendar_date(match[1])
    closed = len(paragraphs) == 6 and paragraphs[5].casefold() in (
        "geschlossen", "bewerbung geschlossen", "bewerbungsfrist abgelaufen"
    )
    if len(paragraphs) == 6 and not closed and not re.fullmatch(
        r"Noch [0-9]+ Tag(?:e)?", paragraphs[5]
    ):
        raise ValueError("Unrecognized vacancy availability")
    if age is None or period is None:
        raise ValueError("Unsupported vacancy age or date format")
    minimum, maximum = map(int, age.groups())
    age_note = ""
    if not 0 <= minimum <= maximum <= 120:
        minimum = maximum = None
        age_note = (
            "Publisher lists an inconsistent age range ("
            + paragraphs[1] + "); confirm eligibility with the provider. "
        )
    start, end = map(calendar_date, period.groups())
    conflict = start > end or (deadline and deadline > end)
    if conflict:
        age_note += "Widersprüchliche Projektdaten. Bitte prüfen. "
    programme = card["programme"]
    if "freiwilligendienst" in programme.casefold() or programme in (
        "weltwärts",
        "Workcamp",
        "Europäisches Solidaritätskorps (ESK)",
    ):
        categories = ["volunteering"]
    elif programme in (
        "Jugendbegegnung",
        "Langfristiger individueller Schüleraustausch",
        "Berufsbildung",
    ):
        categories = ["training"]
    elif programme == "Praktikum für Studierende":
        categories = ["internships"]
    elif programme == "zis-Reisestipendium":
        categories = ["scholarships"]
    else:
        raise ValueError(
            "Unsupported vacancy programme: " + programme
        )
    country = paragraphs[2].split(",", 1)[0].strip()
    if country not in _COUNTRIES:
        raise ValueError(
            "Unknown publisher host country: " + country
        )
    evidence = [
        "Public vacancy card: " + url,
        "Programme: " + programme,
        "Age: " + paragraphs[1],
        "Publisher host label: " + paragraphs[2],
        "Project dates: " + paragraphs[3],
        closing + "; closing clock and time zone unspecified"
        if closing else "No application deadline supplied",
    ]
    closing_label = closing or (
        "Bewerbung geschlossen" if closed else "Keine Bewerbungsfrist"
    )
    record = dict(
        title=card["title"],
        url=url,
        source=SOURCE_ID,
        source_url=SOURCE_URL,
        published_at=None,
        language=LANGUAGE,
        category=categories[0],
        categories=categories,
        kind="opportunity",
        tags=[programme],
        host_countries=[_COUNTRIES[country]],
        eligible_countries=[],
        publisher_country=PUBLISHER_COUNTRY,
        classification=dict(
            method="publisher-vacancy-card",
            status="classified",
            evidence=evidence,
        ),
        id=hashlib.sha256(f"{SOURCE_ID}|{identity[1]}".encode()).hexdigest()[
            :24
        ],
        source_record_id=identity[1],
        attribution=ATTRIBUTION,
        location=paragraphs[2],
        deadline=deadline.isoformat() if deadline else None,
        deadline_precision="date" if deadline else None,
        start_date=start.isoformat() if start <= end else None,
        end_date=end.isoformat() if start <= end else None,
        age_min=minimum,
        age_max=maximum,
        status=(
            "expired" if closed or (deadline and deadline < today)
            else "unknown" if conflict or not deadline or deadline == today
            else "open"
        ),
        summary=(
            f"{programme}; {paragraphs[1]}; {paragraphs[2]}. "
            f"Projekt: {paragraphs[3]}. {closing_label}. "
            f"{age_note}"
            "Nationalitätsvoraussetzungen, Kosten und Leistungen sind "
            "in der Angebotskarte nicht angegeben. Quelle: rausvonzuhaus.de."
        ),
    )
    if len(record["summary"].encode("utf-16-le")) > 1200:
        record["summary"] = (
            f"Projekt: {paragraphs[3]}. {closing_label}. "
            f"{age_note}Quelle: rausvonzuhaus.de."
        )
    return record


class AccessText(HTMLParser):
    """Read primary visible text without navigation or CAPTCHA decoration."""

    def __init__(self, document):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.parts = []
        self.title_parts = []
        self.feed(document)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        skipped = (
            tag
            in {
                "head",
                "script",
                "style",
                "noscript",
                "footer",
                "header",
                "nav",
                "aside",
                "template",
            }
            or "hidden" in attrs
            or attrs.get("aria-hidden") == "true"
            or bool(
                re.search(
                    r"display\s*:\s*none|visibility\s*:\s*hidden",
                    attrs.get("style") or "",
                    re.I,
                )
            )
            or attrs.get("role")
            in {"navigation", "contentinfo", "complementary", "banner"}
        )
        if tag not in {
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
        }:
            self.stack.append((tag, skipped))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                self.stack = self.stack[:index]
                break

    def handle_data(self, data):
        tags = [tag for tag, _ in self.stack]
        if (
            "title" in tags
            and not any(
                tag in {"body", "footer", "nav", "aside", "header", "template"}
                for tag in tags
            )
        ):
            self.title_parts.append(data)
        if not any(skipped for _, skipped in self.stack):
            self.parts.append(data)


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


class PageError(RuntimeError):
    """A local request failure that leaves other inventory pages scannable."""


class CoverageGap(RuntimeError):
    """The listing or its cards could not be verified in full."""


class Publisher(Client):
    """Apply the publisher gap to every completed request, including errors."""

    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        self.limiter.physical_gap = 180
        self.limiter.inventory_gap = 30
        self.limiter.inventory_at = 0
        timing.apply(self.limiter, *sources)
        self.limiter.retry_at = max(
            self.limiter.retry_at,
            self.limiter.inventory_at + self.limiter.physical_gap,
        )

    def _request(self, url, inventory):
        limiter = self.limiter
        request = Request(url, headers={"User-Agent": USER_AGENT})
        transient = (408, 500, 502, 503, 504)
        for attempt in range(2):
            if inventory:
                limiter.retry_at = max(
                    limiter.retry_at,
                    limiter.inventory_at + limiter.inventory_gap,
                )
            limiter.wait(inventory, timeout=90)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if isinstance(reason, ssl.SSLCertVerificationError):
                        raise RuntimeError("Publisher TLS failure") from error
                    if attempt:
                        path = urllib.parse.urlsplit(url).path
                        raise PageError(
                            f"Connection at {path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    if status == 429 and rate_limit._retry_delay(
                        headers.get("Retry-After")
                    ) is None:
                        limiter.retry_at = max(
                            limiter.retry_at, time.time() + 1800 * 2 ** min(
                                limiter.strikes, 30
                            )
                        )
                    limiter.observe(status, headers)
                    path = urllib.parse.urlsplit(url).path
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated") == "challenge":
                        raise Blocked(f"HTTP {status} challenge at {path}")
                    try:
                        body = response.read()
                        if headers.get("Content-Encoding") == "gzip":
                            body = gzip.decompress(body)
                    except (OSError, HTTPException, EOFError, zlib.error) as error:
                        if isinstance(error, ssl.SSLCertVerificationError):
                            raise RuntimeError("Publisher TLS failure") from error
                        if status == 429:
                            raise RuntimeError(
                                f"HTTP 429 at {path}: cooldown"
                            ) from error
                        if not attempt and (status == 200 or status in transient):
                            print(f"HTTP {status} read at {path}, paced retry")
                            continue
                        raise PageError(
                            f"HTTP {status} response at {path}: "
                            f"{type(error).__name__}"
                        ) from error
                visible = AccessText(body.decode("utf-8", errors="replace"))
                if re.search(
                    r"verify (?:that )?you are human|checking your browser|"
                    r"complete the (?:security check|captcha)|"
                    r"you have been blocked|access denied|request blocked|"
                    r"just a moment[.]{3}|"
                    r"please log in to continue|bitte melden sie sich an",
                    " ".join(visible.parts), re.I,
                ) or re.fullmatch(
                    r"Access denied|Forbidden|Just a moment[.]*|"
                    r"Attention required[.]*|Request blocked|"
                    r"verify (?:that )?you are human|checking your browser",
                    " ".join(visible.title_parts).strip(), re.I,
                ):
                    raise Blocked(f"HTTP {status} challenge at {path}")
                if status == 429 and attempt:
                    raise RuntimeError(f"HTTP 429 at {path}: cooldown")
                if attempt or (status != 429 and status not in transient):
                    if inventory and status != 200 and not (
                        status in (301, 302, 303, 307, 308)
                        and headers.get("Location")
                    ):
                        raise PageError(f"HTTP {status} at {path}")
                    return status, headers, body
                print(f"HTTP {status} at {path}, paced retry")
            finally:
                limiter.complete(inventory)
                now = time.time()
                if inventory:
                    limiter.inventory_at = now
                limiter.retry_at = max(
                    limiter.retry_at,
                    now + max(
                        limiter.physical_gap, limiter.robots_delay,
                        limiter.quota_interval or 0,
                    ),
                )
                print(utc_now(), timing.snapshot(limiter), flush=True)


def get_data(client, window, records, format_card):
    """Accumulate validated cards even when inventory coverage is incomplete."""
    pending = [SOURCE_URL]
    visited = set()
    next_links = {}
    cards = {}
    failure = None
    request_failure = None

    def accept(card):
        nonlocal failure
        window.check()
        try:
            key = urllib.parse.urljoin(url, card["url"])
        except ValueError:
            failure = failure or "Unreadable vacancy detail URL"
            return
        card = dict(card, url=key)
        if key in cards and cards[key] != card:
            records.pop(key, None)
            reason = "Conflicting duplicate vacancy"
            path = urllib.parse.urlsplit(key).path
            identity = re.fullmatch(r"/lastminute/detail/([0-9]+)", path)
            if identity:
                reason += f" {identity[1]}"
            print(reason, flush=True)
            failure = failure or reason
            return
        if key in cards:
            return
        cards[key] = card
        try:
            records[key] = format_card(card)
        except ValueError as error:
            path = urllib.parse.urlsplit(key).path
            print(f"Invalid vacancy at {path}", flush=True)
            failure = failure or f"Invalid vacancy at {path}: {error}"

    while pending:
        window.check()
        url = pending.pop()
        if url in visited:
            continue
        visited.add(url)
        page = None
        try:
            document, _ = client.get(url, inventory=True)
        except PageError as error:
            reason = str(error)
            request_failure = request_failure or reason
        except (UnicodeError, LookupError):
            reason = "Invalid inventory encoding"
        except ValueError:
            reason = "Invalid inventory URL or redirect"
        except RuntimeError as error:
            # The shared client also raises RuntimeError for cooldowns.
            if str(error) != "Publisher redirect limit exceeded":
                raise
            reason = str(error)
        else:
            window.check()
            try:
                page = VacancyCards(document, url, window, accept)
            except ValueError:
                failure = failure or "Unreadable vacancy listing"
                continue
            pending.extend(sorted((page.pages | page.next_pages) - visited))
            reason = page.error
            if len(page.next_pages) > 1:
                reason = "Ambiguous vacancy next page"
            elif page.next_pages:
                successor = target = next(iter(page.next_pages))
                while target in next_links:
                    target = next_links[target]
                if target == url:
                    reason = "Repeated vacancy next page"
                else:
                    next_links[url] = successor
        if reason:
            path = urllib.parse.urlsplit(url).path
            print(f"Inventory page {path}: {reason}", flush=True)
            failure = failure or f"{path}: {reason}"
        if page is not None:
            print(f"Page {len(visited)}: {len(page.cards)} cards")
    if request_failure:
        raise PageError(request_failure)
    window.check()
    if failure:
        raise CoverageGap(failure)
