"""Public IPDJ programmes, news and training sessions."""

from bisect import bisect_right
from datetime import datetime, timezone
import gzip
import hashlib
import json
from html.parser import HTMLParser
from http.client import HTTPException
import re
import time
import unicodedata
from urllib.error import HTTPError
import urllib.parse
from urllib.request import Request
import zlib
from zoneinfo import ZoneInfo

from common import http_access, timing
from common.rate_limit import CollectionStopped, _retry_delay
from common.robots import Blocked

SOURCE_ID = "pt-ipdj"
SOURCE_URL = "https://ipdj.gov.pt/candidaturas"
WEBSITE_URL = "https://ipdj.gov.pt/"
LANGUAGE = "pt"
PUBLISHER_COUNTRY = "PT"
PUBLISHER_TYPE = "public-body"
ATTRIBUTION = (
    "Instituto Português do Desporto e Juventude https://ipdj.gov.pt/ "
    "and the named programme administrators"
)


class Node:
    """Minimal HTML tree retaining official links and structural boundaries."""

    def __init__(self, tag="", attrs=()):
        self.tag = tag
        self.attrs = dict(attrs)
        self.children = []

    def text(self, exclude=()):
        if self.tag in ("script", "style") or self.tag in exclude:
            return ""
        parts = []
        for child in self.children:
            parts.append(
                child if isinstance(child, str) else child.text(exclude)
            )
        return " ".join(" ".join(parts).split())

    def walk(self):
        yield self
        for child in self.children:
            if not isinstance(child, str):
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
            class_name is None or class_name in n.attrs.get("class", "").split()
        )
    ]


def one(values, description):
    if len(values) != 1:
        raise AdapterError("Expected one " + description, "parse")
    return values[0]


class AdapterError(Exception):
    def __init__(self, message, stage="parse", status=None):
        super().__init__(message)
        self.stage, self.status = stage, status

def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )

def document_root(text, complete=True):
    if complete and not re.search(
        r"</body\s*>\s*</html\s*>\s*(?:<!--[\s\S]*?-->\s*)*$", text, re.I
    ):
        raise AdapterError("Incomplete public HTML", "parse")
    root = PublisherHTML(text).root
    title = " ".join(n.text() for n in nodes(root, "title")).lower()
    if re.match(
        r"just a moment|access denied|attention required|"
        r"checking your browser|verify you are human",
        title,
    ):
        raise Blocked("Publisher access challenge")
    return root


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


NEWS_URL = WEBSITE_URL + "noticias"
PROGRAMMES_URL = WEBSITE_URL + "programas"
MONTHS = {
    name: number
    for number, name in enumerate(
        (
            "janeiro",
            "fevereiro",
            "marco",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        ),
        1,
    )
}


def folded(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.lower())
        if not unicodedata.combining(c)
    )


def public_url(value):
    """Admit discovered public HTML routes, never forms or delegated hosts."""
    try:
        parsed = urllib.parse.urlsplit(value)
        path = urllib.parse.unquote(parsed.path)
        if (
            parsed.scheme != "https"
            or parsed.hostname != "ipdj.gov.pt"
            or parsed.username
            or parsed.password
            or parsed.port
            or parsed.query
            or ".." in path.split("/")
            or "\\" in path
            or not path.startswith("/")
            or path.startswith(("/c/", "/o/", "/group/", "/web/"))
            or re.match(r"/(?:login|logout|registo|autentic)", path, re.I)
        ):
            raise ValueError()
    except ValueError:
        raise AdapterError(
            "Unsupported official public route", "access"
        ) from None
    return urllib.parse.urlunsplit(parsed._replace(fragment=""))


def classify(title):
    value = folded(title)
    if re.search(
        r"\b(?:webinares?|seminarios?|conferencias?|cursos?|workshops?|"
        r"modulo\s+\d)\b",
        value,
    ):
        return "training"
    for pattern, category in (
        (r"voluntari|campo.s?.de.trabalho", "volunteering"),
        (r"estagio|inov contacto|pejene", "internships"),
        (r"bolsa", "scholarships"),
        (r"premio|concurso|jovens criadores", "competitions"),
        (r"apoio|financia|associa-te|arribar|instalacoes|pndpt", "grants"),
        (
            r"formacao|formar|curso|oficina|workshop|summit|academia|lideranc|"
            r"webinar|seminario|conferencia|simposio|capacitacao",
            "training",
        ),
    ):
        if re.search(pattern, value):
            return category
    return "other"


REOPENING = (
    r"(?:candidaturas|inscricoes) (?:estao |foram |ja estao )?"
    r"(?:reabertas|reabriram)|"
    r"reabertas (?:as )?(?:candidaturas|inscricoes)|"
    r"(?:reabertura de|reabriram as|novas) (?:candidaturas|inscricoes)"
)


# A superlative such as "mais alargado programa" describes the programme.
AMENDMENT = (
    r"\b(?:prorrogad[oa]s?|prorroga(?:cao)?|"
    r"(?!(?<=mais )alargados? programas?\b)alargad[oa]s?|"
    r"novo prazo|prazo revisto)\b"
)

QUALIFIED_OPENING = (
    r"(?:candidaturas|inscricoes) (?:ao programa|para) "
    r"[^.!?;]{1,100}?,? (?:encontram-se|estao) abertas"
)


