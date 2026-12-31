# Cisco US early-career vacancies

[Fetch Cisco](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-cisco.yml)
runs daily at 14:47 UTC, on scoped main pushes and by manual dispatch.
The publisher queue is `youthopps-cisco-careers-publisher-v1`.

## Coverage

Cisco's [entry-level hub](https://careers.cisco.com/global/en/entry-level-careers)
describes the programs. [Discovery evidence](https://github.com/YouthOpps/data-pipeline/issues/236)
established the [global English sitemap](https://careers.cisco.com/global/en/sitemap_index.xml)
as the complete official inventory for this scope. No public API or RSS/Atom
feed with equivalent archive coverage and current application details was
established. Each run reads every advertised partition, checks the selected
details and repeats the inventory. It groups advertised URLs by requisition
and tries verified search and prior URLs after sitemap URLs fail. Slugless
URLs require a detail check. A changed job inventory triggers a fresh search and checks
for added or renamed candidates.

Candidates have internship, graduate, new grad, apprenticeship or co-op
signals in the job URL. The hub also links to [entry-level jobs](https://careers.cisco.com/global/en/entry-level-jobs).
Its embedded search data includes entry-level talent, interns, apprentices
and co-ops, including US roles with generic titles. Follow each advertised
next link. Require the advertised row total and distinct US IDs in one
traversal. Repeated foreign rows do not reduce US coverage. Cisco can change
the order of results between pages, repeating identical requisitions and
locations. [Run 52412832344](https://github.com/YouthOpps/data-pipeline/actions/runs/52412832344)
fell short twice. Up to four traversals independently check the row and
US counts. One complete traversal must account for every advertised US ID
because membership can change between passes even with identical totals.
The collector reads next links independently of search rows. Identical
links count once. Conflicting links, repeated cursors and invalid rows
leave the traversal incomplete. It checks other advertised pages and
available details even when a row, sitemap entry or compressed response
is unreadable. Conflicting US location evidence requires a detail check.
The collector checks available details between passes and retries a missing
content URL once. Persistent gaps in pages, search coverage
or required details fail the refresh. Logs report counts and requisition IDs
without search parameters.
[Run 52509440912](https://github.com/YouthOpps/data-pipeline/actions/runs/52509440912)
showed search IDs absent from the sitemap. Search-only foreign rows are
classified by country and additional locations. US and previously published
matches require verified Cisco details through advertised links, a prior
official URL or the requisition path without a title slug. Missing country
data requires a detail location check before accepting the US count.
[Run 52517789389](https://github.com/YouthOpps/data-pipeline/actions/runs/52517789389)
showed repeated international rows and an unresolved US detail. Missing
required details fail the refresh. Previously published
IDs missing from both inventories require a check of their prior official
URL. An unresolved detail leaves coverage incomplete. A prior generic title
without current entry-level evidence remains unresolved even in the sitemap.
A verified extension for the same posting updates its deadline while the
prior eligibility evidence is preserved. The separate French Canadian
index is outside the scope. Neither the sitemap
nor the rotating search pages guarantee descending application deadlines
or placement of undated jobs. The collector follows all advertised pages
and applies deadline rules locally.

## Eligibility

JobPosting JSON-LD supplies the employer, title, dates and job locations.
Cisco's embedded `phApp.ddo.jobDetail` confirms requisition identity,
posting status and the application link. The collector reads the advertised
Workday action as text. It uses visible HTML for explicit closure and
registration wording. Potential opportunities, closed or expired listings,
unconfirmed youth roles and jobs without a US location are excluded.
The publication includes a short original summary, attribution and the
official Cisco link. Citizenship and work authorization remain unspecified.

Explicit `validThrough` instants retain their offsets. Calendar dates
remain open through the end of the day in Cisco's home timezone
(America/Los_Angeles). Missing deadlines remain unknown. The shared writer removes expired and confirmed closed vacancies
on every attempt. It excludes new IDs due through local day three and
retains existing near-due roles until closure or expiry. The native number determines
`cisco-<id>`. Refreshes preserve first discovery and creation times,
update the content timestamp only on changes and advance both
observation times.

## Access and publication

The collector identifies as `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
It checks robots before content and for each target, including redirects.
It honors refusals, challenges, publisher delays and quota windows. Minimum
gaps are 12.2 seconds after requests and 30 seconds between inventory pages.
The workflow restores timing from the latest trusted main backup and source
metadata. It saves timing before requesting publication credentials.

One five-hour collection window covers access, robots, inventory, details
and retries. A request must fit with its wait and 90-second timeout.
The workflow saves the strongest next inventory time. Failed timing
recovery stops collection without replacing the trusted backup.

A complete scan can publish an empty list. On interrupted coverage the
formatter uses completed details and the shared writer merges verified
records with unseen valid vacancies. A partial removal requires matching
posting date and deadline. An older alias cannot shorten a known extension.
A confirmed newer posting can reopen with an unknown deadline.
Incomplete runs preserve the last full success and report partial, failed
or blocked outcomes in Actions. Even zero progress triggers expiry cleanup.
An empty first failure creates no source pair.
