"""Publish public Bosch programme information without inferring job vacancies."""

from datetime import datetime, timezone
import hashlib
import re
import time
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from common import data_source
from get_data import ENTRY, HUBS, SOURCE

TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}
TITLES = {
    "global-jmp": "Bosch Junior Managers Program — global overview",
    "in-jmp": "Bosch India Junior Managers Program",
    "in-tmt": "Bosch India Technical Management Trainee Program",
    "in-cmt": "Bosch India Commercial Management Trainee Program",
    "in-ga": "Bosch India Graduate Apprentice",
    "in-iit": "Bosch India IIT Graduate Recruitment",
    "in-internship": "Bosch India Internships",
    "sg-jmp": "Bosch Singapore Junior Managers Program",
    "sg-phd": "Bosch Singapore PhD Research Programme",
    "sg-internship": "Bosch Singapore Internships",
    "sg-thesis": "Bosch Singapore Bachelor’s and Master’s Thesis Programme",
    "students-bosch": "Bosch students@bosch Programme",
    "us-rdp": "Bosch USA Rotational Development Program",
    "us-internship": "Bosch USA Student Internships",
    "us-coop": "Bosch USA Co-op Programme",
    "ca-gsp": "Bosch Canada Graduate Specialist Program",
    "africa-gep": "Bosch Africa Graduate Experience Program",
    "za-learnership": "Bosch South Africa Learnerships",
}
HOSTS = {"in": ["IN"], "sg": ["SG"], "us": ["US"], "ca": ["CA"]}
# The US and Canada pages are country-wide, without a specified time zone.
# Use the latest ordinary country day to avoid closing a call early.
REGION_ZONES = {
    "in": "Asia/Kolkata", "sg": "Asia/Singapore", "us": "Pacific/Honolulu",
    "ca": "America/Vancouver",
}
MARKETS = {urlsplit(hubs[0]).hostname: market for market, hubs in HUBS.items()}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _date_zone(record):
    """Resolve the closing zone for current and historical programmes."""
    if "ZA" in record["host_countries"]:
        return ZoneInfo("Africa/Johannesburg")
    market = MARKETS.get(urlsplit(record["url"]).hostname)
    zone = REGION_ZONES.get(market)
    return ZoneInfo(zone) if zone else data_source.LATEST_DAY


def _categories(key, title):
    if key in ("us-coop", "students-bosch"):
        return ["training", "internships"]
    if re.search(r"\binternships?\b", title, re.I):
        return ["internships"]
    if key not in TITLES or key in ("sg-thesis", "in-ga", "za-learnership"):
        return ["training"]
    return ["training", "jobs"]


