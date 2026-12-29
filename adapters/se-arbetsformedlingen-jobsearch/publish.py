"""Format JobSearch advertisements and publish the source pair."""

from collections import Counter
from datetime import datetime, time, timezone
import re
from zoneinfo import ZoneInfo

from .get_data import SOURCE_URL, SWEDEN_CONCEPT, canonical_ad

SOURCE_ID = "se-arbetsformedlingen-jobsearch"
STOCKHOLM = ZoneInfo("Europe/Stockholm")
WEBSITE_URL = "https://data.arbetsformedlingen.se/dataservice/jobsearch/"
ATTRIBUTION = (
    "Arbetsformedlingen JobSearch advertisements (CC0); minimal factual index"
)

_TRAINEE = re.compile(r"\btrainee[^\W\d_]*\b", re.I)
_APPRENTICE = re.compile(r"\b[^\W\d_]*lärling(?:ar)?\b|\bapprentice(?:ship)?\b",
                         re.I)
_STAFF = re.compile(
    r"\b(?:koordinator|samordnare|handledare|specialpedagog|lärare|utbildare|"
    r"instruktör|mentor|instructor|coordinator|trainer)\b", re.I)


def role_decision(ad):
    """Recognize a present applicant route, not a global keyword or history."""
    title = " ".join(ad["headline"].split())
    text = " ".join(ad["description"]["text"].split())

    def decision(kind, reason, evidence=""):
        return {"kind": kind, "reason": reason, "evidence": evidence[:240]}

    support_compound = re.search(
        r"\b(?:trainee(?:program(?:met)?)?|lärlings?)(?:koordinator|samordnare|"
        r"handledare|utbildare|mentor|ansvarig)\b", title, re.I)
    programme_staff = re.search(
        r"\b(?:chef|ansvarig|manager|coordinator|handledare)\s+(?:för|for|of)"
        r"\s+.*\btrainee"
        r"|\btrainee(?:program(?:met)?|[ -]+program(?:me)?)\s+(?:manager"
        r"|coordinator|chef|ansvarig|handledare)\b",
        title, re.I)
    if _STAFF.search(title) or support_compound or programme_staff:
        return decision(None, "support-staff headline", title)

    roles = {
        "trainee":
            r"trainee[^\W\d_]*",
        "apprenticeship":
            r"(?:[^\W\d_]*lärling(?:ar|s(?:plats|anställning))?"
            r"|apprentice(?:s|ships?)?)"
    }

    def negated(kind):
        pattern = (
            r"\b(?:ej|inte|inga|ingen|no|not)\s+"
            r"(?:(?:emot|några|någon|en|a|an|accepting|recruiting|taking)"
            r"\s+){0,2}"
            + roles[kind] + r"\b")
        return re.search(pattern, title + " " + text, re.I)

    if not negated("trainee"):
        match = _TRAINEE.search(title)
        if match:
            return decision("trainee", "explicit trainee-role headline", title)
        trainee_frames = (
            r"\bas (?:a|an) trainee[^\W\d_]*\b[^.!?]{0,120}\byou (?:will|can"
            r"|get|are|start)\b",
            r"\bsom trainee[^\W\d_]*\b[^.!?]{0,100}\b(?:kommer|får|erbjuds"
            r"|ska) du\b",
            r"\b(?:tjänsten|anställningen|rollen)\b[^.!?]{0,60}\b(?:inleds"
            r"|börjar|startar)\b[^.!?]{0,45}\bsom trainee[^\W\d_]*\b",
            r"\b(?:the role|the position|you)\b[^.!?]{0,60}\b(?:starts?"
            r"|begins?)\b[^.!?]{0,40}\bas (?:a |an )?trainee\b",
        )
        for pattern in trainee_frames:
            match = re.search(pattern, text, re.I)
            if match:
                return decision("trainee",
                                "direct current applicant trainee route",
                                match.group())

    if not negated("apprenticeship"):
        match = _APPRENTICE.search(title)
        if match:
            return decision("apprenticeship",
                            "explicit apprentice-role headline", title)
        for match in re.finditer(
                r"\b(?:söker|anställer|rekryterar)\b[^.!?]{0,110}"
                r"\blärling(?:ar)?\b",
                text, re.I):
            span = match.group()
            mentoring = re.search(
                r"\b(?:handleda|mentorera|supervise|mentor|teach)\b", span,
                re.I)
            if not _STAFF.search(span) and not mentoring and not re.search(
                    r"\b(?:tidigare|före detta)\b", span, re.I):
                return decision("apprenticeship",
                                "direct apprentice recruitment", span)
        apprentice_frames = (
            r"\b(?:du|eller)\s*:?\s*vill bli lärling\b",
            r"\bdu\b[^.!?]{0,70}\b(?:börjar|börja|arbeta|jobba|anställas)\b"
            r"[^.!?]{0,40}\bsom [^\W\d_]*lärling\b",
            r"\b(?:det finns|vi erbjuder|du har) (?:en )?möjlighet\b"
            r"[^.!?]{0,70}\b(?:ansöka|söka)\b[^.!?]{0,45}\bsom "
            r"[^\W\d_]*lärling\b",
        )
        for pattern in apprentice_frames:
            match = re.search(pattern, text, re.I)
            if match:
                return decision("apprenticeship",
                                "direct current applicant apprentice route",
                                match.group())
        match = re.search(
            r"\b(?:om|när) du (?:söker|ansöker (?:om|till)) (?:en )?"
            r"[^\W\d_]*lärlingsplats\b",
            text, re.I)
        if match:
            return decision("apprenticeship",
                            "conditional apprenticeship application route",
                            match.group())
    return decision(None,
                    "no explicit current trainee/apprentice applicant route")


