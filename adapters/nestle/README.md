# Nestlé internships and university jobs

The [official category](https://jobdetails.nestle.com/go/InternshipsUniversity-Jobs/3034301/)
covers internships and university vacancies. Other job categories and separate
national sites fall outside this scope. No complete public API is established.
The category advertises RSS under /services/, which robots disallows.
The category provides counts, ranges and page links.
The structured JobPosting and PostalAddress microdata supply individual
vacancy facts. See [the original assessment](https://github.com/YouthOpps/data-pipeline/issues/372).

Follow every advertised page, including older postings. Reconcile ranges,
unique numeric IDs, canonical links and titles. Recheck the full inventory
after reading details. An incomplete scan leaves the previous data intact.
After a local failure, continue scanning known permitted pages and details
while timing allows. A missing inventory page or unresolved detail prevents
publication, including HTTP 404 or 410 for a listed job.
An explicit empty category must agree across both passes. Exclude confirmed
closures from current vacancies. Use the explicit closing instant or the
last possible local day (UTC−12) for dates without a known timezone.
Missing deadlines stay unknown. An Apply now button signals an open vacancy.
After a complete scan, the shared writer retains previously published IDs
with elapsed deadlines as expired for six calendar months after expiry,
even if they disappeared from the category. A renewed listing takes priority.
An explicit early closure marks a known vacancy as expired using its current
deadline or the prior verified deadline if the current one is missing.
The published count includes retained history.

Preserve the native title and structured posting address separately.
Where a labelled workplace differs, report both in the summary. The address supplies the host country, without implying
nationality eligibility. French Stagiaire and Dutch Stagiair identify
internships. Keep the original nestle-prefixed posting ID and first-seen
dates. Only material changes advance the update timestamp.

The ordinary Action runs at 13:43 UTC, on scoped main pushes or by manual
dispatch. It checks robots before collection and applies one publisher
budget across requests, redirects and retries. The default gaps are 12.2
seconds between requests and 30 seconds between inventory pages, with at
most five starts per minute. Respect stronger delays and active cooldowns.
The timing backup precedes token creation. Publication uses the atomic
source pair on success and updates only existing metadata on failure.