def _eligibility(key, market, text):
    """Prioritize explicitly stated thresholds and application restrictions."""
    facts = []

    def has(pattern):
        return bool(re.search(pattern, text, re.I))

    if market == "us":
        age = re.search(
            r"\b(?:minimum age(?: of)?|at least)\s+(\d{2})\s+years? (?:old|of age)"
            r"|\bminimum age(?: of)?\s+(\d{2})\b"
            r"|\b(\d{2})\s+years? (?:old|of age)\s+or older", text, re.I)
        if age:
            minimum_age = next(value for value in age.groups() if value)
            facts.append(f"The minimum applicant age is {minimum_age}.")
        if has(r"\b(?:enrol(?:led|ment)|enroll(?:ed|ment))\b") and has(r"accredited universit"):
            facts.append("Bosch specifies enrolment at an accredited university.")
        if has(r"\bbachelor(?:['’]s|s)?\b") and has(r"\bmaster(?:['’]s|s)?\b"):
            facts.append("Listed degree levels are bachelor’s and master’s.")
        grade = re.search(
            r"\b(?:minimum (?:overall |cumulative )?GPA (?:of )?|"
            r"(?:overall |cumulative )?GPA (?:of )?at least )(\d(?:\.\d+)?)"
            r"|\b(?:overall |cumulative )?GPA (?:of )?(\d(?:\.\d+)?)"
            r"\s*(?:or (?:higher|above|better)|minimum)", text, re.I)
        if grade:
            facts.append(f"The listed GPA threshold is {grade[1] or grade[2]}.")
        if has(r"indefinite(?:ly)?") and has(r"authori[sz]\w* to work|work authori[sz]ation"):
            facts.append("The programme specifies indefinite US work authorization.")
        if has(r"no future sponsorship|future sponsorship (?:is )?(?:not available|unavailable)"
               r"|(?:will not|cannot|does not) (?:provide |offer )?(?:visa )?sponsor\w*"
               r".{0,80}(?:in the future|now or in the future)"
               r"|(?:cannot|must not|without) require.{0,60}sponsorship.{0,80}in the future"):
            facts.append("Future sponsorship is unavailable or cannot be required.")
        elif has(r"(?:no|without) (?:visa |employment )?sponsorship"
                 r"|(?:will not|cannot|does not) (?:provide |offer )?(?:visa )?sponsor\w*"
                 r"|sponsorship (?:is |will )?not (?:available|provided|be provided)"):
            facts.append("Bosch specifies a sponsorship restriction.")
        if key == "us-rdp" and has(r"\brelocat\w*") and has(
                r"willing|ability|must|required"):
            facts.append("Applicants must be willing or able to relocate.")

    if key == "us-rdp":
        experience = re.search(
            r"\b(\d+|six) months?\s*(?:-|to)\s*(\d+|five) years?"
            r"\s+(?:of )?((?:(?:related|relevant|full[- ]time|work|professional)\s+)*)"
            r"experience\b", text, re.I)
        if experience:
            span = f"{experience[1]} months to {experience[2]} years"
            qualifier = experience[3].strip().lower()
            description = (qualifier + " " if qualifier else "") + "experience"
            # Verify that the internship and experience are alternative routes
            # in the current statement, not unrelated programme descriptions.
            before = text[max(0, experience.start() - 150):experience.start()]
            if re.search(r"complet\w*.{0,55}(?:internship|co[- ]?op)"
                         r".{0,60}\b(?:and/or|or)\b", before, re.I):
                facts.append(f"Bosch lists a completed internship/co-op or {span} of {description}.")
            else:
                facts.append(f"The listed {description} range is {span}.")

    if market == "in":
        if has(r"full[- ]time (?:qualified )?engineering graduates?"):
            facts.append("Bosch specifies full-time engineering graduates.")
        if has(r"full[- ]time (?:qualified )?management graduates?"):
            facts.append("Bosch specifies full-time management graduates.")
        if has(r"(?:selected|select) (?:by Bosch )?institut\w*|institut\w* (?:selected|chosen) by Bosch"):
            facts.append("The stated recruitment scope is restricted to selected institutes.")
        if has(r"academics?|academic studies|academic results|examination|graduation"):
            grade = re.search(
                r"\b(minimum(?: of)?|at least|more than|above|over|not less than)\s*"
                r"(\d{2})\s*%|\b(\d{2})\s*%\s*(and above|or higher|or more)", text, re.I)
            if grade:
                relation = grade[1].lower() if grade[1] else grade[4].lower()
                value = grade[2] or grade[3]
                if grade[1]:
                    facts.append(f"The listed academic percentage is {relation} {value}%.")
                else:
                    facts.append(f"The listed academic percentage is {value}% {relation}.")
        cgpa = re.search(r"\b(?:minimum (?:of )?CGPA (?:of )?|CGPA (?:of )?(?:at least )?)"
                         r"(\d(?:\.\d+)?)", text, re.I)
        if cgpa:
            facts.append(f"The page also lists CGPA {cgpa[1]}; check the alternative-grade conditions.")
        if has(r"first[- ]class") and has(r"academics?|results?|marks|grades?|throughout"):
            facts.append("Bosch lists first-class academic results.")
        if has(r"first attempt") and has(r"(?:no|without) (?:any )?backlogs?"):
            facts.append("The listed examinations must be passed on the first attempt without backlog.")
        if has(r"postgraduate|post graduate|post-graduate") and has(r"\bMBA\b|\bM\.?Tech\b|chartered account"):
            degrees = []
            if has(r"\bMBA\b"):
                degrees.append("MBA")
            if has(r"\bM\.?Tech\b"):
                degrees.append("M.Tech")
            if has(r"chartered account"):
                degrees.append("Chartered Accountancy")
            facts.append("Listed postgraduate qualifications include " + ", ".join(degrees) + ".")
        if key == "in-jmp":
            experience = re.search(
                r"\b(\d+|one)\s*(?:-|to)\s*(\d+|three) years?\s+"
                r"(?:of )?(?:relevant )?(?:professional|work|relevant) experience", text, re.I)
            if experience:
                facts.append(f"The listed professional experience range is "
                             f"{experience[1]} to {experience[2]} years.")

    if key in ("sg-jmp", "sg-phd"):
        degree = re.search(
            r"\bbachelor(?:['’]s|s)?(?: degree)?(?:\s+(?:or|and)\s+|\s*/\s*)"
            r"master(?:['’]s|s)?(?: degree| studies)?", text, re.I)
        if degree:
            around_degree = text[max(0, degree.start() - 70):degree.end() + 140]
            if re.search(r"\b(?:completed|graduated|earned|obtained)\b",
                         around_degree, re.I):
                facts.append("Bosch specifies a completed bachelor’s or master’s degree.")
            else:
                facts.append("Listed degree levels are bachelor’s and master’s.")
            if key == "sg-jmp":
                disciplines = []
                fields = {
                    "IT": r"\b(?:IT|information technology)\b",
                    "engineering": r"\bengineering\b",
                    "sciences": r"\b(?:natural )?sciences?\b",
                    "business": r"\bbusiness(?: studies| administration)?\b",
                }
                field_clause = re.match(
                    r"\s+(?:in|of|from)\s+([^.;]{1,140})",
                    text[degree.end():], re.I)
                if field_clause:
                    for field, pattern in fields.items():
                        # Upper-case IT is required for the abbreviation.
                        if field == "IT":
                            found = re.search(r"\bIT\b", field_clause[1]) or re.search(
                                r"\binformation technology\b", field_clause[1], re.I)
                        else:
                            found = re.search(pattern, field_clause[1], re.I)
                        if found:
                            disciplines.append(field)
                if disciplines:
                    facts.append("Listed degree disciplines include " + ", ".join(disciplines) + ".")
        if has(r"\b(?:top|excellent|outstanding|strong|very good) "
               r"(?:academic )?(?:grades?|results?|marks?)\b"):
            facts.append("Bosch specifies strong academic results.")
        if key == "sg-jmp":
            experience = re.search(
                r"\b(?:less than|fewer than|under)\s+(\d+|three) years?"
                r"\s+(?:of |professional |work(?:ing)? |relevant )*experience\b",
                text, re.I)
            if experience:
                if has(r"fresh graduates?") and has(
                        r"fresh graduates?.{0,65}\bor\b.{0,30}(?:less than|fewer than|under)"):
                    facts.append(f"Fresh graduates or applicants with fewer than "
                                 f"{experience[1]} years of experience are listed.")
                else:
                    if has(r"fresh graduates?"):
                        facts.append("Fresh graduates are listed as applicants.")
                    facts.append(f"The listed experience limit is fewer than "
                                 f"{experience[1]} years.")
            elif has(r"fresh graduates?"):
                facts.append("Fresh graduates are listed as applicants.")
    return facts


