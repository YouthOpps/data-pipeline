# Fulbright Austria

The daily `fetch-at-fulbright-austria` workflow runs at 08:17 UTC.
Scoped pushes and manual dispatch share the publisher queue.

The [publisher sitemap](https://www.fulbright.at/sitemap) links award pages
and the Austrian, US and EU programme directories. Follow their grant detail
links and reread the full inventory each run, including older calls. The
December 28, 2026 host check found seven directories and 46 distinct award
URLs. These counts describe the observed inventory. The pages advertised no
API or RSS/Atom feed. Embedded JSON-LD provided breadcrumbs. The HTML
sitemap and programme navigation exposed the full linked inventory, including
the US-AT Bridge Award. The directories had no pagination links. Follow
explicit next links and fail on missing directories or repeated pages.
After a local failure, scan other known permitted URLs. A detail returning
404 or 410 is gone. Unresolved pages and missing inventory prevent publication.
Refusals, challenges and exhausted cooldowns stop collection immediately.

The award pages supply the application period, funding and eligibility.
Explicitly unavailable cycles are excluded. A separately documented eligible
cycle or standing programme can remain. Retain unknown deadlines, preserve
explicit closing instants and keep unzoned dates through the last civil
timezone when the publisher gives no closing zone. Citizenship comes from
requirements in eligibility answers. Institutional applicants have separate
classification. Preserve slug identities, Expert and prize aliases, the shared
Schuman identity and the independent Arts Specialist track.
Repeated identities must agree on published facts apart from collection
timestamps and the two Schuman directory URLs. Conflicts prevent replacement
after the collector finishes checking the remaining permitted details.

After a complete scan, the shared writer retains previously published calls
as expired for six calendar months after their deadline, including calls
missing from the inventory. It uses UTC−12 for unzoned dates. Renewals
take precedence, and the published count includes retained records.

Use attributed excerpts and official programme links under the
[imprint](https://www.fulbright.at/about/imprint). External application
portals, attachment contents and recipient biographies are outside scope.

The collector checks robots before content and paces every attempt, including
redirects and retries. The default gaps are 12.2 seconds after completion and
30 seconds between inventory pages, with at most five requests per minute.
The workflow saves timing before token creation. Publication combines the
retained timing with prior metadata and atomically updates the source pair.
An incomplete scan preserves the last successful records and success time.
