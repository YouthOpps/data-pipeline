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
job IDs. A zero result requires a stable, nonempty board.

The careers component advertises one unparameterized jobs array. The
approved route has no documented deadline sort or guarantee about null
dates. Both reads cover the entire array. Local filtering handles deadlines,
including older postings with changed dates. The API supplies the required
fields directly.

The publisher's Career Site Department must include Early Talent and at
least one Job Posting Location must end in `, US`. Internships and other
jobs retain their numeric Greenhouse identities. Registration listings are
excluded. Open jobs with null deadlines keep an unknown deadline.
Timestamp deadlines use their stated offset. Date-only deadlines use the
website's conservative end-of-day bound in UTC−12.

A complete refresh requires both reads to agree on eligible jobs. It
can remove withdrawals. An incomplete refresh merges verified jobs by
Greenhouse ID and keeps unseen live records. A malformed job, duplicate
ID or conflicting posting affects that ID alone. Closure markers require
the prior job identity and publication period. An older period or shorter
deadline cannot override a known extension. A later posting or extended
deadline can reopen a job. Existing creation and first-seen times carry
forward.

The shared writer removes expired and confirmed closed jobs on every
attempt, including zero progress. It excludes new jobs due today or in
the next three local calendar days. Existing jobs stay through their
actual deadline. Incomplete runs preserve the last full success and
report partial, failed or blocked with status fail. An empty first
incomplete attempt creates no pair.

The bot waits at least 12.2 seconds between physical requests and 30 seconds
between inventory reads. The single collector uses the shared five-hour
window, including access checks, retries and waits. It reserves the full
request timeout and hands off verified jobs and the strongest next request
time before publication. The workflow restores timing from the main workflow
backup and source metadata. Failed restoration stops publisher access and
leaves the backup intact. Publication remains available for expiry cleanup.
