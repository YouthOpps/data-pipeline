"""Publish named programmes without manufacturing dated applications."""

from datetime import datetime, timezone
import hashlib
import re
import time
from zoneinfo import ZoneInfo

from common import data_source
from get_data import ENTRY, SOURCE, WEBSITE

PUBLISHER = "Danish Ministry of Science, Higher Education and Digital Affairs"
ATTRIBUTION = "Study in Denmark — " + PUBLISHER
DATE_ZONE = ZoneInfo("Europe/Copenhagen")
TIMES = {"created_at", "updated_at", "first_seen_at", "last_seen_at", "last_checked_at"}
PROGRAMMES = {
    "government": "Danish government scholarships",
    "nordplus": "Nordplus higher education mobility scholarships",
    "erasmus": "Erasmus higher education exchange scholarships",
    "erasmus-mundus": "Erasmus Mundus / Joint Master Degree scholarships",
    "fulbright": "Fulbright Denmark study and research grants",
    "su": "Danish State Educational Support (SU)",
    "industrial-phd": "Industrial PhD grant",
}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _deadline(value, checked):
    if not value:
        return None, False
    if "T" in value and " " not in value:
        closing = datetime.fromisoformat(value)
        if closing.tzinfo is None:
            raise ValueError("Closing time has no timezone")
        deadline = closing.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        return deadline, closing < checked
    fmt = "%d %B %Y" if " " in value else "%Y-%m-%d"
    day = datetime.strptime(value, fmt).date()
    return day.isoformat(), day < checked.astimezone(DATE_ZONE).date()


def _summary(key, title, context):
    """Write short factual summaries only from evidence in this programme's section."""
    def has(pattern):
        return bool(re.search(pattern, context, re.I))

    facts = []
    if key == "government":
        # The introductory paragraph can mention Switzerland ambiguously.
        if has(r"(?<!not )\b(?:a citizen of a country|citizenship) outside (?:the )?EU"
               r"(?:\s*[,/]\s*| or )(?:the )?(?:EEA|European Economic Area)"
               r"(?: \(EEA\))?(?:\s*/\s*|,? or )Switzerland\b"):
            facts.append("Applicants must hold citizenship in a country outside the EU, "
                         "the European Economic Area and Switzerland.")
        else:
            facts.append("Check the ministry’s citizenship requirements before applying.")
        if has(r"\bfull[- ]degree (?:students?|programmes?|enrolment)\b"):
            facts.append("The scholarships support full-degree study.")
        if has(r"tuition.{0,30}waiver|waiv.{0,35}tuition"):
            facts.append("Funding may include a tuition waiver.")
        if has(r"grant.{0,35}living (?:costs|expenses)"):
            facts.append("A grant towards living expenses may also be available.")
    elif key == "nordplus" and has("Nordic") and has("Baltic") and has("study|studies"):
        facts.append("Students at Nordic or Baltic institutions can study abroad within the region.")
    elif key == "erasmus" and has(r"(?:two|2) (?:and|to) (?:twelve|12) months"):
        facts.append("The exchange supports a study period abroad of two to twelve months.")
    elif key == "erasmus-mundus" and has(r"joint.{0,35}master"):
        facts.append("Scholarships are linked to individual joint master’s programmes.")
    elif key == "fulbright" and has("American") and has("scholar") and has("postgraduate"):
        facts.append("The ministry describes study or research support for American scholars "
                     "and postgraduate students.")
    elif key == "su" and has("equal status") and has("international|foreign"):
        facts.append("International students can apply for equal status under the applicable rules.")
    elif key == "industrial-phd":
        if has(r"company.{0,80}(?:appl|submit)") and has("Innovation Fund Denmark"):
            facts.append("A company applies to Innovation Fund Denmark on the candidate’s behalf.")
        if has("university") and has("company") and has("research"):
            facts.append("The doctoral project combines university research and work with a company.")
    if has(r"contact (?:your|the) home (?:university|institution)"):
        facts.append("Ask your home institution about the application process.")
    if not facts:
        facts.append(f"Study in Denmark lists {title}.")
        if has(r"master.s students?|master.s level"):
            facts.append("The programme information covers master’s study.")
        if has("living (?:costs|expenses)") and has(r"cover|grant towards"):
            facts.append("The ministry provides information on support for living expenses.")
    return " ".join(facts)


def _records(rows, previous, checked):
    existing = {item["id"]: item for item in previous}
    records = []
    for row in rows:
        deadline, expired = _deadline(row.get("deadline"), datetime.fromisoformat(checked))
        key = row["track"]
        record_id = hashlib.sha256((SOURCE + "|" + key).encode()).hexdigest()[:24]
        old = existing.get(record_id, {})
        if row.get("closed"):
            deadline = deadline or old.get("deadline")
            expired = True
        if expired and (not old or not deadline):
            continue
        title = PROGRAMMES.get(key, row["heading"])
        if key == "government" and re.search(
            r"\bfor (?:highly qualified )?non[- ]EU\s*/\s*EEA students\b", row["heading"], re.I
        ):
            title += " for non-EU/EEA students"
        categories = ["scholarships"]
        if key == "industrial-phd":
            categories = ["grants", "jobs"]
        elif key == "fulbright":
            categories.append("fellowships")
        elif key not in PROGRAMMES:
            if "grant" in title.casefold():
                categories = ["grants"]
            elif "fellowship" in title.casefold():
                categories = ["fellowships"]
        summary = _summary(key, title, row["context"])
        record = {
            "id": record_id, "title": title, "url": row["url"],
            "source": SOURCE, "source_url": ENTRY, "publisher_country": "DK",
            "language": "en", "published_at": None, "tags": [], "location": None,
            "summary": summary.encode("utf-16-le")[:1200].decode("utf-16-le", "ignore"),
            "category": categories[0], "categories": categories,
            "kind": "institutional-grant" if key == "industrial-phd" else "programme-overview",
            "host_countries": ["DK"] if key in PROGRAMMES and key != "nordplus" else [],
            "eligible_countries": [], "deadline": deadline,
            "status": "expired" if expired else "open" if deadline else "unknown",
            "classification": {
                "method": "ministry-funding-article", "status": "classified",
                "evidence": [ATTRIBUTION, row["url"], row["heading"]],
            },
        }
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
            print(f"Scanned {scanned} records, excluded {scanned - len(files['data.json'])} "
                  "unseen or undated closures and unseen expired records.")
        except Exception as error:
            outcome.update(state="failed", stage="format", error=str(error)[:250])
    success = outcome["state"] == "success"
    if not success and not old:
        return
    count = len(files["data.json"]) if success else old.get("record_count", 0)
    metadata = {
        "display_name": PUBLISHER, "attribution": ATTRIBUTION,
        "source": SOURCE, "source_url": ENTRY, "website_url": WEBSITE,
        "language": "en", "publisher_country": "DK", "publisher_type": "government",
        "inventory_scope": "ministry-funding-programmes",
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
    revision = data_source.commit(SOURCE, baseline, files, date_zone=DATE_ZONE if success else None)
    count = files["metadata.json"]["record_count"]
    if success:
        outcome["record_count"] = count
        print(f"Published {count} records at data-source revision {revision}")
    else:
        print(f"Published {outcome['state']} metadata at {revision}, retained {count} records")
