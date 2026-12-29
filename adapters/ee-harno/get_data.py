"""Discover and parse Harno's bilingual academic funding inventory."""

from collections import deque
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import posixpath
import re
import urllib.parse
from zoneinfo import ZoneInfo

from common.robots import Blocked

SOURCE_ID = "ee-harno"
SOURCE_URL = (
    "https://www.harno.ee/en/scholarships-and-grants/"
    "scholarships-studying-and-working-estonia/"
    "scholarships-international"
)
ATTRIBUTION = "Estonian Education and Youth Board (Harno)"
TALLINN = ZoneInfo("Europe/Tallinn")
CLOSED_ROUND = "Publisher lists this call under closed application rounds."
NOT_ACCEPTING = "Stipendiumile hetkel taotlusi vastu ei võeta"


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
        raise ValueError("Expected one " + description)
    return values[0]


MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "january januar jaanuar jaanuari",
            "february februar veebruar veebruari veebruariks",
            "march marts märts märtsi märtsiks",
            "april aprill aprilli",
            "may maj mai maiks",
            "june juni juuni",
            "july juli juuli",
            "august augusti",
            "september sept september septemberi septembri",
            "october oktober oktoober oktoobri oktoobrist",
            "november novemberi novembri novembrini",
            "december decemberi detsember detsembri detsembriks",
        ),
        1,
    )
    for name in names.split()
}
MONTH_PATTERN = "(?:" + "|".join(MONTHS) + ")"
DATE_PATTERN = re.compile(
    r"(?<!\d)(?:(?P<day>\d{1,2})(?:st|nd|rd|th|\.)?\s*(?:of\s+)?"
    r"(?P<month>"
    + MONTH_PATTERN
    + r")|(?P<month_first>"
    + MONTH_PATTERN
    + r")\s+(?P<day_last>\d{1,2})(?:st|nd|rd|th|\.)?)"
    r"(?:\s*,?\s*(?P<year>20\d{2}))?\b|"
    r"(?<!\d)(?P<n_day>\d{1,2})\.(?P<n_month>\d{1,2})\."
    r"(?P<n_year>20\d{2})(?!\d)",
    re.I,
)


def dated_values(text, default_year=None):
    """Resolve years only within one explicit application statement."""
    matches = list(DATE_PATTERN.finditer(text))
    years = {
        match["year"] or match["n_year"]
        for match in matches
        if match["year"] or match["n_year"]
    }
    if not years and default_year:
        years = {default_year}
    values = []
    for match in matches:
        year = match["year"] or match["n_year"]
        if not year and len(years) == 1:
            year = next(iter(years))
        if not year:
            continue
        month = (
            int(match["n_month"])
            if match["n_month"]
            else MONTHS[(match["month"] or match["month_first"]).lower()]
        )
        day = int(match["day"] or match["day_last"] or match["n_day"])
        try:
            date = datetime(int(year), month, day).date().isoformat()
        except ValueError:
            continue
        values.append((match.start(), match.end(), date))
    return values


