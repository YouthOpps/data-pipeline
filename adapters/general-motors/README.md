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
again after reading the details. GM supplies no verified descending deadline
order or placement for undated postings in this section. The adapter checks
every permitted page and filters locally. Identical cards count once. After a malformed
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

Each refresh with verified records checks the [pre-gap publication](https://github.com/YouthOpps/data-source/commit/4b67a27e5be16b0ebc5d238bf03aafad5c3cd05d)
during publication to correct the timestamp reset in [#1257](https://github.com/YouthOpps/data-pipeline/issues/1257).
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

One five-hour collection window covers access, pacing, requests, parsing
and the inventory recheck. The collector saves each formatted vacancy as it
goes. A refusal stops the origin. A failed timing restore stops collection
and leaves the previous timing backup intact. Publication can still clean
expiries from the prior snapshot.

Complete scans replace featured membership. Incomplete scans merge verified
rows, preserve unseen valid records and keep the last full success time.
An explicit closure requires matching requisition, URL and posting date.
Conflicting identities or a shorter deadline than a known extension leave
that role unresolved. A verified reopening restores open status.

The shared writer removes closed and expired rows on every attempt. It
excludes new roles due today or within the next three local calendar days.
Existing roles remain through their actual deadline. Partial progress,
failure and blocked access report failure in metadata and Actions, even
when publication succeeds. An empty first incomplete attempt creates no pair.
