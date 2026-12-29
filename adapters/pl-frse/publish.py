"""Format the current FRSE inventory and preserve publication continuity."""

from datetime import datetime
import re
from zoneinfo import ZoneInfo

from common import data_source
from common.robots import Blocked
from .get_data import (
    ATTRIBUTION, LANGUAGE, PUBLISHER_COUNTRY, PUBLISHER_TYPE, SOURCE_ID,
    SOURCE_URL, WEBSITE_URL, _DATE, _MONTHS,
)


def event_dates(record):
    """Read attendance dates separately from application deadlines."""
    details = record["details"]
    facts = [item for group in details["facts"].values() for item in group]
    dates = []
    for fact in facts:
        for date in _DATE.finditer(fact):
            before = fact[:date.start()].lower()
            if not re.search(
                    r"(?:termin:|odbędzie się|spotkanie informacyjne|"
                    r"webinarium|konferencja|wydarzenie|szkolenie)"
                    r"[^.!?;]{0,80}$", before):
                continue
            if re.search(r"wniosk|dofinansowan|rejestrac|zgłosze|zapis",
                         before[-55:]):
                continue
            year = date["year"] or date["y"]
            month = (_MONTHS[date["month"].lower()] if date["month"]
                     else int(date["m"]))
            day = int(date["day"] or date["d"])
            dates.append(f"{year}-{month:02d}-{day:02d}")
    return dates


def event_records(records, prior, today):
    """Reconcile news and calendar versions by their shared registration."""
    events = {}
    for item in records:
        url = item.get("url", "")
        if (item.get("kind") != "opportunity" or not url.startswith(
                (SOURCE_URL + "aktualnosci/",
                 SOURCE_URL + "wydarzenia-i-szkolenia/"))
                or not re.search(
                    r"webinari|warsztat|konferencj|spotkanie|szkolenie|"
                    r"sieciowanie|forum|targi", item["title"], re.I)):
            if item.get("application_closed") and not item.get("deadline"):
                item["deadline"] = prior.get(item["id"], {}).get("deadline")
            yield item
            continue
        # Compare versions using registration evidence only.
        item["application_dates"] = [
            entry for entry in item.get("application_dates", [])
            if re.search(
                r"rejestrac|zapis|zgłosze|przesłać|prześlij|nadsyłać",
                entry["evidence"], re.I)
            and not re.search(r"rezygnac|odwołan|\bo\s+dofinansowanie\b",
                              entry["evidence"], re.I)]
        item["deadline"] = max(
            (entry["date"] for entry in item["application_dates"]), default=None)
        if item.get("application_closed") and not item["deadline"]:
            item["deadline"] = prior.get(item["id"], {}).get("deadline")
        key = (item["title"].casefold(), url.rsplit("/", 1)[-1])
        events.setdefault(key, []).append(item)
    for group in events.values():
        group.sort(key=lambda item: prior.get(item["id"], {}).get(
            "first_seen_at", "9999"))
        while group:
            item = group.pop(0)
            links = set(item["details"]["links"]) - {
                SOURCE_URL + "wydarzenia-i-szkolenia"}
            aliases = [other for other in group
                       if links.intersection(other["details"]["links"])
                       and other["url"].split("/")[3]
                       != item["url"].split("/")[3]]
            for other in aliases:
                group.remove(other)
                item["details"].setdefault("aliases", []).append({
                    "url": other["url"], "details": other["details"]})
                item["classification"]["evidence"].append(other["url"])
            versions = [item, *aliases]
            dates = [date for other in versions for date in event_dates(other)]
            registrations = [entry for other in versions
                             for entry in other["application_dates"]]
            deadline = max(
                (entry["date"] for entry in registrations), default=None)
            # A later open registration supersedes only a dated older closure.
            reopened = deadline is not None and deadline >= today and any(
                other["status"] == "open"
                and not other.get("application_closed")
                and other.get("deadline") == deadline
                for other in versions
            )
            item["application_closed"] = any(
                other.get("application_closed") and not (
                    reopened and other.get("deadline")
                    and other["deadline"] < today)
                for other in versions
            )
            item["application_dates"] = list(
                {entry["date"]: entry for entry in registrations}.values())
            if deadline is None and item["application_closed"]:
                deadline = item.get("deadline")
            item["deadline"] = deadline
            if dates and max(dates) < today:
                print("Completed event:", item["id"], max(dates))
                if deadline and deadline < today:
                    item["status"] = "expired"
                    item["summary"] = (
                        "FRSE. Termin rejestracji: " + deadline + ".")
                    yield item
                continue
            if registrations and not item.get("application_closed"):
                if item["deadline"] < today:
                    item["status"] = "expired"
                elif any(other["status"] == "open" for other in versions):
                    item["status"] = "open"
                elif item["status"] == "expired":
                    item["status"] = "unknown"
            if not registrations and item["status"] == "open":
                facts = item["details"]["facts"].get("application", [])
                if not any(re.search(
                        r"rejestrac|zapis|zgłosze|zarejestruj", fact, re.I)
                           for fact in facts):
                    item["status"] = "unknown"
            if item["deadline"]:
                item["summary"] = (
                    "FRSE. Termin rejestracji: " + item["deadline"] + ".")
            elif not registrations:
                item["summary"] = (
                    "FRSE. Szczegóły udziału na stronie organizatora.")
            yield item