def content_blocks(root):
    """Retain semantic text blocks once, including lists and table rows."""
    result = []
    block_tags = {"p", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6"}

    def visit(node):
        if node.tag in (
            "script",
            "style",
            "noscript",
            "form",
            "nav",
            "footer",
            "button",
        ):
            return
        if (node.attrs.get("id") or "").startswith(
            ("accordion--tulemused", "warning-modal")
        ):
            return
        if node.tag == "a" and node.attrs.get("id"):
            result.append(("anchor", node.attrs["id"]))
        if node.tag in block_tags:
            nested = [
                n for n in node.walk() if n is not node and n.tag in block_tags
            ]
            if not nested:
                for anchor in nodes(node, "a"):
                    if anchor.attrs.get("id"):
                        result.append(("anchor", anchor.attrs["id"]))
                text = node.text()
                if text:
                    result.append((node.tag, text))
                for link in nodes(node, "a"):
                    href = link.attrs.get("href") or ""
                    if re.search(r"\.pdf(?:$|\?)", href, re.I):
                        result.append(("pdf", href))
                return
        if node.tag == "a" and re.search(
            r"\.pdf(?:$|\?)", node.attrs.get("href") or "", re.I
        ):
            result.append(("pdf", node.attrs["href"]))
        for child in node.children:
            if isinstance(child, Node):
                visit(child)
            elif child.strip():
                result.append(("text", " ".join(child.split())))

    visit(root)
    return result


def visible_text(node):
    """Read visible instructions without hidden markup or embedded scripts."""
    if node.tag in ("script", "style", "template", "noscript", "head"):
        return ""
    if "hidden" in node.attrs or node.attrs.get("aria-hidden") == "true":
        return ""
    if re.search(r"(?:display\s*:\s*none|visibility\s*:\s*hidden)",
                 node.attrs.get("style") or "", re.I):
        return ""
    parts = [
        visible_text(child) if isinstance(child, Node) else child
        for child in node.children
    ]
    return " ".join(" ".join(parts).split())


def check_access(root):
    """Identify genuine interstitials and explicit Harno access restrictions."""
    title = " ".join(n.text() for n in nodes(root, "title"))
    if re.search(
        r"^(?:access denied|just a moment|attention required! \| cloudflare|"
        r"checking your browser)",
        title,
        re.I,
    ):
        raise Blocked("Publisher access challenge")
    if re.search(
        r"\b(?:complete the captcha|enable javascript and cookies to continue|"
        r"verify (?:that )?you are human|checking your browser)\b",
        visible_text(root),
        re.I,
    ):
        raise Blocked("Publisher verification required")
    for tag in ("h1", "h2"):
        for heading in nodes(root, tag):
            if re.fullmatch(
                r"(?:access denied|permission denied|request (?:rejected|"
                r"denied|blocked)|human verification|unusual traffic)[.!]?",
                visible_text(heading), re.I,
            ):
                raise Blocked("Publisher access challenge")


def check_policy(root):
    """Recognize express prohibitions on collection in publisher content."""
    for _, text in content_blocks(article(root)):
        if re.search(
            r"\b(?:scraping|automated (?:access|collection))"
            r"(?: of (?:this|our) (?:site|website|content))?"
            r" (?:is|are) (?:prohibited|not permitted|forbidden)\b|"
            r"\b(?:we|Harno) (?:prohibit|forbid|do not permit)"
            r" (?:scraping|automated (?:access|collection))\b",
            text,
            re.I,
        ):
            raise Blocked("Harno explicitly prohibits automated collection")


def fact_evidence(sections):
    """Keep factual clauses and a full material-content change signature."""
    evidence = [ATTRIBUTION]
    for url, blocks in sections:
        material = "\n".join(text for _, text in blocks)
        evidence.append("Source: " + url)
        evidence.append(
            "HTML content SHA-256: "
            + hashlib.sha256(material.encode()).hexdigest()
        )
        heading = ""
        for tag, text in blocks:
            if tag in ("pdf", "shared-pdf"):
                continue
            if tag.startswith("h"):
                heading = text
                continue
            text = re.sub(
                r"[\w.+-]+@[\w.-]+|\[email protected\]",
                "[publisher contact]",
                text,
            )
            for clause in re.split(r"(?<=[.!?])\s+(?=[A-ZÕÄÖÜŠŽ])|;\s*", text):
                if not re.search(
                    r"\d{1,2}\.\s*\w+\s+kuni\s+\d|"
                    r"eligib|applican|appl(?:y|ied|ication)|deadline|"
                    r"funding|EUR|DKK|euros?|must|required|exclud|citizen|"
                    r"residen|"
                    r"fee|tuition|accommod|reimburse|stipend|taotl|tähtaeg|"
                    r"euro|"
                    r"award|cover|payment|tax|duration|minimum|maximum|benefit|"
                    r"degree|bachelor|master|doctoral|\bPhD\b|enrol|student|"
                    r"nationality|restric|condition|months?|weeks?|travel|"
                    r"nõu|tingimus|saavad|võib|peab|vähemalt|maksimaalselt|"
                    r"tasuta|kaetud|sõidu|majutus|päeva|kuud|aastat|"
                    r"receipt|proof|kuludokumen|dokumend|esitada|maksm|"
                    r"õpp|koda(?:nik|kond)|elamis|hüvit|ansøg|legat|medlem|"
                    r"kroner|kr\.|gratis|kurs|mentor|skal|støtte|udgift|"
                    r"book|Teams|Microsoft|Google|Adobe|Office|Windows|LaTeX|"
                    r"Stata|Excel",
                    clause,
                    re.I,
                ):
                    continue
                if len(clause) > 900:
                    evidence.append(
                        "Additional long-form conditions require review at "
                        + url
                    )
                    continue
                evidence.append((heading + ": " if heading else "") + clause)
    return list(dict.fromkeys(evidence))


def concise_summary(title, category, deadline, evidence):
    """Summarize the facts while preserving conditions in the evidence."""
    summary = title + ". " + category.capitalize() + " programme. "
    summary += (
        ("Application deadline: " + deadline + ". ")
        if deadline
        else "No unambiguous dated application deadline extracted. "
    )
    amounts = []
    for text in evidence:
        for match in re.finditer(
            r"(?:EUR|DKK)\s*[\d][\d ,.]*(?:/\w+)?|\d[\d ,.]*(?:euros?|EUR|DKK|"
            r"kroner|kr\.)",
            text,
            re.I,
        ):
            value = match[0].strip()
            if value not in amounts:
                amounts.append(value)
    if amounts:
        summary += (
            "Published amounts (rates, budgets or costs; see conditions): "
            + ", ".join(amounts)
            + ". "
        )
    summary += (
        "Eligibility, benefits and application conditions are linked to "
        "the publisher in the supporting evidence."
    )
    if len(summary.encode("utf-16-le")) // 2 > 600:
        summary = (
            title
            + ". "
            + (
                "Application deadline: " + deadline + ". "
                if deadline
                else "Application deadline not established. "
            )
            + "See publisher-linked evidence for eligibility, benefit rates, "
            "budgets and application conditions."
        )
    return summary


FUNDING_WORDS = re.compile(
    r"scholarship|grant|stipend|toetus|rahastus|nordplus|erasmus", re.I
)
DETAIL_WORDS = re.compile(
    r"taotlemine|tingimused|suurus|maksmine|dokumen|tulemus|valik|aruandlus|"
    r"tagasi|kohustus|additional|lisainfo|applying|application|payment|amount|"
    r"general|üldinfo|kogemus|kokkutulek|veebist",
    re.I,
)
LEGACY_IDS = {
    "summerandwinter": ["9c335c7274ade4d27fe84718"],
    "researchersandacademic": ["b83cfbb0dfd31c22d7214ed5"],
    "degreeandexchange": ["bffcdd50b7368c8156543249"],
    "estophilus": ["edfbff2aa9918bf33620fc1a"],
    "language": ["864e5317a5867bd78144cff4"],
    "agur": ["faa8ba066a793bec8fa3c705"],
    "special": ["60886a73130f74e0daa44502"],
    "valisopingute_stipendium": ["6dea9b9354b852101e7c87f9"],
    "opirande_stipendium": [
        "a3910f205b2a01d3aa8ff239",
        "c5ed1ee0fa27835265cbd090",
        "ac6868c762e4aab548eaf0f0",
    ],
    "kulalisloeng": ["55cc19a79b17e25063064a41"],
    "eesti-teemaline": ["c9f1aeb357052c34cc96d51e"],
}
# ISO 3166-1 names and publisher aliases, not an eligibility snapshot.
COUNTRY_NAMES = {
    "Afghanistan": "AF",
    "Albania": "AL",
    "Algeria": "DZ",
    "American Samoa": "AS",
    "Andorra": "AD",
    "Angola": "AO",
    "Anguilla": "AI",
    "Antarctica": "AQ",
    "Antigua and Barbuda": "AG",
    "Arab Republic of Egypt": "EG",
    "Argentina": "AR",
    "Argentine Republic": "AR",
    "Armenia": "AM",
    "Aruba": "AW",
    "Australia": "AU",
    "Austria": "AT",
    "Azerbaijan": "AZ",
    "Bahamas": "BS",
    "Bahrain": "BH",
    "Bangladesh": "BD",
    "Barbados": "BB",
    "Belarus": "BY",
    "Belgium": "BE",
    "Belize": "BZ",
    "Benin": "BJ",
    "Bermuda": "BM",
    "Bhutan": "BT",
    "Bolivarian Republic of Venezuela": "VE",
    "Bolivia": "BO",
    "Bolivia, Plurinational State of": "BO",
    "Bonaire, Sint Eustatius and Saba": "BQ",
    "Bosnia and Herzegovina": "BA",
    "Botswana": "BW",
    "Bouvet Island": "BV",
    "Brazil": "BR",
    "British Indian Ocean Territory": "IO",
    "British Virgin Islands": "VG",
    "Brunei Darussalam": "BN",
    "Bulgaria": "BG",
    "Burkina Faso": "BF",
    "Burundi": "BI",
    "Cabo Verde": "CV",
    "Cambodia": "KH",
    "Cameroon": "CM",
    "Canada": "CA",
    "Cayman Islands": "KY",
    "Central African Republic": "CF",
    "Chad": "TD",
    "Chile": "CL",
    "China": "CN",
    "Christmas Island": "CX",
    "Cocos (Keeling) Islands": "CC",
    "Colombia": "CO",
    "Commonwealth of Dominica": "DM",
    "Commonwealth of the Bahamas": "BS",
    "Commonwealth of the Northern Mariana Islands": "MP",
    "Comoros": "KM",
    "Congo": "CG",
    "Congo, The Democratic Republic of the": "CD",
    "Cook Islands": "CK",
    "Costa Rica": "CR",
    "Croatia": "HR",
    "Cuba": "CU",
    "Curaçao": "CW",
    "Cyprus": "CY",
    "Czech Republic": "CZ",
    "Czechia": "CZ",
    "Côte d'Ivoire": "CI",
    "Democratic People's Republic of Korea": "KP",
    "Democratic Republic of Sao Tome and Principe": "ST",
    "Democratic Republic of Timor-Leste": "TL",
    "Democratic Socialist Republic of Sri Lanka": "LK",
    "Denmark": "DK",
    "Djibouti": "DJ",
    "Dominica": "DM",
    "Dominican Republic": "DO",
    "Eastern Republic of Uruguay": "UY",
    "Ecuador": "EC",
    "Egypt": "EG",
    "El Salvador": "SV",
    "Equatorial Guinea": "GQ",
    "Eritrea": "ER",
    "Estonia": "EE",
    "Eswatini": "SZ",
    "Ethiopia": "ET",
    "Falkland Islands (Malvinas)": "FK",
    "Faroe Islands": "FO",
    "Federal Democratic Republic of Ethiopia": "ET",
    "Federal Democratic Republic of Nepal": "NP",
    "Federal Republic of Germany": "DE",
    "Federal Republic of Nigeria": "NG",
    "Federal Republic of Somalia": "SO",
    "Federated States of Micronesia": "FM",
    "Federative Republic of Brazil": "BR",
    "Fiji": "FJ",
    "Finland": "FI",
    "France": "FR",
    "French Guiana": "GF",
    "French Polynesia": "PF",
    "French Republic": "FR",
    "French Southern Territories": "TF",
    "Gabon": "GA",
    "Gabonese Republic": "GA",
    "Gambia": "GM",
    "Georgia": "GE",
    "Germany": "DE",
    "Ghana": "GH",
    "Gibraltar": "GI",
    "Grand Duchy of Luxembourg": "LU",
    "Great Britain": "GB",
    "Greece": "GR",
    "Greenland": "GL",
    "Grenada": "GD",
    "Guadeloupe": "GP",
    "Guam": "GU",
    "Guatemala": "GT",
    "Guernsey": "GG",
    "Guinea": "GN",
    "Guinea-Bissau": "GW",
    "Guyana": "GY",
    "Haiti": "HT",
    "Hashemite Kingdom of Jordan": "JO",
    "Heard Island and McDonald Islands": "HM",
    "Hellenic Republic": "GR",
    "Holy See (Vatican City State)": "VA",
    "Honduras": "HN",
    "Hong Kong": "HK",
    "Hong Kong Special Administrative Region of China": "HK",
    "Hungary": "HU",
    "Iceland": "IS",
    "Independent State of Papua New Guinea": "PG",
    "Independent State of Samoa": "WS",
    "India": "IN",
    "Indonesia": "ID",
    "Iran": "IR",
    "Iran, Islamic Republic of": "IR",
    "Iraq": "IQ",
    "Ireland": "IE",
    "Islamic Republic of Afghanistan": "AF",
    "Islamic Republic of Iran": "IR",
    "Islamic Republic of Mauritania": "MR",
    "Islamic Republic of Pakistan": "PK",
    "Isle of Man": "IM",
    "Israel": "IL",
    "Italian Republic": "IT",
    "Italy": "IT",
    "Jamaica": "JM",
    "Japan": "JP",
    "Jersey": "JE",
    "Jordan": "JO",
    "Kazakhstan": "KZ",
    "Kenya": "KE",
    "Kingdom of Bahrain": "BH",
    "Kingdom of Belgium": "BE",
    "Kingdom of Bhutan": "BT",
    "Kingdom of Cambodia": "KH",
    "Kingdom of Denmark": "DK",
    "Kingdom of Eswatini": "SZ",
    "Kingdom of Lesotho": "LS",
    "Kingdom of Morocco": "MA",
    "Kingdom of Norway": "NO",
    "Kingdom of Saudi Arabia": "SA",
    "Kingdom of Spain": "ES",
    "Kingdom of Sweden": "SE",
    "Kingdom of Thailand": "TH",
    "Kingdom of Tonga": "TO",
    "Kingdom of the Netherlands": "NL",
    "Kiribati": "KI",
    "Korea, Democratic People's Republic of": "KP",
    "Korea, Republic of": "KR",
    "Kuwait": "KW",
    "Kyrgyz Republic": "KG",
    "Kyrgyzstan": "KG",
    "Lao People's Democratic Republic": "LA",
    "Laos": "LA",
    "Latvia": "LV",
    "Lebanese Republic": "LB",
    "Lebanon": "LB",
    "Lesotho": "LS",
    "Liberia": "LR",
    "Libya": "LY",
    "Liechtenstein": "LI",
    "Lithuania": "LT",
    "Luxembourg": "LU",
    "Macao": "MO",
    "Macao Special Administrative Region of China": "MO",
    "Madagascar": "MG",
    "Malawi": "MW",
    "Malaysia": "MY",
    "Maldives": "MV",
    "Mali": "ML",
    "Malta": "MT",
    "Marshall Islands": "MH",
    "Martinique": "MQ",
    "Mauritania": "MR",
    "Mauritius": "MU",
    "Mayotte": "YT",
    "Mexico": "MX",
    "Micronesia, Federated States of": "FM",
    "Moldova": "MD",
    "Moldova, Republic of": "MD",
    "Monaco": "MC",
    "Mongolia": "MN",
    "Montenegro": "ME",
    "Montserrat": "MS",
    "Morocco": "MA",
    "Mozambique": "MZ",
    "Myanmar": "MM",
    "Namibia": "NA",
    "Nauru": "NR",
    "Nepal": "NP",
    "Netherlands": "NL",
    "New Caledonia": "NC",
    "New Zealand": "NZ",
    "Nicaragua": "NI",
    "Niger": "NE",
    "Nigeria": "NG",
    "Niue": "NU",
    "Norfolk Island": "NF",
    "North Korea": "KP",
    "North Macedonia": "MK",
    "Northern Mariana Islands": "MP",
    "Norway": "NO",
    "Oman": "OM",
    "Pakistan": "PK",
    "Palau": "PW",
    "Palestine, State of": "PS",
    "Panama": "PA",
    "Papua New Guinea": "PG",
    "Paraguay": "PY",
    "People's Democratic Republic of Algeria": "DZ",
    "People's Republic of Bangladesh": "BD",
    "People's Republic of China": "CN",
    "Peru": "PE",
    "Philippines": "PH",
    "Pitcairn": "PN",
    "Plurinational State of Bolivia": "BO",
    "Poland": "PL",
    "Portugal": "PT",
    "Portuguese Republic": "PT",
    "Principality of Andorra": "AD",
    "Principality of Liechtenstein": "LI",
    "Principality of Monaco": "MC",
    "Puerto Rico": "PR",
    "Qatar": "QA",
    "Republic of Albania": "AL",
    "Republic of Angola": "AO",
    "Republic of Armenia": "AM",
    "Republic of Austria": "AT",
    "Republic of Azerbaijan": "AZ",
    "Republic of Belarus": "BY",
    "Republic of Benin": "BJ",
    "Republic of Bosnia and Herzegovina": "BA",
    "Republic of Botswana": "BW",
    "Republic of Bulgaria": "BG",
    "Republic of Burundi": "BI",
    "Republic of Cabo Verde": "CV",
    "Republic of Cameroon": "CM",
    "Republic of Chad": "TD",
    "Republic of Chile": "CL",
    "Republic of Colombia": "CO",
    "Republic of Costa Rica": "CR",
    "Republic of Croatia": "HR",
    "Republic of Cuba": "CU",
    "Republic of Cyprus": "CY",
    "Republic of Côte d'Ivoire": "CI",
    "Republic of Djibouti": "DJ",
    "Republic of Ecuador": "EC",
    "Republic of El Salvador": "SV",
    "Republic of Equatorial Guinea": "GQ",
    "Republic of Estonia": "EE",
    "Republic of Fiji": "FJ",
    "Republic of Finland": "FI",
    "Republic of Ghana": "GH",
    "Republic of Guatemala": "GT",
    "Republic of Guinea": "GN",
    "Republic of Guinea-Bissau": "GW",
    "Republic of Guyana": "GY",
    "Republic of Haiti": "HT",
    "Republic of Honduras": "HN",
    "Republic of Iceland": "IS",
    "Republic of India": "IN",
    "Republic of Indonesia": "ID",
    "Republic of Iraq": "IQ",
    "Republic of Kazakhstan": "KZ",
    "Republic of Kenya": "KE",
    "Republic of Kiribati": "KI",
    "Republic of Korea": "KR",
    "Republic of Latvia": "LV",
    "Republic of Liberia": "LR",
    "Republic of Lithuania": "LT",
    "Republic of Madagascar": "MG",
    "Republic of Malawi": "MW",
    "Republic of Maldives": "MV",
    "Republic of Mali": "ML",
    "Republic of Malta": "MT",
    "Republic of Mauritius": "MU",
    "Republic of Moldova": "MD",
    "Republic of Mozambique": "MZ",
    "Republic of Myanmar": "MM",
    "Republic of Namibia": "NA",
    "Republic of Nauru": "NR",
    "Republic of Nicaragua": "NI",
    "Republic of North Macedonia": "MK",
    "Republic of Palau": "PW",
    "Republic of Panama": "PA",
    "Republic of Paraguay": "PY",
    "Republic of Peru": "PE",
    "Republic of Poland": "PL",
    "Republic of San Marino": "SM",
    "Republic of Senegal": "SN",
    "Republic of Serbia": "RS",
    "Republic of Seychelles": "SC",
    "Republic of Sierra Leone": "SL",
    "Republic of Singapore": "SG",
    "Republic of Slovenia": "SI",
    "Republic of South Africa": "ZA",
    "Republic of South Sudan": "SS",
    "Republic of Suriname": "SR",
    "Republic of Tajikistan": "TJ",
    "Republic of Trinidad and Tobago": "TT",
    "Republic of Tunisia": "TN",
    "Republic of Türkiye": "TR",
    "Republic of Uganda": "UG",
    "Republic of Uzbekistan": "UZ",
    "Republic of Vanuatu": "VU",
    "Republic of Yemen": "YE",
    "Republic of Zambia": "ZM",
    "Republic of Zimbabwe": "ZW",
    "Republic of the Congo": "CG",
    "Republic of the Gambia": "GM",
    "Republic of the Marshall Islands": "MH",
    "Republic of the Niger": "NE",
    "Republic of the Philippines": "PH",
    "Republic of the Sudan": "SD",
    "Romania": "RO",
    "Russian Federation": "RU",
    "Rwanda": "RW",
    "Rwandese Republic": "RW",
    "Réunion": "RE",
    "Saint Barthélemy": "BL",
    "Saint Helena, Ascension and Tristan da Cunha": "SH",
    "Saint Kitts and Nevis": "KN",
    "Saint Lucia": "LC",
    "Saint Martin (French part)": "MF",
    "Saint Pierre and Miquelon": "PM",
    "Saint Vincent and the Grenadines": "VC",
    "Samoa": "WS",
    "San Marino": "SM",
    "Sao Tome and Principe": "ST",
    "Saudi Arabia": "SA",
    "Senegal": "SN",
    "Serbia": "RS",
    "Seychelles": "SC",
    "Sierra Leone": "SL",
    "Singapore": "SG",
    "Sint Maarten (Dutch part)": "SX",
    "Slovak Republic": "SK",
    "Slovakia": "SK",
    "Slovenia": "SI",
    "Socialist Republic of Viet Nam": "VN",
    "Solomon Islands": "SB",
    "Somalia": "SO",
    "South Africa": "ZA",
    "South Georgia and the South Sandwich Islands": "GS",
    "South Korea": "KR",
    "South Sudan": "SS",
    "Spain": "ES",
    "Sri Lanka": "LK",
    "State of Israel": "IL",
    "State of Kuwait": "KW",
    "State of Qatar": "QA",
    "Sudan": "SD",
    "Sultanate of Oman": "OM",
    "Suriname": "SR",
    "Svalbard and Jan Mayen": "SJ",
    "Sweden": "SE",
    "Swiss Confederation": "CH",
    "Switzerland": "CH",
    "Syria": "SY",
    "Syrian Arab Republic": "SY",
    "Taiwan": "TW",
    "Taiwan, Province of China": "TW",
    "Tajikistan": "TJ",
    "Tanzania": "TZ",
    "Tanzania, United Republic of": "TZ",
    "Thailand": "TH",
    "Timor-Leste": "TL",
    "Togo": "TG",
    "Togolese Republic": "TG",
    "Tokelau": "TK",
    "Tonga": "TO",
    "Trinidad and Tobago": "TT",
    "Tunisia": "TN",
    "Turkey": "TR",
    "Turkmenistan": "TM",
    "Turks and Caicos Islands": "TC",
    "Tuvalu": "TV",
    "Türkiye": "TR",
    "Uganda": "UG",
    "Ukraine": "UA",
    "Union of the Comoros": "KM",
    "United Arab Emirates": "AE",
    "United Kingdom": "GB",
    "United Kingdom of Great Britain and Northern Ireland": "GB",
    "United Mexican States": "MX",
    "United Republic of Tanzania": "TZ",
    "United States": "US",
    "United States Minor Outlying Islands": "UM",
    "United States of America": "US",
    "Uruguay": "UY",
    "Uzbekistan": "UZ",
    "Vanuatu": "VU",
    "Venezuela": "VE",
    "Venezuela, Bolivarian Republic of": "VE",
    "Viet Nam": "VN",
    "Vietnam": "VN",
    "Virgin Islands of the United States": "VI",
    "Virgin Islands, British": "VG",
    "Virgin Islands, U.S.": "VI",
    "Wallis and Futuna": "WF",
    "Western Sahara": "EH",
    "Yemen": "YE",
    "Zambia": "ZM",
    "Zimbabwe": "ZW",
    "the State of Eritrea": "ER",
    "the State of Palestine": "PS",
    "Åland Islands": "AX",
}
HOST_NAMES = {
    "Slovakkia": "SK",
    "Läti": "LV",
    "Itaalia": "IT",
    "Tšehhi": "CZ",
    "Ameerika Ühendriigid": "US",
    "Šveits": "CH",
    "Jaapan": "JP",
    "Hiina": "CN",
    "Bulgaaria": "BG",
    "India": "IN",
    "Kreeka": "GR",
    "Poola": "PL",
    "Prantsusmaa": "FR",
    "Saksamaa": "DE",
    "Ungari": "HU",
}


REFUSED_PATH = (
    "/stipendiumid-ja-toetused/stipendiumid-oppimiseks-eestis/"
    "ustus-aguri-stipendium"
)


def normalized_path(url):
    path = urllib.parse.urlsplit(url).path
    while "%" in path:
        decoded = urllib.parse.unquote(path)
        if decoded == path:
            raise ValueError("Invalid Harno URL encoding")
        path = decoded
    return posixpath.normpath("/" + path.lstrip("/")).lower()


def excluded_path(url):
    """Keep the refused detail and unrelated navigation out of scope."""
    path = normalized_path(url)
    if path in (REFUSED_PATH, "/en/node/145", "/node/12"):
        return True
    return bool(re.search(
        r"(?:^|/)(?:search|otsing|kupsised|cookies)(?:/|$)|"
        r"/processing-personal-data(?:/|$)|"
        r"/muud-toetusmeetmed(?:/|$)|/noortevaldkonna-toetused(?:/|$)|"
        r"/huvihariduse-|/noorte-tervistav|"
        r"/formaal-ja-mitteformaaloppe-loimingu-rakendamise-toetus(?:/|$)|"
        r"^/(?:uudised|en/news|events|sundmused)/",
        path,
    ))


def own_url(value, base):
    parsed = urllib.parse.urlsplit(urllib.parse.urljoin(base, value))
    if (
        parsed.scheme != "https"
        or parsed.username
        or parsed.password
        or parsed.port
        or (parsed.hostname or "").removeprefix("www.") != "harno.ee"
        or excluded_path(parsed.geturl())
    ):
        return None
    if (
        re.search(
            r"\.(?:pdf|docx?|xlsx?|pptx?|jpg|png|zip)$", parsed.path, re.I
        )
        or parsed.path.startswith(
            ("/sites/", "/cdn-cgi/", "/otsing", "/search", "/user", "/admin")
        )
        or "@" in parsed.path
    ):
        return None
    if any(
        key not in ("page",) for key in urllib.parse.parse_qs(parsed.query)
    ):
        return None
    return urllib.parse.urlunsplit(
        ("https", "www.harno.ee", parsed.path.rstrip("/"), parsed.query, "")
    )


def article(root):
    return one(nodes(root, "main"), "Harno main content")


def discovery_links(root, url, advertised, failures):
    """Follow current funding navigation, detail links and HTML pagination."""
    for link in nodes(root, "a"):
        href = link.attrs.get("href") or ""
        label = link.text()
        if page_identity(url) == "agur" and label == "EST":
            continue
        path = href
        try:
            absolute = urllib.parse.urljoin(url, href)
            parsed = urllib.parse.urlsplit(absolute)
            path = parsed.path
            if parsed.hostname not in ("www.harno.ee", "harno.ee"):
                continue
            path = normalized_path(absolute)
            target = own_url(href, url)
        except ValueError:
            if (
                FUNDING_WORDS.search(label)
                or label in ("EST", "ENG")
                or "/scholarships-and-grants/" in path
                or "page=" in href
            ):
                failures.append(
                    f"Bad funding link at {urllib.parse.urlsplit(url).path}"
                )
            continue
        if path == REFUSED_PATH or re.search(r"ustus\s+agur", label, re.I):
            advertised.add("agur")
            if not path.startswith("/en/") or "/node/" in path:
                continue
        if not target:
            continue
        path = urllib.parse.urlsplit(target).path
        if path in ("/en", "/en/Youth-field-digital-leap"):
            continue
        if path.endswith("/summer-and-winter-schools"):
            # The English umbrella retains this obsolete synonym alongside
            # its current explicit scholarship link.
            target = (
                target.rsplit("/", 1)[0] + "/scholarships-summer-and-winter"
            )
        if "/scholarships-and-grants/" in path or FUNDING_WORDS.search(label):
            yield target
        elif label in ("EST", "ENG"):
            yield target
        elif urllib.parse.urlsplit(target).query:
            yield target


def canonical_url(root, fallback):
    canonical = {
        own_url(n.attrs["href"], fallback) if n.attrs.get("href") else None
        for n in nodes(root, "link")
        if n.attrs.get("rel") == "canonical"
    }
    if not canonical:
        return fallback
    target = one(list(canonical), "canonical URL")
    if not target:
        raise ValueError("Invalid Harno canonical URL")
    # Drupal may point all pages to the unpaginated canonical URL.
    query = urllib.parse.urlsplit(fallback).query
    if query:
        return target.split("?", 1)[0] + "?" + query
    return target


def next_pages(root, url, failures):
    """Recognize rel=next and the Drupal pager, including query-only links."""
    path = urllib.parse.urlsplit(url).path
    links = [
        link for link in nodes(root, "a") + nodes(root, "link")
        if "next" in (link.attrs.get("rel") or "").split()
    ]
    for item in nodes(root, class_name="pager__item--next"):
        anchors = nodes(item, "a")
        if not anchors:
            failures.append(f"{path}: missing pager link")
        links.extend(anchors)
    targets = set()
    for link in links:
        try:
            target = own_url(link.attrs.get("href") or "", url)
        except ValueError:
            target = None
        if not target or target == url:
            failures.append(f"{path}: invalid continuation")
        else:
            targets.add(target)
    return sorted(targets)


def read_pages(client, stats):
    """Explore the funding graph and distinguish pagination from aliases."""
    pending = deque([SOURCE_URL])
    pages = {}
    visited = set()
    continuations = {}
    cursors = set()
    failures = []
    disallowed = None
    advertised = set()
    while pending:
        url = pending.popleft()
        if url in visited:
            continue
        inventory = is_inventory_url(url) or url in cursors
        path = urllib.parse.urlsplit(url).path
        visited.add(url)
        try:
            document, _ = client.get(url, inventory=inventory)
        except Blocked as error:
            if not str(error).startswith("robots.txt disallows "):
                raise
            disallowed = error
            continue
        except (ValueError, LookupError) as error:
            failures.append(f"{path}: invalid response: {type(error).__name__}")
            continue
        except RuntimeError as error:
            if str(error).startswith(
                ("HTTP 429", "Publisher requests deferred")
            ):
                raise
            failures.append(f"{path}: {error}")
            continue
        stats["pages"] += 1
        root = PublisherHTML(document).root
        check_access(root)
        try:
            check_policy(root)
            if not re.search(r"</body\s*>\s*</html\s*>\s*$", document, re.I):
                raise ValueError("Incomplete Harno HTML document")
            main = article(root)
            if not main.text():
                raise ValueError("Empty Harno page")
            canonical = canonical_url(root, url)
            if canonical != url and (
                canonical in cursors
                or (url in cursors and canonical in visited)
            ):
                raise ValueError("Aliased Harno pagination cursor")
            if (
                canonical in pages
                and main.text() != article(pages[canonical]).text()
            ):
                raise ValueError("Conflicting Harno canonical pages")
            visited.add(canonical)
            pages[canonical] = root
        except ValueError as error:
            failures.append(f"{path}: {error}")
            canonical = url

        links = list(discovery_links(root, url, advertised, failures))
        following = next_pages(root, url, failures)
        for target in following:
            if continuations.get(canonical) == target:
                continue
            if target in visited or target in cursors:
                failures.append(f"{path}: repeated Harno pagination cursor")
                continue
            if canonical in continuations:
                failures.append(f"{path}: conflicting Harno continuation")
            continuations[url] = continuations[canonical] = target
            cursors.add(target)
            links.insert(0, target)
        if following or any(urllib.parse.urlsplit(link).query
                            for link in links):
            # A previously unclassified page can introduce a new inventory.
            client.limiter.last_page = client.limiter.last
        for target in links:
            if target not in visited and target not in pending:
                pending.append(target)
    if disallowed:
        raise disallowed
    if failures:
        raise RuntimeError(f"Incomplete Harno inventory: {failures[0]}")
    if "agur" in advertised and not any(
        normalized_path(url).startswith("/en/")
        and any(re.search(r"ustus\s+agur", n.text(), re.I)
                for n in nodes(article(root), "h1"))
        for url, root in pages.items()
    ):
        raise ValueError("Missing English Ustus Agur award detail")
    return pages


def page_identity(url):
    path = normalized_path(url)
    if re.search(r"estophil", path):
        return "estophilus"
    if re.search(
        r"summer-and-winter|eesti-keele(?:-ja-kultuuri-suve)?$", path
    ):
        return "language"
    if re.search(r"ustus-agur", path):
        return "agur"
    if re.search(r"special-needs|erivajadusega", path):
        return "special"
    if re.search(r"scholarships-international|/riikliku", path):
        return "international"
    if re.search(r"kristjan", path):
        return "kristjan"
    if re.search(
        r"academic-studies-estonian|eesti-keele-ja-kultuuri-akadeemiline", path
    ):
        return "ekkav"
    if re.search(r"scholarship-program-aimed|valiseestlaste", path):
        return "expatriate"
    return path


def is_inventory_url(url):
    parsed = urllib.parse.urlsplit(url)
    path = parsed.path.rstrip("/")
    return (
        "page" in urllib.parse.parse_qs(parsed.query)
        or url == SOURCE_URL
        or page_identity(url)
        in {
            "international",
            "kristjan",
            "ekkav",
            "expatriate",
            "/nordplus",
            "/valisriikide-stipendiumipakkumised",
        }
        or path.endswith(
            (
                "/scholarships-and-grants",
                "/scholarships-studying-and-working-estonia",
                "/stipendiumid-ja-toetused",
            )
        )
    )


def programme_sections(root, identity):
    blocks = content_blocks(article(root))
    title = next((text for tag, text in blocks if tag == "h1"), None)
    if not title:
        raise ValueError("Missing Harno programme title")
    blocks = blocks[
        next(i for i, (tag, _) in enumerate(blocks) if tag == "h1") :
    ]
    if identity == "/valisriikide-stipendiumipakkumised":
        return foreign_sections(root)
    if identity == "/nordplus":
        result = []
        panels = [
            n
            for n in article(root).walk()
            if (n.attrs.get("id") or "").startswith("accordion--nordplus")
        ]
        if not panels:
            raise ValueError("Missing Nordplus subprogrammes")
        common = blocks[
            : next(
                (
                    i
                    for i, (_, text) in enumerate(blocks)
                    if text.startswith("Nordplus juunior")
                ),
                len(blocks),
            )
        ]
        for panel in panels:
            anchor = panel.attrs["id"]
            heading = one(
                [
                    n.text()
                    for n in root.walk()
                    if n.attrs.get("id")
                    == anchor.replace("accordion--", "accordion-title--")
                ],
                "Nordplus subprogramme title",
            )
            result.append((anchor, heading, common + content_blocks(panel)))
        return result
    # Exclude archived contracts, biographies and page updates.
    cleaned = []
    skip = False
    for tag, text in blocks:
        if tag == "anchor" and text == "kraadiope_2023":
            break
        if re.search(
            r"^(?:Last updated:|Viimati uuendatud|Stay tuned!|Püsi kursis!)",
            text,
        ):
            break
        if tag.startswith("h"):
            skip = bool(
                re.search(
                    r"(?:aasta stipendiaadid|Veebist|kogemuslugusid)",
                    text,
                    re.I,
                )
            )
        if not skip:
            cleaned.append((tag, text))
    blocks = cleaned
    anchors = [
        (i, text)
        for i, (tag, text) in enumerate(blocks)
        if tag == "anchor"
        and (
            text in LEGACY_IDS
            or (
                i + 1 < len(blocks)
                and blocks[i + 1][0].startswith("h")
                and FUNDING_WORDS.search(blocks[i + 1][1])
                and not DETAIL_WORDS.search(blocks[i + 1][1])
            )
        )
    ]
    if anchors:
        common = []
        if identity == "international":
            common = [
                (tag, text)
                for tag, text in blocks[: anchors[0][0]]
                if re.search(r"Russian Federation|Belarus", text)
            ]
        sections = []
        notices = {}
        if identity == "kristjan":
            active = None
            for tag, text in blocks[: anchors[0][0]]:
                if text.startswith(
                    "Kristjan Jaagu nimelise õpirände stipendiumiga"
                ):
                    active = "opirande_stipendium"
                elif text.startswith(
                    "Kristjan Jaagu nimelise välisõpingute stipendiumiga"
                ):
                    active = "valisopingute_stipendium"
                elif text.startswith("Kui te ei leidnud") or tag.startswith(
                    "h"
                ):
                    active = None
                if active:
                    notices.setdefault(active, []).append((tag, text))
        for index, (start, anchor) in enumerate(anchors):
            end = (
                anchors[index + 1][0]
                if index + 1 < len(anchors)
                else len(blocks)
            )
            section = blocks[start + 1 : end]
            heading = next(
                (text for tag, text in section if tag in ("h1", "h2", "h3")),
                title,
            )
            sections.append(
                (anchor, heading, common + notices.get(anchor, []) + section)
            )
        return sections
    starts = [
        (i, text)
        for i, (tag, text) in enumerate(blocks)
        if tag in ("h2", "h3")
        and FUNDING_WORDS.search(text)
        and not DETAIL_WORDS.search(text)
    ]
    if len(starts) > 1:
        return [
            (
                re.sub(r"\W+", "-", heading.lower()).strip("-"),
                heading,
                blocks[
                    start : (
                        starts[index + 1][0]
                        if index + 1 < len(starts)
                        else len(blocks)
                    )
                ],
            )
            for index, (start, heading) in enumerate(starts)
        ]
    return [(identity, title, blocks)]


def foreign_sections(root):
    """Retain each award within the foreign scholarship country panels."""
    sections = []
    closed = False
    for node in article(root).walk():
        if node.tag == "h2" and node.text() in (
            "Käimasolevad taotlusvoorud", "Lõppenud taotlusvoorud"
        ):
            closed = node.text() == "Lõppenud taotlusvoorud"
        anchor = node.attrs.get("id") or ""
        if not anchor.startswith("accordion--"):
            continue
        if not node.attrs.get("aria-labelledby"):
            continue
        labels = [
            n.text()
            for n in root.walk()
            if n.attrs.get("id")
            == node.attrs["aria-labelledby"]
        ]
        country = one(labels, "foreign scholarship panel heading")
        blocks = content_blocks(node)
        if not blocks:
            raise ValueError("Empty foreign scholarship panel")
        starts = []
        for index, (tag, text) in enumerate(blocks):
            enumerated = bool(re.match(r"^\d+\.\s+.*stipendium", text, re.I))
            if not enumerated and (
                DETAIL_WORDS.search(text)
                or re.search(
                    r"^(?:Üldtingimused|Stipendiumi suurus|Stipendiume "
                    r"pakutakse|.*pakub.*järgmisi|.*pakub.*õppeaastaks)",
                    text,
                    re.I,
                )
            ):
                continue
            heading = (
                tag in ("h3", "h4")
                and len(text) > 20
                and not re.search(
                    r"võivad kandideerida|saavad kandideerida|võimalik "
                    r"taotleda|taotlusvoorud",
                    text,
                )
            )
            short_name = (
                tag == "p"
                and len(text) < 130
                and re.search(
                    r"^(?:Stipendium tasemeõppeks|Teadusstipendium|"
                    r"PhD-stipendium|Kunstistipendium)",
                    text,
                )
            )
            benefit_track = tag == "p" and bool(
                re.match(
                    r"^(?:Tšehhi keele ja kultuuri suvekursuste stipendiumi "
                    r"saajatele|tasemeõppe üliõpilaste õpirände stipendiumid)",
                    text,
                )
            )
            award_list = tag == "li" and bool(
                re.search(r"\(.*Scholarship\s*\)", text)
            )
            if (
                heading
                or short_name
                or enumerated
                or award_list
                or benefit_track
            ):
                label = re.sub(r"^\d+\.\s*", "", text)
                if enumerated:
                    label = label.split(". ", 1)[0]
                if benefit_track:
                    label = re.split(r" saajatele|:", label, maxsplit=1)[0]
                starts.append((index, label))
        common_end = next(
            (
                i
                for i, (_, text) in enumerate(blocks)
                if re.search(r"^(?:Üldtingimused|Dokumentide esitamine)", text)
            ),
            len(blocks),
        )
        # Numbered offer lists share the paragraphs following their final item.
        if starts and all(
            re.match(r"^\d+\.", blocks[i][1]) or blocks[i][0] == "li"
            for i, _ in starts
        ):
            common_end = starts[-1][0] + 1
            while common_end < len(blocks) and blocks[common_end][0] == "pdf":
                common_end += 1
        common = (
            [
                ("shared-pdf" if tag == "pdf" else "shared", text)
                for tag, text in blocks[: starts[0][0]] + blocks[common_end:]
            ]
            if starts
            else []
        )
        if starts and any(
            re.match(r"^tasemeõppe üliõpilaste õpirände stipendiumid", label)
            for _, label in starts
        ):
            shared_links = [
                block for block in common if block[0] == "shared-pdf"
            ]
            common = [
                ("shared", text)
                for tag, text in blocks
                if tag != "pdf"
                and not text.startswith(
                    (
                        "Tšehhi keele ja kultuuri suvekursuste stipendiumi "
                        "saajatele",
                        "tasemeõppe üliõpilaste õpirände stipendiumid",
                    )
                )
            ] + shared_links
        inherited = (
            [
                (
                    "context",
                    CLOSED_ROUND,
                )
            ]
            if closed
            else []
        )
        if not starts:
            title = (
                country
                + ": "
                + next(
                    (text for tag, text in blocks if tag == "p"), country
                ).split(". ", 1)[0]
            )
            if len(title) > 250:
                title = country + " - riikidevaheline stipendium"
            sections.append((anchor, title, inherited + blocks))
            continue
        for index, (start, title) in enumerate(starts):
            end = min(
                common_end,
                (
                    starts[index + 1][0]
                    if index + 1 < len(starts)
                    else len(blocks)
                ),
            )
            selected = inherited + common + blocks[start:end]
            sections.append(
                (
                    anchor
                    + ":"
                    + re.sub(r"\W+", "-", title.lower()).strip("-"),
                    country + ": " + title,
                    selected,
                )
            )
    if not sections:
        raise ValueError("Missing foreign scholarship panels")
    return sections


def application_windows(blocks):
    """Extract explicit closing windows; event and project dates stay prose."""
    result = []
    blocks = [
        block for block in blocks if block[0] not in ("pdf", "shared-pdf")
    ]
    local = [block for block in blocks if block[0] != "shared"]
    unresolved = any(
        re.search(
            r"deadline|application|taotlus|tähtaeg|kandideerimis",
            text,
            re.I,
        )
        and re.search(
            r"not (?:yet )?(?:announced|known|published|confirmed)|"
            r"to be announced|\bTBA\b|teadmata|täpsustamisel|"
            r"(?:ei ole|pole).{0,30}(?:teada|avaldatud)|selgumisel",
            text,
            re.I,
        )
        for _, text in local
    )
    if unresolved:
        return []
    if len(local) != len(blocks):
        own_windows = application_windows(local)
        if any(
            re.search(
                r"deadline|application (?:period|round)|taotlustäht|"
                r"taotluste.{0,40}tähtaeg|kandideerimis.{0,30}tähtaeg|"
                r"taotlusvoor.{0,40}(?:avaneb|toimub|avatud)",
                text,
                re.I,
            )
            and DATE_PATTERN.search(text)
            for _, text in local
        ):
            return own_windows
        return own_windows or application_windows(
            [("p", text) for tag, text in blocks if tag == "shared"]
        )
    round_years = []
    round_ranges = []
    statements = []
    for tag, text in blocks:
        context = False
        for clause in re.split(r"(?<=[.!?])\s+(?=[A-ZÕÄÖÜŠŽ0-9])|;", text):
            if re.search(
                r"application|taotlus|taotluste|kandideerimis", clause, re.I
            ):
                context = True
            if context and re.match(
                r"^\d{1,2}\.?\s*" + MONTH_PATTERN, clause, re.I
            ):
                clause = "Taotlustähtaeg: " + clause
            statements.append((tag, clause))
    for tag, text in statements + [("", "")]:
        if round_years and re.search(r"\d{1,2}\.\s*\w+\s+kuni\s+\d", text):
            round_ranges.append(text)
            continue
        if round_ranges:
            clock = re.search(
                r"taotlusi.*?kuni.*?lõppkuupäevani kell\s+(\d{1,2})[.:](\d{2})",
                text, re.I,
            )
            for period in round_ranges:
                years = re.findall(r"20\d{2}", period) or round_years
                for year in dict.fromkeys(years):
                    dates = dated_values(period, year)
                    if len(dates) != 2:
                        raise ValueError("Incomplete Harno application period")
                    opening, deadline = dates[0][2], dates[1][2]
                    if clock:
                        deadline = local_closing_time(deadline, clock)
                    result.append((opening, deadline))
            round_ranges = []
        round_years = []
        if re.search(
            r"20\d{2}\. aasta taotlusvoorud", text, re.I
        ) and not DATE_PATTERN.search(text):
            round_years = re.findall(r"20\d{2}", text)
            continue
        is_application = bool(
            re.search(
                r"application (?:period|deadline|round)|"
                r"application.{0,100}(?:submitted|until)|applications? (?:must|"
                r"should|can|will|are)|"
                r"(?:apply|submit).{0,50}(?:by|until|before)|"
                r"taotlusvoor.{0,50}(?:avatud|toimub|avaneb|täht)|taotlustäht|"
                r"taotlus(?:te|e|\b).*?(?:täht|esita)|taotlemis.{0,20}tähta|"
                r"kandideerimis.{0,20}tähtaeg|taotlusi.{0,60}hiljemalt|"
                r"taotluse.{0,80}hiljemalt|taotlus tuleb saata.*?hiljemalt|"
                r"dokumentide.{0,100}hiljemalt",
                text,
                re.I,
            )
        )
        call_year = re.search(
            r"\b(20\d{2})\.\s*aasta\s+.{0,80}?taotlusvoor", text, re.I
        )
        years = set(re.findall(r"20\d{2}", text))
        inherited_year = call_year[1] if call_year and len(years) == 1 else None
        if not is_application or re.search(
            r"after.{0,30}deadline|45 days|45 päeva|aruand|report|decision|"
            r"projektid peavad lõppema|määratakse stipendiume perioodiks",
            text,
            re.I,
        ):
            continue
        text = re.split(
            r"lähetusteks|\b(?:for\s+)?(?:trips?|projects?|courses?|studies)\s+"
            r"(?:that\s+)?(?:start(?:s|ing)?|begin(?:s|ning)?|end(?:s|ing)?)\b|"
            r"stipendiumi kasutamise algus|projekt(?:i|ide) algus|õppeperiood "
            r"algab",
            text,
            maxsplit=1,
            flags=re.I,
        )[0]
        dates = dated_values(text, inherited_year)
        if not dates:
            continue
        if len(dates) > 1:
            separator = text[dates[0][1] : dates[1][0]]
            is_range = len(dates) == 2 and re.fullmatch(
                r"\s*(?:(?:at|kell)\s+\d{1,2}[:.]\d{2}\s*)?"
                r"(?:[-–—]|to|until|kuni|(?:ning|ja) kestab kuni)\s*",
                separator,
                re.I,
            )
            if not is_range:
                if re.search(
                    r"deadline|täht|hiljemalt|(?:submit|apply).{0,50}\bby\b",
                    text[: dates[0][0]],
                    re.I,
                ):
                    dates = dates[:1]
                else:
                    continue
        if (
            len(dates) == 1
            and re.search(r"from|alates|open|avatud", text, re.I)
            and not re.search(
                r"until|by|täht|kuni|deadline|\bto\b", text, re.I
            )
        ):
            continue
        deadline = dates[-1][2]
        opening = dates[0][2] if len(dates) > 1 else None
        if opening and opening > deadline:
            opening = None
        if re.search(r"Estonian time", text, re.I):
            clock = re.search(r"\b(\d{1,2}):(\d{2})\b", text[dates[-1][1] :])
            if clock is None:
                clock = re.search(
                    r"(?:until|by|kuni|hiljemalt)\s+(?:at\s+|kell\s+)?"
                    r"(\d{1,2}):(\d{2})\s*(?:on\s*)?$",
                    text[: dates[-1][0]],
                    re.I,
                )
            if clock:
                deadline = local_closing_time(deadline, clock)
        value = (opening, deadline)
        if value not in result:
            result.append(value)
    # Combine repeated descriptions of the same closing day.
    combined = {}
    for opening, deadline in result:
        day = closing_day(deadline)
        before = combined.get(day, (None, deadline))
        combined[day] = (
            opening or before[0],
            deadline if "T" in deadline else before[1],
        )
    return sorted(combined.values(), key=lambda item: item[1])


def closing_day(deadline):
    if "T" not in deadline:
        return deadline
    local = datetime.fromisoformat(deadline).astimezone(TALLINN)
    return local.date().isoformat()


def local_closing_time(day, clock):
    moment = datetime.fromisoformat(day).replace(
        hour=int(clock[1]), minute=int(clock[2]), tzinfo=TALLINN,
    )
    utc = moment.astimezone(timezone.utc).isoformat(timespec="seconds")
    return utc.replace("+00:00", "Z")


def eligible_countries(blocks):
    result = []
    active = False
    expected_list = False
    names = {name.casefold(): code for name, code in COUNTRY_NAMES.items()}
    for tag, text in blocks:
        if re.search(
            r"countries whose citizenship|whose citizenship is", text, re.I
        ):
            active = True
            expected_list = True
        elif active and text.casefold() in names:
            result.append(names[text.casefold()])
        elif active and any(
            re.match(re.escape(name) + r"\b", text, re.I)
            for name in COUNTRY_NAMES
        ):
            remainder = text
            occurrences = []
            for name in sorted(COUNTRY_NAMES, key=len, reverse=True):
                pattern = re.compile(
                    r"(?<!\w)" + re.escape(name) + r"(?!\w)", re.I
                )
                occurrences.extend(
                    (match.start(), COUNTRY_NAMES[name])
                    for match in pattern.finditer(remainder)
                )
                remainder = pattern.sub(
                    lambda match: " " * len(match[0]), remainder
                )
            remainder = re.sub(r"\b(?:and|or)\b|&", "", remainder, flags=re.I)
            if remainder.strip(" ,;."):
                raise ValueError(
                    "Unrecognized citizenship list entry")
            result.extend(code for _, code in sorted(occurrences))
        elif active and tag == "li":
            raise ValueError("Unrecognized citizenship list entry")
        elif active and tag not in ("pdf", "shared-pdf"):
            active = False
    if expected_list and not result:
        raise ValueError("Missing citizenship eligibility entries")
    return list(dict.fromkeys(result))


def parse_inventory(pages):
    """Select the primary language and retain matching translated evidence."""
    groups = {}
    for url, root in pages.items():
        identity = page_identity(url)
        title = next((n.text() for n in nodes(article(root), "h1")), "")
        if re.search(r"ustus\s+agur", title, re.I):
            identity = "agur"
        if (
            FUNDING_WORDS.search(title)
            or identity in LEGACY_IDS
            or identity in ("international", "kristjan", "ekkav", "expatriate")
        ):
            query = urllib.parse.urlsplit(url).query
            groups.setdefault((identity, query), []).append((url, root))
    records = {}
    for (identity, _), variants in groups.items():
        variants.sort(
            key=lambda item: (
                ("/en/" in item[0])
                if identity in ("kristjan", "ekkav", "estophilus")
                else ("/en/" not in item[0])
            )
        )
        url, root = variants[0]
        sections = programme_sections(root, identity)
        if identity == "/opirande-stipendiumid":
            continue
        for anchor, title, blocks in sections:
            if (
                identity in ("international", "kristjan", "ekkav")
                and anchor == identity
            ):
                # These are umbrellas linking substantive programme sections.
                continue
            text = " ".join(value for _, value in blocks)
            if not re.search(
                r"appl|taotl|kandid|stipend|rahast|toetus", text, re.I
            ):
                if anchor in LEGACY_IDS or identity in LEGACY_IDS:
                    raise ValueError("Unreadable Harno programme section")
                continue
            closed = CLOSED_ROUND in text or NOT_ACCEPTING in text
            if identity == "expatriate":
                closed = closed or bool(re.search(
                    r"no application rounds|alates 20\d{2}.{0,80}"
                    r"(?:ei toimu|lõpet)|acceptance of applications "
                    r"for scholarship.{0,80}has ended", text, re.I,
                ))
            windows = application_windows(blocks)
            if identity == "kristjan" and anchor == "valisopingute_stipendium":
                clock = re.search(
                    r"tähtpäev on .*?kell (\d{1,2})[.:](\d{2})", text
                )
                if clock and len(windows) == 1:
                    start, end = windows[0]
                    windows = [(start, local_closing_time(end, clock))]
            if identity == "agur":
                if not (
                    re.search(r"doctoral|PhD", text, re.I)
                    and re.search(r"applicant|eligible|eligibility", text, re.I)
                    and (windows or closed)
                ):
                    raise ValueError("Incomplete English Ustus Agur detail")
            source_anchor = anchor.split(":", 1)[0]
            record_url = url + (
                "#" + source_anchor
                if any(n.attrs.get("id") == source_anchor for n in root.walk())
                else ""
            )
            evidence_sections = [(record_url, blocks)]
            for related_url, related_root in variants[1:]:
                related = programme_sections(related_root, identity)
                matching = [
                    (related_url, other_blocks)
                    for other_anchor, _, other_blocks in related
                    if other_anchor == anchor
                ]
                if matching:
                    evidence_sections.extend(matching)
            evidence = fact_evidence(evidence_sections)
            if identity == "estophilus" and len(variants) > 1:
                evidence.append(
                    "The Estonian programme page supplies the current "
                    "application round; the English translation may retain an "
                    "older round. Each version is attributed separately."
                )
            attachments = sorted(
                {
                    urllib.parse.urljoin(section_url, value)
                    for section_url, section_blocks in evidence_sections
                    for tag, value in section_blocks
                    if tag in ("pdf", "shared-pdf")
                }
            )
            if attachments:
                evidence.append(
                    "Linked PDF conditions are not parsed; HTML coverage is "
                    "retained. PDF-only amounts or conditions remain "
                    "unverified: "
                    + " ".join(attachments)
                )
            category = (
                "grants"
                if re.search(r"rahastus|toetus|grant", title, re.I)
                and not re.search(r"stipend|scholar", title, re.I)
                else "scholarships"
            )
            calls = (
                windows
                if anchor == "opirande_stipendium"
                else [windows[0] if len(windows) == 1 else (None, None)]
            )
            for opening, deadline in calls or [(None, None)]:
                record = {
                    "title": title,
                    "url": record_url,
                    "category": category,
                    "language": "en" if "/en/" in url else "et",
                    "deadline": deadline,
                    "host_countries": [],
                    "eligible_countries": eligible_countries(blocks),
                    "closed": closed,
                    "evidence": evidence,
                }
                aliases = LEGACY_IDS.get(anchor, [])
                if anchor == "opirande_stipendium":
                    previous_calls = dict(
                        zip(
                            ("2026-03-02", "2026-05-31", "2026-10-31"), aliases
                        )
                    )
                    day = closing_day(deadline) if deadline else None
                    record["id"] = (
                        previous_calls.get(day)
                        or hashlib.sha256(
                            (
                                SOURCE_ID + "|" + anchor + "|" + str(day)
                            ).encode()
                        ).hexdigest()[:24]
                    )
                else:
                    record["id"] = (
                        aliases[0]
                        if aliases
                        else hashlib.sha256(
                            (
                                SOURCE_ID + "|" + identity + "|" + anchor
                            ).encode()
                        ).hexdigest()[:24]
                    )
                record["application_windows"] = [
                    {"opening": start, "deadline": end}
                    for start, end in (
                        [(opening, deadline)]
                        if anchor == "opirande_stipendium"
                        else windows
                    )
                ]
                record["kind"] = (
                    "institutional-grant"
                    if re.search(
                        r"(?:rahastust võivad taotleda väliskõrgkoolid|"
                        r"omavalitsus|juriidili)",
                        text,
                        re.I,
                    )
                    else "opportunity" if deadline else "programme-overview"
                )
                if re.search(
                    r"(?:stud(?:y|ies|ying)|stay|research|courses?).{0,50}in "
                    r"Estonia|Estonian (?:university|higher education "
                    r"institution)",
                    text,
                    re.I,
                ) and identity not in ("kristjan", "ekkav"):
                    record["host_countries"] = ["EE"]
                if identity == "/valisriikide-stipendiumipakkumised":
                    host = HOST_NAMES.get(title.split(":", 1)[0])
                    if host and "ainult veebipõhiselt" not in text:
                        record["host_countries"] = [host]
                    if any(
                        value.strip().lower() == "eesti kodanik"
                        for _, value in blocks
                    ):
                        record["eligible_countries"] = ["EE"]
                elif "Õpingud toimuvad Itaalias" in text:
                    record["host_countries"] = ["IT"]
                elif identity in (
                    "estophilus",
                    "language",
                    "special",
                ) and re.search(r"Eestis|Estonia", text):
                    record["host_countries"] = ["EE"]
                record["summary"] = concise_summary(
                    title, category, deadline, evidence
                )
                key = record["id"]
                if key in records and records[key] != record:
                    raise ValueError("Conflicting Harno programme identities")
                records[key] = record
    if not records:
        raise ValueError("Empty Harno funding inventory")
    return list(records.values())


def get_data(client, stats):
    """Return all discovered calls before applying the run-date cutoff."""
    pages = read_pages(client, stats)
    stats["canonical_pages"] = len(pages)
    rows = parse_inventory(pages)
    stats["records_read"] = len(rows)
    return rows