def _summary(title, key, market, text):
    """Use only the current programme section for durations and supporting facts."""
    def has(pattern):
        return bool(re.search(pattern, text, re.I))

    facts = _eligibility(key, market, text)
    length = re.search(
        r"\b(?:duration (?:of |is )?|lasts? |over (?:a period of )?)"
        r"(\d{1,2})(?:\s*(?:-|to)\s*(\d{1,2}))?\s+(months?|years?)\b", text, re.I)
    if length:
        span = length[1] + (" to " + length[2] if length[2] else "")
        facts.append(f"Bosch describes a period of {span} {length[3].lower()}.")
    if key == "students-bosch" and has(r"invit\w*") and has(r"internship"):
        facts.append("Bosch describes an invitation route linked to internship experience.")
    if key == "sg-phd" and has(r"research|dissertation"):
        facts.append("The programme supports doctoral research.")
    if key == "sg-thesis" and has(r"(bachelor|master)") and has(r"practical|project"):
        facts.append("The thesis work links university study with a practical project at Bosch.")
    if key == "za-learnership" and has("workplace") and has("college|training cent"):
        facts.append("The learnership combines classroom study with workplace learning.")
    if key == "us-coop" and has("universit") and has("work|practical"):
        facts.append("The co-op combines university study with practical work.")
    if has(r"\brotations?\b|assignments? (?:in|across) (?:different|several)"):
        facts.append("The programme includes rotations between assignments.")
    if has(r"(?:assignment|rotation) abroad|international (?:assignment|rotation)"):
        facts.append("Bosch describes the possibility of an international assignment.")
    if has(r"\bmentor(?:s|ing|ship)?\b"):
        facts.append("Bosch describes mentoring for participants.")
    if has(r"\bclassroom\b") and has(r"on.the.job|workplace"):
        facts.append("Training combines classroom and workplace learning.")
    if has(r"placement (?:office|officer|cell)") and has(r"apply|application|recruit"):
        facts.append("Bosch lists the institution’s placement office as a recruitment contact.")
    if not facts:
        facts.append(f"Bosch provides information about {title.removeprefix('Bosch ')}.")
    notice = "Check Bosch for current openings and application dates."
    retained = []
    for fact in facts:
        candidate = " ".join(retained + [fact, notice])
        if len(candidate.encode("utf-16-le")) <= 1200:
            retained.append(fact)
    return " ".join(retained + [notice])