def format_records(records, old, attempt, checked):
    now = datetime.fromisoformat(checked).astimezone(ZoneInfo("Europe/Warsaw"))
    today = now.date().isoformat()
    prior = {item["id"]: item for item in old}
    current = []
    for record in event_records(records, prior, today):
        deadline = record.get("deadline")
        if record.get("application_closed"):
            print("Closed:", record["id"], record["title"])
            if record["id"] in prior and deadline:
                record["status"] = "expired"
                current.append(record)
            continue
        if deadline:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", deadline):
                expired = deadline < today
            else:
                expired = datetime.fromisoformat(deadline) < now
            if expired:
                print("Expired:", record["id"], deadline)
                before = prior.get(record["id"])
                if before and before.get("deadline") != deadline:
                    record["status"] = "expired"
                    current.append(record)
                continue
        current.append(record)
    fresh_records(current, old, attempt, checked)
    return current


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
        same = {
            k: v for k, v in before.items() if k not in temporal
        } == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])


def metadata(attempt, previous, records, error=None, checked_at=None):
    outcome = {
        "display_name": "FRSE",
        "source": SOURCE_ID,
        "name": "FRSE — funding, training, jobs and awards",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": LANGUAGE,
        "publisher_country": PUBLISHER_COUNTRY,
        "publisher_type": PUBLISHER_TYPE,
        "attribution": ATTRIBUTION,
        "status": "fail" if error else "success",
        "last_attempt_at": attempt,
        "last_success_at":
            (previous.get("last_success_at") if error else attempt),
        "last_checked_at":
            (previous.get("last_checked_at") if error else checked_at),
        "record_count": len(records),
        "message":
            ("Collection failed; last-good data preserved" if error else
             f"Validated refresh retains {len(records)} FRSE opportunities"),
        "error": str(error).split("?")[0][:250] if error else None,
    }
    if error:
        stage = "access" if isinstance(error, Blocked) else "collect"
        outcome["failure_stage"] = getattr(error, "stage", stage)
    outcome["state"] = (
        "blocked" if isinstance(error, Blocked)
        else "failed" if error else "success"
    )
    return outcome


def publish(result):
    baseline = result["baseline"]
    info = result["metadata"]
    files = {"metadata.json": info}
    if info["state"] == "success":
        files["data.json"] = result["records"]
    elif not baseline["files"]:
        raise RuntimeError(info["error"])
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=ZoneInfo("Europe/Warsaw"))
    print("Data-source revision", revision)
    if info["state"] != "success":
        raise RuntimeError(info["error"])
    print("Published", info["record_count"])
