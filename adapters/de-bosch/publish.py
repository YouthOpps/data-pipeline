"""Publish public Bosch programme information without inferring job vacancies."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
import time

from common import data_source
from get_data import ENTRY, SOURCE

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


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _expired(deadline, now):
    if not deadline:
        return False
    if "T" in deadline:
        return datetime.fromisoformat(deadline) < now
    return deadline < now.astimezone(timezone(-timedelta(hours=12))).date().isoformat()


def _categories(key, title):
    if key in ("us-coop", "students-bosch"):
        return ["training", "internships"]
    if re.search(r"\binternships?\b", title, re.I):
        return ["internships"]
    if key not in TITLES or key in ("sg-thesis", "in-ga", "za-learnership"):
        return ["training"]
    return ["training", "jobs"]


def _summary(title, key, text):
    """Use only the current programme section for durations and supporting facts."""
    def has(pattern):
        return bool(re.search(pattern, text, re.I))

    facts = []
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
    if key.startswith("us-"):
        grade = re.search(r"\b(?:minimum (?:overall )?GPA (?:of )?|(?:overall )?GPA (?:of )?"
                          r"at least )(\d\.\d+)", text, re.I)
        if grade:
            facts.append(f"The listed overall GPA threshold is {grade[1]}.")
        if has("indefinite") and has(r"authori[sz]\w+ to work|work authori[sz]ation"):
            facts.append("The programme specifies indefinite US work authorization.")
    if not facts:
        facts.append(f"Bosch provides information about {title.removeprefix('Bosch ')}.")
    facts.append("Check Bosch for current openings and application dates.")
    return " ".join(facts).encode("utf-16-le")[:1200].decode("utf-16-le", "ignore")


def _records(rows, previous, checked):
    existing = {item["id"]: item for item in previous}
    now = datetime.fromisoformat(checked)
    records = []
    for row in rows:
        key, deadline = row["key"], row["deadline"]
        if row["closed"] or _expired(deadline, now):
            continue
        title = TITLES.get(key) or "Bosch " + row["name"]
        categories = _categories(key, title)
        hosts = HOSTS.get(row["market"], []) if key in TITLES and key != "students-bosch" else []
        if key == "za-learnership":
            hosts = ["ZA"]
        record_id = hashlib.sha256(f"{SOURCE}|{key}".encode()).hexdigest()[:24]
        record = {
            "id": record_id, "title": title, "url": row["url"],
            "source": SOURCE, "source_url": ENTRY, "publisher_country": "DE",
            "language": "en", "published_at": None, "tags": [], "location": None,
            "summary": _summary(title, key, row["context"]), "summary_language": "en",
            "category": categories[0], "categories": categories, "kind": "programme-overview",
            "host_countries": hosts, "eligible_countries": [], "deadline": deadline,
            "status": "open" if row["open"] else "unknown",
            "classification": {
                "method": "bosch-programme-section", "status": "classified",
                "evidence": [row["url"]],
            },
        }
        old = existing.get(record_id, {})
        same = record == {key: value for key, value in old.items() if key not in TIMES}
        record.update(created_at=old.get("created_at", checked),
                      first_seen_at=old.get("first_seen_at", checked),
                      updated_at=old.get("updated_at", checked) if same else checked,
                      last_checked_at=checked, last_seen_at=checked)
        records.append(record)
    return sorted(records, key=lambda item: item["id"])


def publish(outcome):
    baseline, old = outcome["baseline"], outcome["previous"]
    checked = utc_now()
    files = {}
    if outcome["state"] == "success":
        try:
            previous = data_source.read(SOURCE, baseline, "data.json", [])
            files["data.json"] = _records(outcome["rows"], previous, checked)
            scanned = len(outcome["rows"])
            print(f"Scanned {scanned} programmes before publication, "
                  f"excluded {scanned - len(files['data.json'])} closed or expired.")
            retained = {item["id"] for item in files["data.json"]}
            print(f"Retained {sum(item['id'] in retained for item in previous)} "
                  f"of {len(previous)} previous IDs")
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
    revision = data_source.commit(SOURCE, baseline, files)
    if success:
        print(f"Published {count} records at data-source revision {revision}")
    else:
        print(f"Published {outcome['state']} metadata at {revision}, retained {count} records")
