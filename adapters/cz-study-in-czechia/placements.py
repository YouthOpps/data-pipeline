"""Interpret explicit Czech placement windows separately from call dates."""

from calendar import monthrange, month_name
from datetime import date
import re

MONTHS = (
    "leden", "únor", "březen", "duben", "květen", "červen",
    "červenec", "srpen", "září", "říjen", "listopad", "prosinec",
)
GENITIVE = (
    "ledna", "února", "března", "dubna", "května", "června",
    "července", "srpna", "září", "října", "listopadu", "prosince",
)
FLEXIBLE = re.compile(
    r"flexibil|dle (?:dohody|domluvy)|upraven|po celý rok|celoroč|"
    r"ideáln|preferuj|průběžně|prodlouž|(?:i|nebo) déle|další termín"
)


def placement_end(period, conditions):
    """Return a last day only when every stated window has clearly ended."""
    text = period.casefold().replace("\u2060", "")
    text = re.sub(r"[‐‑–—−]", "-", text)
    for variant, name in zip(GENITIVE, MONTHS):
        text = re.sub(rf"\b{variant}\b", name, text)
    if FLEXIBLE.search(text + " " + conditions.casefold()):
        return None
    years = re.findall(r"\b20\d{2}\b", text)
    if not years or re.search(r"\b20\d{2}/(?:20)?\d{2}\b", text):
        return None
    # A deadline in parentheses belongs to the application, not the stay.
    text = re.sub(r"\([^)]*nejpozději[^)]*\)", "", text)
    dates = []
    windows = re.finditer(
        r"-\s*(?:(\d{1,2})\.\s*(\d{1,2})\.|("
        + "|".join(MONTHS)
        + r"))\s*(20\d{2})\b", text,
    )
    for match in windows:
        day, month, word, year = match.groups()
        year = int(year)
        month = int(month) if month else MONTHS.index(word) + 1
        try:
            last = int(day) if day else monthrange(year, month)[1]
            dates.append(date(year, month, last))
        except ValueError:
            return None
    if not dates:
        # A fixed start and duration establish an upper bound, not a deadline.
        fixed = re.search(
            r"\bod\s+(\d{1,2})\.\s*(\d{1,2})\.\s*(20\d{2})\s+na\s+"
            r"(\d{1,2})\s+měsíc", text,
        )
        if fixed and len(years) == 1:
            day, month, year, months = map(int, fixed.groups())
            try:
                date(year, month, day)
                year, offset = divmod(year * 12 + month - 1 + months, 12)
                return date(year, offset + 1, monthrange(year, offset + 1)[1])
            except ValueError:
                return None
        mid = re.search(
            r"\bdo (?:poloviny |konce )?(" + "|".join(MONTHS)
            + r")\s+(20\d{2})\b", text,
        )
        if mid and len(years) == 1:
            month = MONTHS.index(mid[1]) + 1
            year = int(mid[2])
            return date(year, month, monthrange(year, month)[1])
    if not dates or max(dates).year != int(max(years)):
        return None
    # Do not silently drop a second window with an unspecified year.
    if re.search(
            r"-\s*(?:\d{1,2}\.\s*\d{1,2}\.|(?:"
            + "|".join(MONTHS)
            + r")\b)(?!\s*20\d{2})", text):
        return None
    tail = text.rsplit(max(years), 1)[-1]
    if re.search(r"\b(?:nebo|další|popř|od)\s+\w+", tail):
        return None
    return max(dates)


def interest_deadline(text):
    """Extract explicit latest dates for expressions of interest."""
    match = re.search(
        r"(?:zájem|přihláš\w*)[^.]{0,80}?nejpozději\s+do\s+"
        r"(\d{1,2})\.\s*(\d{1,2})\.\s*(20\d{2})", text, re.I,
    )
    if match:
        try:
            return date(int(match[3]), int(match[2]), int(match[1]))
        except ValueError:
            return None
    return None


def application_dates(value):
    """Read explicit calendar days without inventing dates for month windows."""
    dates = []
    for day, month, year in re.findall(
            r"\b(\d{1,2})\.\s*(\d{1,2})\s*\.\s*(20\d{2})\b", value):
        try:
            dates.append(date(int(year), int(month), int(day)))
        except ValueError:
            continue
    return dates


def prose_deadline(value):
    """Read explicit application cutoffs in Czech or English prose."""
    english = re.search(
        r"\bapply by\s+(\d{1,2})\s+([A-Za-z]+)\s+(20\d{2})\b",
        value, re.I,
    )
    if english and english[2].title() in list(month_name):
        try:
            return date(int(english[3]), list(month_name).index(
                english[2].title()), int(english[1]))
        except ValueError:
            return None
    match = re.search(
        r"(?:příjem přihlášek|žádost s přílohami|přihlášku)[^.]{0,80}?\bdo\s+"
        r"(\d{1,2})\.\s*(\w+)\s+(20\d{2})\b", value, re.I,
    )
    if match and match[2].lower() in GENITIVE:
        try:
            return date(int(match[3]), GENITIVE.index(match[2].lower()) + 1,
                        int(match[1]))
        except ValueError:
            return None
    return None
