"""Format current catalogue facts without publication credentials."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re

from get_data import ALIASES, EN_FIELDS, SK_FIELDS, VISEGRAD_MENUS
from get_data import detail_facts, utc_now

SOURCE = "sk-study-in-slovakia"
SOURCE_URL = "https://www.studyinslovakia.saia.sk/en/main/scholarships"
ATTRIBUTION = "SAIA, n. o. – www.saia.sk"


COUNTRIES = {
    "AT": "Rakúsko", "AU": "Austrália", "BE": "Belgicko",
    "BG": "Bulharsko", "CA": "Kanada", "CH": "Švajčiarsko",
    "CN": "Čína", "CZ": "Česko", "DE": "Nemecko", "EE": "Estónsko",
    "EG": "Egypt", "FI": "Fínsko", "FR": "Francúzsko", "GR": "Grécko",
    "HK": "Hongkong", "HR": "Chorvátsko", "HU": "Maďarsko",
    "ID": "Indonézia", "IE": "Írsko", "IL": "Izrael", "IN": "India",
    "IS": "Island", "IT": "Taliansko", "JO": "Jordánsko", "JP": "Japonsko",
    "KR": "Kórea", "KZ": "Kazachstan", "LT": "Litva", "LU": "Luxembursko",
    "LV": "Lotyšsko", "MD": "Moldavsko", "ME": "Čierna Hora",
    "MK": "Severné Macedónsko", "MX": "Mexiko", "NL": "Holandsko",
    "NO": "Nórsko", "PL": "Poľsko", "PT": "Portugalsko",
    "RO": "Rumunsko", "RS": "Srbsko", "SG": "Singapur",
    "SI": "Slovinsko", "SK": "Slovensko", "TH": "Thajsko",
    "TR": "Turecko", "TW": "Taiwan", "UA": "Ukrajina", "US": "USA",
    "GB": "Spojené kráľovstvo", "ES": "Španielsko",
    "AL": "Albánsko", "BA": "Bosna a Hercegovina", "SE": "Švédsko",
}


def destinations(value):
    names = {name.casefold(): code for code, name in COUNTRIES.items()}
    names.update({"spojené štáty americké": "US", "južná kórea": "KR",
                  "slovakia": "SK", "slovak republic": "SK",
                  "slovenská republika": "SK", "united states": "US"})
    if re.search(r"európska únia|other european|ostatné krajiny|asia|ázia",
                 value, re.I):
        return []
    matches = []
    for name, code in names.items():
        match = re.search(r"(?<!\w)" + re.escape(name) + r"(?!\w)",
                          value.casefold())
        if match:
            matches.append((match.start(), code))
    return list(dict.fromkeys(code for _, code in sorted(matches)))


def classify(title, values):
    description = " ".join((title, values[3], values[4])).casefold()
    if "mentoring" in description or "odborné stáže a pobyty" in description:
        return ["training"], "programme-overview"
    if "letná odborná škola" in description and "daad" in description:
        return ["training", "scholarships"], "programme-overview"
    if "letná odborná škola" in description and "cern" in description:
        return ["training"], "programme-overview"
    if "letný kurz" in description and "politickej" in description:
        return ["training", "scholarships"], "programme-overview"
    if "jazykový kurz" in description or "stážový" in description:
        categories = ["scholarships"]
        if "kurz" in description:
            categories.append("training")
        return categories, "programme-overview"
    if "výskumné stáže" in description or "výskumné granty" in description:
        return ["fellowships"], "programme-overview"
    if "rezidenčný pobyt" in description:
        return ["fellowships"], "programme-overview"
    if "duo-korea" in description:
        return ["scholarships"], "programme-overview"
    if "fulbright" in description and "inter-country" not in description:
        return ["fellowships"], "programme-overview"
    if "national scholarship programme" in description or (
        "národný štipendijný program" in description
    ):
        category = "fellowships" if "postdoktor" in description else (
            "scholarships"
        )
        return [category], "programme-overview"
    institutional = re.search(
        r"\b(?:erc|cost|eureka)\b|msca (?:staff|doctoral|cofund)|"
        r"granty vyšehrad|strategické granty|mini grant|spoločných projektoch|"
        r"fulbright inter-country travel",
        description,
    )
    if institutional and not re.search(
        r"postdoctoral fellowships|postdoktor|výskumný pobyt", title, re.I
    ):
        return ["grants"], "institutional-grant"
    categories = []
    for category, pattern in (
        ("competitions", r"\bcena\b|\bprize\b"),
        ("internships", r"stáž|internship|traineeship"),
        ("fellowships", r"fellowship|postdoktor|postdoc|rezidenčný program"),
        ("scholarships", r"štipend|scholarship"),
        ("grants", r"\bgrant|príspevok|rezidenčný pobyt"),
        ("training", r"kurz|seminár|letná.*škola|summer school|"
                     r"training|jazyk[ao]"),
    ):
        if re.search(pattern, description):
            categories.append(category)
    if "competitions" in categories:
        return ["competitions", "grants"], "programme-overview"
    if "výskumné cesty" in description and "kurzy" in description:
        return ["fellowships", "training"], "programme-overview"
    if "travel grant" in description:
        return ["grants"], "programme-overview"
    if "cotutelle" in description or "bilaterál" in description:
        return ["scholarships"], "programme-overview"
    if "výskumná mobilita" in values[4] and not re.search(
        r"študijná mobilita|študent vysokej školy|bilaterál|riadne",
        values[4] + " " + values[5] + " " + title, re.I,
    ):
        if "scholarships" in categories:
            categories.remove("scholarships")
        if "fellowships" not in categories:
            categories.insert(0, "fellowships")
    if "fellowships" in categories and "scholarships" in categories:
        categories.remove("scholarships")
    if "internships" in categories and "scholarships" in categories:
        if "štipend" not in title.lower():
            categories.remove("scholarships")
    return categories or ["other"], "programme-overview"


MONTHS = {
    name: month
    for month, names in enumerate((
        "january január januára", "february február februára",
        "march marec marca", "april apríl apríla", "may máj mája",
        "june jún júna", "july júl júla", "august augusta",
        "september septembra", "october október októbra",
        "november novembra", "december decembra",
    ), 1)
    for name in names.split()
}


def deadline(text, application=""):
    """Keep ambiguous dates and invalid calendar values unresolved."""
    dates = set()
    clocks = set()
    try:
        for day, month, year in re.findall(
            r"\b(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})\b", text
        ):
            dates.add(datetime(int(year), int(month), int(day)).date())
        for day, month, year in re.findall(
            r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})"
            r"\s+je posledná uzávierka", application, re.I
        ):
            dates.add(datetime(int(year), int(month), int(day)).date())
        prose = (
            r"(?:uzávierk[ay]|termín na podanie žiadosti bol|"
            r"uzatvára sa|deadline|submitted until|"
            r"podávanie žiadostí:\s*\d+\.\s*\w+\s*[-–])"
            r"\s*[:–-]?\s*(\d{1,2})\.?\s+(\w+)\s+(\d{4})"
        )
        for day, name, year in re.findall(prose, application, re.I):
            month = MONTHS.get(name.casefold())
            if month:
                dates.add(datetime(int(year), month, int(day)).date())
        for day, name, year in re.findall(
            r"\b(\d{1,2})\.?\s+(\w+)\s+(\d{4})\b", text
        ):
            month = MONTHS.get(name.casefold())
            if month:
                dates.add(datetime(int(year), month, int(day)).date())
        if len(dates) != 1:
            return None
        closing = dates.pop()
        for match in re.finditer(
            r"(\d{1,2})\.?\s+(\w+)(?:\s+(\d{4}))?"
            r"(?:,\s*|\s+(?:at\s+)?)(\d{1,2}):(\d{2})\s+(CET|CEST)\b",
            application + " " + text, re.I,
        ):
            day, name, year, hour, minute, zone = match.groups()
            if int(day) != closing.day or MONTHS.get(name.casefold()) != (
                closing.month
            ) or (year and int(year) != closing.year):
                continue
            clocks.add((int(hour), int(minute), zone.casefold()))
        if len(clocks) > 1:
            return None
        if not clocks:
            return closing.isoformat()
        hour, minute, zone = clocks.pop()
        offset = timezone(timedelta(hours=2 if zone == "cest" else 1))
        instant = datetime(
            closing.year, closing.month, closing.day, hour, minute,
            tzinfo=offset,
        )
        return instant.astimezone(timezone.utc).isoformat().replace(
            "+00:00", "Z"
        )
    except (ValueError, OverflowError):
        return None


def expired(value, now):
    if not value:
        return False
    if "T" in value:
        return datetime.fromisoformat(value.replace("Z", "+00:00")) < now
    return value < (now - timedelta(hours=12)).date().isoformat()


def normalized(value):
    return re.sub(r"[\W_]+", "", value.casefold())


def same_programme(left, right, title, other_title):
    """Match programme names and applicant evidence across translations."""
    if not all(left[i] and right[i] for i in (3, 5, 11)):
        return False
    if "duo-korea" in title.lower() and "duo-korea" in other_title.lower():
        return "student" in right[5].lower() and "študent" in left[5]
    if "rozběh" in title.lower():
        return left[5] == right[5] and "rozběh" in right[9].lower()
    name = normalized(title.split(" - ")[0]).removesuffix("s")
    if not name or not normalized(other_title).startswith(name):
        return False
    if "staff exchanges" in title.lower():
        return "staff exchanges" in right[9].lower()
    return "výskumný pracovník" in left[5] and "researcher" in right[5]


def programme_summary(title, values, lang, categories, kind):
    """Use short field values and supported benefits, never prose fragments."""
    group, duration = values[5], values[6].rstrip(".")
    support = values[9]
    if lang == "en":
        text = f"Applicants: {group}. " if group not in ("", "other") else ""
        if duration and len(duration) <= 90:
            text += f"Duration: {duration}. "
        if ("Staff Exchanges" in title and "4 years" in support
                and "1 month to 1 year" in support):
            return ("Organisations can fund staff secondments of one month "
                    "to one year within a project lasting up to four years.")
        if ("Fulbright Inter-Country" in title
                and "airfare" in support and "host institution" in support
                and "5 days" in duration):
            return ("A Slovak institution invites a US Fulbright scholar "
                    "for up to five days. The commission pays airfare and "
                    "the host covers meals, lodging and local transport.")
        if "National Scholarship Programme" in title:
            if ("university teachers" in support
                    and "work experience" in support):
                text += "Monthly support varies by degree and experience."
            else:
                amount = re.search(r"(\d+(?:,\d+)?) €/month", support)
                if amount:
                    text += f"Living allowance: €{amount[1]} per month."
            return text.strip()
        if kind == "institutional-grant":
            text += "Funding supports institutional projects."
        elif values[4]:
            text += f"Scope: {values[4]}."
    else:
        text = f"Pre koho: {group}. " if group not in ("", "iné") else ""
        if duration and len(duration) <= 90:
            text += f"Trvanie: {duration}. "
        if ("Národný štipendijný program" in title
                and "životných náklad" in support
                and re.search(r"trvalý[m]? pobyt", support)
                and "cestovný grant" in values[11]):
            if "postdoktorandi" in support:
                text = ("Pre postdoktorandov na oprávnených slovenských "
                        f"výskumných pracoviskách. Trvanie: {duration}. ")
                if "10 rokov" in support and "13 rokov" in support:
                    text += ("Od PhD spravidla najviac 10 rokov, "
                             "v odôvodnených prípadoch 13. ")
            if ("Občania SR bez ohľadu" in support
                    and "EÚ/EHP/Švajčiarska" in support
                    and "trvalým/dlhodobým pobytom v SR" in support):
                text += ("Opis uvádza trvalý pobyt v SR, no zoznam "
                         "oprávnených pripúšťa občanov SR bez ohľadu na "
                         "pobyt. Pre EÚ/EHP a Švajčiarsko platí právo na "
                         "pobyt, pre tretie krajiny trvalý alebo dlhodobý "
                         "pobyt v SR. ")
            else:
                text += "Opis uvádza trvalý pobyt v SR. "
            text += ("Mesačná podpora závisí od životných nákladov v "
                     "cieľovej krajine. O cestovný grant sa žiada osobitne.")
            travel = re.search(
                r"vzdialenosť viac ako (\d+ \d+) km – (\d+ \d+)€", support
            )
            if travel:
                text += f" Nad {travel[1]} km je grant {travel[2]} EUR."
            return text.strip()
        if "Camões" in support and "zahraničných univerzitách" in support:
            text += "Príprava prebieha aj na zahraničných školách. "
        if "na portugalských univerzitách" in support:
            text += "Podpora zahŕňa aktivity na portugalských univerzitách. "
        if "pôžičky" in support and "študentov" in support:
            return ("Ide o pôžičku na štúdium. Výška úveru závisí od "
                    "stupňa štúdia a podmienok fondu.")
        if "ceny Nadácie" in title and "eur" in support.lower():
            return "Výška výskumnej ceny závisí od druhu ocenenia."
        if kind == "institutional-grant":
            text += "Grant je určený na spoluprácu inštitúcií."
            if "až 100 %" in support:
                text += " Grant môže pokryť celý rozpočet projektu."
            if "max. 10 000 EUR na projekt" in support:
                text += " Strop je 10 000 EUR na projekt."
        elif "internships" in categories:
            text += "Program ponúka odbornú prax."
        elif "training" in categories:
            text += "Podpora sa týka odborného alebo jazykového vzdelávania."
        elif values[4]:
            text += f"Zameranie: {values[4]}."
        amount = re.search(
            r"(?:mesačné štipendium vo výške |štipendium vo výške )"
            r"(\d{1,3}(?: \d{3})?) EUR(?:/mesiac| mesačne)",
            support, re.I,
        )
        if not amount:
            amount = re.search(
                r"mesačné štipendium vo výške (\d{1,3}(?: \d{3})?) EUR",
                support, re.I,
            )
        if amount and not re.search(r"príplatok|odstupň|podľa", support):
            text += f" Mesačné štipendium je {amount[1]} EUR."
            cofund = re.search(
                r"Rodičia študenta spolufinancujú pobyt sumou "
                r"(\d+) EUR mesačne", support,
            )
            if cofund:
                text += f" Rodičia prispievajú {cofund[1]} EUR mesačne."
        if "Platená odborná stáž" in support:
            rate = re.search(r"navrhovaná odmena (\d+) EUR za hodinu", support)
            if rate:
                text += f" Navrhovaná odmena je {rate[1]} EUR za hodinu."
        cap = re.search(r"akademický rok je maximálne (\d+ \d+) EUR", support)
        if cap:
            text += f" Ročný strop je {cap[1]} EUR."
            text += " Suma závisí od miesta štúdia."
    return text.strip()


def format_records(entries, pages, previous=(), *, withdrawn=()):
    now = utc_now()
    current = datetime.now(timezone.utc)
    old = {item["id"]: item for item in previous}
    facts = {}
    for pid in entries:
        body, headers, _ = pages[pid]
        lang = "en" if "grants.saia.sk" in entries[pid]["url"] else "sk"
        title, fields, _ = detail_facts(body, lang, headers)
        if normalized(title) != normalized(entries[pid]["title"]):
            raise ValueError(f"Different listing and detail titles: {pid}")
        labels = EN_FIELDS if lang == "en" else SK_FIELDS
        facts[pid] = (lang, [fields.get(label, "") for label in labels])
    records = []
    aliases = {}
    for alias, canonical in ALIASES.items():
        if alias in facts and canonical in facts and same_programme(
            facts[alias][1], facts[canonical][1],
            entries[alias]["title"], entries[canonical]["title"],
        ):
            aliases[alias] = canonical
    for pid, (lang, values) in facts.items():
        if (pid == "835" and "univerzít" in entries[pid]["title"]
                and "konkrétnej talianskej univerzity" in values[11]):
            continue
        if pid in VISEGRAD_MENUS and "schemes" in values[9] and all(
            member in facts for member in VISEGRAD_MENUS[pid]
        ):
            continue
        if pid in aliases:
            continue
        related = [key for key, target in aliases.items() if target == pid]
        related += [menu for menu, members in VISEGRAD_MENUS.items()
                    if pid in members and menu in facts]
        entry = entries[pid]
        url = entry["url"]
        identity = sha256(f"{SOURCE}|{url}".encode()).hexdigest()[:24]
        windows = set()
        for key in [pid, *related]:
            if key != pid and key not in aliases:
                continue
            fields = facts[key][1]
            windows.add(deadline(fields[10], fields[11] + " " + fields[13]))
        elapsed = all(expired(value, current) for value in windows)
        closing = windows.pop() if len(windows) == 1 else None
        if elapsed and (not closing or identity not in old):
            continue
        categories, kind = classify(entry["title"], values)
        if closing and kind == "programme-overview":
            kind = "opportunity"
        text = programme_summary(
            entry["title"], values, lang, categories, kind
        )
        if any(key in aliases for key in related):
            note = (" Other catalogue versions give different application "
                    "details. Confirm the current call." if lang == "en"
                    else " Podmienky sa v katalógoch líšia.")
            if any(facts[key][1][10] != values[10] for key in related
                   if key in aliases):
                text += note
        if lang == "sk" and re.search(
            r"iba slovenskí občania|len pre slovenských študentov",
            values[13], re.I
        ):
            text += " Určené pre slovenských uchádzačov."
        copied = max(pages[key][2] for key in [pid, *related])
        suffix = f" {ATTRIBUTION}; copied {copied}."
        summary = text + suffix
        if len(summary.encode("utf-16-le")) > 1200:
            raise ValueError(f"Summary is too long: {pid}")
        hosts = destinations(values[1])
        for key in related:
            if key in aliases:
                hosts.extend(destinations(facts[key][1][1]))
        if "PT" in hosts and "Camões" in values[9] and (
            "na portugalských univerzitách" not in values[9]
        ):
            hosts.remove("PT")
        if "staff exchanges" in entry["title"].lower():
            hosts = []
        if "Schuman Program" in entry["title"] and "EU" in entry["title"]:
            hosts = []
        record = dict(
            id=identity, title=entry["title"], url=url, source=SOURCE,
            source_url=SOURCE_URL, publisher_country="SK", language=lang,
            summary_language=lang, summary=summary,
            category=categories[0], kind=kind,
            categories=categories, deadline=closing,
            status="expired" if elapsed else "unknown",
            host_countries=list(dict.fromkeys(hosts)),
            eligible_countries=[], published_at=None,
            created_at=now, updated_at=now, first_seen_at=now,
            last_seen_at=now, last_checked_at=now,
            classification=dict(
                method="catalogue-fields",
                status="classified" if categories != ["other"] else "unknown",
                evidence=[values[3], values[4], values[5]]
                + [facts[key][1][5] for key in related if key in aliases],
            ),
        )
        prior = old.get(identity)
        if prior:
            for key in ("created_at", "first_seen_at"):
                record[key] = prior[key]
            changes = (
                "title", "url", "category", "categories", "kind", "status",
                "deadline", "host_countries", "eligible_countries",
                "language", "summary_language", "classification",
            )
            same = all(record[k] == prior.get(k) for k in changes)
            if same and prior["summary"].rsplit(" copied ", 1)[0] == (
                summary.rsplit(" copied ", 1)[0]
            ):
                record["updated_at"] = prior["updated_at"]
        records.append(record)
    for prior in old.values():
        if prior["url"] in withdrawn and prior.get("deadline"):
            records.append(dict(prior, status="expired"))
    return records


def publish():
    from common import data_source

    folder = Path(os.environ["RUNNER_TEMP"])
    result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    head = result["head"]
    meta = data_source.read(SOURCE, head, "metadata.json", {})
    state = result["state"]
    meta.update(state=state, last_attempt_at=result["attempt"],
                timing=result["timing"])
    if state == "success":
        records = result["records"]
        checked = utc_now()
        meta.update(
            source=SOURCE, source_url=SOURCE_URL,
            website_url="https://www.studyinslovakia.saia.sk/",
            name="Study in Slovakia", display_name="SAIA", language="en",
            publisher_country="SK", publisher_type="nonprofit",
            attribution=ATTRIBUTION, last_success_at=checked,
            last_checked_at=checked, status="success", error=None,
            record_count=len(records),
            message="English and Slovak SAIA catalogue programmes",
            description="Noncommercial use. Destination rates unverified.",
        )
        meta.pop("failure_stage", None)
        files = {"metadata.json": meta, "data.json": records}
        revision = data_source.commit(
            SOURCE, head, files, date_zone=data_source.LATEST_DAY
        )
        print("Published records", files["metadata.json"]["record_count"])
    else:
        if not meta.get("last_success_at"):
            raise SystemExit(result["error"])
        meta.update(status="fail", error=result["error"],
                    failure_stage=result["failure_stage"],
                    message="Previous records retained")
        files = {"metadata.json": meta}
        revision = data_source.commit(SOURCE, head, files)
    print("Source revision", revision)
    if state != "success":
        raise SystemExit(result["error"])


if __name__ == "__main__":
    publish()
