# Cloudflare US Early Talent

The [Cloudflare careers page](https://www.cloudflare.com/careers/jobs/)
uses the [Greenhouse board](https://boards-api.greenhouse.io/v1/boards/cloudflare/jobs).
[Discovery #566](https://github.com/YouthOpps/data-pipeline/issues/566)
documents the route and terms review for factual listings. The public array
provides titles, locations, posting dates, deadlines and application links.
The adapter links to the original jobs for qualifications and application
details. It collects no descriptions and makes no inference about nationality
or sponsorship.

The [daily Action](../../.github/workflows/fetch-cloudflare.yml) runs at
10:17 UTC, on scoped main pushes and by manual dispatch. The publisher queue
serializes access. The collector checks robots on the API origin and reads
the full board twice. Each read must match its reported total and have unique
job IDs. The eligible postings must agree across both reads. A zero result
requires a stable, nonempty board.

The publisher's Career Site Department must include Early Talent and at
least one Job Posting Location must end in `, US`. Internships and other
jobs retain their numeric Greenhouse identities. Registration listings are
excluded. Open jobs with null deadlines keep an unknown deadline.
Timestamp deadlines use their stated offset. Date-only deadlines use the
website's conservative end-of-day bound in UTC−12.

On a complete refresh, the shared writer retains previously published jobs
as expired for six calendar months after their deadline. Both board reads
must agree on newly observed expiries for those jobs. Explicit closure or
archival marks a previously published job expired even before its deadline.
If the board omits the deadline, use the stored deadline for that exact ID.
Undated withdrawals and previously unseen expiries are excluded. A renewed
listing replaces its expired record. The published count includes retained
history.

The bot waits at least 12.2 seconds between physical requests and 30 seconds
between inventory reads. The workflow restores publisher timing from the
main workflow backup and source metadata. It saves timing before requesting
publication credentials. A complete refresh updates the source pair together.
A failed or blocked refresh preserves the last good records and reports the
failure in existing metadata. The first failure leaves an absent pair absent.
