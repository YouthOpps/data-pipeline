# CampusBourses / Campus France

[The daily refresh](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-campus-france.yml)
runs at 14:38 UTC on main. The publisher queue is
`youthopps-campus-france-publisher-v1`.

## Coverage

The [English catalogue](https://campusbourses.campusfrance.org/?lang=en)
uses [the public API](https://bourses-api.campusfrance.org/sgetgrants/en).
The client paginates locally. No complete feed, sitemap or change feed
was established. The homepage identifies the current client script.
The script and its [English labels](https://campusbourses.campusfrance.org/i18n/en.json)
connect `endAt` to the application date displayed as “Apply before”.

The API supplies one inventory without guaranteed application-deadline
order. The adapter checks every row, including undated programmes and
renewals. Complete coverage requires two nonempty reads with matching
counts per response and matching facts by ID. Identical duplicates count
once. A malformed or conflicting ID fails the refresh and is withheld
from updates. Other valid rows from either read remain eligible.

Date-only deadlines run through the end of the Paris day. A timestamp
with an explicit offset closes at its stated instant. Each attempt
removes expired programmes, including previously retained expiries.
New programmes due today through the next three calendar days are
excluded. Existing programmes remain until expiry or verified withdrawal.
A renewal takes precedence.

An unclear binding or label leaves new deadlines unknown and preserves
known dates. A missing English label resource or transport failure still allows the
terms check and permitted catalogue reads, with a failed outcome.
Access refusals, challenges and publisher cooldowns stop collection.
Missing dates and open status remain unknown. The source lists
programmes with different applicant tracks. The adapter keeps distinct IDs even when
titles or catalogue links coincide. It retains the original support
categories, source attribution and the verified Sciences Po CARE link
when the publisher supplies that URL as its title. It omits copied
descriptions and unsupported eligibility or destination claims.

## Access and publication

The three origins share the YouthOppsBot budget. Each robots response
governs its own paths. The minimum gaps are 12.2 seconds after requests
and 30 seconds between inventory reads. Publisher delays and active
quotas take precedence. The [main-site terms](https://www.campusfrance.org/fr/conditions-generales-d-utilisation)
address substantial database extraction and deep links on that site.
Their scope for the separate CampusBourses service remains unresolved.
The adapter collects minimal programme facts under the assigned scope.

The Action restores timing from the main workflow and source metadata.
It saves operational timing before requesting publication credentials.
If restoration fails, collection stops and the previous timing artifact
remains authoritative. Publication still processes expiry cleanup.
The single collection worker uses the shared five-hour budget, including
access checks and pacing. Publication runs outside that window. Incomplete
refreshes merge verified rows into the previous inventory, preserve unseen
valid programmes and retain the last full success time. Only complete
coverage permits removal by absence. An initial empty failure creates no
pair. Existing records keep their creation and first-seen times. Only
content changes advance updated_at.

Complete coverage reports success. A coverage gap or budget stop with
verified rows reports partial. Zero progress and unexpected errors report
failed. Explicit refusals report blocked, even after verified progress.
All three incomplete states report fail in metadata and Actions, preserve
any verified work and apply expiry cleanup.
