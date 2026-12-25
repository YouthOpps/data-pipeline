"""Format and atomically publish Volkswagen AG's current factual listings."""

from datetime import datetime, timezone
import hashlib
import re
import time
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from common import data_source
from get_data import AdapterError, SOURCE, LEVEL_CATEGORIES

SOURCE_ID = SOURCE
SOURCE_URL = WEBSITE_URL = "https://www.volkswagen-karriere.de/"


LANGUAGE = "de"


PUBLISHER_COUNTRY = "DE"


PUBLISHER_TYPE = "company"


SOURCE_NAME = "Volkswagen AG student and early-career opportunities"


ATTRIBUTION = (
    "Volkswagen AG — original factual summaries and direct official "
    "individual opportunity links."
)


DESCRIPTION = (
    "Volkswagen AG individual student and early-career listings; "
    "excludes non-youth roles, other Group brands and the "
    "robots-blocked HRD apprenticeship portal."
)


CATEGORIES = {
    "scholarships",
    "internships",
    "volunteering",
    "training",
    "jobs",
    "competitions",
    "grants",
    "fellowships",
    "other",
}


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def profile_identity(profile):
    return (
        SOURCE_ID
        + "-"
        + hashlib.sha256(
            (SOURCE_ID + "|" + profile["identity"]).encode()
        ).hexdigest()[:24]
    )


def make_record(profile, checked=None):
    """Normalize only facts extracted from the current official detail page."""
    now = checked or utc_now()
    category, categories = LEVEL_CATEGORIES[profile["level"]]
    if profile["level"] == "Studierende" and re.search(
        r"Abschlussarbeit|Masterarbeit",
        profile["title"],
    ):
        category, categories = "training", ["training"]
    summary, window, requirements = summarize_detail(profile)
    status = "unknown"
    if window:
        today = (
            datetime.fromisoformat(now.replace("Z", "+00:00"))
            .astimezone(ZoneInfo("Europe/Berlin"))
            .date()
            .isoformat()
        )
        if today > window["closes"]:
            status = "expired"
        elif window["opens"] and window["opens"] <= today:
            status = "open"
    record = {
        "id": profile_identity(profile),
        "title": profile["title"],
        "url": profile["url"],
        "source": SOURCE_ID,
        "source_url": SOURCE_URL,
        "published_at": None,
        "summary": summary,
        "summary_language": profile["language"],
        "tags": [],
        "location": profile["location"],
        "deadline": window["closes"] if window else None,
        "language": profile["language"],
        "category": category,
        "categories": categories,
        "kind": "individual-opportunity",
        "host_countries": ["DE"],
        "eligible_countries": [],
        "publisher_country": PUBLISHER_COUNTRY,
        "classification": {
            "method": "publisher-native-fields",
            "status": "classified",
            "evidence": [
                profile["url"],
                "Actual publisher Karrierelevel: " + profile["level"],
                "Actual publisher JobID: " + profile["identity"],
                *profile.get("aliases", []),
            ],
        },
        "status": status,
    }
    if requirements:
        record["requirements"] = requirements
    for key in (
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    ):
        record[key] = now
    return record


def validate_owned_records(records):
    """Validate current and earlier published source-owned records."""
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        url = urlsplit(record["url"])
        classification = record.get("classification")
        if (
            record.get("source") != SOURCE_ID
            or record.get("source_url") != SOURCE_URL
            or url.netloc != "jobs.volkswagen-group.com"
            or not re.fullmatch(r"/Volkswagen/job/[^/]+/[1-9][0-9]*/", url.path)
            or url.query
            or url.fragment
            or record.get("publisher_country") != "DE"
            or record.get("host_countries") != ["DE"]
            or record.get("eligible_countries") != []
            or record.get("kind") != "individual-opportunity"
            or record.get("language") not in {"de", "en"}
            or record.get("summary_language") not in {"de", "en"}
            or record.get("status") not in {"open", "expired", "unknown"}
            or record.get("category") not in CATEGORIES
            or not isinstance(record.get("categories"), list)
            or record["category"] not in record["categories"]
            or not set(record["categories"]) <= CATEGORIES
            or not isinstance(classification, dict)
            or set(classification) != {"method", "status", "evidence"}
            or classification.get("method")
            not in {"editorial-review", "publisher-native-fields"}
            or classification.get("status") != "classified"
            or not isinstance(classification.get("evidence"), list)
            or record["url"] not in classification["evidence"]
        ):
            raise AdapterError(
                "Invalid owned Volkswagen AG factual contract", "validate"
            )
        evidence = classification["evidence"]
        job_ids = {
            item.split(": ", 1)[1]
            for item in evidence
            if isinstance(item, str)
            and item.startswith("Actual publisher JobID: ")
        }
        if classification["method"] == "publisher-native-fields":
            if (
                len(job_ids) != 1
                or not re.fullmatch(r"[1-9][0-9]*", next(iter(job_ids)))
                or profile_identity({"identity": next(iter(job_ids))})
                != record["id"]
            ):
                raise AdapterError(
                    "Native stable JobID does not match record", "validate"
                )
        deadline = record.get("deadline")
        if deadline is not None:
            if not isinstance(deadline, str) or not re.fullmatch(
                r"\d{4}-\d{2}-\d{2}", deadline
            ):
                raise AdapterError("Unsupported native deadline", "validate")
            try:
                datetime.strptime(deadline, "%Y-%m-%d")
            except ValueError:
                raise AdapterError(
                    "Invalid native deadline", "validate"
                ) from None
        clocks = {
            field: datetime.fromisoformat(record[field].replace("Z", "+00:00"))
            for field in temporal
        }
        if not (
            clocks["created_at"]
            <= clocks["updated_at"]
            <= clocks["last_checked_at"]
            and clocks["first_seen_at"]
            <= clocks["last_seen_at"]
            <= clocks["last_checked_at"]
        ):
            raise AdapterError("Invalid Volkswagen AG chronology", "validate")


