"""Format the current IPDJ inventory and publish its source pair."""

from collections import Counter
from datetime import datetime
import re
from urllib.parse import unquote, urlsplit
from zoneinfo import ZoneInfo

from common import data_source
from get_data import (
    ATTRIBUTION,
    SOURCE_ID,
    SOURCE_URL,
    WEBSITE_URL,
    application_dates,
    folded,
    utc_now,
)


# The returning cohort received this attempt stamp in the intervening refresh.
HISTORY_REVISION = "44dbffabb3aa886cc0f22f8c529c31cea2aebc08"
RESET_ATTEMPT = "2026-12-29T21:19:52.776Z"


def content(record):
    """Compare publisher facts independently of collection timestamps."""
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    return {key: value for key, value in record.items() if key not in temporal}


def reconcile_extensions(records):
    """Link an explicit former date to the same named award and edition."""
    awards = {}
    changes = {}
    for row in records:
        former = row.pop("_former_day", None)
        closed = row.pop("_closed", False)
        title = folded(row["title"])
        award = re.search(
            r"\bpremios ([a-z ]+?)(?:['’](\d{2})|: edicao (20\d{2}))\b",
            title,
        )
        if not award or "|" in title:
            continue
        name = award[1].strip()
        if former and award[2]:
            key = (name, award[2], former)
            changes.setdefault(key, set()).add(row.get("deadline"))
        elif award[3] and row.get("deadline") and not closed:
            key = (name, award[3][-2:], row["deadline"][5:])
            awards.setdefault(key, []).append(row)
    for key, replacements in changes.items():
        matches = awards.get(key, [])
        if len(matches) != 1:
            continue
        original = matches[0]
        revised = next(iter(replacements)) if len(replacements) == 1 else None
        # The former day is superseded even if its replacement is undated.
        original["deadline"] = (
            revised if revised and revised > original["deadline"] else None
        )
        original["status"] = "unknown"


