"""Format Charles University funding records for the public site."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from .get_data import (
    LANGUAGE, PUBLISHER_COUNTRY, SOURCE_ID, SOURCE_URL,
    nodes, one,
)


PRAGUE = ZoneInfo("Europe/Prague")


def utc_now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


def make_record(
    key,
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
        "id": hashlib.sha256(f"{SOURCE_ID}|{key}".encode()).hexdigest()[:24],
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


def programme(
    key,
    title,
    url,
    text,
    facts,
    summary,
    hosts=(),
    eligible=(),
    deadline=None,
    opening=None,
    rolling=False,
    category="scholarships",
):
    """Normalize only directly supported, reviewed funding programme facts."""
    evidence = []
    for fact in facts:
        match = re.search(re.escape(fact), text, re.IGNORECASE)
        if not match:
            raise ValueError("Changed programme facts: " + key)
        evidence.append(text[match.start() : match.end()])
    record = make_record(
        key,
        title,
        url,
        [category],
        kind="opportunity" if deadline else "programme-overview",
        evidence=evidence,
        host_countries=list(hosts),
    )
    record["summary"] = summary
    record["eligible_countries"] = list(eligible)
    record["deadline"] = deadline
    if rolling:
        record["status"] = "open"
    if opening:
        record["_opening"] = opening
    return record


MFF_AWARDS = (
    (
        "cs-ba",
        "cs",
        "Computer Science Tuition Fee Scholarship – Bachelor’s",
        "Computer Science Bachelor’s",
        3,
    ),
    (
        "cs-ma",
        "cs",
        "Computer Science Tuition Fee Scholarship – Master’s",
        "Computer Science Master’s",
        2,
    ),
    (
        "math",
        "math",
        "Prague Mathematics Tuition Fee Scholarship",
        "Mathematics Master’s",
        2,
    ),
    (
        "physics",
        "physics",
        "Prague Physics Tuition Fee Scholarship",
        "Physics Master’s",
        2,
    ),
    (
        "linguistics",
        "linguistics",
        "Computational Linguistics Scholarship",
        "Language Technologies and Computational Linguistics Master’s",
        2,
    ),
)


INTERNATIONAL = (
    (
        "aktion",
        "Aktion",
        (
            "MA/PhD final-thesis mobility to Austria for 1–5 months; "
            "EUR1300 monthly. Application months March/October have no "
            "stated year."
        ),
        ("MA and PhD students", "EUR 1,300 per month"),
        ("AT",),
    ),
    (
        "daad-summer",
        "DAAD summer-course scholarship",
        (
            "Approximately one-month course in Germany with "
            "course/accommodation covered and a travel allowance; "
            "yearless October application deadline."
        ),
        ("participation in a summer course", "accommodation covered"),
        ("DE",),
    ),
    (
        "daad-masters",
        "DAAD Study Scholarships: Master’s Degree Programmes in All Fields",
        (
            "Full/partial Master’s study in Germany for 10–24 months; "
            "EUR992 monthly plus travel/study allowance; November has "
            "no stated application year."
        ),
        ("10–24 months", "EUR 992 per month"),
        ("DE",),
    ),
    (
        "daad-research",
        "DAAD Research Grants",
        (
            "Research projects in Germany for doctoral candidates "
            "(2–12 months) or postdoctoral researchers (2–6 months); "
            "EUR1400 monthly plus travel allowance, yearless November "
            "deadline."
        ),
        ("2–12 months", "2–6 months", "EUR 1,400 per month"),
        ("DE",),
    ),
    (
        "daad-cotutelle",
        "DAAD Research Grants for Doctoral Candidates within COTUTELLE",
        (
            "Doctoral cotutelle research in Germany for 7–24 months, "
            "EUR1400 monthly; yearless November application deadline."
        ),
        ("within COTUTELLE", "7–24 months"),
        ("DE",),
    ),
    (
        "future-fund",
        "Czech-German Future Fund study scholarship",
        (
            "BA/MA/PhD humanities/social-science Czech–German research "
            "in Germany for 1–2 semesters. BA EUR650/month, MA/PhD "
            "EUR900/month plus matching one-time materials/travel "
            "contribution; January deadline is yearless."
        ),
        ("Czech-German topics", "EUR 900 per month", "EUR 650 per month"),
        ("DE",),
    ),
    (
        "btha-postgraduate",
        "BTHA postgraduate study funding",
        (
            "Consecutive Master’s, doctoral/postdoctoral study at "
            "Bavarian public universities; EUR992/month for one "
            "academic year, renewable twice (maximum three years); "
            "December deadline has no year."
        ),
        (
            "Funding for Postgraduate Study Programmes",
            "EUR 992 per month",
            "maximum total of 3 years",
        ),
        ("DE",),
    ),
    (
        "btha-summer",
        "BTHA language-course and summer-school funding",
        (
            "Approximately one-month Bavarian summer/language course "
            "with participation and accommodation covered; March "
            "deadline has no year."
        ),
        (
            "Language Courses and Summer Schools in Bavaria",
            "accommodation covered",
        ),
        ("DE",),
    ),
    (
        "gfps",
        "GFPS study and internship scholarship",
        (
            "BA/MA/PhD applicants no older than30; German "
            "study-project stay or internship (three work days/week, "
            "remaining time study). EUR650/month up to five months; "
            "May/October application months are yearless."
        ),
        (
            "not be older than 30 years",
            "EUR 650 per month",
            "maximum of 5 months",
        ),
        ("DE",),
    ),
    (
        "kaad",
        "KAAD scholarship",
        (
            "MA/PhD study/research in Germany requires church/social "
            "engagement, interreligious openness and B1 German. "
            "Master’s up to24 months, doctorate up to36, doctoral "
            "research up to12; actual-cost funding, amount "
            "unspecified; recommended six-month application lead."
        ),
        (
            "church and social engagement",
            "minimum level of B1",
            "up to 36 months",
        ),
        ("DE",),
    ),
    (
        "cern",
        "CERN Doctoral Student Programme",
        (
            "Doctoral dissertation/employment in Switzerland for12–36 "
            "months in applied physics, engineering or computing; "
            "publisher indicative CHF3891/month plus benefits. No "
            "current-cycle deadline stated."
        ),
        ("Applied Physics, Engineering, or Computing", "CHF 3,891 per month"),
        ("CH",),
    ),
    (
        "barrande",
        "Barrande Fellowship",
        (
            "PhD mobility to France: cotutelle up to three years (five "
            "funded months/year), or1–3-month research stay. "
            "Non-Francophone applicants may participate with "
            "supervisor agreement to English. Current hub quotes "
            "EUR1690/1704 monthly, older linked detail quotes EUR1500; "
            "both claims retained, no definitive amount selected. "
            "January deadline is yearless."
        ),
        ("EUR 1,690 per month", "EUR 1,704 per month", "non-Francophone"),
        ("FR",),
    ),
    (
        "ceepus",
        "CEEPUS mobility scholarship",
        (
            "BA/MA/PhD exchange in Central/South-Eastern Europe: "
            "thesis1–2 months, semester3–10 months, study visit3–5 "
            "days or summer school6–30 days. Host-paid amounts and "
            "deadlines vary; no exact country list inferred."
        ),
        ("Central and South-Eastern Europe", "amounts vary"),
        (),
    ),
    (
        "fulbright",
        "Fulbright study and research funding",
        (
            "MA/PhD study, internship or research in the United "
            "States; full degrees or short stays up to12 months. "
            "Academic excellence and civic engagement emphasized; "
            "programme-specific amounts/deadlines unstated."
        ),
        ("civic engagement", "up to 12 months"),
        ("US",),
    ),
)
FOUNDATIONS = (
    (
        "sophia",
        "Sophia Foundation study funding",
        (
            "BA/MA study abroad, primarily economics/law but other "
            "disciplines eligible. Up to CZK15000 one-time "
            "expense-based funding; Czech application, multiple "
            "application rounds with no dates stated."
        ),
        ("Sophia Foundation",),
        (),
    ),
    (
        "education-foundation",
        "Foundation for the Development of Education scholarship",
        (
            "BA/MA applicants up to25 whose Erasmus/other-exchange "
            "funding is insufficient; technical/medical fields "
            "preferred. CZK10000–20000, apply two months before "
            "departure; no fixed date stated."
        ),
        ("Foundation for the Development of Education",),
        (),
    ),
    (
        "bakala",
        "Bakala Foundation scholarship",
        (
            "Excellent BA/MA applicants under34; amount depends on "
            "family finances and destination. Yearless November "
            "application month."
        ),
        ("Bakala Foundation",),
        (),
    ),
    (
        "bader",
        "Bader Scholarship",
        (
            "PhD history/theory of art/architecture support for "
            "international study, internship, travel, equipment or "
            "literature; USD12500 award, usually January without a "
            "stated year. Three awards are capacity, not separate "
            "opportunities."
        ),
        ("Bader Scholarship",),
        (),
    ),
    (
        "experentia",
        "Experentia chemistry scholarship",
        (
            "Organic/bioorganic/medicinal chemistry overseas research "
            "up to12 months for applicants up to35 with recent "
            "doctoral qualification. Publisher groups PhD/postdoctoral "
            "applicants but also states recent-PhD completion; "
            "qualification ambiguity retained. March has no stated "
            "year."
        ),
        ("Experentia",),
        (),
    ),
    (
        "sylff",
        "SYLFF doctoral scholarship",
        (
            "Full-time social-science/humanities PhD applicants "
            "through third year, with societal-impact leadership "
            "potential. USD12500/year includes international mobility; "
            "usually late April without a year, apply through faculty "
            "coordinators."
        ),
        ("SYLFF",),
        (),
    ),
    (
        "visegrad",
        "Visegrad scholarship",
        (
            "Master’s/postgraduate citizens of "
            "Czechia/Hungary/Poland/Slovakia studying in another "
            "Visegrad country or explicitly listed "
            "eastern/southeastern partners. EUR3500 per semester "
            "for1–2 semesters; April has no stated year, own-country "
            "study excluded."
        ),
        ("Visegrad Fund",),
        (),
    ),
)


COUNTRY_NAMES = {
    "United Arab Emirates": "AE",
    "Andorra": "AD",
    "Afghanistan": "AF",
    "Antigua and Barbuda": "AG",
    "Albania": "AL",
    "Armenia": "AM",
    "Angola": "AO",
    "Argentina": "AR",
    "Australia": "AU",
    "Azerbaijan": "AZ",
    "Bosnia and Herzegovina": "BA",
    "Barbados": "BB",
    "Bangaldesh": "BD",
    "Belgium": "BE",
    "Burkina Faso": "BF",
    "Bulgaria": "BG",
    "Bahrain": "BH",
    "Burundi": "BI",
    "Benin": "BJ",
    "Brunei": "BN",
    "Bolivia": "BO",
    "Brazil": "BR",
    "Bahamas": "BS",
    "Bhutan": "BT",
    "Botswana": "BW",
    "Belarus": "BY",
    "Belize": "BZ",
    "Canada": "CA",
    "Democratic Republic of Congo": "CD",
    "Democratic Republic of the Congo": "CD",
    "Central African Republic": "CF",
    "Republic of Congo": "CG",
    "Switzerland": "CH",
    "Republic of Côte d'Ivoire": "CI",
    "Cook Islands": "CK",
    "Chile": "CL",
    "Cameroon": "CM",
    "China": "CN",
    "Colombia": "CO",
    "Costa Rica": "CR",
    "Cuba": "CU",
    "Cape Verde": "CV",
    "Cyprus": "CY",
    "Czech Republic": "CZ",
    "Germany": "DE",
    "Djibouti": "DJ",
    "Denmark": "DK",
    "Dominica": "DM",
    "Algeria": "DZ",
    "Ecuador": "EC",
    "Estonia": "EE",
    "Egypt": "EG",
    "Eritrea": "ER",
    "Spain": "ES",
    "Ethiopia": "ET",
    "Finland": "FI",
    "Fiji": "FJ",
    "Federated States of Micronesia": "FM",
    "Faroe Islands": "FO",
    "France": "FR",
    "Gabon": "GA",
    "United Kingdom": "GB",
    "Grenada": "GD",
    "Georgia": "GE",
    "Ghana": "GH",
    "Gambia": "GM",
    "Guinea": "GN",
    "Equatorial Guinea": "GQ",
    "Greece": "GR",
    "Guatemala": "GT",
    "Guinea-Bissau": "GW",
    "Guyana": "GY",
    "Hong Kong": "HK",
    "Honduras": "HN",
    "Croatia": "HR",
    "Haiti": "HT",
    "Hungary": "HU",
    "Indonesia": "ID",
    "Ireland": "IE",
    "Israel": "IL",
    "India": "IN",
    "Iraq": "IQ",
    "Iran": "IR",
    "Iceland": "IS",
    "Italy": "IT",
    "Jamaica": "JM",
    "Jordan": "JO",
    "Japan": "JP",
    "Kenya": "KE",
    "Kyrgyzstan": "KG",
    "Cambodia": "KH",
    "Kiribati": "KI",
    "Comoros": "KM",
    "Saint Kitts and Nevis": "KN",
    "Democratic People's Republic of Korea": "KP",
    "Kuwait": "KW",
    "Lao People's Democratic Republic": "LA",
    "Lebanon": "LB",
    "Saint Lucia": "LC",
    "Liechtenstein": "LI",
    "Sri Lanka": "LK",
    "Liberia": "LR",
    "Lesotho": "LS",
    "Lithuania": "LT",
    "Luxembourg": "LU",
    "Latvia": "LV",
    "Libya": "LY",
    "Morocco": "MA",
    "Monaco": "MC",
    "Moldova": "MD",
    "Montenegro": "ME",
    "Madagascar": "MG",
    "Marshall Islands": "MH",
    "North Macedonia": "MK",
    "Mali": "ML",
    "Myanmar": "MM",
    "Mongolia": "MN",
    "Macao": "MO",
    "Mauritania": "MR",
    "Malta": "MT",
    "Mauritius": "MU",
    "Maldives": "MV",
    "Malawi": "MW",
    "Mexico": "MX",
    "Malaysia": "MY",
    "Mozambique": "MZ",
    "Namibia": "NA",
    "Niger": "NE",
    "Nigeria": "NG",
    "Nicaragua": "NI",
    "Netherlands": "NL",
    "Norway": "NO",
    "Nepal": "NP",
    "Nauru": "NR",
    "Niue": "NU",
    "New Zealand": "NZ",
    "Oman": "OM",
    "Panama": "PA",
    "Peru": "PE",
    "Papua New Guinea": "PG",
    "Philippines": "PH",
    "Pakistan": "PK",
    "Poland": "PL",
    "Palestine": "PS",
    "Portugal": "PT",
    "Palau": "PW",
    "Paraguay": "PY",
    "Qatar": "QA",
    "Romania": "RO",
    "Serbia": "RS",
    "Territory of Russia recognized under international law": "RU",
    "Rwanda": "RW",
    "Saudi Arabia": "SA",
    "Solomon Islands": "SB",
    "Seychelles": "SC",
    "Sudan": "SD",
    "Sweden": "SE",
    "Singapore": "SG",
    "Slovenia": "SI",
    "Slovakia": "SK",
    "Sierra Leone": "SL",
    "San Marino": "SM",
    "Senegal": "SN",
    "Somalia": "SO",
    "Suriname": "SR",
    "South Sudan": "SS",
    "Saint Thomas and Principe": "ST",
    "El Salvador": "SV",
    "Syria": "SY",
    "Swaziland": "SZ",
    "Chad": "TD",
    "Togo": "TG",
    "Thailand": "TH",
    "Tajikistan": "TJ",
    "East Timor": "TL",
    "Turkmenistan": "TM",
    "Tunisia": "TN",
    "Tonga": "TO",
    "Turkey": "TR",
    "Trinidad and Tobago": "TT",
    "Tuvalu": "TV",
    "Taiwan": "TW",
    "Tanzania": "TZ",
    "Territory of Ukraine recognized under international law": "UA",
    "Uganda": "UG",
    "United States of America": "US",
    "Uruguay": "UY",
    "Uzbekistan": "UZ",
    "Vatican City State": "VA",
    "Saint Vincent and the Grenadines": "VC",
    "Venezuela": "VE",
    "Vietnam": "VN",
    "Vanuatu": "VU",
    "Samoa": "WS",
    "Kosovo": "XK",
    "Yemen": "YE",
    "South Africa": "ZA",
    "Zambia": "ZM",
    "Zimbabwe": "ZW",
    "Austria": "AT",
}


def named_countries(names, excluded=()):
    """Normalize actual destination names, retaining declared exclusions."""
    countries = set()
    for name in names:
        name = name.strip().rstrip(".")
        if name not in COUNTRY_NAMES:
            raise ValueError("Unreviewed destination name: " + name)
        code = COUNTRY_NAMES[name]
        if code not in excluded:
            countries.add(code)
    return sorted(countries)


def erasmus_hosts(pages):
    """Read both the traditional and international actual destination lists."""
    rate_node = pages["rates"][1]
    table = one(
        [
            item
            for item in nodes(rate_node, "table")
            if "Group of countries" in item.text()
        ],
        "Erasmus destination rate table",
    )
    groups = []
    for row in nodes(table, "tr"):
        cells = nodes(row, "td")
        if cells and "," in cells[0].text():
            groups.extend(cells[0].text().split(","))
    standard = named_countries(groups)
    global_text = pages["global"][1].text()
    start = "Partner countries of Region 14: "
    middle = "Partner countries in the region 13: "
    last = "Partner countries from region 1–12: "
    try:
        part = global_text.split(start, 1)[1]
        a, part = part.split(middle, 1)
        b, part = part.split(last, 1)
        c, _ = part.split(" ATTENTION!", 1)
    except (IndexError, ValueError) as error:
        raise ValueError(
            "Changed international destination list"
        ) from error
    international = named_countries(
        (a + "," + b + "," + c).split(","), excluded=("BY", "RU")
    )
    return standard, international


FSV_DEADLINE = re.compile(
    r"The deadline for scholarship applications for (20\d{2})/(20\d{2}) is "
    r"([A-Z][a-z]+ \d{1,2}, 20\d{2})\s*\."
)
FSV_STUDY_DEADLINE = re.compile(
    r"the application fee paid by ([A-Z][a-z]+ "
    r"\d{1,2}(?:st|nd|rd|th) 20\d{2})\."
)
FSV_PAYMENT = re.compile(
    r"no later than ([A-Z][a-z]+ (20\d{2})) provided that all "
    r"conditions are met\."
)


def fsv_programme(url, section):
    application = section.text()
    scholarship = one(FSV_DEADLINE.findall(application), "FSV deadline")
    study_date = one(FSV_STUDY_DEADLINE.findall(application), "FSV admission")
    payment, _ = one(FSV_PAYMENT.findall(application), "FSV payment")
    year, next_year = int(scholarship[0]), int(scholarship[1])
    deadline = datetime.strptime(scholarship[2], "%B %d, %Y").date()
    study_deadline = datetime.strptime(
        re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", study_date), "%B %d %Y"
    ).date()
    if next_year != year + 1 or deadline.year != year:
        raise ValueError("Inconsistent FSV cycle")
    evidence = scholarship[2]
    return programme(
        f"fsv-{year}-{(year + 1) % 100:02}",
        f"FSV UK SCHOLARS scholarship {year}/{year + 1}",
        url,
        section.text(),
        (evidence, "75 000", "no tuition fee waiver"),
        "One-time payment of about CZK 75,000 for living costs of "
        "financially disadvantaged fee-paying "
        "Social Sciences students. Incoming students and current BA "
        "year 1/2 or MA year 1 "
        "may apply. No tuition waiver. Renewal requires a new "
        "application. Submit an English "
        "or certified-translated application with a motivation essay "
        "and academic reference. "
        f"New applicants must file and pay for programme admission by "
        f"{study_deadline.isoformat()}. "
        f"Payment by {payment} after winter registration and tuition "
        f"settlement, if conditions are met.",
        hosts=("CZ",),
        deadline=deadline.isoformat(),
    )


def mff_programmes(pages):
    records = []
    for key, role, title, field, years in MFF_AWARDS:
        url, section = pages[role]
        mff_year = int(url.rsplit("-", 1)[1])
        if str(mff_year) not in pages["mff"][1].text():
            raise ValueError("MFF cycle differs from the index")
        date_evidence = one(re.findall(
            r"(?:application deadline|deadline for submitting applications)"
            r"\s+is\s+(\d{1,2} [A-Z][a-z]+ 20\d{2}|[A-Z][a-z]+ \d{1,2}, "
            r"20\d{2})",
            section.text(), re.I,
        ), "MFF application deadline")
        fmt = "%B %d, %Y" if "," in date_evidence else "%d %B %Y"
        deadline = datetime.strptime(date_evidence, fmt).date().isoformat()
        allocation = re.findall(
            r"up to (one|two|three|four|five|\d+) scholarships?\b",
            section.text(), re.I,
        )
        if role == "cs":
            index = 0 if key == "cs-ba" else 1
            if len(allocation) != 2:
                raise ValueError("Missing CS cohort allocations")
            count = allocation[index]
        else:
            count = one(allocation, "award allocation")
        awards = dict(one=1, two=2, three=3, four=4, five=5).get(
            count.lower(), count
        )
        combined_support = (
            "No other external living-allowance scholarship or grant. "
            "CZK 120,000 living allowance/year, subject to first-semester "
            "progress. "
            if role == "linguistics"
            else "New entrants only, with no other scholarship or maintenance "
            "grant. "
        )
        result = programme(
            f"mff-{key}-{mff_year}",
            f"{title} {mff_year}",
            url,
            section.text(),
            (str(mff_year), date_evidence, "4 200 EUR", "7 500 EUR"),
            f"Up to {awards} academic-excellence awards for English-taught "
            f"{field} "
            f"entrants at CU Mathematics and Physics in "
            f"{mff_year}/{mff_year + 1}. "
            "Tuition coverage EUR 4,200/year for EU students "
            f"or EUR 7,500/year otherwise, for {years} academic years. "
            "English application documents include CV, motivation, "
            "transcripts and two recommendations. "
            + combined_support
            + "Continued support requires full-time study and academic "
            "progress.",
            hosts=("CZ",),
            deadline=deadline,
        )
        records.append(result)
    return records


def german_programmes(pages):
    """Match bilateral programmes to their anchors and the linked notice."""
    url, root = pages["germany"]
    notice_url, notice = pages["german-call"]
    text = notice.text()
    deadlines = set(re.findall(
        r"\bby\s+(\d{1,2})\s*(?:st|nd|rd|th)?\s+"
        r"([A-Z][a-z]+)\s+(\d{4})", text, re.I,
    ))
    date = " ".join(one(sorted(deadlines), "German monthly deadline"))
    due = datetime.strptime(date, "%d %B %Y").date().isoformat()
    sections = {}
    anchor = None
    for node in nodes(root, "div"):
        if node.attrs.get("class") == "anchorDiv":
            anchor = node.attrs.get("id")
        if node.attrs.get("class") == "overflowHidden" and anchor:
            sections[anchor] = node.text()

    definitions = (
        (
            "2",
            "Saarland",
            "semester",
            "934 EUR",
            None,
            "BA/MA semester scholarship EUR934/month; one or two places.",
        ),
        (
            "2",
            "Saarland",
            "doctoral",
            "1,200 EUR",
            None,
            (
                "Doctoral mobility for several weeks up to three months, "
                "EUR1200/month; one or two places."
            ),
        ),
        (
            "3",
            "Düsseldorf",
            "semester",
            "934 EUR",
            None,
            (
                "BA/MA semester scholarship EUR934/month; supervisor "
                "confirmation required, one place."
            ),
        ),
        (
            "5",
            "Hamburg",
            "semester",
            "1,000 EUR",
            None,
            (
                "BA/MA/doctoral semester scholarship EUR1000/month; winter "
                "five months or summer four, three places."
            ),
        ),
        (
            "5",
            "Hamburg",
            "monthly",
            "1,300 EUR",
            due,
            (
                "One-month scholarships: doctoral EUR1300/month (four "
                "places), academic staff EUR2000 (six places)."
            ),
        ),
        (
            "13",
            "Heidelberg",
            "semester",
            "700 EUR",
            None,
            (
                "BA/MA/doctoral semester support EUR700/month for five "
                "months, optional pre-semester intensive German; two "
                "places."
            ),
        ),
        (
            "13",
            "Heidelberg",
            "monthly",
            "1,300 EUR",
            due,
            "Doctoral one-month scholarship EUR1300, one place.",
        ),
        (
            "7",
            "Cologne",
            "monthly",
            "1,300 EUR",
            due,
            (
                "One-month doctoral EUR1300 or academic staff EUR2000 "
                "scholarship; one place per cohort."
            ),
        ),
        (
            "14",
            "Bonn",
            "monthly",
            "1,200 EUR",
            due,
            (
                "One-month doctoral EUR1200 scholarship (two places) or "
                "academic staff EUR2000 (one place)."
            ),
        ),
        (
            "15",
            "Regensburg",
            "monthly",
            "1,300 EUR",
            due,
            (
                "Doctoral analytical-chemistry scholarship for CU Faculty "
                "of Science EUR1300/month, one place."
            ),
        ),
    )
    result = []
    links = {
        link.attrs["href"][1:]: link.text()
        for link in nodes(root, "a")
        if (link.attrs.get("href") or "").startswith("#")
    }
    for anchor, university, route, amount, closing, details in definitions:
        if anchor not in links:
            continue
        name = "Köln" if university == "Cologne" else university
        if name not in links[anchor]:
            raise ValueError("Mismatched German university " + university)
        if closing and name not in text:
            continue
        section = sections[anchor]
        summary = (
            f"Charles University bilateral mobility to {university}, Germany. "
            f"{details} Medical and Pharmacy faculties excluded. "
            "Submit a CV, motivation letter and study-specific documents "
            "through the university system. "
        )
        if closing:
            summary += f"Monthly notice deadline {closing}."
        else:
            summary += "No application deadline specified."
            if route == "doctoral":
                span = re.search(
                    r"Length of stay: [^()]+\(([^)]+)\)", section
                )
                if span:
                    summary += f" Stay period: {span[1]}."
        record = programme(
            f"germany-{university.lower()}-{route}",
            f"{university} {route} mobility scholarship",
            url + "#" + anchor, section, (amount,), summary,
            hosts=("DE",), deadline=closing,
        )
        if closing:
            record["classification"]["evidence"].append(
                f"Application notice: {notice_url}; {date}"
            )
        result.append(record)
    return result


def mobility_deadline(closing):
    """Keep a date-only cutoff unless the university specifies a clock."""
    date = re.search(r"[A-Za-z]+ \d{1,2}, \d{4}", closing)
    if not date:
        raise ValueError("Unreadable mobility deadline")
    due = datetime.strptime(date[0], "%B %d, %Y")
    clock = re.search(
        r"\b(\d{1,2}):(\d{2})(?:\s*([ap])\.?m\.?)?", closing, re.I
    )
    if not clock:
        return due.date().isoformat()
    hour, minute, meridiem = clock.groups()
    hour = int(hour)
    if meridiem:
        hour = hour % 12 + (12 if meridiem.lower() == "p" else 0)
    zone = PRAGUE
    explicit = re.search(r"\b(CEST|CET|UTC|GMT)\b", closing, re.I)
    if explicit:
        offset = {"CEST": 2, "CET": 1, "UTC": 0, "GMT": 0}
        zone = timezone(timedelta(hours=offset[explicit[0].upper()]))
    return due.replace(
        hour=hour, minute=int(minute), tzinfo=zone
    ).isoformat()


def mobility_programmes(pages):
    """Read each round's own application table, excluding reporting dates."""
    url, root = pages["mobility"]
    records = []
    season = None
    for node in root.walk():
        if node.tag in ("h2", "h3"):
            match = re.search(r"(\w+)\s+round\b", node.text(), re.I)
            season = match[1].title() if match else None
        if not season or node.tag != "table":
            continue
        rows = [row.text() for row in nodes(node, "tr")]
        closing = one([
            row for row in rows
            if re.search(r"university.wide|central", row, re.I)
            and "deadline" in row.lower()
        ], "central mobility deadline")
        if closing.endswith(("–", "-", "—")):
            print("Mobility planned", season)
            continue
        due = mobility_deadline(closing)
        year = due[:4]
        opening = next((
            re.search(r"[A-Za-z]+ \d{1,2}, \d{4}", row)
            for row in rows if "opening" in row.lower()
        ), None)
        start = (
            datetime.strptime(opening[0], "%B %d, %Y").date().isoformat()
            if opening else None
        )
        records.append(programme(
            f"mobility-{season.lower()}-{year}",
            f"Charles University Mobility Fund – {season} {year}",
            url, root.text(), (closing, "full-time", "21–29 days"),
            "Partial mobility funding for full-time CU BA, MA and doctoral "
            "students within standard study duration plus one year. Study or "
            "traineeship for at least 30 days, short doctoral stays up to "
            "29 days or medical Master’s traineeships of 21–29 days. "
            f"{closing}",
            opening=start, deadline=due,
        ))
        season = None
    if not records and not re.search(r"planned|closed", root.text(), re.I):
        raise ValueError("Missing Mobility Fund rounds")
    return records