def _records(rows, previous, checked, gone):
    existing = {item["id"]: item for item in previous}
    unresolved = {item["id"] for item in previous
                  if item["url"] in gone and item["status"] != "expired"}
    records = []
    for row in rows:
        key, deadline = row["key"], row["deadline"]
        record_id = hashlib.sha256(f"{SOURCE}|{key}".encode()).hexdigest()[:24]
        unresolved.discard(record_id)
        old = existing.get(record_id, {})
        if row["closed"]:
            deadline = deadline or old.get("deadline")
            if not deadline:
                continue
        title = TITLES.get(key) or "Bosch " + row["name"]
        categories = _categories(key, title)
        hosts = HOSTS.get(row["market"], []) if key in TITLES and key != "students-bosch" else []
        if key == "za-learnership":
            hosts = ["ZA"]
        record = {
            "id": record_id, "title": title, "url": row["url"],
            "source": SOURCE, "source_url": ENTRY, "publisher_country": "DE",
            "language": "en", "published_at": None, "tags": [], "location": None,
            "summary": _summary(title, key, row["market"], row["context"]), "summary_language": "en",
            "category": categories[0], "categories": categories, "kind": "programme-overview",
            "host_countries": hosts, "eligible_countries": [], "deadline": deadline,
            "status": ("expired" if row["closed"]
                       else "open" if row["open"] else "unknown"),
            "classification": {
                "method": "bosch-programme-section", "status": "classified",
                "evidence": [row["url"]],
            },
        }
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=old.get("updated_at", checked) if same else checked,
                      last_checked_at=checked, last_seen_at=checked)
        records.append(record)
    if unresolved:
        raise ValueError(
            f"Missing pages left {len(unresolved)} programmes unresolved"
        )
    return sorted(records, key=lambda item: item["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            files["data.json"] = _records(
                outcome["rows"], previous, checked, set(outcome["gone"])
            )
        except Exception as error:
            outcome.update(state="failed", stage="format", error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "display_name": "Bosch", "name": "Bosch career programmes",
        "description": "Official student and graduate programme overviews from Bosch.",
        "attribution": "Bosch — official career programme information.",
        "source": SOURCE, "source_url": ENTRY, "website_url": ENTRY,
        "language": "en", "publisher_country": "DE", "publisher_type": "company",
        "inventory_scope": "student-and-graduate-programmes",
        "state": outcome["state"], "status": "success" if success else "fail",
        "last_attempt_at": outcome["attempt"],
        "last_success_at": checked if success else old.get("last_success_at"),
        "last_checked_at": checked if success else old.get("last_checked_at"),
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
    revision = data_source.commit(
        SOURCE, baseline, files, date_zone=_date_zone if success else None
    )
    count = files["metadata.json"]["record_count"]
    if success:
        outcome["record_count"] = count
        retained = {item["id"] for item in files["data.json"]}
        print(f"Retained {sum(item['id'] in retained for item in previous)} "
              f"of {len(previous)} previous IDs")
        print(f"Published {count} records at data-source revision {revision}")
    else:
        print(f"Published {outcome['state']} metadata at {revision}, retained {count} records")
