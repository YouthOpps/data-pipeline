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
and undated current records before shared retention.
Reconcile IDs and first-seen timestamps against the previous source pair.
For returning identities, the ordinary writer checks the reviewed historical
revision for earlier creation and first-seen timestamps. It requires the
same source, ID, URL and title and only updates records surviving retention.
New arrivals and the known reset cohort trigger this lookup. The history
supplies no offer facts or additional records.
Send previously published calls with a deadline as expired when they close
early or the deadline passes. Shared retention ends six calendar months
after the deadline. New historical calls are excluded.
When a closure omits the deadline, use the matched prior deadline.

The inventory job restarts news pagination once on count drift, duplicate
slugs or a missing interior page. Each pass scans all advertised pages.
The retry accepts identical repeats only with complete unique coverage.
Conflicting items prevent publication. If both passes fail, scan readable news
entries from either pass and retain the prior publication. A failed directory
leaves other known directories and details scannable. Unresolved inventory
gaps prevent publication.
The inventory job produces one sorted, unique detail plan.
Two serial workers read successive halves and pass forward parsed records,
remaining URLs with publication dates, unresolved gaps, coverage counts and
timing within the same run and attempt. Workers retry transport failures
after unrelated details. A direct HTTP 410 confirms a withdrawn detail.
A missing required detail still fails publication
because catalogue summaries can omit eligibility and separate offers.
For recovery, select **Re-run all jobs**. Each attempt starts with a fresh
inventory and restores applicable publisher waits. Partial reruns cannot
reuse another attempt's collection results.
The final writer checks coverage and formats the complete result. Each
worker checks robots and restores the strongest applicable publisher waits.

The collector checks robots and uses one request budget. A partial scan
preserves the last successful data. Only a complete result can replace it.