def ambassador_programme(url, section):
    """Distinguish applications from the later award announcement."""
    text = section.text()
    heading = one([
        node.text() for node in nodes(section, "h1")
        if "ambassador scholarship" in node.text().lower()
    ], "Ambassador Scholarship")
    cycle = re.search(r"\d{4}/\d{4}", heading)
    if not cycle:
        raise ValueError("Missing Ambassador scholarship cycle")
    dates = re.search(
        r"Applications open\s*:\s*(\d{1,2}\.\d{1,2}\.\d{4})\s*"
        r"Application deadline\s*:\s*(\d{1,2}\.\d{1,2}\.\d{4})",
        text, re.I,
    )
    if not dates:
        raise ValueError("Missing Ambassador scholarship dates")
    start, end = [
        datetime.strptime(value, "%d.%m.%Y").date().isoformat()
        for value in dates.groups()
    ]
    country_link = one({
        link.attrs["href"] for link in nodes(section, "a")
        if "selected countries" in link.text().casefold()
        and link.attrs.get("href")
    }, "UJOP country list")
    country_url = urljoin(url, country_link)
    if urlsplit(country_url).scheme != "https" or (
        urlsplit(country_url).netloc != urlsplit(url).netloc
    ):
        raise ValueError("Unexpected country list origin")
    record = programme(
        "ujop-ambassador-" + cycle[0],
        "UJOP Ambassador Scholarship " + cycle[0],
        url, text, (dates[2], "50%", "selected countries", "B1"),
        "UJOP covers half of foundation programme tuition for students "
        "from selected countries who complete secondary school before "
        "enrolment. Applicants need strong grades, B1 English and an active "
        "Instagram or Facebook profile. Submit academic records, an English "
        "motivation letter, language proof, a profile link and a video. "
        "Recipients share their experience and attend UJOP events. "
        "Students cover the remaining tuition and living costs. "
        "Check the country list linked on the scholarship page.",
        hosts=("CZ",), opening=start, deadline=end,
    )
    record["classification"]["evidence"].append(
        "Eligible countries: " + country_url
    )
    return record


