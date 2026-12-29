# Mercedes-Benz public youth vacancies

The [production workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-de-mercedes-benz.yml)
runs at **19:59 UTC** when enabled. It accepts manual dispatch and scoped
pushes to main. The publisher queue serializes runs under
`youthopps-mercedes-publisher-v1`.

## Official inventory

The [job portal](https://jobs.mercedes-benz.com/en) supplies vacancies through
`jobs.api.mercedes-benz.com/search`. Its career-level filter covers the assigned
catalogue and returns position and language identifiers, locations, descriptions
and original links. No complete public feed or sitemap is established. The
Group pages supplement the catalogue with entry conditions and policy information.

[October's Group refusal](https://github.com/YouthOpps/data-pipeline/actions/runs/38740150497/job/116439445329)
covered Group robots and dual-study content. [The December held run](https://github.com/YouthOpps/data-pipeline/actions/runs/51955102475)
made no publisher requests. Each authorized run checks current access after
any outstanding cooldown.

1. Check Group robots first using `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
   Reuse the response and apply current and explicit legacy crawler rules to
   the actual URLs. A missing robots file (404 or 410) permits collection.
   Check the four Group pages for dual study, working students, internships
   and theses, plus the provider notice and careers terms. Stop Group traffic
   on refusal. Record the limitation and retain only supported vacancy facts.
   A genuine challenge, login requirement or applicable collection prohibition
   stops the run. Retain continuing restrictions in existing source metadata.
   Before first publication, failure creates no folder or saved metadata.
   The coordinator must use the Action outcome to honor active restrictions
   and cooldowns before another dispatch. A historical HTTP status alone
   does not establish a continuing ban. After a Group document exhausts its
   connection, timeout or server-error retry, log the gap and check remaining
   permitted documents and the independent API. Fail the refresh if the gap
   remains.
2. Check API robots independently. Query the official EN inventory for career
   levels 19–27 in ascending PositionID order. Read 100-row windows with
   three-row overlap until the reported total is covered. Verify the total,
   order, overlap and variant identities. Retry an unreadable search window
   once and log the offset and validation error. Continue known windows after
   a gap, using the last reported total if the first window fails. Count
   all returned rows outside the overlap, keeping identical variants once
   and rejecting conflicting facts for the same ID. Discard
   incomplete passes and allow up to four traversals to obtain
   two consecutive complete inventories with matching facts and criteria links,
   including for a zero total. Unresolved gaps prevent replacement.
   Include older open roles and reconcile removals each run.
   [Run 52434826067](https://github.com/YouthOpps/data-pipeline/actions/runs/52434826067)
   failed validation on the first HTTP 200 search response. The log cannot
   distinguish malformed data from a descriptor change. Missing city, employer,
   language or individual description fields can coexist with usable catalogue
   facts. The position, variant identity, title, URL, levels and country remain
   required.
3. Group language variants by PositionID and retain original links, including
   linked Group conditions. Links identify references in vacancy notices and
   do not establish eligibility. Publish original English factual summaries, titles,
   career levels, locations and host countries. Keep eligibility and prose
   language unknown unless established. Do not copy task or qualification prose.
   Apprenticeships and dual study map to training, internships to internships
   and working-student, holiday, thesis and doctoral roles to jobs. Keep both
   categories for hybrid working-student internships.

The first 24 hexadecimal characters of SHA-256 over
`de-mercedes-benz|mercedes-public-position|<PositionID>` identify each position.
Preserve creation and first-seen timestamps. Exclude closed or expired variants
before selecting a title and combining locations. Retain a position while it has
a current variant. Use explicit application deadlines only. Date-only deadlines
without a documented timezone remain inclusive through the end of the day in
UTC−12. Publication and employment dates are provenance only. Missing
application deadlines stay unknown. For a previously published position with
no active variant and a confirmed elapsed application deadline, send the
expired record to shared publication. For confirmed early closure of all
variants, keep the original published deadline. Retain expired records for
six calendar months from the deadline, including after disappearance.
Conflicting deadlines require review. Closure alone supplies no deadline.

## Budget and publication

One budget covers both origins, robots, redirects and retries. Wait at least
60 seconds before the first request, 12.2 seconds after each response and
30 seconds between inventory requests, including across passes. Permit at most
five starts per rolling minute. Respect stronger retained and publisher timing.
A 429 stops collection, doubles both intervals and retains the longer of
Retry-After or an exponential cooldown starting at 30 minutes. A transient
connection failure, timeout or HTTP 500, 502, 503 or 504 permits one retry
after at least 30 seconds. Retry missing Group documents once and continue
other permitted documents after an isolated 404, 410 or robots exclusion.
An interrupted or short HTTP 200 response leaves a document or window gap.
Continue independent requests without reopening that response. An unreadable
Group document prevents replacement even if the API inventory is complete.
Never retry a challenge.

The collection step uses a read-only snapshot. Only the separate publication
step receives the write credential. A complete refresh atomically replaces
`datas/de-mercedes-benz/{data,metadata}.json`. A failed or blocked refresh
preserves the prior records and success time and updates only metadata for
an existing valid pair. A first failure creates no source folder. The Action
reports the outcome and retained timing, including any pending retry.
