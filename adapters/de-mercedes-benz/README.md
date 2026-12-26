# Mercedes-Benz public youth vacancies

The [production workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-de-mercedes-benz.yml)
runs at **19:59 UTC** when enabled. It accepts manual dispatch and scoped
pushes to main. The publisher queue serializes runs under
`youthopps-mercedes-publisher-v1`. The workflow is administratively paused
pending resolution of [#115](https://github.com/YouthOpps/data-pipeline/issues/115).

## Active refusal

[Production job 116439445329](https://github.com/YouthOpps/data-pipeline/actions/runs/38740150497/job/116439445329)
observed HTTP 404 on the API robots file and HTTP 403 on the Group robots file.
The previous implementation continued to the required
[dual-study application page](https://group.mercedes-benz.com/karriere/schueler/duales-studium/bewerbung/),
which returned **HTTP 403 on content**. This request establishes the active
publisher-family refusal. The current HTTP rules also stop on a fresh robots
401, 403 or 451. A missing robots file alone permits collection.

The verified state from artifact 11975931584 recorded `blocked=true`,
`not_before=1792069840.1914506`, a 12-second response interval and a
30-second inventory gap. The refusal has no recorded expiry. `main.py` retains
it before any publisher traffic, including when source metadata is absent or the
historical artifact expires. The authorized held run reports `blocked`, zero
publisher requests and zero pages, records read, exclusions and publications.
It exits unsuccessfully. With no existing pair it skips the publication token
and creates no source folder.

The [official job portal](https://jobs.mercedes-benz.com/en) supplies vacancy
facts. Its API alone cannot establish all Group entry conditions or release the
family restriction. Historical collection of 526 records establishes neither
current access nor current completeness. The [provider notice](https://group.mercedes-benz.com/provider/)
and [careers terms](https://group.mercedes-benz.com/careers/general-terms-conditions.html)
are informational unless an explicit restriction applies to this collection.
See [#140](https://github.com/YouthOpps/data-pipeline/issues/140) and
[#707](https://github.com/YouthOpps/data-pipeline/issues/707). Resumption requires
documented publisher clearance, review of all retained timing restrictions and
authorized maintenance. A first attempt without a prior pair requires review
of any recorded cooldown or refusal before another attempt.

## Collection after clearance

1. Check both HTTPS robots endpoints with
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)` and reuse each response.
   Apply the current and explicit legacy crawler rules to the actual URLs,
   including queries. Reject unreviewed redirects before requesting content.
2. Check the four Group pages for dual study, working students, internships and
   theses, plus the provider notice and careers terms. Require substantive
   content and stop on a genuine challenge or applicable collection prohibition.
3. Query `jobs.api.mercedes-benz.com/search` in EN with career levels 19–27
   and ascending PositionID. Read 100-row windows with a three-row overlap
   until the reported total is covered. Verify the total, order, exact overlap,
   variant identities and descriptor fields. Require two complete matching
   traversals, including for a zero total. Changes or gaps fail the scan.
4. Group language variants by PositionID and retain original links, including
   linked Group conditions. Publish original English factual summaries, titles,
   career levels, locations and host countries. Keep eligibility and prose
   language unknown unless established. Do not copy task or qualification prose.
   Apprenticeships and dual study map to training, internships to internships
   and working-student, holiday, thesis and doctoral roles to jobs. Keep both
   categories for hybrid working-student internships.

The first 24 hexadecimal characters of SHA-256 over
`de-mercedes-benz|mercedes-public-position|<PositionID>` identify each position.
Preserve creation and first-seen timestamps. Exclude explicit closures and elapsed
application deadlines. Date-only deadlines without a documented timezone remain
inclusive through the end of the day in UTC−12. Publication and employment dates
are provenance only. Missing application deadlines stay unknown.

## Budget and publication

One budget covers both origins, robots, redirects and retries. Wait at least
60 seconds before the first request, 12.2 seconds after each response and
30 seconds between inventory requests, including across passes. Permit at most
five starts per rolling minute. Respect stronger retained and publisher timing.
A 429 stops collection, doubles both intervals and retains the longer of
Retry-After or an exponential cooldown starting at 30 minutes. A transient
connection failure, timeout or HTTP 503 permits one retry after at least
30 seconds. Never retry a challenge.

Limits are 1,552 variants, 42 physical starts, 8 MiB per response, 64 MiB total,
30 minutes for collection, four minutes for publication, two minutes for failure
metadata and 45 minutes for the job. The separate publication step alone receives
the data-source write credential. A complete refresh atomically replaces
`datas/de-mercedes-benz/{data,metadata}.json`. A failed or blocked refresh
preserves the prior records and success time and updates only metadata for an
existing valid pair. The Action reports timing and outcome. No new pacing
artifact is required for the retained refusal.