def application_dates(
    text, context_year=None, published=None, *, title="", diagnostics=None
):
    """Resolve only application dates, using the edition before news context."""
    heading = folded(title).rstrip(".")
    value = re.sub(r"(?<=\d)\.(?=[ªº])", "", folded(text))
    if heading:
        # Ignore copies of the headline in navigation, even when the
        # publication date is supplied by metadata instead of visible text.
        header, marker, body = value.partition("publicada a ")
        if re.search(AMENDMENT, heading):
            copies = r"(?<!\w)" + re.escape(heading) + r"(?!\w)"
            if marker:
                header = re.sub(copies, ". ", header)
                value = header + marker + body
            else:
                value = re.sub(
                    r"^(?:(?:inicio noticias|noticias|" + re.escape(heading)
                    + r")\s+)+", "", value
                )
        value = heading + ". " + value
    value = re.sub(
        r"\bpublicada a (?:\d{1,2} (?:de )?[a-z]+ (?:de )?20\d{2}"
        r"|\d{1,2}/\d{1,2}/20\d{2})\b[.:]?",
        "", value,
    )
    start = 0
    for reopening in re.finditer(rf"\b(?:{REOPENING})\b", value):
        start = reopening.start()
    value = value[start:]
    if start:
        heading = ""
    # Record the signal before date parsing can reject an invalid window.
    # Project execution and geographic scope do not amend applications.
    execution = r"prazos? (?:de|para a) execucao(?: dos? projetos?)?"
    changes = []
    execution_changes = set()
    for change in re.finditer(AMENDMENT, value):
        before = value[:change.start()]
        # A single predicate can extend both applications and execution.
        joint = re.search(
            rf"\b(?:candidaturas|inscricoes) e (?:o|os) {execution} "
            r"(?:foram|sao) $", before
        )
        execution_subject = re.search(
            rf"\b{execution} (?:foi|foram|e|sao) $", before
        )
        execution_object = re.match(
            rf"(?:prorrogad[oa]s? (?:o|os) {execution}|"
            rf"prorrogacao (?:do|dos) {execution})\b",
            value[change.start():],
        )
        if (execution_subject and not joint) or execution_object:
            execution_changes.add(change.start())
        elif not re.match(
            r"alargad[oa]s? (?:a |ao |para )?(?:todo o )?"
            r"(?:territorio|pais|ambito geografico)\b",
            value[change.start():],
        ):
            changes.append(change)
    if diagnostics is not None:
        diagnostics["application_changes"] = len(changes)
        diagnostics["body_changes"] = sum(
            change.start() >= len(heading) for change in changes
        )
    closings = set()
    pattern = (
        r"(?:(?:candidaturas|inscricoes)\s+"
        r"(?:(?:estao|encontram-se)\s+)?(?:abertas\s*)?"
        r"(?:(?:estao a )?decorre[m]?\s+(?:aqui\s+)?|(?:podem|devem) ser "
        r"(?:apresentadas|formalizadas)\s+)?"
        r",?\s*(?:ate|terminam(?:\s+em)?|encerram(?:\s+em)?)"
        r"|candidaturas\s+para atribuicao de bolsas\s+ate"
        r"|candidaturas\s+podem ser realizadas "
        r"aqui\s*,\s*de\s+\d{1,2}\s+de\s+[a-z]+\s+a"
        r"|periodo de "
        r"candidaturas?\s*(?:\d{4}(?:-\d{4})?)?\s*:\s*decorreu\s+ate"
        r"|prazo(?:\s+limite)?\s+(?:de|para)\s+(?:candidaturas?|inscric(?:ao|"
        r"oes))"
        r"\s+(?:termina(?:\s+em)?|encerra(?:\s+em)?|ate)"
        r"|(?:candidaturas|inscricoes)\s+(?:decorrem|estao abertas)\s+de\s+"
        r"\d{1,2}(?:\s+de\s+[a-z]+(?:\s+de\s+\d{4})?)?\s+(?:a|ate))\s+"
        r"(?:(?:ao\s+)?(?:proximo\s+)?dia\s+)?"
        r"(?:as\s+\d{1,2}[h:]\d{2}\s+(?:de|do dia)\s+)?"
        r"(\d{1,2})(?:\s+de\s+|/)([a-z]+|\d{1,2})"
        r"(?:(?:\s+de\s+|/)(\d{4}))?"
    )
    matches = list(re.finditer(pattern, value))
    # A date range qualifies only when its predicate explicitly opens
    # applications.
    reverse = (
        r"de\s+\d{1,2}(?:\s+de\s+[a-z]+)?\s+a\s+"
        r"(\d{1,2})\s+de\s+([a-z]+)(?:\s+de\s+(\d{4}))?\s*,\s*"
        r"(?:(?:estao abertas|decorre o periodo de)\s+)?(?:as\s+)?candidaturas"
    )
    matches.extend(re.finditer(reverse, value))
    date_end = r"(\d{1,2})\s+de\s+([a-z]+)(?:\s+de\s+(\d{4}))?"
    date_start = r"\d{1,2}(?:\s+de\s+[a-z]+(?:\s+de\s+\d{4})?)?"
    until_prefix = r"ate (?:ao dia |dia |ao proximo dia )?"
    until = until_prefix + date_end
    # Extension headlines sometimes omit the connector before the month.
    extension_date = (
        until_prefix + r"(\d{1,2})\s+(?:de\s+)?([a-z]+)(?:\s+de\s+(\d{4}))?"
    )
    # Keep project schedules outside application qualifiers.
    qualifier = (
        r"(?:(?!\b(?:que|execucao|decorrem|decorre|decorrera|"
        r"calendario|realizacao|duracao)\b|"
        r"(?:,\s*|\bcom\s+)(?:com\s+)?(?:atividades?|acoes|sessoes?)\b|"
        r"\be\s+(?:as?\s+|os?\s+)?(?:atividades?|acoes|sessoes?|"
        r"projetos?|eventos?)\s+(?:decorrem|decorre|decorrera|ate)\b)"
        r"[^.!?;]){0,180}?"
    )
    # A numbered device or programme label may contain a decimal point.
    label = qualifier + r'(?:\d+\.\d+(?: (?:«[^»]+»|"[^"]+"))?)?'
    for expression in (
        r"\bprorrogado (?:o )?prazo para apresentacao de candidaturas"
        r"[^.!?;]{0,100}?\s+" + until,
        r"\b(?:prorrogacao de candidaturas|prazo para apresentacao de "
        r"candidaturas [^.!?;]{0,110}?foi prorrogado) " + until,
        r"\b(?:periodo|prazo)(?: anual)? de candidaturas [^.!?;]{0,220}?"
        r"foi prorrogado " + until,
        r"\bfoi prorrogado " + until
        + r"(?=\s+o (?:prazo|periodo)(?: anual)? de candidaturas\b)",
        r"\b(?:candidaturas|inscricoes) [^.!?;]{0,100}?"
        r"foram prorrogadas " + until,
        r"\bperiodo de candidaturas vai decorrer " + until,
        r"\b(?:candidaturas|inscricoes) podem ser (?:apresentadas|submetidas) de "
        + date_start + r" (?:a|ate) " + date_end,
        r"\b(?:candidaturas|inscricoes) (?:para [^.!?;]{1,90}?,? )?"
        r"(?:estao )?abertas (?:entre|de) " + date_start + r" (?:e|a) " + date_end,
        r"\b(?:candidaturas|inscricoes) [^.!?;]{0,100}?estao abertas "
        r"a partir de (?:dia )?" + date_start + r" e terminam a " + date_end,
        r"\babriu candidaturas (?:a nivel nacional,? )?de "
        + date_start + r",? a " + date_end,
        r"\bprazo (?:foi |e )?(?:prorrogado|alargado) " + until,
        r"\b(?:prazo (?:de|da|das|para as) candidaturas|candidaturas)"
        r"[^.!?;]{0,100} (?:foi |foram )?(?:alargad[oa]s?|prorrogad[oa]s?) "
        + until,
        r"\bnovo prazo (?:de candidaturas )?(?:termina |decorre )?" + until,
        r"\b(?:candidaturas|inscricoes),?\s+no periodo de "
        r"\d{1,2}(?: de [a-z]+)? a " + date_end,
        r"\bprazo de submissao(?: de candidaturas)?"
        r"(?: a [^.!?;]{1,90})? decorre de "
        r"\d{1,2}(?: de [a-z]+)? a " + date_end,
        r"\bperiodo de candidaturas (?:ira decorrer|decorre) " + until,
        r"\bcandidaturas (?:a financiamento|ao apoio financeiro"
        r"(?: a planos de formacao[^.!?;]{0,60})?)"
        r" podem ser (?:apresentadas|submetidas) " + until,
        r"\bpodem concorrer,?\s+" + until,
        r"\binscreva-se (?:aqui )?" + until,
        until + r" (?:foi possivel submeter candidaturas|podem candidatar-se|"
        r"decorre o periodo de candidaturas|podem ser remetidos ao ipdj)\b",
        r"\b(?:prorroga processo de candidaturas"
        r" [^.!?;]{1,100}|prorrogado prazo para concorrer [^.!?;]{1,100}) "
        + until,
        rf"\b{QUALIFIED_OPENING} " + until,
        r"\bprorroga (?:o prazo (?:de|das) |(?:a )?fase de |as )?"
        r"candidaturas(?: (?:para|por) " + label + r",?)? " + extension_date,
        r"\bprorrogado (?:o )?prazo de candidaturas (?:para|a) "
        + qualifier + r",? " + extension_date,
        r"\bprorrogacao (?:do prazo (?:de|para)|das) candidaturas"
        r"(?: " + qualifier + r",)? " + extension_date,
        r"\bprazo para (?:entidades )?promotor[ae]s "
        + qualifier + r" alargado " + until,
        r"\bcandidaturas para entidades (?:promotoras|organizadoras) " + until,
        r"\b(?:candidaturas|inscricoes) (?:estao |encontram-se )?abertas "
        r"para (?:o|a) (?:proxim[oa]|nov[oa]) (?:ciclo|edicao) " + until,
        r"\bentidades (?:promotoras|organizadoras) podem apresentar "
        r"a (?:sua )?candidatura " + until,
        r"\bcandidaturas para entidades organizadoras decorrem "
        r"\d{1,2} de [a-z]+ a " + date_end,
        r"\bcandidate [^.!?;]{1,100} a estes premios,\s+" + until,
        r"\b(?:propostas podem ser apresentadas|podem agora apresentar "
        r"propostas para organizacao)(?: por [^.!?;]{1,90})?\s+" + until,
        r"\bcandidaturas podem ser apresentadas,? a partir do dia "
        + date_start + r" e " + until,
        rf"\b(?:{REOPENING}),?\s+" + until,
        r"\bcandidaturas (?:abertas )?(?:ao|para o) programa "
        r"[\w ]{0,120}?\b20\d{2}\+?\s+" + until,
        r"\bcandidaturas abertas para a edicao (?:de )?20\d{2} "
        r"[\w ]{0,120}?\s+" + until,
        r"\b(?:candidaturas|inscricoes) (?:[a-z]+ )?"
        r"prorrogad[oa]s?\s+" + until,
        r"\b(?:prorrogad[oa]s?|candidaturas abertas),?\s+" + until
        + r"(?=, [^.!?;]{0,90}\bcandidaturas\b|,? aos? )",
        until + r", [^.!?;]{0,150}\bpodem apresentar a candidatura\b",
    ):
        matches.extend(re.finditer(expression, value))
    # The usual annual window can intervene between the application period
    # and its extension. Only use the revised date for that same intake.
    annual = (
        r", que decorre anualmente entre " + date_start + r" e "
        + date_start + r", foi prorrogado " + until
    )
    matches.extend(
        re.finditer(
            r"\b(?:periodo|prazo)(?: anual)? de candidaturas" + qualifier + annual,
            value,
        )
    )
    matches.extend(
        re.finditer(
            r"(?:candidaturas|inscricoes)"
            + qualifier
            + r"\s+(?:decorrem|decorre|decorrera)\s+(?:entre|de)\s+"
            + date_start
            + r"\s+(?:e|a)\s+"
            + date_end,
            value,
        )
    )
    matches.extend(
        re.finditer(
            r"(?:periodo de inscricoes)"
            + qualifier
            + r", que decorre entre\s+"
            + date_start
            + r"\s+e\s+"
            + date_end,
            value,
        )
    )
    matches.extend(
        re.finditer(
            r"(?:candidaturas|inscricoes)"
            + qualifier
            + r"\s+(?:foi|foram) prorrogad[oa]s?\s+ate\s+"
            + r"(?:(?:ao\s+)?(?:proximo\s+)?dia\s+)?"
            + date_end,
            value,
        )
    )
    matches.extend(
        re.finditer(
            r"estao abertas,\s+ate\s+(?:(?:ao\s+)?(?:proximo\s+)?dia\s+)?"
            + date_end
            + r",\s+as candidaturas",
            value,
        )
    )
    # An announced new date belongs to the advertised intake only when
    # the heading itself identifies an application extension.
    if re.search(r"\bprorrogacao das candidaturas\b", heading):
        matches.extend(re.finditer(
            r"\bnova data\s*\|\s*" + date_end, value
        ))
    # A broad application qualifier can reach a second predicate in the
    # same sentence. Its project date belongs only to that predicate.
    matches = [
        match for match in matches
        if not any(match.start() <= pos < match.end() for pos in execution_changes)
    ]
    amendments = set()
    if diagnostics is not None:
        diagnostics["matches"] = len(matches)
    # An undated application extension heading can introduce a revised
    # submission date in the body, including a proposal for an intake.
    extension_heading = re.search(
        r"\b(?:prorrogado (?:o )?prazo de candidaturas|"
        r"candidaturas [^.!?;]{0,150}prorrogadas)\b", heading
    )
    if diagnostics is not None and context_year:
        diagnostics["edition"] = context_year
    dated_extension_heading = False
    resolved_changes = []
    explicit_years = {}
    for match in matches:
        day, month, year = match.groups()
        if year:
            number = int(month) if month.isdigit() else MONTHS.get(month)
            explicit_years.setdefault((int(day), number), set()).add(year)
    for match in matches:
        extension = re.match(
            r",?\s+(?:agora )?prorrogad[oa]s?\s+" + until,
            value[match.end():],
        )
        # A dated application period can complete an extension headline.
        announced = match.start() > len(heading) and (
            re.search(r"\bprorroga (?:as )?candidaturas\b", heading)
            and match[0].startswith("periodo de candidaturas vai decorrer ")
            or extension_heading
            and match[0].startswith((
                "propostas podem ser apresentadas",
                "podem agora apresentar propostas para organizacao",
                "candidaturas podem ser apresentadas",
                "candidaturas decorrem ate",
            ))
        )
        day, month, year = match.groups()
        try:
            number = int(month) if month.isdigit() else MONTHS[month]
            years = explicit_years.get((int(day), number), set())
            if not year and len(years) == 1:
                year = next(iter(years))
                if match.end() <= len(heading):
                    # A dated body can establish a cross-year intake. Reject
                    # a different edition or a year outside that intake.
                    if context_year and int(context_year) != int(year):
                        # The intake may close before the advertised edition
                        # when the same application window names that edition.
                        if int(context_year) != int(year) + 1 or not any(
                            other.start() > len(heading)
                            and other.groups() == (day, month, year)
                            and re.search(
                                rf"\bedicao (?:de )?{context_year}\b", other[0]
                            )
                            for other in matches
                        ):
                            return set()
                    if published and int(year) - int(published[:4]) not in (0, 1):
                        return set()
            if not year and context_year and published:
                # An edition may follow its intake. A dated application
                # reference can settle the conflict, an edition alone cannot.
                rollover = published[5:7] == "12" and number == 1
                if (
                    extension_heading and number == 1
                    and int(published[5:7]) > number
                    and int(context_year) == int(published[:4]) + 1
                    and context_year in heading
                    and announced
                ):
                    rollover = True
                if published[5:7] == "12" and re.search(
                    r"\b(?:de|entre) \d{1,2} de janeiro (?:a|e) \d{1,2} de fevereiro\b",
                    match[0],
                ):
                    rollover = True
                if int(context_year) != int(published[:4]) + rollover:
                    if diagnostics is not None:
                        diagnostics["reason"] = "year conflict"
                    return set()
            year = year or context_year
            if not year and published:
                # Only infer a rollover across the turn of the year.
                year = published[:4]
                if published[5:7] == "12" and number == 1:
                    year = str(int(year) + 1)
                elif number < int(published[5:7]):
                    return set()
            if not year:
                return set()
            closing = datetime(int(year), number, int(day)).date()
            opening = re.search(
                r"\ba partir do dia " + date_end + r" e ate\b", match[0]
            )
            if opening:
                day, month, start_year = opening.groups()
                start_month = MONTHS[month]
                if not start_year:
                    start_year = closing.year
                    if start_month == 12 and closing.month == 1:
                        start_year -= 1
                if datetime(int(start_year), start_month, int(day)).date() > closing:
                    if diagnostics is not None:
                        diagnostics["reason"] = "reversed window"
                    return set()
        except (ValueError, KeyError):
            return set()
        if extension:
            day, month, replacement_year = extension.groups()
            try:
                replacement = datetime(
                    int(replacement_year or year), MONTHS[month], int(day)
                ).date()
            except (ValueError, KeyError):
                replacement = None
            if not replacement or replacement < closing:
                return set()
            closing = replacement
        # Check the effective date, since an inline extension may repeat
        # an already elapsed original deadline. An intake may precede its
        # advertised edition by one year.
        if announced and (
            (published and closing < datetime.fromisoformat(published).date())
            or (context_year and int(context_year) - closing.year not in (0, 1))
        ):
            if diagnostics is not None:
                diagnostics["reason"] = "extension outside intake"
            return set()
        active_extension = match[0].startswith("prorroga ")
        if active_extension and match.end() <= len(heading):
            dated_extension_heading = True
        if extension or announced or active_extension or (
            re.search(AMENDMENT, match[0]) or match[0].startswith("nova data")
        ):
            amendments.add(closing.isoformat())
            end = match.end() + (extension.end() if extension else 0)
            resolved_changes.append((match.start(), end))
        closings.add(closing.isoformat())
    if diagnostics is not None:
        dates = ",".join(sorted(closings)[:3]) or "none"
        diagnostics["dates"] = dates
        diagnostics["amendments"] = len(amendments)
    if re.search(AMENDMENT, value):
        # A heading may introduce the revised date in the body without
        # repeating the word for extension in that sentence.
        if (
            re.search(r"\bprorrogado (?:o )?prazo para apresentacao de "
                      r"candidaturas\b", heading)
            and len(closings) == 1
            and not re.search(AMENDMENT, value[len(heading):])
            and not re.search(r"\d{1,2} de [a-z]+", heading)
        ):
            return closings
        # A bare heading can announce the same change as the dated body.
        bare_heading = re.match(
            r"^(?:as )?(candidaturas|inscricoes) "
            r"(?:foram )?(prorrogadas|alargadas)\.\s+", value
        )
        for change in changes:
            if not any(a <= change.start() < b for a, b in resolved_changes):
                # An undated restatement of the headline's application
                # extension does not supersede its explicit closing date.
                if (
                    dated_extension_heading
                    and len(closings) == len(amendments) == 1
                    and re.match(
                        r"(?:alargado|prorrogado) o prazo de candidaturas\b"
                        r"(?: a (?:\d+ª )?edicao(?: d[oa] [^.!?;\d]+)?)?"
                        r"(?:[.!?;]|$)",
                        value[change.start():],
                    )
                ):
                    continue
                if (
                    len(closings) == len(amendments) == 1
                    and change.start() < len(heading)
                    and re.search(
                        r"\b(?:candidaturas|inscricoes|prazo para concorrer)\b",
                        heading,
                    )
                    and not re.search(r"\d{1,2} de [a-z]+", heading)
                    and any(a > len(heading) for a, _ in resolved_changes)
                ):
                    continue
                if (
                    bare_heading and change.start() == bare_heading.start(2)
                    and len(closings) == len(amendments) == 1
                    and any(
                        value[bare_heading.end():a] in ("", "as ")
                        and re.match(
                            rf"{bare_heading[1]} (?:foram )?{bare_heading[2]}\s+ate\b",
                            value[a:b],
                        )
                        for a, b in resolved_changes
                    )
                ):
                    continue
                if diagnostics is not None:
                    diagnostics["reason"] = "unmatched amendment"
                return set()
        if len(amendments) == 1 and len(closings) == 2:
            original = next(iter(closings - amendments))
            if original < next(iter(amendments)) and re.search(
                r"\b(?:inicialmente|prazo anterior|prazo original|"
                r"novo prazo|o prazo (?:foi |e )?(?:prorrogado|alargado))\b", value
            ):
                return amendments
    return closings


