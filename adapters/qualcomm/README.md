# Qualcomm US early-career opportunities

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-qualcomm.yml)
runs daily at 18:19 UTC. [Source research](https://github.com/YouthOpps/data-pipeline/issues/235)
established the official careers sitemap as a complete inventory of explicitly
labelled roles. No complete public API or RSS/Atom feed with comparable coverage
and application terms has been verified.

The collector checks robots, reads the index and job partition, then checks
every internship, co-op, graduate, apprenticeship, working-student, entry-level
or early-career URL. The category partition lists navigation pages. Roles without
these title signals may escape discovery. A second inventory must agree on job
IDs and candidate URLs. Full scans include older listings, edits and removals.
Repeated identical links count once. Conflicting URLs for one ID, malformed
sitemap entries and unreadable details leave the scan incomplete. The collector
finishes known permitted candidates and checks the closing inventory before
reporting these gaps. Publisher refusals and cooldowns still stop requests.

The final URL and structured job identity or canonical link must match the
requested job. Applicable HTTP indexing directives and active head metadata
exclude noindex pages. Template and body metadata are ignored. The December 28
host scan found 2,230 job IDs and 118 candidates. All 118 carried active head
noindex. An empty result here means no indexable candidates.

JobPosting JSON-LD supplies the employer, workplace and application terms.
US programme intakes need a dated cohort and application evidence. Potential-only
registrations, closed roles and expired listings are excluded. Listing validity
uses explicit offsets or calendar dates checked against UTC. Application deadlines
remain unknown without a stated cutoff. Native numeric IDs retain the qualcomm-
prefix and existing first-seen dates.

After a complete scan, the shared writer retains previously published records
with elapsed application deadlines as expired for six calendar months. Current
renewals take precedence. Date-only deadlines use UTC−12 because Qualcomm's
application closing zone is unverified. Listing validity alone does not
establish an application deadline.

Requests share one publisher budget with 12.2-second physical and 30-second
inventory gaps. The workflow saves timing before token creation. Successful
refreshes atomically publish the record and metadata pair. Incomplete scans
preserve the last successful data and report the failure in metadata.
