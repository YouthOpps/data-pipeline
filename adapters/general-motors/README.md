# General Motors US featured early-career vacancies

The [Early Careers hub](https://search-careers.gm.com/en/early-careers/)
defines this source. It covers the featured student and graduate vacancies,
including older postings that remain featured. A requisition that leaves the
section is withdrawn from this source. The separate team search covers more
roles. Its membership cannot establish which roles GM features.

No complete public API or RSS/Atom feed for this section is verified. The
sitemap advertised by robots does not establish featured membership. The
hub provides visible requisition links and teams. Each detail provides
structured JobPosting data, a canonical URL and a visible application action.
The collector follows explicit featured pagination and checks the full hub
again after reading the details. Identical cards count once. After a malformed
card or link, the collector continues with valid siblings and known permitted
pages and details. Conflicting identities, missing pages and unresolved
changes fail the refresh. An empty section requires explicit
empty-state evidence.

Only the Students & Recent Graduates team with a US postal location qualifies.
The adapter checks application links locally and never requests them. It
excludes explicit closures and elapsed deadlines from open vacancies.
Missing deadlines stay unknown. Offset-bearing deadlines use the stated
instant. A date without a verified zone remains a calendar date, with
expiry at the end of that day
in UTC−12, matching the website. Eligibility by nationality remains unknown.
Records retain the native `general-motors-jr-<number>` ID, attribution and
first observation times. Material edits advance `updated_at`.

Each successful refresh checks the [pre-gap publication](https://github.com/YouthOpps/data-source/commit/4b67a27e5be16b0ebc5d238bf03aafad5c3cd05d)
after retention to correct the timestamp reset in [#1257](https://github.com/YouthOpps/data-pipeline/issues/1257).
The writer restores earlier observations only for surviving records with
matching source, ID, title and URL. This covers later returns of roles in
that publication. Other roles use the preceding snapshot for continuity.

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-general-motors.yml)
runs at 19:53 UTC daily, on scoped main pushes and by manual dispatch.
The publisher queue serializes runs. Each starts with robots on
`search-careers.gm.com` and checks every target. The
[corporate refusal](https://github.com/YouthOpps/data-pipeline/issues/254#issuecomment-7446678238)
excludes the apex and www origins. Requests use the YouthOpps bot identity
and at least 12.2 seconds after completion, with 30 seconds between inventory
requests. The collector restores stronger timing from metadata and the
workflow's timing backup. It saves timing before requesting publication
credentials.

Success publishes the source pair atomically. Previously published vacancies
with elapsed deadlines remain in the data as expired for six calendar months
after the deadline, even if they leave the hub. Confirmed early closures
with a verified deadline become expired immediately and use the same cutoff.
If GM omits the deadline on closure, the last verified deadline applies.
A current renewal takes precedence.
The stored record count includes retained expiries. A blocked or failed scan
preserves the previous records and success time and updates only existing
metadata when publication is available. The first failed scan creates no pair.