def application_deadline(
    text, context_year=None, published=None, *, title="", diagnostics=None
):
    closings = application_dates(
        text, context_year, published, title=title, diagnostics=diagnostics
    )
    return next(iter(closings)) if len(closings) == 1 else None


def amendment_diagnostic(details):
    """Report only parsed timing facts, never the source text."""
    return "unresolved application amendment: " + " ".join(
        f"{key}={value}" for key, value in details.items()
    )


def material_facts(text):
    """Extract funding and entry conditions beyond the introduction."""
    normalized = folded(text)
    facts = []
    patterns = (
        (
            "Published funding: ",
            r"\d[\d., ]*\s*(?:eur\b|€|euros?\b)|financiamento|dotacao",
        ),
        (
            "Published eligibility: ",
            r"destinatarios|beneficiarios|podem candidatar|idades?\s|ensino "
            r"basico|requisitos|criterios de selecao|direitos dos|residencia|"
            r"experiencia|qualquer jovem|independentemente|\d+ (?:a|aos) \d+ "
            r"anos",
        ),
    )
    for label, pattern in patterns:
        for match in re.finditer(pattern, normalized):
            excerpt = text[
                max(0, match.start() - 100) : match.end() + 180
            ].strip()
            fact = label + excerpt
            if fact not in facts:
                facts.append(fact)
    return facts


