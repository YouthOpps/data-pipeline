# Wallonie-Bruxelles International

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-be-wbi.yml)
runs daily at 07:11 UTC and serializes WBI requests. The collector reads
public programme and call information. It attributes WBI, links original
articles and uses short independent summaries under the
[noncommercial terms](https://www.wbi.be/fr/mentions-legales-0).

## Coverage

No complete public API was established. The French RSS feed at
`/fr/rss-feeds` returned 20 news and agenda items on December 28, 2026.
It included the contributor call with an empty description and omitted
the scholarship catalogue. Robots advertised no sitemap. Drupal JSON
on the inspected article supplied page settings. The collector therefore
uses the [scholarships](https://www.wbi.be/en/bourses) and
[calls](https://www.wbi.be/fr/appels-a-projets) listings and their
linked articles. It includes the Tournesol programme outside the filter.

Every refresh follows all advertised pages and rereads details, including
older open calls. Repeated links and equivalent pagers collapse. A bad
card or pager link leaves other validated targets available to scan.
Conflicting controls and unresolved links fail the refresh after the
remaining permitted requests. Missing pages, ambiguous
identities or unreadable essential fields fail the refresh. Explicit
empty listings and complete exclusions can yield zero. Article node
IDs and named tracks preserve established identities. A linked call
replaces a single programme only when their explicit deadlines agree.
The separate CIRC pilot remains eligible. The expired CIRC SEE notice,
node 25108, and its aliases stay excluded under [#373](https://github.com/YouthOpps/data-pipeline/issues/373).

Employment calls with explicit early-career eligibility and contract
evidence qualify as jobs. General recruitment without student or
early-career evidence falls outside the scope. The contributor call
in [#735](https://github.com/YouthOpps/data-pipeline/issues/735) welcomes
early-career applicants with a relevant bachelor's degree or higher.
Applications require French and German by January 12, 2027.

Only explicit application dates with a year establish deadlines.
Yearless windows remain unknown. Date-only deadlines without a stated
timezone use the website's conservative end-of-day UTC−12 bound.
After a complete refresh, the shared writer keeps previously published
calls with elapsed deadlines as expired through the day six calendar
months after the deadline. A current renewal takes precedence. The
published count includes retained expiries. Explicit closure expires
prior records for the same article node when a deadline is known.
A single call can first state its deadline at closure. Shared articles
retain each track's own deadline.
Unchanged content retains
its update date. All retained identities keep creation and first-seen dates.

## Access and publication

The collector checks robots before content and checks each redirect.
The budget covers all exchanges with at least 12.2 seconds after
completion and 30 seconds between inventory pages. Stronger publisher
delays and cooldowns apply. Current refusals and challenges stop access.
Transient transport and server errors get one paced retry. A failed
listing or detail leaves other known permitted URLs available to scan.
HTTP 410 confirms a removed page. HTTP 404 leaves its availability
unresolved. Both leave a gap when the page is required, so the refresh
fails without replacing the previous records.
The Action backs up timing before requesting a publication token.
A complete run atomically replaces the source pair. Partial runs
preserve previous data and success time and report failure in metadata
when a previous successful pair exists.