def parse_inventory(pages):
    international_url, international_section = pages["international"]
    records = []

    def add(page_key, key, title, facts, summary, **options):
        url, node = pages[page_key]
        result = programme(
            key, title, url, node.text(), facts, summary, **options
        )
        records.append(result)
        return result

    add(
        "hub",
        "doctoral-income",
        "Charles University doctoral studying income",
        ("1.2", "full-time"),
        (
            "Full-time doctoral study during the standard four-year "
            "period qualifies for doctoral studying income of at "
            "least1.2 times the Czech minimum wage. Income may combine "
            "scholarship and salary; exact wage/amount not inferred."
        ),
        hosts=("CZ",),
    )
    add(
        "hub",
        "stars",
        "STARS doctoral scholarship",
        ("STARS scholarship", "talented PhD students"),
        (
            "Charles University’s own scholarship page identifies a "
            "Faculty of Science scholarship for talented PhD students. "
            "Amount, application dates and further conditions are not "
            "stated on this accessible page. Linked STARS detail has a "
            "bot-verification gate and is not accessed by the "
            "collector."
        ),
    )
    add(
        "hub",
        "gi-bill",
        "GI Bill at Charles University Faculty of Social Sciences",
        ("GI Bill", "U.S. veterans only"),
        (
            "Charles University explicitly states that its Faculty of "
            "Social Sciences participates in GI Bill for U.S. veterans "
            "only. Veteran status is the supported condition; "
            "citizenship, funding amount and application dates are "
            "unspecified. This is a limited programme overview, not a "
            "claim of an open application call."
        ),
    )
    add(
        "havel",
        "havel",
        "Václav Havel Bursary",
        ("repression",),
        (
            "International students whose studies are hindered by "
            "oppressive regimes may seek CU financial support. The "
            "detailed page requires admission/enrolment in a CU degree "
            "programme; the general hub also mentions foundation "
            "programmes. Contributions to Czech-language preparation "
            "may be possible. Evidence of repression and translated "
            "documents required. Application dates March31/October31 "
            "have no stated year; amount unknown."
        ),
        hosts=("CZ",),
    )
    records.append(fsv_programme(*pages["fsv"]))
    records.append(ambassador_programme(*pages["ujop"]))
    cards = nodes(international_section, "div", "medailon-text")
    for key, title, summary, facts, hosts in INTERNATIONAL:
        card_text = one({
            node.text() for node in cards
            if all(fact.casefold() in node.text().casefold() for fact in facts)
        }, key)
        records.append(
            programme(
                key, title, international_url, card_text,
                facts, summary, hosts=hosts,
            )
        )
    for key, title, summary, facts, hosts in FOUNDATIONS:
        item = add("foundations", key, title, facts, summary, hosts=hosts)
        if key == "visegrad":
            item["eligible_countries"] = ["CZ", "HU", "PL", "SK"]
            item["host_countries"] = [
                "AL",
                "AM",
                "AZ",
                "BA",
                "BY",
                "CZ",
                "GE",
                "HU",
                "MD",
                "ME",
                "MK",
                "PL",
                "RS",
                "SK",
                "UA",
                "XK",
            ]
    add(
        "jasso",
        "jasso",
        "JASSO scholarship",
        ("80,000",),
        (
            "Students admitted to a Japanese partner university may "
            "receive JPY80000/month for a stay up to12 months. "
            "Selection occurs during the host application process; no "
            "fixed current deadline stated."
        ),
        hosts=("JP",),
    )
    add(
        "mext",
        "mext",
        "MEXT partner-university scholarship",
        ("117,000",),
        (
            "Japanese government support for a one-year stay at "
            "selected partner universities beginning October of the "
            "following academic year. JPY117000/month plus travel "
            "support; December/January annual announcements are "
            "yearless. One-student partner capacity is not a separate "
            "scholarship."
        ),
        hosts=("JP",),
    )
    add(
        "erasmus",
        "erasmus",
        "Erasmus+ student mobility funding",
        ("scholarship",),
        (
            "Partial living-cost funding for approved Erasmus+ student "
            "mobility, subject to a participant agreement. Long-stay "
            "grants depend on the destination and whether the stay is "
            "for study or a traineeship. Short stays use daily rates. "
            "Travel support varies by distance and transport method. "
            "See the university’s linked tables for the applicable rates. "
            "No general application deadline is stated."
        ),
    )
    add(
        "supplement",
        "erasmus-supplement",
        "Erasmus+ supplementary scholarship",
        ("limited opportunities",),
        (
            "Additional conditional mobility funding for students with "
            "special needs or limited opportunities, including "
            "disability, financial disadvantage, children, dietary "
            "restrictions or orphan’s pension. Supporting "
            "documentation is required; no fixed amount/deadline "
            "stated."
        ),
    )
    add(
        "global",
        "erasmus-international",
        "Erasmus+ international mobility scholarship",
        ("700 EUR/month", "60 days"),
        (
            "CU-enrolled accredited BA/MA/PhD students may apply "
            "through faculty selection for funded2–12-month mobility "
            "where traditional Erasmus is unavailable. Total Erasmus "
            "participation maximum12 months per cycle, or24 for "
            "undivided Master’s. Region13/14 study EUR660/month and "
            "traineeship810; regions1–12 EUR700/month. No travel to "
            "Belarus/Russia allowed despite their appearance in the "
            "regional list; no fixed application date stated."
        ),
    )
    add(
        "acute",
        "acute",
        "Bursary for Students in Acute Difficulties",
        ("CZK 100,000", "throughout the calendar year"),
        (
            "Discretionary emergency assistance for CU students when "
            "other assistance is unavailable or insufficient. "
            "Circumstances include bereavement, dependent "
            "care/parenthood, health issues, disasters/accidents or "
            "crime. Applications with explanation/evidence may go to "
            "dean and Rector; lump-sum amount depends on need, "
            "combined annual maximumCZK100000. Rector applications "
            "accepted throughout the calendar year; no automatic "
            "entitlement."
        ),
        rolling=True,
    )
    add(
        "carolina",
        "ukraine-emergency",
        "Bursary for Students in Acute Difficulties related to Ukraine",
        ("crisis in Ukraine", "monthly income and expenses"),
        (
            "Emergency support related to the Ukraine crisis requires "
            "a signed posted application describing monthly income, "
            "expenses and intended use. Financial/residence evidence "
            "requested; affidavit possible if documents unavailable. "
            "No amount, fixed application date or citizenship "
            "requirement stated."
        ),
    )
    add(
        "carolina",
        "accommodation",
        "Charles University accommodation bursary",
        ("Accommodation bursaries", "at most two incidents"),
        (
            "Requested support for uninterrupted full-time students "
            "not studying as foreign-language self-payers, with at "
            "most two academic failures and within standard study "
            "duration plus one year. Basic support requires residence "
            "outside the teaching district (outside Prague when "
            "studying there); only one bursary for concurrent "
            "programmes. No amount/current deadline stated."
        ),
    )
    add(
        "carolina",
        "hlavka",
        "Josef, Marie, and Zdenka Hlávka Foundation Scholarship",
        ("not automatically available", "standard period"),
        (
            "Conditional support for students already included in the "
            "foundation’s programme for student-citizens permanently "
            "living abroad. Enrollment in the relevant study unit and "
            "standard programme duration required. Not automatically "
            "available; exact nationality, amount and deadline "
            "unstated."
        ),
    )
    add(
        "carolina",
        "eu4belarus",
        "EU4Belarus scholarship",
        ("Belarusian students", "2020–2022"),
        (
            "For Belarusian students displaced by repression "
            "during2020–2022 who began university study in Lithuania, "
            "Latvia, Czechia or Poland no earlier than2020/2021. No "
            "current application dates or benefit amounts stated on "
            "CU’s page."
        ),
        hosts=("LT", "LV", "CZ", "PL"),
        eligible=("BY",),
    )
    records.extend(mff_programmes(pages))
    add(
        "mff",
        "mff-math-phd",
        "Mathematics PhD financial support programme",
        ("20000 CZK", "25000 CZK"),
        (
            "Active mathematics PhD students are offered guaranteed "
            "monthly tax-exempt incomeCZK20000; projects/teaching may "
            "increase income, typical total approximately25000. "
            "Contact department or vice-dean; no fixed application "
            "date stated."
        ),
        hosts=("CZ",),
    )
    add(
        "mff",
        "mff-cs-phd",
        "Computer Science PhD employment programme",
        ("20,000 CZK", "12,500 CZK", "separate application"),
        (
            "Computer Science PhD students supervised in the faculty "
            "may apply separately for academic-assistant employment. "
            "Minimum salaryCZK20000/month plus tax-free stipend12500; "
            "project participation can increase income. "
            "Published2024/25 median project increment11000 is "
            "historical context, not guaranteed current benefit. No "
            "fixed application deadline stated."
        ),
        hosts=("CZ",),
        category="jobs",
    )
    standard_hosts, global_hosts = erasmus_hosts(pages)
    for record in records:
        if record["title"] == "Erasmus+ student mobility funding":
            record["host_countries"] = standard_hosts
        elif record["title"] == "Erasmus+ international mobility scholarship":
            record["host_countries"] = global_hosts
    records.extend(german_programmes(pages))
    records.extend(mobility_programmes(pages))
    return records


def format_records(pages, previous, now=None):
    """Filter in Prague time and retain the original observation dates."""
    now = now or utc_now()
    current = datetime.fromisoformat(now).astimezone(PRAGUE)
    today = current.date().isoformat()
    old = {item["id"]: item for item in previous}
    records = {}
    for item in parse_inventory(pages):
        identity = item["id"]
        opening = item.pop("_opening", None)
        deadline = item["deadline"]
        expired = deadline and (
            current >= datetime.fromisoformat(deadline)
            if "T" in deadline else deadline < today
        )
        if expired:
            print("Expired", item["title"], deadline)
            if identity not in old:
                continue
            item["status"] = "expired"
        elif deadline and (not opening or opening <= today):
            item["status"] = "open"
        if identity in records:
            raise ValueError("Duplicate award " + identity)
        prior = old.get(identity, {})
        item["created_at"] = prior.get("created_at", now)
        item["first_seen_at"] = prior.get("first_seen_at", now)
        unchanged = all(prior.get(k) == v for k, v in item.items())
        item["updated_at"] = prior.get("updated_at", now) if unchanged else now
        item["last_seen_at"] = item["last_checked_at"] = now
        records[identity] = item
    return [records[key] for key in sorted(records)]