def article_content(root, url):
    articles = nodes(root, "article")
    content = articles or nodes(root, "main")
    main = one(content, f"content at {url}")
    title = one(nodes(main, "h1"), "article title").text()
    return title, [main]


def publication_date(value):
    """Keep the publisher's date or a timezone-qualified instant."""
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value)
    except ValueError:
        return None
    if stamp.tzinfo:
        return stamp.isoformat()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    return None


def concluded_report(record, title, body, year, published):
    """Distinguish a result or recap from a new invitation in the same news."""
    heading = folded(title)
    report = re.search(
        r"^(?:balanco|resultados|vencedores|entrega)\b|"
        r"\b(?:foram distingu(?:idos|idas)|foram premiad[oa]s|"
        r"resultados(?: definitivos)? (?:das candidaturas|"
        r"da (?:[\w.]+ )?edicao)"
        r"|resultados (?:de )?20\d{2}|vencedor(?:es)? (?:na|da|dos|do|das)"
        r"|projetos vencedores|eleicao da mesa|eleita a mesa|mesa eleita"
        r"|acolheu a cerimonia de entrega|promoveu,? [^.!?;]{0,80}acao de formacao)\b",
        heading,
    ) or re.search(
        r"\b(?:encontra-se concluida a (?:\d+\.?ª|[ivxlc]+) edicao"
        r"|(?:ja )?foram apurados os textos premiados"
        r"|foi apurado o trabalho vencedor|(?:teve lugar|realizou-se)"
        r" [^.!?;]{0,160}reuniao de eleicao"
        r"|decorreu no passado [^.!?;]{0,160}sessao regional de escolha)\b",
        body,
    ) or (
        "apresentacao dos resultados" in heading
        and re.search(r"\bfoi o vencedor dos\b", body)
        and re.search(r"\bdecorreu no passado\b", body)
    )
    if not report:
        return False
    # Background eligibility, totals and previous winners are not invitations.
    notice = heading + ". " + body
    invitations = list(re.finditer(
        rf"\b(?:(?P<opening>{REOPENING}|{QUALIFIED_OPENING}|(?:candidaturas|inscricoes) "
        r"(?:abertas|ate|decorrem|(?:estao|encontram-se) abertas|a decorrer)"
        r"|(?:prazo|periodo) de candidaturas (?:foi |e )?(?:prorrogado|alargado)"
        r"|(?:candidaturas|inscricoes) (?:foram )?(?:prorrogadas|alargadas)"
        r"|abertura (?:de|das) candidaturas|abertas (?:as )?candidaturas"
        r"|novo prazo|(?:nova|proxima) edicao [^.!?;]{0,80}(?:candidaturas|inscricoes))"
        r"|(?:candidaturas|inscricoes) podem ser (?:apresentadas|submetidas)"
        r"|(?:podem|pode|para) (?:candidatar-se|concorrer|inscrever-se)"
        r"|inscreva-se|candidate-se|concorra|participe)\b",
        notice,
    ))
    if not invitations:
        return True
    # Keep the whole parser's decision for a single intake, including
    # conflicting dates and inline amendments. Only isolate a new round.
    for match in invitations:
        if not match["opening"] or match.start() <= len(heading):
            continue
        intake = notice[match.start():]
        if re.search(
            r"^[^.!?;]*\b(?:nov[oa]|proxim[oa]) "
            r"(?:edicao|ciclo|fase|periodo|ronda)\b", intake
        ):
            record["deadline"] = application_deadline(intake, year, published)
    return False


def parse_detail(root, url, published=None):
    canonical = [
        link.attrs["href"]
        for link in nodes(root, "link")
        if "canonical" in link.attrs.get("rel", "").split()
        and link.attrs.get("href")
    ]
    if canonical:
        url = public_url(
            urllib.parse.urljoin(url, one(canonical, "canonical URL"))
        )
    programme = "/noticias/" not in url
    title, blocks = article_content(root, url)
    dates = {
        publication_date(node.attrs.get("content"))
        for node in nodes(root, "meta")
        if node.attrs.get("property") == "article:published_time"
    }
    dates.update(
        publication_date(node.attrs.get("datetime"))
        for node in nodes(root, "time")
        if node.attrs.get("itemprop") == "datePublished"
    )
    dates.discard(None)
    if len(dates) == 1:
        published = dates.pop()
    text = " ".join(block.text() for block in blocks)
    if not title or not text:
        raise AdapterError("Incomplete official detail: " + url, "parse")
    value = folded(text)
    if not published and not programme:
        # The article also prints its publication date in Portuguese.
        labels = set(re.findall(
            r"\bpublicada a (\d{1,2}) (?:de )?([a-z]+) (?:de )?(20\d{2})\b",
            value,
        ))
        if len(labels) == 1:
            day, month, year = labels.pop()
            if month in MONTHS:
                published = publication_date(
                    f"{year}-{MONTHS[month]:02d}-{int(day):02d}"
                )
    # Require an applicant/participant offer; a navigation label is
    # insufficient.
    if not re.search(
        r"candidatur|candidatar\b|inscric|inscrev|participar\b|participe\b|"
        r"destinatari|beneficiari|requerer\b|destina-se|destinam-se|aberto ao "
        r"publico|sao destinadas|podem usufruir|promove, no proximo|junte-se a "
        r"nos|podem dirigir as suas sugestoes|aceda aqui ao programa do evento",
        value,
    ) and not (
        programme
        and re.search(
            r"apoio formativo|bolsas individuais|apoio ao empreendedorismo|"
            r"formacao destinado",
            value,
        )
    ):
        return None
    category = classify(title)
    if category == "other":
        category = classify(
            " ".join(n.text() for b in blocks for n in nodes(b, "h2"))
        )
    kind = "programme-overview" if programme else "opportunity"
    if category == "grants" and re.search(
        r"associac|entidades|organizac|municip", value
    ):
        kind = "institutional-grant"
    record = make_record(
        title,
        url,
        [category],
        kind=kind,
        published_at=published,
        method="publisher-html",
        evidence=[ATTRIBUTION, "Live official content: " + url]
        + material_facts(text),
    )
    paragraphs = [
        n.text() for b in blocks for n in nodes(b, "p") if len(n.text()) > 60
    ]
    summary = " ".join(paragraphs[:2]) or text
    record["summary"] = (
        summary[:480].rsplit(" ", 1)[0] if len(summary) > 480 else summary
    )
    record["summary_language"] = LANGUAGE
    year = edition_year(title, offer_units(blocks))
    # Keep the heading once and compare it with the first substantive
    # paragraph, retaining later amendments and conflicting dates.
    body = " ".join(
        block.text(exclude=("h1", "nav")) for block in blocks
    )
    body = folded(body).strip()
    notice = title.rstrip(".") + ". " + body
    diagnostics = {}
    record["deadline"] = application_deadline(
        body, year, published, title=title, diagnostics=diagnostics
    )
    if not programme and re.search(AMENDMENT, folded(title)):
        former = re.search(
            r"\binicialmente previsto para o dia (\d{1,2}) de ([a-z]+)\b", value
        )
        if former and former[2] in MONTHS:
            record["_former_day"] = (
                f"{MONTHS[former[2]]:02d}-{int(former[1]):02d}"
            )
    today = datetime.now(ZoneInfo("Europe/Lisbon")).date().isoformat()
    concluded_round = (
        not programme
        and concluded_report(record, title, body, year, published)
    )
    if concluded_round or closed(
        folded(notice), today, record["deadline"]
    ):
        record["status"] = "expired"
        if record["deadline"] and "premios" in folded(title):
            record["_closed"] = True
    elif record["deadline"] and record["deadline"] < today:
        record["status"] = "expired"
    elif not record["deadline"]:
        completion = completed_event(title, value, today, year, published)
        if completion:
            record["status"] = "expired"
            record["_completed"] = completion
        elif re.search(AMENDMENT, folded(notice)):
            record["_ambiguity"] = amendment_diagnostic(diagnostics)
    # Publication and event dates are not application deadlines.
    return record


def offer_units(blocks):
    """Flatten prose boundaries without repeating nested list/paragraph text."""
    result = []
    for block in blocks:
        for node in block.walk():
            if node.tag in ("p", "h2", "h3", "h4") or (
                node.tag == "li"
                and not nodes(node, "p")
                and len(nodes(node, "li")) == 1
            ):
                if node.text() and not folded(node.text()).startswith(
                    "atualizado em:"
                ):
                    result.append((node.tag, node.text()))
    return result


