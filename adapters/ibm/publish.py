"""Format the IBM inventory and publish a complete source pair."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from urllib.parse import urljoin, urlsplit

from adapters.ibm.get_data import (
    AdapterError, INTERNSHIP_URL, Node, SOURCE_URL, article_body, nodes, one,
)

SOURCE_ID = "ibm"
LANGUAGE = "en"
PUBLISHER_COUNTRY = "US"


def profile_identity(profile):
    """Use the reviewed canonical programme URL, never its menu position."""
    return (
        "ibm-"
        + hashlib.sha256(
            (SOURCE_ID + "|" + profile["url"]).encode()
        ).hexdigest()[:24]
    )


def content_blocks(root):
    """Retain complete article sections, excluding shared navigation."""
    body = article_body(root)
    return [
        node.text()
        for node in body.walk()
        if node.tag in {"h2", "h3", "p", "li"}
        and node.text()
        and not (node.tag == "li" and nodes(node, "p"))
    ]


def normalize_fact(text):
    return text.translate(str.maketrans({"‑": "-", "–": "-", "’": "'"}))


def hub_blocks(root):
    """Read substantive hub text while pruning navigation and testimonials."""
    blocks = []
    navigation_tail = False

    def visit(node):
        nonlocal navigation_tail
        if node.tag in {"h2", "h3"} and node.text().lower().startswith(
            ("keep exploring", "let's find your next steps")
        ):
            navigation_tail = True
        classes = node.attrs.get("class", "").lower()
        if (
            navigation_tail
            or node.tag in {"nav", "header", "footer", "script", "style"}
            or any(word in node.tag for word in (
                "masthead", "footer", "breadcrumb"
            ))
            or any(word in classes for word in (
                "breadcrumb", "testimonial", "quote"
            ))
            or node.attrs.get("data-component-name") == "next-steps"
        ):
            return
        if node.tag in {"h2", "h3", "p", "li"}:
            text = node.text()
            if text and not text.startswith(("“", '"', "-")):
                blocks.append(text)
            return
        for child in node.children:
            if isinstance(child, Node):
                visit(child)

    visit(root)
    return blocks


def closing_dates(blocks):
    """Resolve closing clauses only when every advertised timing is known."""
    statements = []
    dates = set()
    unresolved = False
    trigger = re.compile(
        r"\b(?:applications? (?:deadline|close|closing)|"
        r"apply (?:by|before)|deadline for applications|"
        r"closing date for applications)\b",
        re.I,
    )
    date_pattern = re.compile(
        r"\b\d{4}-\d{2}-\d{2}"
        r"(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?(?:Z|[+-]\d{2}:\d{2}))?\b|"
        r"\b\d{1,2}\s+[A-Za-z]+\s+\d{4}\b|"
        r"\b[A-Za-z]+\s+\d{1,2},?\s+\d{4}\b"
    )
    for block in blocks:
        for sentence in re.split(r"(?<=[.!?])\s+", block):
            closings = list(trigger.finditer(sentence))
            if not closings:
                continue
            statements.append(sentence)
            for index, closing in enumerate(closings):
                end = (
                    closings[index + 1].start()
                    if index + 1 < len(closings)
                    else len(sentence)
                )
                clause = sentence[closing.end() : end]
                # Dates belonging to a project, event or programme start are
                # outside the application-closing clause, even in one sentence.
                clause = re.split(
                    r"\b(?:for\s+)?"
                    r"(?:projects?|events?|courses?|programmes?)\s+"
                    r"(?:start(?:ing|s)?|begin(?:ning|s)?|on)|"
                    r"\b(?:starting|beginning)\b",
                    clause,
                    maxsplit=1,
                    flags=re.I,
                )[0]
                matches = list(date_pattern.finditer(clause))
                if len(matches) != 1 or re.search(
                    r"\d", clause[:matches[0].start()]
                ):
                    unresolved = True
                    continue
                value = matches[0].group()
                if "T" in value:
                    try:
                        dates.add(datetime.fromisoformat(value).isoformat())
                    except ValueError:
                        unresolved = True
                    continue
                if re.search(
                    r"\d{1,2}:\d{2}|\b(?:am|pm)\b", clause, re.I
                ):
                    unresolved = True
                    continue
                for fmt in (
                    "%Y-%m-%d", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y"
                ):
                    try:
                        dates.add(
                            datetime.strptime(value.replace(",", ""), fmt)
                            .date()
                            .isoformat()
                        )
                        break
                    except ValueError:
                        continue
                else:
                    unresolved = True
    return (
        next(iter(dates)) if len(dates) == 1 and not unresolved else None
    ), statements


def card_description(card):
    """Keep a repeated heading once when it also opens the description."""
    return re.sub(r"^(.+?) \1(?= |$)", r"\1", normalize_fact(card))


def current_facts(blocks):
    """Extract eligibility and funding without inferred nationality."""
    sentences = list(
        dict.fromkeys(
            sentence.strip()
            for block in blocks
            for sentence in re.split(r"(?<=[.!?])\s+", normalize_fact(block))
            if sentence.strip()
        )
    )
    eligibility = [
        text
        for text in sentences
        if re.search(
            r"\b(?:eligible|eligibility|applicants? must|enrolled|"
            r"pursuing a degree|designed for|requires? less than|"
            r"recent (?:university|college|graduate)|fresh graduates|"
            r"career switcher|individuals who|citizen|nationality)\b",
            text,
            re.I,
        )
    ]
    funding = [
        text
        for text in sentences
        if re.search(
            r"\b(?:salary|salaries|stipend|paid|unpaid|earn-and-learn|"
            r"funding|scholarship|tuition|remuneration)\b",
            text,
            re.I,
        )
    ]
    features = []
    for pattern, label in (
        (r"\bmentor(?:ing|ship|s)?\b", "Mentoring"),
        (r"\bstructured onboarding\b", "Structured onboarding"),
        (r"\bcertifications?\b", "Certifications"),
        (r"\bdigital credentials\b", "Digital credentials"),
        (r"\bhands-on\b", "Hands-on work"),
        (
            r"\b(?:program(?:me)?|experience)\b[^.]*\bfull-time\b|"
            r"\bfull-time\b[^.]*\b(?:program(?:me)?|experience)\b",
            "Full-time",
        ),
        (r"\bon-site\b", "On-site"),
        (
            r"\blearning (?:and career development )?resources\b|"
            r"\blearning.*?platform",
            "Learning resources",
        ),
    ):
        if any(re.search(pattern, text, re.I) for text in sentences):
            features.append(label)
    return eligibility, funding, features


def format_records(pages, previous, attempt, checked):
    documents, programmes = pages["documents"], pages["programmes"]
    prior = {record["id"]: record for record in previous}
    records = []
    # IBM's global pages give no common time zone. Match the site's AoE bound.
    now = datetime.fromisoformat(checked).astimezone(timezone.utc)
    today = (now - timedelta(hours=12)).date()

    for url, sources in sorted(programmes.items()):
        root = documents[url]
        title = one(
            [node.text() for node in nodes(root, "h1") if node.text()],
            "programme title",
        )
        blocks = []
        guidance = []
        provenance = []
        for source in sorted(sources):
            page = documents[source]
            if "/blog/" in source:
                blocks.extend(content_blocks(page))
                body = article_body(page)
            else:
                blocks.extend(hub_blocks(page))
                body = page
            for link in nodes(body, "a"):
                href = urljoin(source, link.attrs.get("href", ""))
                parts = urlsplit(href)
                if (parts.scheme == "https" and parts.netloc == "www.ibm.com"
                        and parts.path.endswith((
                            "/careers/search", "/careers/application-process"
                        )) and link.text()):
                    item = {"label": link.text(), "url": href}
                    if item not in guidance:
                        guidance.append(item)
            provenance.append(
                {
                    "url": source,
                    "sha256": hashlib.sha256(
                        json.dumps(
                            {
                                "text": body.text(),
                                "links": sorted(
                                    {
                                        node.attrs["href"]
                                        for node in body.walk()
                                        if node.attrs.get("href")
                                    }
                                ),
                            },
                            ensure_ascii=False,
                            sort_keys=True,
                        ).encode()
                    ).hexdigest(),
                }
            )
        if url == INTERNSHIP_URL:
            # The co-op comparison explicitly covers both programmes. Keep
            # its scope in the statement rather than generalizing its duration.
            for other_url, other_root in documents.items():
                if "/blog/" not in other_url or other_url in sources:
                    continue
                comparisons = [
                    block
                    for block in content_blocks(other_root)
                    if re.search(r"Both co.ops and internships", block)
                ]
                if comparisons:
                    blocks.extend(comparisons)
                    provenance.append(
                        {
                            "url": other_url,
                            "sha256": hashlib.sha256(
                                " ".join(comparisons).encode()
                            ).hexdigest(),
                        }
                    )
        if not blocks:
            raise AdapterError(
                "Programme has no substantive article facts: " + url
            )
        card_text = pages["cards"].get(url, [])
        blocks.extend(card_description(card) for card in card_text)
        eligibility, funding, features = current_facts(blocks)
        details = list(
            dict.fromkeys(
                sentence
                for block in blocks
                for sentence in re.split(
                    r"(?<=[.!?])\s+", normalize_fact(block)
                )
                if re.search(
                    r"\b(?:\d+|one|two|three|four|six|twelve|sixteen)[- ]"
                    r"(?:weeks?|months?|years?|hours?)\b",
                    sentence,
                    re.I,
                )
            )
        )
        deadline, deadline_text = closing_dates(blocks)
        record_id = profile_identity({"url": url})
        expired = deadline and (
            datetime.fromisoformat(deadline) <= now if "T" in deadline
            else deadline < today.isoformat()
        )
        closed = any(re.search(
            r"\bapplications? (?:are |have )?(?:now )?closed\b|"
            r"\bno longer accepting applications\b", block, re.I
        ) for block in blocks)
        if (expired or closed) and record_id not in prior:
            print(f"Excluded closed or expired programme {url}")
            continue
        if closed and not deadline:
            deadline = prior[record_id].get("deadline")
            if not deadline:
                print(f"Closed {url} without a verified deadline")
                continue
            if not deadline_text:
                deadline_text = prior[record_id].get("deadline_text", [])
        title_key = normalize_fact(title + " " + urlsplit(url).path).lower()
        if "apprentic" in title_key:
            categories = ["training", "jobs"]
        elif "intern" in title_key or "co-op" in title_key:
            categories = ["internships"]
        elif re.search(r"entry.level|sales.*program", title_key):
            categories = ["jobs", "training"]
        else:
            categories = ["training"]
        instructions = list(dict.fromkeys(
            sentence for block in blocks
            for sentence in re.split(r"(?<=[.!?])\s+", block)
            if re.search(
                r"\b(?:apply (?:online|for|by|before|through|via)|"
                r"how to apply|open roles|internship openings|"
                r"application (?:process|steps)|digital assessment)\b",
                sentence, re.I,
            )
        ))
        summary_parts = []
        for statement in eligibility + funding + details:
            if not statement.endswith((".", "!", "?")):
                statement += "."
            if (
                statement not in summary_parts
                and len(" ".join(summary_parts + [statement])) <= 400
            ):
                summary_parts.append(statement)
        if features:
            summary_parts.append(
                "Programme features: " + ", ".join(features) + "."
            )
        suffix = "See IBM for current openings."
        if instructions:
            suffix = instructions[0]
        elif guidance:
            suffix = "See IBM for " + guidance[0]["label"].lower() + "."
        if deadline_text:
            suffix = "See IBM for application timing."
        if len(suffix.encode("utf-16-le")) // 2 > 600:
            suffix = "See IBM for application guidance."
        if not summary_parts and card_text:
            summary_parts.append(card_text[0])
        summary_parts.append(suffix)
        summary = " ".join(summary_parts)
        # Never clip a qualification or funding condition to fit the summary.
        # Complete extracted statements remain in their dedicated fields.
        while len(summary.encode("utf-16-le")) // 2 > 600 and len(
            summary_parts
        ) > 1:
            summary_parts.pop(-2)
            summary = " ".join(summary_parts)
        summary = re.sub(r" +([.,!?])", r"\1", summary)
        tracks = []
        in_tracks = False
        for block in blocks:
            if re.search(r"(?:specialized|specialised) tracks:", block, re.I):
                in_tracks = True
                continue
            if in_tracks:
                if " – " in block or " –" in block or " - " in block:
                    tracks.append(block)
                else:
                    in_tracks = False
        host_countries = []
        for track in tracks:
            if re.search(r"assignment in", track, re.I):
                for name, code in (("Spain", "ES"), ("Ireland", "IE")):
                    if re.search(r"\b" + name + r"\b", track):
                        host_countries.append(code)
        record = {
            "title": title,
            "url": url,
            "source": SOURCE_ID,
            "source_url": SOURCE_URL,
            "published_at": None,
            "summary": summary,
            "tags": [],
            "location": None,
            "deadline": deadline,
            "deadline_text": deadline_text,
            "language": LANGUAGE,
            "summary_language": LANGUAGE,
            "category": categories[0],
            "categories": categories,
            "kind": "opportunity" if deadline_text else "programme-overview",
            "host_countries": sorted(set(host_countries)),
            "eligible_countries": [],
            "publisher_country": PUBLISHER_COUNTRY,
            "status": "expired" if expired or closed else "unknown",
            "programme_cards": card_text,
            "application_guidance": instructions,
            "application_links": guidance,
            "eligibility": eligibility,
            "funding": funding,
            "programme_features": features,
            "programme_details": details,
            "tracks": tracks,
            "source_documents": provenance,
            "classification": {
                "method": "official-html-programme",
                "status": "classified",
                "evidence": [
                    "Official early-career programme discovery",
                    *sorted(sources),
                ],
            },
        }
        record["id"] = record_id
        records.append(record)
    print(f"Read {len(programmes)}, excluded {len(programmes) - len(records)}")
    fresh_records(records, prior, attempt, checked)
    return records


def fresh_records(records, prior, attempt, checked):
    temporal = {
        "created_at",
        "updated_at",
        "first_seen_at",
        "last_seen_at",
        "last_checked_at",
    }
    for record in records:
        before = prior.get(record["id"], {})
        same = {k: v for k, v in before.items() if k not in temporal} == {
            k: v for k, v in record.items() if k not in temporal
        }
        record.update(
            created_at=before.get("created_at", attempt),
            first_seen_at=before.get("first_seen_at", attempt),
            updated_at=before.get("updated_at", checked) if same else checked,
            last_seen_at=attempt,
            last_checked_at=checked,
        )
    records.sort(key=lambda record: record["id"])


def publish(result):
    """Write the pair on success or preserve the previous successful data."""
    from common import data_source

    state = result["state"]
    success = state == "success"
    previous = result["previous"]
    if not success and not previous.get("last_success_at"):
        raise SystemExit(result["message"])
    metadata = dict(
        display_name="IBM", source=SOURCE_ID,
        name="IBM — advertised early-career programme information",
        source_url=SOURCE_URL, website_url="https://www.ibm.com/",
        language=LANGUAGE, publisher_country=PUBLISHER_COUNTRY,
        publisher_type="company",
        attribution="IBM https://www.ibm.com/ ; original factual programme "
                    "summaries and direct official links",
        status="success" if success else "fail", state=state,
        last_attempt_at=result["attempt"], last_checked_at=result["checked"],
        last_success_at=(result["attempt"] if success
                         else previous["last_success_at"]),
        record_count=len(result["records"]), message=result["message"],
        error=None if success else result["message"], timing=result["waits"],
    )
    files = {"metadata.json": metadata}
    if success:
        files["data.json"] = result["records"]
    revision = data_source.commit(
        SOURCE_ID, result["baseline"], files,
        date_zone=data_source.LATEST_DAY if success else None,
    )
    confirmed = files["metadata.json"]
    print(f"{state}: {confirmed['message']} at {revision} "
          f"({confirmed['record_count']} stored)")
    if not success:
        raise SystemExit(result["message"])


if __name__ == "__main__":
    import os
    from pathlib import Path

    handoff = Path(os.environ["RUNNER_TEMP"], "ibm.json")
    publish(json.loads(handoff.read_text(encoding="utf-8")))
