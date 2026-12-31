# IPDJ public opportunities

The [ordinary workflow](../../.github/workflows/fetch-pt-ipdj.yml) runs daily
at 22:01 UTC and serializes requests to the Portuguese Institute of Sport and
Youth. It backs up publisher timing before obtaining the publication token.

The [IPDJ portal](https://ipdj.gov.pt/) exposes youth and sport resources
through topic directories. The former programme directory redirects to
services. The applications page may explicitly report zero results. The
former online calendar returned HTTP 410. Its historical sessions need
current enrolment evidence to qualify.

The public listings advertised no complete API or feed during route
inspection. Topic pages embed resources beyond the visible first page.
The [news archive](https://ipdj.gov.pt/noticias) embeds titles, summaries,
tags and dates. The public listing uses the pagina parameter. Follow every
page to the advertised total and check for duplicate slugs. Read the
deduplicated candidate details for eligibility, grouped offers and deadlines.

Exclude results and recaps without a new invitation, explicit closures and
completed events. An audience description or past application count does
not establish a new offer. Use the news date
or article publication metadata when available. Resolve yearless application
dates against explicit application dates first. Leave conflicting edition
and notice years unknown unless the intake establishes a year transition.
Publication age alone never establishes expiry. Multiple unresolved closing
dates stay unknown. Shared application extensions apply to each track.
Project execution dates and event schedules are separate from closing dates,
including when the same sentence joins applications and activities.
Date-only deadlines include the closing day in Europe/Lisbon. Keep unknown
deadlines when the publisher supplies no unambiguous closing date.
Read submission windows, funding deadlines and extensions in the relevant
offer. An extension headline can introduce a dated application period in
the body. Descriptions of a broader programme do not amend that period.
Read the revised deadline when an annual application window is extended.
Ignore repeated navigation headings before the publication date.
Match separate award
extensions by name, edition and explicit former day. Unresolved changes
leave the deadline unknown. A dated short working-day window can establish
historical closure only when no later window or renewal is evident.
Leave the date unset when the notice gives
only a duration. An activity end is evidence of completion, separate from
the application deadline. The scan reports elapsed deadlines, other closures
and undated current records before the shared writer applies expiry.
Reconcile IDs and first-seen timestamps against the previous source pair.
The writer can restore earlier stamps from the reviewed historical revision
for the exact source, ID, URL and title. History supplies no offer facts.

The news archive is ordered by publication, which supplies no guarantee
about application deadlines or undated calls. Scan all advertised pages.
Restart on count drift, duplicate slugs or a missing interior page. A
failed directory leaves independent directories and readable details
scannable. Retry transport failures after unrelated details. A direct
HTTP 410 confirms withdrawal of the requested detail.

The ordinary collection job checks robots and uses one five-hour window
for inventory, details, waits, redirects and retries. The shared limiter
reserves the request timeout before starting another request. A refusal,
cooldown or insufficient budget stops further requests. Save the strongest
publisher waits separately before requesting a publication token. If
restoring a timing backup fails, leave the prior backup authoritative
and still run expiry cleanup.

Each run builds a fresh sorted plan. On an incomplete refresh the last
processed URL is a rotation point only. Start after it in the new plan and
wrap around. Never request a URL solely because it appeared in metadata.
A complete scan clears the cursor. Coverage across multiple runs does not
constitute a complete refresh.

Reconcile award extensions against the previous snapshot on incomplete
attempts. A newly read amendment can update an earlier verified award.
The writer merges verified details on incomplete attempts and preserves
unseen unexpired offers and the last complete success time. On every
attempt it removes verified closures, stored expiries and elapsed
deadlines. Newly discovered calls closing today or within three calendar
days are excluded. Existing calls stay through their actual deadline.
The final job reports partial coverage when gaps or the budget leave
verified records after formatting. Zero progress and actual collection
or formatting errors are failed. An explicit refusal is blocked. All
three use fail status and preserve verified progress. Only complete
coverage reports success. Select **Re-run all jobs** for a fresh collection.