def edition_year(title, units):
    years = set(re.findall(r"\b20\d{2}\b", title))
    if not years:
        text = " ".join(value for _, value in units)
        years = set(re.findall(r"\bedicao (?:de )?(20\d{2})\b", folded(text)))
    return next(iter(years)) if len(years) == 1 else None


def section_marker(text):
    value = folded(text)
    if value.startswith("webinar ") and ":" in value and len(text) <= 240:
        if "papel dos municipios" in value:
            return "municipalities", text
        if "papel dos clubes e associacoes" in value:
            return "clubs-associations", text
        return re.sub(r"\W+", "-", value).strip("-"), text
    module = re.match(r"modulo\s+(\d+)\s*[-–]\s*(.+)", value)
    if module:
        key = "module-" + module[1]
        for pattern, legacy in (
            ("enraizar a mudanca", "enraizar-mudanca"),
            ("orientacao sexual", "oiec"),
            ("mutilacao genital", "fgm"),
        ):
            if pattern in module[2]:
                key = legacy
        return key, text
    if value.startswith("premio boas praticas | associativismo "):
        audience = value.split(" | ", 1)[1]
        key = {
            "associativismo juvenil": "youth-associations",
            "associativismo estudantil": (
                "higher-education-student-associations"
            ),
        }.get(audience, re.sub(r"\W+", "-", audience).strip("-"))
        # Some list items contain the explanatory paragraph in the same element.
        if "associativismo juvenil" in audience:
            key = "youth-associations"
        elif "associativismo estudantil" in audience:
            key = "higher-education-student-associations"
        return key, text.split(" Reconhece", 1)[0]
    if len(text) <= 240 and (
        value.startswith("programa de apoio")
        or re.match(r"PA[A-Z]+\s*\|", text)
    ):
        code = re.search(r"\b(PA[A-Z]+)\b", text)
        if code:
            return code[1].lower(), text.split(" – ", 1)[0]
    return None


def split_offers(root, record):
    """Split independently selectable modules, regions and funding tracks."""
    _, blocks = article_content(root, record["url"])
    units = offer_units(blocks)
    year = edition_year(record["title"], units)
    independent_modules = re.search(
        r"inscricao nao e obrigatoria para todos os modulos|inscrever-se nas "
        r"sessoes",
        folded(" ".join(text for _, text in units)),
    )
    common, sections = [], {}
    current = None
    pending_date = ""
    for tag, text in units:
        if tag in ("h3", "h4") and re.match(r"\d{1,2} de [^|]+\|", text):
            pending_date = text
            continue
        marker = section_marker(text)
        if folded(text).startswith("modulo ") and not independent_modules:
            marker = None
        if marker:
            key, label = marker
            current = sections.setdefault(key, {"label": label, "facts": []})
            if pending_date:
                current["facts"].append(pending_date)
                pending_date = ""
            current["facts"].append(text)
        elif folded(text) in (
            "premios por regiao",
            "premios por regiao:",
            "como candidatar-se",
            "divulgacao dos vencedores",
        ):
            current = None
            common.append(text)
        elif current is not None:
            current["facts"].append(text)
        else:
            common.append(text)
    value = folded(record["title"])
    if value == "namorar com fair play":
        common, sections = [], {}
        current = None
        edition = None
        for tag, text in units:
            label = folded(text)
            if label == "modalidade 1":
                current = sections.setdefault(
                    "entidades", {"label": "Entidades", "facts": []}
                )
            elif label == "inscricoes":
                current = sections.setdefault(
                    "voluntariado", {"label": "Voluntariado", "facts": []}
                )
            elif label == "modalidade 2":
                current = None
            elif label == "financiamento da modalidade 1":
                current = sections.get("entidades")
            elif label == "mais informacoes":
                current = None
            elif current is not None:
                current["facts"].append(text)
                if "candidaturas" in label:
                    years = set(re.findall(r"\b20\d{2}\b", text))
                    if len(years) == 1:
                        edition = years.pop()
            else:
                common.append(text)
        if edition:
            for key, section in sections.items():
                section["legacy"] = (
                    "Namorar com Fair Play — "
                    + key
                    + " — "
                    + edition
                    + "::::::::"
                )
    if "apoio financeiro" in value and "desporto federado" in value:
        common, sections, current = [], {}, None
        for tag, text in units:
            if tag == "h3":
                key = re.sub(r"\W+", "-", folded(text)).strip("-")
                current = sections.setdefault(key, {"label": text, "facts": []})
            elif current is None:
                common.append(text)
            else:
                current["facts"].append(text)
        for section in sections.values():
            facts = " ".join(section["facts"])
            edition = re.search(
                r"período de candidatura\s+(\d{4}(?:-\d{4})?)", facts, re.I
            )
            label = folded(section["label"])
            legacy = None
            if edition and label == "atividades regulares":
                legacy = (
                    "Apoio à atividade regular das federações — " + edition[1]
                )
            elif (
                edition
                and label == "organizacao de eventos desportivos internacionais"
            ):
                legacy = (
                    "Apoio à organização de eventos desportivos internacionais "
                    "— "
                    + edition[1]
                )
            elif (
                edition
                and label == "deslocacoes de e para as regioes autonomas"
            ):
                legacy = "Deslocações às Regiões Autónomas — época " + edition[
                    1
                ].replace("-", "/")
            if legacy:
                section["legacy"] = legacy + "::::::::"
    if not sections and "academias" in value and "regionais" in value:
        common = []
        for tag, paragraph in units:
            if tag != "p":
                continue
            current = None
            date = re.search(r"No dia \d{1,2} de \w+", paragraph)
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                match = re.search(
                    r"sessão(?: regional)? (?:do|de|da) ([^,.]+?)"
                    r"(?= (?:realiza|acontece)|,)",
                    sentence,
                    re.I,
                )
                if match:
                    label = match[1]
                    key = re.sub(r"\W+", "-", folded(label)).strip("-")
                    if key == "lisboa-e-vale-do-tejo":
                        key = "lvt"
                    current = sections.setdefault(
                        key, {"label": label, "facts": []}
                    )
                    if date:
                        current["facts"].append(date[0])
                if current is not None:
                    current["facts"].append(sentence)
                else:
                    common.append(sentence)
    if not sections and "festival politica" in value:
        common = []
        for _, paragraph in units:
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                match = re.search(
                    r"edição de (.+?)(?= do Festival| serão)", sentence
                )
                if match:
                    label = match[1]
                    key = re.sub(r"\W+", "-", folded(label)).strip("-")
                    sections[key] = {"label": label, "facts": [sentence]}
                else:
                    common.append(sentence)
    if not sections and "voluntariado" in value and "portugal vs" in value:
        common = [text for _, text in units]
        for _, paragraph in units:
            match = re.search(
                r"dias (\d{1,2}) e (\d{1,2}) de (\w+).*?nacionais da (.+?) e "
                r"da (.+?), respetivamente",
                paragraph,
                re.I,
            )
            if not match:
                continue
            day1, day2, month, country1, country2 = match.groups()
            number = MONTHS.get(folded(month))
            if not number:
                raise AdapterError("Unknown volunteering event month", "parse")
            month_key = (
                "jan",
                "feb",
                "mar",
                "apr",
                "may",
                "jun",
                "jul",
                "aug",
                "sep",
                "oct",
                "nov",
                "dec",
            )[number - 1]
            for day, country in ((day1, country1), (day2, country2)):
                key = {
                    "republica da irlanda": "ireland",
                    "hungria": "hungary",
                }.get(
                    folded(country),
                    re.sub(r"\W+", "-", folded(country)).strip("-"),
                )
                sections[key + "-" + month_key + str(int(day))] = {
                    "label": "Portugal vs " + country,
                    "facts": [
                        "Portugal vs "
                        + country
                        + ": "
                        + day
                        + " de "
                        + month
                        + "."
                    ],
                }
    if not sections:
        return [record]
    shared = record["title"] + " " + " ".join(common)
    introduction = folded(" ".join(common))
    today = datetime.now(ZoneInfo("Europe/Lisbon")).date().isoformat()
    result = []
    for key, section in sections.items():
        facts = " ".join(section["facts"])
        track = dict(record)
        track.pop("_completed", None)
        track.pop("_ambiguity", None)
        track["id"] = hashlib.sha256(
            (
                SOURCE_ID
                + "|"
                + record["url"]
                + "::"
                + section.get("legacy", key)
            ).encode()
        ).hexdigest()[:24]
        track["title"] = record["title"] + " | " + section["label"]
        category = classify(section["label"])
        if category == "other":
            category = classify(record["title"])
        kind = (
            "programme-overview"
            if "/noticias/" not in record["url"]
            else "opportunity"
        )
        if value == "namorar com fair play":
            category = "grants" if key == "entidades" else "volunteering"
        if category == "grants" and re.search(
            r"associac|entidades|organizac|municip|federac|comite",
            folded(shared + " " + facts),
        ):
            kind = "institutional-grant"
        track["category"] = category
        track["categories"] = [category]
        track["kind"] = kind
        summary = facts or section["label"]
        track["summary"] = (
            summary[:480].rsplit(" ", 1)[0] if len(summary) > 480 else summary
        )
        track["classification"] = {
            **record["classification"],
            "status": "unknown" if category == "other" else "classified",
            "evidence": [
                ATTRIBUTION,
                "Live official section: " + record["url"],
                "Published section: " + section["label"],
            ]
            + material_facts(shared + " " + facts),
        }
        published = record["published_at"]
        track["status"] = "unknown"
        applicable = set(common + section["facts"])
        ordered = []
        for _, text in units:
            if text in applicable:
                ordered.append(text)
            else:
                ordered.extend(
                    sentence for sentence in re.split(r"(?<=[.!?])\s+", text)
                    if sentence in applicable
                )
        offer = record["title"] + ". " + " ".join(ordered)
        diagnostics = {}
        if re.search(rf"\b(?:{REOPENING})\b", folded(offer)):
            track["deadline"] = application_deadline(
                offer, year, published, diagnostics=diagnostics
            )
        else:
            closings = application_dates(
                facts, year, published, diagnostics=diagnostics
            )
            track_change = diagnostics.get("amendments", 0)
            # Only an undated track may inherit the introduction outright.
            # A rejected track window must remain unresolved.
            inherit = not diagnostics["matches"] and not diagnostics["application_changes"]
            if inherit or closings:
                shared_details = {}
                shared_dates = application_dates(
                    introduction, year, published, title=record["title"],
                    diagnostics=shared_details,
                )
                if inherit:
                    closings = shared_dates
                    diagnostics = shared_details
                # Only a bare headline can be completed by the track's
                # own amendment. An unresolved shared clause still applies.
                elif shared_details["application_changes"] and not shared_dates and (
                    not track_change or shared_details["body_changes"]
                    or shared_details["matches"]
                ):
                    closings = set()
                    diagnostics = shared_details
                elif shared_details.get("amendments") and shared_dates != closings:
                    diagnostics = shared_details
                    if (
                        len(shared_dates) == len(closings) == 1
                        and not track_change
                        and min(shared_dates) > min(closings)
                    ):
                        closings = shared_dates
                    else:
                        closings = set()
                        diagnostics["reason"] = "conflicting track dates"
            track["deadline"] = (
                next(iter(closings)) if len(closings) == 1 else None
            )
        if (
            "/noticias/" in record["url"]
            and concluded_report(
                track, track["title"], folded(" ".join(ordered)), year, published
            )
        ) or closed(folded(offer), today, track["deadline"]):
            track["status"] = "expired"
        if not track["deadline"]:
            completion = completed_event(
                track["title"], folded(facts), today, year, published,
                shared=introduction,
            )
            if completion:
                track["status"] = "expired"
                track["_completed"] = completion
            elif re.search(AMENDMENT, folded(offer)):
                track["_ambiguity"] = amendment_diagnostic(diagnostics)
        if track["deadline"] and track["deadline"] < today:
            track["status"] = "expired"
        result.append(track)
    return result