def swedish_locations(ad):
    primary = ad.get("workplace_address")
    addresses = ad.get("workplace_addresses")
    if addresses is None:
        addresses = []
    if not isinstance(addresses, list) or any(
            not isinstance(x, dict) for x in addresses):
        raise ValueError("Unsupported JobSearch workplace-address shape")
    if primary is not None:
        if not isinstance(primary, dict):
            raise ValueError("Unsupported primary workplace address")
        addresses = addresses + [primary]
    locations = set()
    for address in addresses:
        concept = address.get("country_concept_id")
        label = address.get("country")
        code = address.get("country_code")
        if concept == SWEDEN_CONCEPT:
            if label not in ("Sverige", "Sweden") or code not in ("199", None):
                raise ValueError("Conflicting explicit Sweden country facts")
            place = address.get("city") or address.get(
                "municipality") or "Sweden"
            if not isinstance(place, str) or not place.strip():
                raise ValueError("Invalid Sweden workplace location")
            locations.add(" ".join(place.split()))
    return sorted(locations)


def publisher_date(value, *, deadline=False):
    """Preserve an explicit date when the API does not identify a timezone."""
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("Unsupported publisher date type")
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return datetime.fromisoformat(value).date().isoformat()
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T.+", value):
            raise ValueError()
        if parsed.utcoffset() is None:
            if not deadline or parsed.time() == time.min:
                return parsed.date().isoformat()
            parsed = parsed.replace(tzinfo=STOCKHOLM)
        return parsed.astimezone(timezone.utc).isoformat().replace(
            "+00:00", "Z")
    except ValueError as error:
        raise ValueError("Invalid JobSearch calendar date") from error


def deadline_time(value):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return datetime.combine(
            datetime.fromisoformat(value), time.max,
            STOCKHOLM
        )
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.utcoffset() is None:
        raise ValueError("Deadline timestamp has no supported timezone")
    return parsed


