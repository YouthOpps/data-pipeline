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

Both full reads must agree on unique grant IDs, titles, support types
and verified dates. Each count must match its returned array before
deduplication. Repeated IDs with identical facts count once. Conflicting
facts fail the refresh. This covers older entries, edits and removals.
An empty or incomplete inventory fails.
A complete inventory can publish zero when no current or retained
programmes qualify.

Deadlines run through the end of the Paris day. Each successful refresh
retains previously published programmes as expired for six calendar
months after their deadline, even if they disappear from the catalogue.
A renewal takes precedence. The published count includes retained
programmes.

When the client binding or label is unclear, the catalogue remains usable with
unknown deadlines. If the English label request fails in transit, the adapter
checks the terms and completes both permitted catalogue reads, then fails the
refresh to preserve verified deadlines and expiry history. Access refusals,
challenges and publisher cooldowns still stop
collection. Missing dates and open status remain unknown. The source lists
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
A complete refresh atomically updates the source pair. A failed or
blocked refresh preserves the last successful data and success time.
An initial failure leaves the pair absent. Existing records keep their
creation and first-seen times. Only content changes advance updated_at.