class TransportError(RuntimeError):
    """A connection or response body could not be read."""


class Publisher(http_access.Client):
    """Use shared robots, redirects and pacing with bounded IPDJ retries."""

    def __init__(self, *sources):
        super().__init__(WEBSITE_URL)
        self.request_hops = 0
        limit = self.limiter
        timing.apply(limit, *sources)
        limit.physical_gap = max(12.2, getattr(limit, "physical_gap", 0))
        limit.inventory_gap = max(30, getattr(limit, "inventory_gap", 0))
        limit.inventory_at = getattr(limit, "inventory_at", 0)

    def _request(self, url, inventory):
        # The shared client calls this once per redirect hop.
        self.request_hops += 1
        limit = self.limiter
        path = urllib.parse.urlsplit(url).path
        request = Request(url, headers={"User-Agent": http_access.USER_AGENT})
        for attempt in range(2):
            limit.robots_delay = max(limit.robots_delay, limit.physical_gap)
            if inventory:
                limit.retry_at = max(limit.retry_at, limit.inventory_at)
            if limit.quota_until > time.time():
                limit.retry_at = max(
                    limit.retry_at,
                    time.time() + limit.last + limit.quota_interval
                    - time.monotonic(),
                )
            limit.wait(inventory, timeout=90)
            try:
                try:
                    response = self.opener.open(request, timeout=90)
                except HTTPError as error:
                    response = error
                except (OSError, HTTPException) as error:
                    reason = getattr(error, "reason", error)
                    if attempt or not inventory:
                        raise TransportError(
                            f"{path}: {type(reason).__name__}"
                        ) from error
                    continue
                with response:
                    status, headers = response.status, response.headers
                    previous_until = limit.quota_until
                    previous_gap = limit.quota_interval or 0
                    limit.observe(status, headers)
                    if previous_until > time.time():
                        limit.quota_until = max(
                            previous_until, limit.quota_until
                        )
                        limit.quota_interval = max(
                            previous_gap, limit.quota_interval or 0
                        )
                    if status in (401, 403, 451):
                        raise Blocked(f"HTTP {status} at {path}")
                    if headers.get("cf-mitigated", "").lower() == "challenge":
                        raise Blocked(f"Publisher challenge at {path}")
                    if status == 429:
                        if _retry_delay(headers.get("Retry-After")) is None:
                            delay = 1800 * 2 ** min(limit.strikes - 1, 28)
                            deadline = min(253402300799, time.time() + delay)
                            limit.retry_at = max(limit.retry_at, deadline)
                        limit.physical_gap = max(
                            limit.physical_gap, min(30, limit.physical_gap * 2)
                        )
                        limit.inventory_gap = max(
                            limit.inventory_gap,
                            min(120, limit.inventory_gap * 2),
                        )
                    try:
                        body = response.read()
                        if body.startswith(b"\x1f\x8b"):
                            body = gzip.decompress(body)
                    except (EOFError, zlib.error, OSError, HTTPException) as error:
                        if status == 429:
                            raise RuntimeError(
                                f"HTTP 429 at {path}: unreadable quota response"
                            ) from error
                        if inventory and not attempt:
                            continue
                        raise TransportError(
                            f"{path}: {type(error).__name__}"
                        ) from error
                if re.search(
                    rb"<(?:title|h1)\b[^>]*>\s*(?:access denied|request "
                    rb"blocked|"
                    rb"verify (?:that )?you are human|checking your browser|"
                    rb"just a moment|attention required|human verification)|"
                    rb"\b(?:complete|solve) (?:the )?captcha\b|"
                    rb"\bverify (?:that )?you are human\b|"
                    rb"\bchecking your browser\b",
                    body, re.I,
                ):
                    raise Blocked(f"Publisher challenge at {path}")
                if (status == 429 or 500 <= status < 600) and not attempt:
                    print(f"HTTP {status} {path}, paced retry")
                    continue
                return status, headers, body
            finally:
                limit.complete(inventory)
                now = time.time()
                gap = max(limit.physical_gap, limit.robots_delay)
                if limit.quota_until > now:
                    gap = max(gap, limit.quota_interval)
                limit.retry_at = max(limit.retry_at, now + gap)
                if inventory:
                    limit.inventory_at = now + limit.inventory_gap


def read_html(client, url, inventory=False):
    client.request_hops = 0
    try:
        text, headers = client.get(url, inventory)
    except LookupError as error:
        raise ValueError("Unsupported publisher character encoding") from error
    if "html" not in headers.get("Content-Type", "").lower():
        raise ValueError(f"Expected HTML at {url}")
    return document_root(text)


def embedded(root):
    """Decode the public Next.js payload containing the current result page."""
    chunks = []
    for node in nodes(root, "script"):
        for part in node.children:
            if not isinstance(part, str) or "self.__next_f.push(" not in part:
                continue
            payload, _ = json.JSONDecoder().raw_decode(
                part.split("self.__next_f.push(", 1)[1]
            )
            if len(payload) < 2 or not isinstance(payload[1], str):
                continue
            chunks.append(payload[1])
    return "".join(chunks)


def listing(root):
    stream = embedded(root)
    for match in re.finditer(r'\{"items":\[', stream):
        data, _ = json.JSONDecoder().raw_decode(stream, match.start())
        if "total" in data and "page" in data:
            return data
    raise ValueError("Missing embedded IPDJ inventory")


class InventoryChanged(ValueError):
    """A moving archive requires a new complete pagination pass."""