def normalize_ad(item, now, old):
    ad = item["facts"]
    deadline = publisher_date(ad.get("application_deadline"), deadline=True)
    removed = ad.get("removed") is True
    if removed and deadline is None:
        deadline = old.get("deadline")
    if deadline and (removed or deadline_time(deadline) <= now):
        if old:
            return dict(old, deadline=deadline, status="expired"), "expired"
        return None, "expired"
    if removed:
        return None, "removed"
    decision = role_decision(ad)
    kind = decision["kind"]
    if not kind:
        return None, decision["reason"]
    locations = swedish_locations(ad)
    if not locations:
        return None, "no Swedish workplace"
    native_id, url = canonical_ad(ad["webpage_url"])
    name = ad["employer"].get("name")
    employer = " ".join(name.split()) if name else None
    if len(locations) == 1:
        location = locations[0]
        if location != "Sweden":
            location += ", Sweden"
    else:
        location = f"{len(locations)} advertised Swedish locations"
    label = ("Trainee opportunity" if kind == "trainee"
             else "Advertised apprenticeship route")
    provider = ("advertised by " + employer if employer
                else "published through Arbetsformedlingen")
    summary = (
        f"{label} {provider} in {location}. See the official advertisement "
        "for education, experience and programme eligibility."
    )
    if len(summary.encode("utf-16-le")) > 1200:
        raise ValueError("Summary exceeds the website limit")
    experience = ad.get("experience_required")
    if experience is not None and type(experience) is not bool:
        raise ValueError("Invalid experience requirement")
    return {
        "id": SOURCE_ID + "-" + native_id,
        "source": SOURCE_ID,
        "title": " ".join(ad["headline"].split()),
        "url": url,
        "category": "training",
        "kind": kind,
        "summary": summary,
        "summary_language": "en",
        "employer": employer,
        "locations": locations,
        "host_countries": ["SE"],
        "eligible_countries": [],
        "deadline": deadline,
        "published_at": publisher_date(ad.get("publication_date")),
        "status": ("open" if deadline or ad.get("removed") is False
                   else "unknown"),
        "attribution": ATTRIBUTION,
        "source_documents": sorted(item["documents"]),
        "agency_experience_required": experience,
    }, kind


def format_records(inventory, previous, checked):
    now = datetime.fromisoformat(checked)
    prior = {record["id"]: record for record in previous}
    counts = Counter()
    records = []
    for native_id, item in inventory.items():
        old = prior.get(SOURCE_ID + "-" + native_id, {})
        record, reason = normalize_ad(item, now, old)
        counts[reason] += 1
        if record is None:
            continue
        changed = any(old.get(key) != value for key, value in record.items())
        record.update(
            created_at=old.get("created_at", checked),
            first_seen_at=old.get("first_seen_at", checked),
            updated_at=checked if changed else old.get("updated_at", checked),
            last_seen_at=checked,
            last_checked_at=checked,
        )
        records.append(record)
    print(f"Read {len(inventory)}, excluded {len(inventory) - len(records)}, "
          f"submitted {len(records)}. {dict(counts)}")
    return sorted(records, key=lambda record: record["id"])


def metadata(previous, checked, count, state, message, timing):
    success = state == "success"
    return {
        "source": SOURCE_ID,
        "display_name": (
            "Arbetsformedlingen Sweden trainee and apprentice vacancies"
        ),
        "source_url": SOURCE_URL,
        "website_url": WEBSITE_URL,
        "publisher_country": "SE",
        "attribution": ATTRIBUTION,
        "status": "success" if success else "fail",
        "state": state,
        "last_attempt_at": checked,
        "last_success_at": checked if success else previous["last_success_at"],
        "last_checked_at": checked if success else previous["last_checked_at"],
        "record_count": count,
        "message": message,
        "error": None if success else message,
        "timing": timing,
    }

def publish(result):
    """Keep the original data on failure and leave an absent pair absent."""
    from common import data_source

    previous = result["previous"]
    records = result["records"]
    state = result["state"]
    if records is None and not previous:
        raise SystemExit(result["message"])
    checked = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    count = len(records) if records is not None else previous["record_count"]
    files = {"metadata.json": metadata(
        previous, checked, count, state, result["message"], result["timing"]
    )}
    if records is not None:
        files["data.json"] = records
    revision = data_source.commit(
        SOURCE_ID, result["baseline"], files, date_zone=STOCKHOLM
    )
    count = files["metadata.json"]["record_count"]
    print(f"Published {revision} with {count} ads")
    if state != "success":
        raise SystemExit(result["message"])
