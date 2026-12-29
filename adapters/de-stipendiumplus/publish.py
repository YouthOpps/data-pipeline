"""Format shared programmes and exclude completed training editions."""

from datetime import date, datetime, timezone
from hashlib import sha256
import re
from zoneinfo import ZoneInfo

from get_data import HOME

SOURCE = "de-stipendiumplus"
DATE_ZONE = ZoneInfo("Europe/Berlin")
MONTHS = ("Januar Februar März April Mai Juni Juli August September "
          "Oktober November Dezember").split()
EVENT = re.compile(
    r"(\d{1,2})\.\s*(?:bis|[–-])\s*(\d{1,2})\.\s*(\w+)\s+(\d{4})"
)


def format_records(pages, previous):
    now = datetime.now(timezone.utc)
    today = now.astimezone(DATE_ZONE).date()
    stamp = now.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    old = {item["id"]: item for item in previous}
    records = []

    def add(track, url, title, summary, hosts=(), training=False, event=None,
            evidence=(), language="en", completed=False):
        text = pages[url]
        key = sha256(f"{SOURCE}|{track}".encode()).hexdigest()[:24]
        prior = old.get(key, {})
        closed = re.search(
            r"(?:Anmeldung|Bewerbung)\s+(?:ist\s+)?"
            r"(?:geschlossen|beendet|abgeschlossen)", text, re.I
        )
        deadline = None
        expired = False
        match = re.search(
            r"(?:Bewerbungsfrist|Anmeldeschluss)\s*:?\s*"
            r"(\d{1,2})\.(\d{1,2})\.(\d{4})", text, re.I
        )
        if match:
            day, month, year = map(int, match.groups())
            closing = date(year, month, day)
            deadline = closing.isoformat()
            expired = closing < today
        if closed:
            deadline = deadline or prior.get("deadline")
            expired = True
        if expired and (not prior or not deadline):
            print(f"Expired: {track}")
            return
        if completed and not expired:
            print(f"Closed: {track}")
            return
        category = "training" if training else "scholarships"
        record = dict(
            id=key, title=title, summary=summary, url=url, source=SOURCE,
            source_url=HOME, language=language, summary_language="en",
            publisher_country="DE",
            kind="opportunity" if event else "programme-overview",
            category=category, categories=[category], tags=[], location=None,
            host_countries=list(hosts), eligible_countries=[],
            published_at=None, deadline=deadline,
            status="expired" if expired else "unknown",
            classification=dict(method="editorial-review", status="classified",
                                evidence=[url, *evidence]),
        )
        if event:
            record.update(event_start=event[0], event_end=event[1])
        changed = any(prior.get(k) != v for k, v in record.items())
        record.update(
            created_at=prior.get("created_at", stamp),
            first_seen_at=prior.get("first_seen_at", stamp),
            updated_at=stamp if changed else prior["updated_at"],
            last_seen_at=stamp, last_checked_at=stamp,
        )
        records.append(record)

    def read(path):
        url = HOME + path + "/"
        text = pages[url]
        if not text:
            raise ValueError(f"Empty programme page: {path}")
        return url, text

    for group, track in (("studierende", "student"),
                         ("promovierende", "doctoral")):
        url, text = read(group + "/was-bietet-mir-ein-stipendium")
        application, eligibility, faq = [
            read(group + "/" + topic)
            for topic in ("wie-und-wann-bewerbe-ich-mich",
                          "was-sollte-ich-mitbringen",
                          "haeufig-gestellte-fragen")
        ]
        if "Frist" not in application[1] or "Engagement" not in eligibility[1]:
            raise ValueError(f"Unclear {track} application conditions")

        def amount(label):
            values = set(re.findall(label, text, re.I))
            if len(values) != 1:
                raise ValueError(f"Ambiguous {track} funding: {label}")
            return values.pop().replace(".", ",")

        if track == "student":
            allowance = amount(r"Studienkostenpauschale von ([\d.]+) Euro")
            maintenance = amount(
                r"Lebenshaltungsstipendium von bis zu ([\d.]+) Euro")
            if not all(s in faq[1] for s in (
                "Hochschule", "Abitur", "Ausland"
            )):
                raise ValueError("Unclear student eligibility")
            summary = (
                f"Students receive €{allowance} monthly for study costs "
                f"regardless of income and up to €{maintenance} in "
                "means-tested maintenance. Enrolment at a recognised "
                "institution is required. An Abitur is optional. Overseas "
                "study, language courses and internships can qualify. "
                "Foundations assess performance and engagement. Apply "
                "directly to each foundation under its own deadlines."
            )
        else:
            total = amount(r"([\d.]+) Euro im Monat \([\d.]+ Euro Lebenshalt")
            research = amount(r"([\d.]+) Euro Forschungs")
            if not all(s in faq[1] for s in (
                "Staatsangehörigkeit", "Abitur", "cotutelle", "zweite Promotion"
            )):
                raise ValueError("Unclear doctoral eligibility")
            summary = (
                f"Doctoral funding is €{total} monthly including €{research} "
                "for research. Applicants need strong academic results, "
                "engagement and a supervised project. Any nationality can "
                "apply for a German doctorate. Overseas exceptions require "
                "German citizenship or an Abitur earned in Germany. "
                "Cotutelle is possible. Second doctorates generally qualify "
                "only for a new field after a medical degree doctorate. "
                "Each foundation sets its own procedure and deadline."
            )
        add(track + "-scholarships", url,
            f"Begabtenförderungswerke {track} scholarships", summary,
            ["DE"] if track == "doctoral" else [],
            evidence=[application[0], eligibility[0], faq[0]])

    url, text = read("auszubildende")
    add("apprentice-scholarships", url, "Apprentice scholarships",
        "Member foundations offer financial support, mentoring and "
        "workshops for apprentices in recognised vocational training.")
    student, benefits = read("studierende/was-bietet-mir-ein-stipendium")
    if "Aufstiegsstipendium" in benefits:
        add("aufstiegsstipendium", student, "Aufstiegsstipendium",
            "The federal scholarship supports a first degree for qualified "
            "workers with several years of professional experience.",
            evidence=[url] if "Aufstiegsstipendium" in text else [],
            language="de")
    elif "Aufstiegsstipendium" in text:
        raise ValueError("Check relocated Aufstiegsstipendium")

    parent, overview = read("die-werke/gemeinsame-sommerakademie")
    editions = {url for url in pages
                if url.startswith(parent) and url != parent}
    if not editions:
        raise ValueError("Missing academy editions")
    years = set(re.findall(r"Sommerakademie\s+(\d{4})", overview))
    for url in sorted(editions):
        text = pages[url]
        match = EVENT.search(text)
        if not match:
            raise ValueError(f"Unclear academy dates: {url}")
        first, last, month, year = match.groups()
        month_number = MONTHS.index(month) + 1
        start = date(int(year), month_number, int(first))
        end = date(int(year), month_number, int(last))
        if not re.search(
            rf"Sommerakademie\s+{year}", text
        ):
            raise ValueError("Unclear academy identity")
        years.discard(year)
        if end < start:
            raise ValueError("Invalid academy schedule")
        summary = (
            f"Training for funded scholars of the member foundations and "
            f"SBB from {start} to {end}."
        )
        if "Bad Staffelstein" in text:
            summary += " Venue: Bad Staffelstein, Germany."
        if "Gemeinsinn" in text:
            summary += " The theme is coexistence and the common good."
        if "Mitte Februar " + year in text:
            summary += f" Registration is expected from mid-February {year}."
        add("summer-academy-" + year, url, "Gemeinsame Sommerakademie " + year,
            summary, ["DE"] if "Bad Staffelstein" in text else [], True,
            (start.isoformat(), end.isoformat()), evidence=[parent],
            language="de", completed=end < today)

    if years:
        raise ValueError("Missing linked academy edition")
    for url, text in pages.items():
        if not url.startswith(HOME + "die-werke/"):
            continue
        if url.count("/") != 5:
            continue
        heading = text.partition("Zur Startseite")[0]
        if re.search(r"CHIN[-‐– ]KoBe", heading, re.I):
            if not all(word in text for word in ("Taiwan", "Bochum", "China")):
                raise ValueError("Incomplete CHIN-KoBe programme")
            add("chin-kobe", url, "CHIN-KoBe China competence programme",
                "Funded scholars can join language courses, seminars, "
                "a China study trip and a Taiwan academy.",
                ["DE", "CN", "TW"], True)
        elif "Nie wieder" in heading and "Antisemitismus" in heading:
            if "Seminare" not in text or "Workshops" not in text:
                raise ValueError("Incomplete Nie wieder programme")
            add("nie-wieder", url, "Nie wieder!?",
                "Seminars and workshops for funded scholars address "
                "antisemitism and pluralism. Separate evening events "
                "welcome the public.", training=True, language="de")
    if len({item["id"] for item in records}) != len(records):
        raise ValueError("Duplicate programme identity")
    return records