def news_inventory(read, items, *, retry=False):
    page = 1
    total = None
    missing = []
    repeated = False
    while True:
        url = NEWS_URL if page == 1 else f"{NEWS_URL}?pagina={page}"
        try:
            data = listing(read(url, True))
            if data.get("page") != page or not isinstance(
                data.get("items"), list
            ):
                raise ValueError(f"Unreadable news page {page}")
            if not isinstance(data["total"], int) or data["total"] < 0:
                raise ValueError(f"Invalid news total on page {page}")
            if not data["items"] and data["total"]:
                raise ValueError(f"Empty news page {page}")
        except (Blocked, CollectionStopped):
            raise
        except (
            RuntimeError, ValueError, AdapterError, HTTPException, OSError
        ) as error:
            if not total or str(error).startswith("HTTP 429 "):
                raise
            print(f"Missing news page {page}: {error}")
            missing.append(page)
            page += 1
            if page > last_page:
                raise InventoryChanged(f"Missing news pages: {missing}")
            continue
        if total is None:
            total = data["total"]
            size = len(data["items"])
            last_page = (total + size - 1) // size if size else 1
        if data["total"] != total:
            print(f"News total changed on page {page}")
            missing.append(page)
        for item in data["items"]:
            slug = item.get("slug") if isinstance(item, dict) else None
            if not isinstance(slug, str) or not slug or not isinstance(
                item.get("title"), str
            ):
                missing.append(page)
                continue
            if slug in items:
                repeated = True
                if items[slug] != item:
                    missing.append(page)
                    print(f"Conflicting news item on page {page}")
                continue
            items[slug] = item
        print(f"News page {page}: {len(data['items'])}, total {len(items)}")
        if page >= last_page:
            if missing or len(items) != total:
                raise InventoryChanged(
                    f"Incomplete news archive: {len(items)} of {total}, "
                    f"affected pages: {sorted(set(missing))}"
                )
            if repeated and not retry:
                raise InventoryChanged("Repeated news items")
            return items
        page += 1


def completed_event(title, text, today, context_year, published, shared=""):
    """Require completion evidence tied to the advertised event."""
    heading = folded(title)
    if re.search(r"\b(?:voluntariado|curso)\b", heading) and not re.search(
        rf"\b(?:{REOPENING}|nova acao|nova edicao)\b|{AMENDMENT}", text
    ):
        activity = (
            r"\bacao de voluntariado [^.!?;]{0,140}?\ba decorrer "
            r"(?:ate (?:dia )?|de \d{1,2} de [a-z]+ a )"
            if "voluntariado" in heading else
            r"\b(?:capacitacao|formacao|curso) sera ministrad[oa]"
            r"[^.!?;]{0,90}?\bno periodo de \d{1,2} de [a-z]+ a "
        )
        ends = list(re.finditer(
            activity +
            r"(\d{1,2}) de ([a-z]+) de (20\d{2})\b", text
        ))
        if len(ends) == 1 and ends[0][2] in MONTHS:
            day, month, year = ends[0].groups()
            date = publication_date(
                f"{year}-{MONTHS[month]:02d}-{int(day):02d}"
            )
            return date if date and date < today and not re.search(
                r"\b(?:candidaturas|inscricoes|prazo|ate \d+ de)\b",
                text[ends[0].end():],
            ) else False
    event = re.search(
        r"webinar|seminario|workshop|conferencia|oficina|sessao|summit|"
        r"apresentacao dos resultados",
        heading,
    )
    if not event:
        return False
    years = set(re.findall(r"\b20\d{2}\b", heading))
    if years and max(years) > today[:4]:
        return False
    # A generic date may describe the previous edition or another session.
    if event[0] != "apresentacao dos resultados" and re.search(
        r"\b(?:nova|proxima|outra) (?:edicao|sessao)\b|"
        r"\binscricoes abertas para a segunda (?:edicao|sessao)\b",
        text,
    ):
        return False
    if "summit" in heading and "voluntariado" in heading:
        period = re.search(
            r"\bo evento decorre de \d{1,2} a (\d{1,2}) de ([a-z]+)"
            r"(?: de (20\d{2}))?\b", text
        )
        if period and period[2] in MONTHS:
            years.update(re.findall(r"\bsummit (20\d{2})\b", text))
            year = period[3]
            if not year and published and years == {published[:4]}:
                year = published[:4]
            if not year or (years and years != {year}):
                return False
            end = publication_date(
                f"{year}-{MONTHS[period[2]]:02d}-{int(period[1]):02d}"
            )
            if end and end < today and not re.search(
                rf"\b(?:nova edicao|nova sessao|novo prazo|{REOPENING})\b|"
                rf"{AMENDMENT}", text
            ):
                return end
            return False
    dates = event_dates(heading, event[0], text, context_year, published, years)
    if not dates and shared:
        # A section's own schedule takes precedence over the introduction.
        parent = heading.partition(" | ")[0]
        dates = event_dates(
            parent, event[0], shared, context_year, published, years
        )
    if dates:
        # A separate invitation can follow a dated recap. Registration for
        # the dated event itself does not establish a second session.
        later = re.search(
            r"\b(?:inscrever-se|inscreva-se|convidamos|convite|"
            r"inscricoes abertas|participe)\b[^.!?;]{0,100}\b"
            r"(nov[oa]|outr[oa]|segund[oa]|proxim[oa]) (?:webinar|sessao|"
            r"seminario|workshop|conferencia|oficina|evento)\b"
            r"(?: de debate)?",
            text,
        )
        if later:
            rescheduled = re.match(
                r",? (?:que )?(?:se realizara|tera lugar|decorrera) (?:no dia |a )?"
                r"(\d{1,2}) de ([a-z]+) de (20\d{2})\b", text[later.end():]
            )
            if rescheduled and rescheduled[2] in MONTHS:
                day, month, year = rescheduled.groups()
                date = publication_date(
                    f"{year}-{MONTHS[month]:02d}-{int(day):02d}"
                )
                if date and date > max(dates):
                    dates.add(date)
            elif (
                not later[1].startswith("proxim")
                or (event[0] == "apresentacao dos resultados"
                    and later[0].endswith("sessao de debate"))
                or (published and max(dates) < published[:10])
                or re.search(
                    rf"\b(?:{event[0]}|sessao) (?:decorreu|realizou-se|teve lugar)\b",
                    text[:later.start()],
                )
            ):
                return False
        return max(dates) if max(dates) < today else False
    if event[0] == "apresentacao dos resultados":
        return False
    if re.search(r"\b(?:promoveu|reuniu|realizou|organizou)\b", heading):
        return True
    if re.search(
        r"inscricoes abertas|inscreva-se|participe|"
        r"convidamos|convite|realizar-se-a|decorrera|tera lugar|vai decorrer",
        text,
    ):
        return False
    past = r"(?:realizou-se|decorreu|teve lugar|aconteceu)"
    return bool(
        re.search(rf"\b{past}\b", heading)
        or re.search(
            rf"(?:^|[.!?] )(?:o|a) {re.escape(heading)} {past}\b", text
        )
    )


def event_dates(heading, event, text, context_year, published, years):
    """Extract dates tied to the named event, excluding application dates."""
    dates = set()
    # A dated invitation can name the event after the date in its headline.
    dated = re.findall(
        rf"\b(?:promove|dinamiza),? no (?:proximo )?dia (\d{{1,2}}) de ([a-z]+)"
        rf"(?: de (20\d{{2}}))?(?: proximo)?,?"
        rf"(?: (?:entre|das) [^.!?;]{{1,60}},)? (?:o|a|um|uma) {event}\b",
        heading + ". " + text,
    )
    if event == "apresentacao dos resultados":
        dated.extend(re.findall(
            r"\bno proximo dia (\d{1,2}) de ([a-z]+)(?: de (20\d{2}))?,? "
            r"serao apresentados os resultados\b", text
        ))
    dated.extend(re.findall(
        rf"(?:^|[.!?] )(?:(?:o|a) (?:{re.escape(heading)}|{event}) )?"
        r"(?:realiza-se|realizar-se-a|decorrera|tera lugar|acontece|"
        r"webinar|sessao) (?:no dia |a |em )?"
        r"(\d{1,2}) de ([a-z]+)(?: de (20\d{2}))?\b", text
    ))
    for day, month, year in dated:
        if month not in MONTHS:
            continue
        number = MONTHS[month]
        rollover = not year and published and published[5:7] == "12" and number == 1
        if rollover:
            year = str(int(published[:4]) + 1)
        year = year or context_year
        if not year and published and number >= int(published[5:7]):
            year = published[:4]
        if year and (not years or year in years or rollover or " | " in heading):
            date = publication_date(f"{year}-{number:02d}-{int(day):02d}")
            if date:
                dates.add(date)
    if "sessao" in heading and "|" in heading:
        for day, month, year in re.findall(
            r"(?:no dia |(?:realiza-se|acontece|decorre) a )"
            r"(\d{1,2}) de ([a-z]+)(?: de (20\d{2}))?\b", text
        ):
            year = year or context_year
            if year and month in MONTHS:
                dates.add(f"{year}-{MONTHS[month]:02d}-{int(day):02d}")
    return dates