def format_records(records, old, attempt, checked):
    """Match unchanged IDs first, then unambiguous title or URL changes."""
    instant = datetime.fromisoformat(checked)
    today = instant.astimezone(ZoneInfo("Europe/Lisbon")).date().isoformat()
    unique = {}
    for record in records:
        key = record["id"]
        if key in unique and content(record) != content(unique[key]):
            raise ValueError(f"Conflicting IPDJ identity {key}")
        unique[key] = record
    records = list(unique.values())
    reconcile_extensions(records)
    prior = {record["id"]: record for record in old}

    def slug_title(record):
        slug = folded(unquote(urlsplit(record["url"]).path.rsplit("/", 1)[-1]))
        title = folded(record["title"])
        return slug, title

    old_keys = {}
    for record in old:
        old_keys.setdefault(slug_title(record), []).append(record)
    counts = Counter(slug_title(record) for record in records)
    identities = {}
    prior_urls = {}
    current_urls = {}
    current_identities = {}
    used_ids = {record["id"] for record in records if record["id"] in prior}
    for record in old:
        identities.setdefault(
            (record["url"], folded(record["title"])), []
        ).append(record)
        prior_urls.setdefault(record["url"], []).append(record)
    for record in records:
        current_urls[record["url"]] = current_urls.get(record["url"], 0) + 1
        identity = (record["url"], folded(record["title"]))
        current_identities[identity] = current_identities.get(identity, 0) + 1
    result = []
    elapsed_count = 0
    concluded_count = 0
    for record in records:
        identity = (record["url"], folded(record["title"]))
        matches = (
            identities.get(identity, [])
            if current_identities[identity] == 1
            else []
        )
        if (
            len(matches) != 1
            and len(prior_urls.get(record["url"], [])) == 1
            and current_urls[record["url"]] == 1
        ):
            matches = prior_urls[record["url"]]
        key = slug_title(record)
        if not matches and counts[key] == 1:
            matches = old_keys.get(key, [])
        if (
            record["id"] not in prior
            and len(matches) == 1
            and matches[0]["id"] not in used_ids
        ):
            record["id"] = matches[0]["id"]
            used_ids.add(record["id"])
        before = prior.get(record["id"], {})
        deadline = record.get("deadline")
        completed = record.pop("_completed", False)
        ambiguity = record.pop("_ambiguity", None)
        if record["status"] == "expired" and not deadline:
            deadline = before.get("deadline")
            # A matching event end alone cannot invalidate a closing date.
            # Require the old notice to describe that schedule without
            # any corresponding application timing.
            if deadline and deadline == completed:
                classification = before.get("classification") or {}
                excerpts = [before.get("title") or "", before.get("summary") or ""]
                excerpts.extend(
                    item for item in classification.get("evidence") or []
                    if isinstance(item, str) and item.startswith(
                        ("Published eligibility: ", "Published funding: ")
                    )
                )
                excerpts = [
                    re.sub(r"https?://\S+", "", item) for item in excerpts
                ]
                evidence = folded(" ".join(excerpts))
                if re.search(
                    r"\bo evento decorre de \d{1,2} a \d{1,2} de [a-z]+",
                    evidence,
                ) and not any(
                    deadline in application_dates(item, deadline[:4])
                    for item in excerpts
                ):
                    deadline = None
            record["deadline"] = deadline
        elapsed = deadline and (
            deadline < today if len(deadline) == 10
            else datetime.fromisoformat(deadline) < instant
        )
        if elapsed:
            record["status"] = "expired"
            elapsed_count += 1
            print(f"Elapsed application {record['id']} {deadline}")
        elif record["status"] == "expired":
            concluded_count += 1
            reason = (
                f"event ended {completed}" if isinstance(completed, str)
                else "completed event" if completed else "confirmed closure"
            )
            print(f"Concluded offer {record['id']}: {reason}")
        elif not deadline and ambiguity:
            print(f"{record['id']}: {ambiguity}")
        if completed and before and not deadline:
            # The writer must see the current undated closure.
            result.append(record)
            continue
        if record["status"] == "expired" and not (before and deadline):
            continue
        result.append(record)
        same = content(before) == content(record)
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", attempt) if same else attempt,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    if len({record["id"] for record in records}) != len(records):
        raise ValueError("Duplicate reconciled IPDJ identity")
    undated = sum(
        not row.get("deadline") and row["status"] != "expired" for row in result
    )
    print(
        f"Current scan: {elapsed_count} elapsed deadlines, "
        f"{concluded_count} other confirmed closures or completed events, "
        f"{undated} undated current records"
    )
    return sorted(result, key=lambda record: record["id"])


def publish(baseline, previous, attempt, state, message, timing, records=None):
    """Keep the last complete pair when collection or formatting fails."""
    success = state == "success"
    if not success and not previous.get("last_success_at"):
        return
    metadata = {
        "display_name": "IPDJ",
        "source": SOURCE_ID,
        "name": "IPDJ public programmes and calls",
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "language": "pt",
        "publisher_country": "PT",
        "publisher_type": "public-body",
        "attribution": ATTRIBUTION,
        "state": state,
        "status": "success" if success else "fail",
        "last_attempt_at": attempt,
        "last_success_at": (
            attempt if success else previous["last_success_at"]
        ),
        "last_checked_at": utc_now(),
        "record_count": (
            len(records) if success else previous["record_count"]
        ),
        "message": message,
        "error": None if success else message,
        **timing,
    }
    files = {"metadata.json": metadata}
    history = None
    if success:
        files["data.json"] = records
        if any(row["first_seen_at"] in (RESET_ATTEMPT, attempt)
               for row in records):
            history = HISTORY_REVISION
    revision = data_source.commit(
        SOURCE_ID, baseline, files, date_zone=ZoneInfo("Europe/Lisbon"),
        history_revision=history,
    )
    if success:
        print(f"Published {metadata['record_count']} records including retention")
    return revision