def remove_expired_records(records, now=None):
    """Filter a validated refresh; never mutate the prior published snapshot."""
    now = now or datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("Europe/Berlin")).date()
    retained = []
    for record in records:
        value = record.get("deadline")
        expired = False
        if isinstance(value, str):
            try:
                if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                    expired = datetime.fromisoformat(value).date() < today
                else:
                    closing = datetime.fromisoformat(
                        value.replace("Z", "+00:00")
                    )
                    expired = closing.tzinfo is not None and closing < now
            except ValueError:
                # Ambiguous deadlines never establish expiry.
                pass
        if not expired:
            retained.append(record)
    return retained


def validate_records(records, *, allow_empty=True):
    """Check the owned website record contract and unique native identities."""
    if not isinstance(records, list) or not records and not allow_empty:
        raise AdapterError("Invalid Volkswagen AG record array", "validate")
    expected_fields = {
        "id",
        "title",
        "url",
        "source",
        "source_url",
        "published_at",
        "summary",
        "summary_language",
        "tags",
        "location",
        "deadline",
        "language",
        "category",
        "categories",
        "kind",
        "host_countries",
        "eligible_countries",
        "publisher_country",
        "classification",
        "status",
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    identities = set()
    for record in records:
        if not isinstance(record, dict) or set(record) not in (
            expected_fields,
            expected_fields | {"requirements"},
        ):
            raise AdapterError(
                "Invalid complete source record contract", "validate"
            )
        if (
            not isinstance(record.get("id"), str)
            or not re.fullmatch(
                SOURCE_ID + r"-[0-9a-f]{24}", record.get("id", "")
            )
            or record["id"] in identities
        ):
            raise AdapterError(
                "Invalid or duplicate Volkswagen AG identity", "validate"
            )
        identities.add(record["id"])
        for field in (
            "created_at",
            "updated_at",
            "first_seen_at",
            "last_seen_at",
            "last_checked_at",
        ):
            try:
                value = record[field]
                if (
                    not isinstance(value, str)
                    or not re.fullmatch(
                        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z",
                        value,
                    )
                    or datetime.fromisoformat(
                        value.replace("Z", "+00:00")
                    ).tzinfo
                    is None
                ):
                    raise ValueError()
            except (ValueError, TypeError, AttributeError):
                raise AdapterError(
                    "Invalid Volkswagen AG UTC timestamp", "validate"
                ) from None
        summary = record["summary"]
        if (
            not isinstance(summary, str)
            or not summary.strip()
            or len(summary.encode("utf-16-le")) // 2 > 600
            or re.search(r"<[^>]+>|[\x00-\x1f\x7f]", summary)
        ):
            raise AdapterError("Invalid original factual summary", "validate")
        for name in ("host_countries", "eligible_countries"):
            values = record[name]
            if (
                not isinstance(values, list)
                or any(
                    not isinstance(v, str) or not re.fullmatch(r"[A-Z]{2}", v)
                    for v in values
                )
                or len(values) != len(set(values))
            ):
                raise AdapterError("Invalid country array", "validate")
        if not isinstance(record["title"], str) or not record["title"].strip():
            raise AdapterError("Invalid programme title", "validate")
        if not isinstance(record["url"], str):
            raise AdapterError("Invalid official URL type", "validate")
        try:
            url = urlsplit(record["url"])
            invalid_url = (
                url.scheme != "https"
                or not url.hostname
                or url.username
                or url.password
                or url.port
            )
        except ValueError:
            invalid_url = True
        if invalid_url:
            raise AdapterError("Unsafe official URL", "validate")
    for record in records:
        requirements = record.get("requirements")
        if requirements is not None and (
            not isinstance(requirements, list)
            or not 1 <= len(requirements) <= 64
            or any(
                not isinstance(value, str)
                or not value.strip()
                or len(value.encode("utf-16-le")) // 2 > 2000
                or re.search(r"<[^>]+>|[\x00-\x1f\x7f]", value)
                for value in requirements
            )
        ):
            raise AdapterError("Invalid native requirements array", "validate")
    validate_owned_records(records)


def fresh_records(records, old, attempt, checked):
    prior = {record["id"]: record for record in old}
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        before = prior.get(record["id"], {})
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", checked) if same else checked,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])
    validate_records(records, allow_empty=True)


def application_window(text):
    """Extract native German calendar closing dates, without guessing a day."""
    matches = set(re.findall(
        r"(?:Bewerbungszeitraum|Bewerbungsfrist) (?:läuft|geht) vom "
        r"(\d{2}\.\d{2}\.\d{4}) bis (?:zum )?(\d{2}\.\d{2}\.\d{4})", text
    ))
    closing_only = set(re.findall(
        r"(?:Bewerbungsfrist|Bewerbungsschluss|Bewerbungsschlusstermin)"
        r"\s*(?::|ist|endet am|läuft bis(?: zum)?|bis(?: zum)?)?\s*"
        r"(\d{2}\.\d{2}\.\d{4})", text
    ))
    if len(matches) > 1:
        raise AdapterError("Conflicting native application windows")
    try:
        if matches:
            began, closes = next(iter(matches))
            opened = datetime.strptime(began, "%d.%m.%Y").date()
            closed = datetime.strptime(closes, "%d.%m.%Y").date()
        elif closing_only:
            if len(closing_only) != 1:
                raise AdapterError("Conflicting native application deadlines")
            opened = None
            closed = datetime.strptime(next(iter(closing_only)), "%d.%m.%Y").date()
        else:
            if re.search(
                r"(?:Bewerbungsfrist|Bewerbungszeitraum|Bewerbungsschluss)"
                r"[^.!?]{0,80}(?:\d{1,2}\.\d{1,2}\.\d{4}|\d{4}-\d{2}-\d{2})", text
            ):
                raise AdapterError("Unreadable explicit native application deadline")
            return None
        if opened and opened > closed:
            raise AdapterError("Native application window reversed")
    except ValueError as error:
        raise AdapterError("Invalid native application dates") from error
    if closing_only and any(
        datetime.strptime(value, "%d.%m.%Y").date() != closed for value in closing_only
    ):
        raise AdapterError("Conflicting native application deadlines")
    return {"opens": opened.isoformat() if opened else None, "closes": closed.isoformat()}


def compact_qualification(text):
    """Preserve qualification alternatives and numeric thresholds in recaps."""
    text = text.replace("\u200b", "").replace("\xad", "")
    for before, after in _FACT_CONTRACTIONS:
        text = text.replace(before, after)
    return " ".join(text.split()).strip(" .;,")


def summarize_detail(detail):
    sections = detail["sections"]
    qualifications = sections.get(
        "Anforderungen an die Qualifikation",
        sections.get("Anforderung an die Qualifikation", []),
    )
    if not qualifications:
        qualifications = [
            value
            for heading, values in sections.items()
            if re.search(
                r"qualifikation|anforderungen|ihr profil|voraussetzungen|"
                r"was sie mitbringen", heading, re.I
            )
            for value in values
        ]
    qualifications = [value for value in qualifications if value.strip()]
    if not qualifications:
        raise AdapterError("Missing native qualification or eligibility section")
    documents = []
    benefits = sections.get("Das bieten wir", [])
    for heading, values in sections.items():
        if heading.startswith(
            ("Folgende Dokumente sind", "Folgende Unterlagen sind")
        ):
            documents.extend(values)
    facts = []
    for requirement in qualifications:
        if nonspecific_personality(requirement):
            continue
        value = compact_qualification(requirement)
        if value:
            facts.append(value)
    docs = []
    for value in documents:
        if value.startswith(
            (
                "Für eine zügige",
                "Kontakt für",
                "Der Bruttostundenlohn",
                "Das Bruttomonatsentgelt",
                "Höhe des aktuellen Mindestlohns",
                "Weitere Informationen",
            )
        ):
            continue
        if re.search(r"Bachelorstudierende.*(?:CP|CreditPoints)", value):
            facts.append(compact_qualification(value))
            continue
        if re.search(
            (
                r"Lebenslauf|Anschreiben|Motivationsschreiben|"
                r"Immatrikulations|Notenspiegel|Notenübersicht|"
                r"Arbeitserlaubnis|Aufenthaltserlaubnis|"
                r"Führungszeugnis|Zeugnis|Bescheinigung|Zertifikat|"
                r"Abschluss|Portfolio|Arbeitsprobe|Mappe"
            ),
            value,
            re.IGNORECASE,
        ):
            docs.append(compact_qualification(value))
        else:
            # A document clause in the publisher's document section remains
            # relevant even when it uses a previously unseen document name.
            value = compact_qualification(value)
            if value:
                docs.append(value)
    if docs:
        facts.append("Dok.: " + ", ".join(docs))
    requirements = [
        "Qualifikation: " + fact
        for fact in facts
        if not fact.startswith("Dok.:")
    ]
    requirements.extend("Dokument: " + doc for doc in docs)
    text = detail["description_text"]
    window = application_window(text)
    if window and window["opens"]:
        facts.append("Bewerbung ab " + window["opens"])
    starts = set(
        re.findall(
            r"starten (?:zum|im) (\d{2}\.\d{2}\.\d{4}|[A-Za-zäöüÄÖÜ]+ \d{4})",
            text,
        )
    )
    title_years = set(re.findall(r"\b20\d{2}\b", detail["title"]))
    if len(starts) > 1:
        raise AdapterError("Conflicting native start dates", "parse")
    if starts:
        facts.append("Start: " + next(iter(starts)))
    if starts and title_years:
        start = next(iter(starts))
        start_year = re.search(r"20\d{2}", start).group()
        if start_year not in title_years:
            facts.append(
                "Titeljahr "
                + "/".join(sorted(title_years))
                + "; Start "
                + start
            )
    pay = []
    for clause in benefits:
        if re.fullmatch(
            (
                r"Attraktive Vergütung & (\d+) Urlaubstage \(\+ "
                r"24\.12\. und 31\.12\. frei\)"
            ),
            clause,
        ):
            days = re.search(r"(\d+) Urlaubstage", clause).group(1)
            pay.append(days + " Urlaubstage+24./31.12. frei")
        elif clause.startswith(
            ("Attraktive Ausbildungsvergütung", "Attraktive Vergütung")
        ):
            match = re.fullmatch(
                (
                    r"Attraktive (?:Ausbildungsvergütung|Vergütung) "
                    r"von monatlich (über )?([\d.,]+)\s*€"
                ),
                clause,
            )
            if not match:
                continue
            pay.append((">" if match[1] else "") + match[2] + "€/Monat")
        elif re.fullmatch(
            r"\d+ Urlaubstage \+ 24\.12\. und 31\.12\. frei", clause
        ):
            pay.append(clause.split()[0] + " Urlaubstage+24./31.12. frei")
        elif re.fullmatch(r"\d+-Stunden-Woche", clause):
            pay.append(clause.split("-")[0] + "h/W")
        elif re.fullmatch(
            r"(\d+)-Stunden-Woche, flexible Arbeitszeit, mobile Arbeit", clause
        ):
            hours = clause.split("-")[0]
            pay.append(hours + "h/W; flexibel/mobil")
        elif clause.startswith("Das Bruttomonatsentgelt für diese Stelle"):
            pattern = (
                r"Das Bruttomonatsentgelt für diese Stelle liegt auf "
                r"Basis einer (\d+)-Stunden-Woche, gestaffelt nach "
                r"dem jeweiligen Beschäftigungsjahr, bei ([\d.]+) € "
                r"\(1\. Jahr\), ([\d.]+) € \(2\. Jahr\) und ([\d.]+) "
                r"€ \(3\. Jahr\)\. Hinzu kommt eine monatliche Zulage "
                r"i\.H\.v\. (\d+) € sowie eine Beteiligung am "
                r"variablen Bonus zu (\d+)%\."
            )
            match = re.fullmatch(pattern, clause)
            if not match:
                continue
            hours, first, second, third, allowance, bonus = match.groups()
            pay.append(
                "Jahr1/2/3: "
                + "/".join((first, second, third))
                + "€ brutto/Monat+"
                + allowance
                + "€ Zulage; "
                + bonus
                + "% variabler Bonus; "
                + hours
                + "h/W"
            )
        elif clause == (
            "Seminare zu wissenschaftlichem Arbeiten und "
            "überfachlicher Qualifizierung"
        ):
            pay.append("Wissenschafts-/Qualifizierungsseminare")
        elif clause.startswith(
            "Teilnahme am Doktorandenkolleg zum wissenschaftlichen Austausch"
        ):
            pay.append("Doktorandenkolleg")
        elif clause == "Tarifliche Urlaubstage + 24.12. und 31.12. frei":
            pay.append("Tarifurlaub (Zahl offen)+24./31.12. frei")
        elif clause == "Bildungs- und Beratungsangebote":
            pay.append("Bildungs-/Beratungsangebote")
        elif clause == "Flexible Arbeitszeiten":
            pay.append("flexible Arbeitszeiten")
        elif clause == "Mobiles Arbeiten":
            pay.append("mobiles Arbeiten")
        elif clause == (
            "Individuelle Sonderzahlung: Zusätzlich zum "
            "Fixgehalt bieten wir eine variable Sonderzahlung, "
            "die sich an Ihrer regelmäßigen Leistungsbeurteilung "
            "orientiert"
        ):
            pay.append("leistungsabhängige variable Sonderzahlung")
        elif clause == (
            "30 Urlaubstage + 24.12. und 31.12. frei zzgl. 6 "
            "Tage Tarifliche Freistellungszeit (Anspruch ab zwei "
            "Jahren Konzernzugehörigkeit)"
        ):
            pay.append(
                (
                    "30 Urlaubstage+24./31.12. frei; 6 Freistelltage "
                    "ab 2 Konzernjahren"
                )
            )
        elif clause == "Dienstwagen inkl. Nutzung für private Zwecke":
            pay.append("Dienstwagen privat nutzbar")
        elif clause == (
            "Beteiligung am Zeit-Wertpapier mit dem Anspruch auf "
            "bezahlte Freistellung unmittelbar vor dem Übergang "
            "in die gesetzliche Altersrente"
        ):
            pay.append("Zeit-Wertpapier: bezahlt frei vor Altersrente")
        elif clause == "Erstklassige Gesundheitsangebote on the Job":
            pay.append("Gesundheitsangebote bei der Arbeit")
        elif clause.startswith("Das Einstiegsmonatsbruttoentgelt kann"):
            match = re.fullmatch(
                (
                    r"Das Einstiegsmonatsbruttoentgelt kann für diese "
                    r"Stelle bei einer (\d+)[-‑]Stunden[-‑]Woche "
                    r"([\d.,]+) € betragen\."
                ),
                clause,
            )
            if not match:
                continue
            pay.append(
                "Einstieg kann "
                + match[2]
                + "€ brutto/Monat bei "
                + match[1]
                + "h/W betragen"
            )
        elif clause == "Betriebsrente":
            pay.append("Betriebsrente")
        elif clause == "Sonderkonditionen bei Kauf und Leasing von Fahrzeugen":
            pay.append("Fahrzeugkauf/-leasing: Sonderkond.")
        elif (
            clause
            == "FahrradleasingÜbernahmemöglichkeit nach erfolgreichem Abschluss"
        ):
            pay.append("Radleasing; Übernahme bei Abschluss möglich")
        elif clause == "Fahrradleasing":
            pay.append("Radleasing")
        elif clause == "Übernahmemöglichkeit nach erfolgreichem Abschluss":
            pay.append("Übernahme bei Abschluss möglich")
        elif clause.startswith(
            (
                "Haben wir Ihr Interesse",
                "Weitere Informationen",
                "Wir freuen uns",
                "Kontakt für",
            )
        ):
            continue
        # Unrecognized optional benefit wording is not an unreadable job.
    if pay:
        facts.append("; ".join(pay))
    internship_or_thesis = detail["level"] == "Praktikanten" or (
        detail["level"] == "Studierende"
        and re.search(r"Abschlussarbeit|Masterarbeit", detail["title"])
    )
    if internship_or_thesis:
        minimum_wage = (
            "Der Bruttostundenlohn für Praktika (auch Pflichtpraktika) und "
            "Abschlussarbeiten entspricht der Höhe des aktuellen Mindestlohns"
        )
        if minimum_wage in text:
            facts.append("Praktikum/Abschlussarbeit: aktueller Mindestlohn")
    elif detail["level"] == "Studierende":
        wages = re.findall(
            r"Bruttostundenlohn für Werkstudierende beträgt aktuell "
            r"([\d.,]+) €",
            text,
        )
        if wages:
            if len(set(wages)) != 1:
                raise AdapterError("Conflicting student pay", "parse")
            facts.append(wages[0] + "€ brutto/h")
    duration = re.findall(r"mindestens (zehn|drei|\d+) (Wochen|Monate)", text)
    for count, unit in sorted(set(duration)):
        facts.append(
            "mindestens "
            + {"zehn": "10", "drei": "3"}.get(count, count)
            + " "
            + unit
        )
    # The existing evidence array retains every extracted objective clause.
    # The overview selects semantic groups consistently, never slices text.
    overview = facts[:1]
    for item in facts[1:]:
        if re.search(
            (
                r"Studienleistung|(?:DE|EN)\b.*[ABC][12]|"
                r"(?:Sprachniveau|Mindestalter|Führerschein|"
                r"Startalter|Grundstudium|Bachelorstudierende)|"
                r"Titeljahr|Start:|Bewerbung ab|mindestens \d+ "
                r"(?:Wochen|Monate)"
            ),
            item,
        ):
            overview.append(item)
    overview.extend(pay)
    overview.extend(
        item
        for item in facts
        if re.fullmatch(
            (
                r"[\d.,]+€ brutto/h|Praktikum/Abschlussarbeit: "
                r"aktueller Mindestlohn"
            ),
            item,
        )
    )
    notice = "Weitere Fach-/Dokumentanforderungen: offizielle Ausschreibung prüfen"
    # Retain complete clauses instead of truncating text or failing a readable
    # posting on the summary's website length limit. The requirements array and
    # official individual vacancy link retain the fuller eligibility context.
    selected = []
    for item in dict.fromkeys(overview):
        candidate = "; ".join(selected + [item, notice]) + "."
        if len(candidate.encode("utf-16-le")) // 2 <= 600:
            selected.append(item)
    if not selected:
        selected.append("Volkswagen AG: " + detail["level"])
    summary = "; ".join(selected + [notice]) + "."
    return summary, window, requirements


def nonspecific_personality(text):
    """Omit exact generic traits while retaining mixed technical clauses."""
    return text in {
        "Ausgeprägte Team- und Kommunikationsfähigkeit",
        "Selbstständige, strukturierte und zuverlässige Arbeitsweise",
        "Selbstständige, strukturierte und engagierte Arbeitsweise",
        "Selbstständige und strukturierte Arbeitsweise",
        "Selbständige und strukturierte Arbeitsweise",
        "Teamfähigkeit und eine ausgeprägte Kommunikationsfähigkeit",
        "Ausgeprägte Kommunikations- und Teamfähigkeit",
        "Hohe Eigeninitiative sowie wissenschaftliche Neugier",
        "Ausgeprägte analytische und konzeptionelle Denkweise",
        "Stark ausgeprägter Sinn für Kreativität",
        "Klaren Denkvermögen und zielgerichtetem Arbeiten",
        "Einsatzbereitschaft sowie eine selbständige Arbeitsweise",
    }


_FACT_CONTRACTIONS = (
    (
        "Für eine zügige und optimale Bearbeitung fordern wir vollständige "
        "Bewerbungsunterlagen:",
        "",
    ),
    (
        "Aktueller vollständiger Lebenslauf, der unter anderem die derzeitige "
        "Tätigkeit verdeutlicht",
        "aktueller vollständiger CV",
    ),
    (
        (
            "Alle Seiten des letzten Zeugnisses sowie alle "
            "erreichten Schulabschlüsse (bei ausländischen "
            "Zeugnissen beglaubigte deutsche Übersetzung)"
        ),
        (
            "letztes Zeugnis vollständig+alle Schulabschlüsse; "
            "ausländisch: beglaubigte DE-Übersetzung"
        ),
    ),
    (
        "Auswahlverfahren, Ausbildung und Prüfungen finden auf Deutsch statt",
        "Auswahl/Ausbildung/Prüfung auf DE",
    ),
    (
        "Abitur mit einem Durchschnitt von mindestens ",
        "Abitur-Schnitt mindestens ",
    ),
    (
        "Gute Noten in studiennahen Leistungskursen",
        "gute fachnahe Leistungskursnoten",
    ),
    (
        (
            "Abgeschlossene Schulausbildung, min. ein "
            "Realschulabschluss wird empfohlen"
        ),
        "Schule abgeschlossen; Realschulabschluss empfohlen",
    ),
    ("Abgeschlossene Schulausbildung", "Schule abgeschlossen"),
    ("Lust, sich mit ", "Interesse: "),
    (
        " zu beschäftigen und innovative Lösungen zu entwickeln",
        "+innovative Lösungen",
    ),
    (" zu beschäftigen", ""),
    ("Interesse an den Fächern ", "Interesse: "),
    ("Besonders Ihr ", ""),
    ("Besonders Ihre ", ""),
    ("Besonders ihr ", ""),
    (" zeichnen Sie aus", ""),
    ("Deutsch Sprachniveau ", "DE "),
    ("Englisch Sprachniveau ", "EN "),
    ("Deutsch und Englisch Sprachniveau ", "DE UND EN "),
    (
        "Deutsch und Englisch Sprach- und Schriftniveau ",
        "DE UND EN mündlich/schriftlich ",
    ),
    ("Sprachniveau Deutsch ", "DE "),
    ("Sprachniveau Englisch ", "EN "),
    ("Gute bis sehr gute Studienleistungen", "gut–sehr gute Studienleistungen"),
    ("Sehr gute Studienleistungen", "sehr gute Studienleistungen"),
    ("Studierende ", "Studium: "),
    ("in den Bereichen ", ""),
    ("im Bereich ", ""),
    ("Fachrichtung ", ""),
    ("vergleichbare Studienrichtungen", "vergleichbare Fächer"),
    ("vergleichbaren Studienrichtungen", "vergleichbare Fächer"),
    ("vergleichbarer Studienrichtungen", "vergleichbare Fächer"),
    ("erfolgreich absolviertem Grundstudium", "abgeschlossenem Grundstudium"),
    ("Credit Points", "CP"),
    ("Gute Kenntnisse in der ", "gute Kenntnisse: "),
    ("Gute Kenntnisse im ", "gute Kenntnisse: "),
    ("Gute Kenntnisse ", "gute Kenntnisse "),
    ("Grundkenntnisse im Bereich ", "Grundlagen: "),
    ("Grundkenntnisse in der ", "Grundlagen: "),
    ("Grundkenntnisse in ", "Grundlagen: "),
    ("Grundlagen in ", "Grundlagen: "),
    ("Kenntnisse im Umgang mit ", "Kenntnisse: "),
    ("Kenntnisse im Bereich ", "Kenntnisse: "),
    ("Kenntnisse über die Durchführung von ", "Kenntnisse: "),
    ("Kenntnisse in ", "Kenntnisse: "),
    ("Sicherer Umgang mit den gängigen ", "sicher: "),
    ("Sicherer Umgang mit ", "sicher: "),
    ("Erfahrung in ", "Erfahrung: "),
    ("Erfahrungen in ", "Erfahrungen: "),
    ("Ausgeprägte ", "starke "),
    ("Kommunikationsfähigkeit", "Kommunikation"),
    ("Problemlösungskompetenz", "Problemlösen"),
    ("Kooperationsbereitschaft", "Kooperation"),
    ("Organisationsstärke", "Organisation"),
    ("Teamfähigkeit", "Teamarbeit"),
    (
        "Selbstständige, strukturierte und zuverlässige Arbeitsweise",
        "selbstständig, strukturiert UND zuverlässig",
    ),
    ("sorgfältige Arbeitsweise", "sorgfältig"),
    ("modernen Technologien in der Automobilindustrie", "moderner Autotechnik"),
    ("logisches und analytisches Denken", "logisch UND analytisch"),
    (
        "Spaß an innovativen Problemlösungsstrategien",
        "innovatives Problemlösen",
    ),
    (
        "tiefes Verständnis für technische Zusammenhänge",
        "tiefes technisches Verständnis",
    ),
    ("MS-Office-Anwendungen", "MS Office"),
    (
        "Erstellung und Bearbeitung von Medieninhalten (Bilder, Logos, Videos, "
        "usw.)",
        "Medienerstellung/-bearbeitung (Bild/Logo/Video)",
    ),
    ("Gestaltung und Pflege von Webseiten", "Webgestaltung/-pflege"),
    ("Arbeitsweise", "Arbeit"),
    ("Aktuelle Immatrikulationsbescheinigung", "aktuelle Immatrikulation"),
    ("Aktueller Notenspiegel", "aktueller Notenspiegel"),
    (
        (
            "Bei einem Pflichtpraktikum zusätzlich eine "
            "Bescheinigung der Hochschule"
        ),
        "Pflichtpraktikum: Hochschulnachweis",
    ),
    (
        "Arbeitserlaubnis für Nicht-EU Bürgerinnen / Bürger",
        "Nicht-EU: Arbeitserlaubnis",
    ),
    ("Anschreiben und Lebenslauf", "Anschreiben+CV"),
    ("Studierende im Bachelorstudium", "Bachelor"),
    ("Studium: im Bachelorstudium", "Bachelor"),
    (
        "Masterstudierende mit guten bis sehr guten Studienleistungen",
        "Master; Studienleistung gut–sehr gut:",
    ),
    (
        "Studium: mit guten bis sehr guten Studienleistungen",
        "Studium; Studienleistung gut–sehr gut:",
    ),
    (
        (
            "Gute Programmierkenntnisse, vorzugsweise in Python "
            "(oder einer vergleichbaren Programmiersprache) sowie "
            "Erfahrung mit GenAI, LLMs und AI-gestützten "
            "Engineering-Workflows"
        ),
        (
            "gut programmieren; Python oder vergl. Sprache "
            "bevorzugt; Erfahrung GenAI, LLMs UND AI-Engineering"
        ),
    ),
    (
        (
            "Erste Kenntnisse: Simulations- und "
            "Engineering-Werkzeugen (z. B. MATLAB/Simulink, LTspice, "
            "PCB-Entwicklungsumgebungen oder vergleichbare Software) "
            "sind von Vorteil"
        ),
        "erste Simulations-/Engineering-Kenntnisse (MATLAB/Simulink, LTspice, "
        "PCB-Tools oder vergl.) vorteilhaft",
    ),
    (
        (
            "Erste Kenntnisse oder Erfahrungen CFD-Berechnung und "
            "1-D-Berechnung sind wünschenswert"
        ),
        "CFD- UND 1-D-Kenntnisse/Erfahrung erwünscht",
    ),
    (
        "Gutes Verständnis für komplexe technische Zusammenhänge",
        "gutes komplexes Technikverständnis",
    ),
    (
        (
            "Kreativität sowie Interesse an der Entwicklung neuer "
            "Ansätze und Methoden"
        ),
        "Kreativität UND neue Methoden",
    ),
    (
        "Selbstständige, strukturierte und engagierte Arbeit",
        "selbstständig, strukturiert UND engagiert",
    ),
    (
        (
            "Versiert im Skizzieren von Konzepten, der Illustration "
            "mit Photoshop und dem Erstellen von 3D-Modellen"
        ),
        "versiert: Konzeptskizzen, Photoshop-Illustration UND 3D-Modellierung",
    ),
    ("Stark ausgeprägter Sinn für Kreativität", "stark kreativ"),
    (
        "Klaren Denkvermögen und zielgerichtetem Arbeiten",
        "klar denken UND zielgerichtet arbeiten",
    ),
    ("Deutsch und EN ", "DE UND EN "),
    ("Englisch und DE ", "EN UND DE "),
    ("Gute bis sehr gute ", "gut–sehr gute "),
    ("mit guten bis sehr guten ", "mit gut–sehr guten "),
    ("mit sehr guten ", "mit sehr guten "),
    ("Grundkenntnisse mit ", "Grundlagen: "),
    ("sind wünschenswert", "erwünscht"),
    ("sind von Vorteil", "vorteilhaft"),
    ("ist wünschenswert", "erwünscht"),
    ("ist von Vorteil", "vorteilhaft"),
    ("idealerweise", "bevorzugt"),
    ("vorzugsweise", "bevorzugt"),
    ("Studienrichtungen", "Fächer"),
    ("Studiengänge", "Fächer"),
    ("Studienrichtung", "Fach"),
    ("oder einer vergleichbaren ", "oder vergl. "),
    ("oder vergleichbare ", "oder vergl. "),
    ("Erste Kenntnisse ", "erste Kenntnisse "),
    (
        "in der Programmierung und Datenanalyse",
        "Programmierung UND Datenanalyse",
    ),
    ("Begeisterung für Themen rund um Mobilität", "Mobilitätsinteresse"),
    (
        (
            "Relevante Erfahrungen in der Beratung, Automobilbranche "
            "oder Industrie"
        ),
        "relevante Beratungs-, Auto- oder Industrieerfahrung",
    ),
    (
        (
            "Erfolgreiches bestandenes 1. Staatsexamen, Verständnis "
            "für wirtschaftliche und technische Zusammenhänge"
        ),
        (
            "1. Staatsexamen bestanden; wirtschaftliches UND "
            "technisches Verständnis"
        ),
    ),
    (
        "Freude an juristisch anspruchsvoller Tätigkeit, ",
        "Interesse an anspruchsvoller juristischer Arbeit; ",
    ),
    (
        "Einsatzbereitschaft sowie eine selbständige Arbeit",
        "einsatzbereit UND selbstständig",
    ),
    (
        (
            "Begeisterung, als Jurist/in in einem internationalen "
            "Unternehmen tätig zu sein"
        ),
        "Interesse an internationaler juristischer Tätigkeit",
    ),
    (
        (
            "logistischen Prozessen in der Automobilindustrie und "
            "modernen Technologien"
        ),
        "Automobillogistik UND moderner Technik",
    ),
    (
        "technischen Zeichnungen sowie modernen Technologien",
        "Technikzeichnen UND moderner Technik",
    ),
    (
        "technischen Zeichnungen und modernen Technologien",
        "Technikzeichnen UND moderner Technik",
    ),
    (
        "Programmiersprachen, Coding und IT-Sicherheit",
        "Programmiersprachen, Coding UND IT-Sicherheit",
    ),
    (
        "betriebswirtschaftlichen Zusammenhängen in der Automobilindustrie",
        "Automobilwirtschaft",
    ),
    ("aktueller vollständiger CV", "CV aktuell/vollständig"),
    (
        "letztes Zeugnis vollständig+alle Schulabschlüsse",
        "letztes Zeugnis alle Seiten+alle Schulabschlüsse",
    ),
    ("Auswahl/Ausbildung/Prüfung auf DE", "Auswahl/Ausbildung/Prüfung DE"),
    (
        "Mindestalter 16 ½ bei Ausbildungsstart und Führerschein Klasse B "
        "spätestens 18 Monate nach Ausbildungsbeginn",
        "Startalter≥16½; Führerschein B spätestens 18 Monate nach Start",
    ),
    (
        "Lust sich mit Rettungstechniken sowie Maßnahmen zur Brandbekämpfung",
        "Interesse: Rettung UND Brandbekämpfung",
    ),
    (
        (
            "Sicherheitstechnik und Wartung von Hard- und "
            "Softwarekomponenten sowie IT-Systemen"
        ),
        "Sicherheitstechnik UND Hard-/Software-/IT-Wartung",
    ),
    (
        "Software im Bereich IT-Sicherheit sowie Netzwerk- und "
        "Kommunikationstechnik",
        "IT-Sicherheitssoftware, Netzwerk-/Kommunikationstechnik",
    ),
    (
        "Arbeits- und Aufenthaltserlaubnis für Nicht-EU-Bürgerinnen / -Bürger",
        "Nicht-EU: Arbeits-/Aufenthaltserlaubnis",
    ),
    (
        "Arbeits- und Aufenthaltserlaubnis für Nicht-EU Bürgerinnen / Bürger",
        "Nicht-EU: Arbeits-/Aufenthaltserlaubnis",
    ),
    (
        "Ggf. Arbeits- und Aufenthaltserlaubnis inkl. Zusatzblatt für Nicht-EU "
        "Bürgerinnen / Bürger",
        "ggf. Nicht-EU: Arbeits-/Aufenthaltserlaubnis+Zusatzblatt",
    ),
    (
        "Ggf. Arbeits- und Aufenthaltserlaubnis inkl. Zusatzblatt für "
        "Nicht-EU-Bürgerinnen / -Bürger",
        "ggf. Nicht-EU: Arbeits-/Aufenthaltserlaubnis+Zusatzblatt",
    ),
    (
        "Ggf. Arbeits- und Aufenthaltserlaubnis inkl. Zusatzblatt für "
        "Nicht-EU-Bürgerinnen/-Bürger",
        "ggf. Nicht-EU: Arbeits-/Aufenthaltserlaubnis+Zusatzblatt",
    ),
    (
        "Gute Kommunikations- und Teamarbeit",
        "gute Kommunikation UND Teamarbeit",
    ),
    ("sicher: den MS Office", "sicher: MS Office"),
    ("Idealerweise", "bevorzugt"),
    ("oder vergleichbarer", "oder vergl."),
    (
        "Gut bis sehr gut abgeschlossenes Studium mit Promotionsberechtigung",
        "Promotionsberechtigter Abschluss gut–sehr gut",
    ),
    ("Künstliche Intelligenz", "KI"),
    ("Generativer Künstlicher Intelligenz", "GenAI"),
    (
        "Multi-Agenten-Systemen oder verwandten Technologien",
        "Multi-Agenten-Systeme oder Verwandtes",
    ),
    ("Wirtschaftsingenieurwissenschaften", "Wirtschaftsingenieurwiss."),
    (
        "Softwareentwicklung oder der Entwicklung datenbasierter Systeme",
        "Software- oder datenbasierte Systementwicklung",
    ),
    (
        "Interesse an wissenschaftlicher Forschung und der Anwendung moderner "
        "KI-Verfahren auf reale Problemstellungen",
        "Forschungsinteresse UND reale KI-Anwendung",
    ),
    (
        "Aktueller Notenspiegel / Master- oder Diplomzeugnis",
        "Notenspiegel / Master- oder Diplomzeugnis",
    ),
    (
        "Ausgeprägte analytische und konzeptionelle Denkweise",
        "stark analytisch UND konzeptionell",
    ),
    ("Vorlage eines aktuellen Führungszeugnisses", "aktuelles Führungszeugnis"),
    ("gut–sehr gute Studienleistungen", "Studienleistungen gut–sehr gut"),
    ("sehr gute Studienleistungen", "Studienleistungen sehr gut"),
    (
        "Abgeschlossene Schulausbildung, mind. ein Realschulabschluss wird "
        "empfohlen",
        "Schule abgeschlossen; Realschulabschluss empfohlen",
    ),
    (
        "Schule abgeschlossen, mind. ein Realschulabschluss wird empfohlen",
        "Schule abgeschlossen; Realschulabschluss empfohlen",
    ),
    (
        (
            "Kreativität, gestalterisches Verständnis sowie ein "
            "ausgeprägtes Gespür für Farben und Formen"
        ),
        "kreativ; starkes Gestaltungs-/Farb-/Formverständnis",
    ),
    (
        "Interesse an Gestaltung, Medien, digitalen Technologien und kreativen "
        "Prozessen",
        "Interesse: Gestaltung, Medien, digitale Technik UND kreative Prozesse",
    ),
    (
        (
            "Bitte fügen Sie Ihrer Bewerbung 5 bis 10 Arbeitsproben "
            "als eine zusammengefasste PDF-Datei bei. Die "
            "Arbeitsproben sollen Ihre fachlichen Fähigkeiten und "
            "Ihre Arbeitsweise veranschaulichen und jeweils mit "
            "einer kurzen Beschreibung (Thema, Zielsetzung und Ihr "
            "Beitrag) versehen sein. Bei Teamprojekten bitten wir "
            "zusätzlich um eine kurze Erläuterung Ihrer Rolle im "
            "Projekt."
        ),
        (
            "5–10 Arbeitsproben in 1 PDF; je Thema/Ziel/eigener "
            "Beitrag; Team: eigene Rolle erklären"
        ),
    ),
    ("Deutsch oder EN ", "DE ODER EN "),
    ("Sutidenleistungen", "Studienleistungen"),
    (
        (
            "tiefes technisches Verständnis, -Dokumentationen und - "
            "Programmen zeichnet Sie aus"
        ),
        (
            "tiefes Verständnis: technische Zusammenhänge, "
            "Dokumentationen UND Programme"
        ),
    ),
    (
        (
            "Bitte fügen Sie Ihrer Bewerbung 5 bis 10 Arbeitsproben "
            "als eine zusammengefasste PDF-Datei bei. Die "
            "Arbeitsproben sollen Ihre fachlichen Fähigkeiten und "
            "Ihre Arbeit veranschaulichen und jeweils mit einer "
            "kurzen Beschreibung (Thema, Zielsetzung und Ihr "
            "Beitrag) versehen sein. Bei Teamprojekten bitten wir "
            "zusätzlich um eine kurze Erläuterung Ihrer Rolle im "
            "Projekt."
        ),
        (
            "5–10 Arbeitsproben in 1 PDF; je Thema/Ziel/eigener "
            "Beitrag; Team: eigene Rolle erklären"
        ),
    ),
)


def publish(outcome):
    """Publish a complete successful pair, or update only last-good metadata."""
    baseline = outcome["baseline"]
    previous = outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            old = data_source.read(SOURCE, baseline, "data.json", [])
            validate_records(old)
            if previous and previous.get("record_count") != len(old):
                raise AdapterError("Previous Volkswagen record count disagrees")
            profiles = outcome["profiles"]
            records = [make_record(profile, checked) for profile in profiles]
            validate_records(records)
            records = remove_expired_records(records)
            fresh_records(records, old, outcome["attempt"], checked)
            files["data.json"] = records
            retained = {record["id"] for record in records}
            print(f"Formatted {len(profiles)} current qualifying JobIDs; "
                  f"excluded {len(profiles) - len(records)} expired; "
                  f"retained {sum(record['id'] in retained for record in old)} "
                  f"of {len(old)} previous IDs.", flush=True)
        except Exception as error:
            outcome.update(state="failed", stage="format",
                           error=" ".join(str(error).split())[:250])
    success = outcome["state"] == "success"
    if not success and not previous:
        return
    count = len(files["data.json"]) if success else previous["record_count"]
    metadata = {
        "display_name": "Volkswagen",
        "source": SOURCE,
        "name": SOURCE_NAME,
        "description": DESCRIPTION,
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "attribution": ATTRIBUTION,
        "state": outcome["state"],
        "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else previous.get("last_success_at"),
        "last_checked_at": checked if success else previous.get("last_checked_at"),
        "record_count": count,
        "message": f"Refresh retained {count} records" if success else "Last good data retained",
        "error": outcome.get("error"),
    }
    if not success:
        metadata["failure_stage"] = outcome["stage"]
    if outcome["rate_limit_strikes"]:
        metadata["rate_limit_strikes"] = outcome["rate_limit_strikes"]
    if outcome["retry_at"] > time.time():
        metadata["retry_at"] = outcome["retry_at"]
    files["metadata.json"] = metadata
    revision = data_source.commit(SOURCE, baseline, files)
    if success:
        print(f"Published {count} records at data-source revision {revision}", flush=True)
    else:
        print(f"Published {outcome['state']} metadata at {revision}, "
              f"retained {count} records", flush=True)
