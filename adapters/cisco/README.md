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
details and repeats the inventory. It compares all requisition IDs and URLs
and logs changes to unrelated pages. Repeated URLs across partitions count
once. Conflicting identities, missing pages or unresolved candidates fail
the refresh.

Candidates have internship, graduate, new grad, apprenticeship or co-op
signals in the job URL. The hub also links to [entry-level jobs](https://careers.cisco.com/global/en/entry-level-jobs).
Its embedded search data includes entry-level talent, interns, apprentices
and co-ops, including US roles with generic titles. Follow each advertised
next link and match the search IDs to the sitemap. Require the total row
count and distinct US IDs to match the advertised counts. Cisco can change
the order of results between pages, repeating identical requisitions and
locations. If the US count falls short, read the advertised pages once more.
Combine distinct IDs only when both passes agree on totals. An unresolved
gap fails the refresh.
Previously published IDs still in the sitemap are also checked. The
separate French Canadian index is outside the scope.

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
(America/Los_Angeles). Missing deadlines remain unknown. The native number
determines `cisco-<id>`. Refreshes preserve first discovery and creation
times, update the content timestamp only on changes and advance both
observation times.

## Access and publication

The collector identifies as `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
It checks robots before content and for each target, including redirects.
It honors refusals, challenges, publisher delays and quota windows. Minimum
gaps are 12.2 seconds after requests and 30 seconds between inventory pages.
The workflow restores timing from the latest trusted main backup and source
metadata. It saves timing before requesting publication credentials.

A complete scan can publish an empty list. Success writes the source pair
atomically. Incomplete or blocked runs preserve the previous records and
success time and report failure in Actions. The first failure leaves a
missing source pair absent.