def closed(value, today, deadline):
    """Use the last explicit change to the applicable application window."""
    changes = re.finditer(
        r"(?P<closed>(?:candidaturas|inscricoes) (?:estao |foram |ja estao )?"
        r"(?:encerradas|fechadas|terminadas)\b|"
        r"(?:prazo|periodo) de (?:candidatura|inscricao)s? "
        r"(?:terminou|encerrou|decorreu)\b)|"
        r"(?:candidaturas|inscricoes) (?:estao |foram |ja estao )?"
        r"abertas\b|"
        r"abertas (?:as )?(?:candidaturas|inscricoes)\b|"
        rf"\b(?:{REOPENING})\b",
        value,
    )
    latest = None
    for change in changes:
        latest = change
    if latest and latest.group("closed"):
        return True
    if deadline or re.search(
        rf"{AMENDMENT}|\b(?:{REOPENING}|renovad[oa]s?|nova edicao)\b", value
    ):
        return False
    # A short, dated working-day window can be conclusively historical
    # without knowing the precise holiday-adjusted closing day.
    window = re.search(
        r"\bcandidaturas,? pelo prazo de (?:dez|quinze|10|15) dias uteis "
        r"a contar do dia (\d{1,2}) de ([a-z]+) de (20\d{2})\b|"
        r"\baviso n[.º ]+\d+/(20\d{2})(?:/\d+)?,? de (\d{1,2}) de "
        r"([a-z]+) *,? abre por um prazo de (?:dez|quinze|10|15) dias uteis",
        value,
    )
    if not window or (latest and latest.start() > window.start()):
        return False
    if application_dates(value) or re.search(
        r"\b(?:dias uteis|candidaturas|inscricoes|prazo|ate \d+ de)\b",
        value[window.end():],
    ):
        return False
    if window[1]:
        day, month, year = window.group(1, 2, 3)
    else:
        year, day, month = window.group(4, 5, 6)
    if month not in MONTHS or int(year) + 1 >= int(today[:4]):
        return False
    return bool(publication_date(f"{year}-{MONTHS[month]:02d}-{int(day):02d}"))


def links(root, prefix):
    return {
        node.attrs["href"] for node in nodes(root, "a")
        if node.attrs.get("href", "").startswith(prefix)
    }


def resource_items(root):
    stream = embedded(root)
    for match in re.finditer(r'"items":\[', stream):
        items, _ = json.JSONDecoder().raw_decode(stream, match.end() - 1)
        if any(
            isinstance(item, dict) and "title" in item and "id" in item
            for item in items
        ):
            return items
    raise ValueError("Missing embedded IPDJ resources")


def programme_inventory(read, failures):
    """Keep independent directories scannable after a localized failure."""
    home = read(WEBSITE_URL)
    if home is None:
        paths = set()
    else:
        paths = links(home, "/juventude/") | links(home, "/desporto/")
    topics = sorted(path for path in paths if path.count("/") == 2)
    if home is not None and not topics:
        failures.append("Missing IPDJ resource directory")
    urls = set()
    for path in topics:
        try:
            topic_url = public_url(WEBSITE_URL.rstrip("/") + path)
        except AdapterError:
            failures.append("Unsupported topic directory URL")
            continue
        root = read(topic_url)
        if root is None:
            continue
        try:
            items = resource_items(root)
        except ValueError:
            failures.append(f"Unreadable resource directory {path}")
            continue
        resources = set()
        for item in items:
            identifier = item.get("id") if isinstance(item, dict) else None
            if not isinstance(identifier, str) or not identifier.strip():
                failures.append(f"Invalid resource ID at {path}")
                continue
            resources.add(path + "/" + identifier)
        visible = links(root, path + "/")
        if not visible.issubset(resources):
            failures.append(f"Unmatched resource links at {path}")
        count = re.search(r"(\d+) Resultados", root.text(), re.I)
        if not count or len(resources) != int(count[1]):
            failures.append(f"Incomplete resource directory {path}")
        urls.update(resources)
        print(f"{path}: {len(resources)} resources")
    for url, prefix in (
        (PROGRAMMES_URL, "/servicos/"), (SOURCE_URL, "/candidaturas/")
    ):
        root = read(url)
        if root is None:
            continue
        entries = links(root, prefix)
        if url == SOURCE_URL and not entries and "Sem resultados" in root.text():
            continue
        count = re.search(r"(\d+) resultados?", root.text(), re.I)
        if not count or int(count[1]) != len(entries):
            failures.append(f"Incomplete directory {prefix}")
        urls.update(entries)
    valid = set()
    for url in sorted(urls):
        try:
            valid.add(public_url(WEBSITE_URL.rstrip("/") + url))
        except AdapterError:
            directory = url.rsplit("/", 1)[0].split("?", 1)[0]
            failures.append(f"Unsupported resource URL under {directory}")
    return valid


def news_candidate(item):
    """Retain invitations and notices about programmes across all editions."""
    summary = item.get("summary")
    tags = item.get("tags")
    if summary is not None and not isinstance(summary, str):
        return True
    if tags is not None and (
        not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags)
    ):
        return True
    text = folded(" ".join([item["title"], summary or "", *(tags or [])]))
    if re.search(
        r"candidat|inscri|inscrev|participa|participe|bolsa|estagio|"
        r"voluntari|curso|formacao|oficina|workshop|summit|webinar|"
        r"seminario|conferencia|simposio|capacitacao|encontro|concurso|"
        r"obter apoio|financiamento|premio|convite|oportunidade|"
        r"programa|projeto|intercambio|mobilidade|jovens|recrutamento",
        text,
    ):
        # A results headline can also advertise a new intake. Admission
        # belongs to the detail parser, which can read the entire notice.
        return True
    return False


def get_data(client, old):
    """Collect the complete, deduplicated detail plan."""
    def read(url, inventory=False):
        return read_html(client, url, inventory)

    failures = []

    def directory(url):
        try:
            return read(url, True)
        except (Blocked, CollectionStopped):
            raise
        except (RuntimeError, ValueError, AdapterError, HTTPException, OSError) as error:
            if str(error).startswith("HTTP 429 "):
                raise
            failures.append(f"{url}: {error}")
            print(failures[-1])
            return None

    programmes = programme_inventory(directory, failures)
    archive = {}
    retry = {}
    try:
        try:
            news_inventory(read, archive)
        except InventoryChanged as error:
            print(f"{error}, restarting news inventory")
            archive = news_inventory(read, retry, retry=True)
    except (Blocked, CollectionStopped):
        raise
    except (RuntimeError, ValueError, AdapterError, HTTPException, OSError) as error:
        if str(error).startswith("HTTP 429 "):
            raise
        failures.append(f"News inventory: {error}")
        print(failures[-1])
        # A partial pass supplies scan targets only, never publication evidence.
        archive.update(retry)
    return detail_urls(programmes, archive, old, failures), failures


def detail_urls(programmes, archive, old, failures):
    prior_slugs = {
        folded(urllib.parse.unquote(r["url"].split("/")[-1])) for r in old
    }
    details = dict.fromkeys(programmes)
    for index, (slug, item) in enumerate(archive.items(), 1):
        try:
            segment = urllib.parse.unquote(slug, errors="strict")
            if (
                re.search(r"%(?![0-9a-fA-F]{2})", slug)
                or segment.strip() in ("", ".", "..")
                or re.search(r"[/\\\x00-\x1f\x7f]", segment)
            ):
                raise ValueError("Invalid news slug")
            url = public_url(NEWS_URL + "/" + urllib.parse.quote(slug, safe="%"))
        except (AdapterError, ValueError):
            failures.append(f"Unsupported news URL at archive entry {index}")
            continue
        if news_candidate(item) or folded(segment) in prior_slugs:
            details[url] = (
                publication_date(item.get("publishedAt"))
                or publication_date(item.get("date"))
            )
    print(f"{len(details)} candidate pages from {len(archive)} news items")
    return sorted(details.items())


def detail_order(details, cursor):
    """Rotate a freshly discovered plan, without trusting saved URLs as targets."""
    if not isinstance(cursor, str):
        return details
    start = bisect_right([url for url, _ in details], cursor)
    return details[start:] + details[:start]


def collect_details(read, details, client, window, outcome):
    """Keep complete articles in the caller's accumulator on interruption."""
    records, failures = outcome["records"], outcome["failures"]
    queue = list(details)
    for index, (url, published) in enumerate(queue):
        window.check()
        try:
            root = read(url)
            record = parse_detail(root, url, published)
            if record:
                records.extend(split_offers(root, record))
        except (Blocked, CollectionStopped):
            raise
        except (TransportError, HTTPException, OSError) as error:
            if index < len(details):
                queue.append((url, published))
                print(f"Deferred {type(error).__name__}: {url}")
            else:
                failures.append(f"{url}: {type(error).__name__}")
                print(failures[-1])
            continue
        except (RuntimeError, ValueError, AdapterError) as error:
            path = urllib.parse.urlsplit(url).path
            if str(error).startswith("HTTP 429 "):
                raise
            if str(error) == f"HTTP 404 at {path}" and index < len(details):
                queue.append((url, published))
                print(f"Deferred missing detail {path}")
                continue
            if (
                client.request_hops == 1
                and str(error) == f"HTTP 410 at {path}"
            ):
                print(f"Publisher withdrew detail {path}")
                outcome["withdrawn"].append(url)
            else:
                cause = str(error) if isinstance(error, RuntimeError) else (
                    type(error).__name__
                )
                failures.append(f"{path}: {cause}")
                print(failures[-1])
                continue
        outcome["completed"] += 1
        if index < len(details):
            outcome["cursor"] = url
