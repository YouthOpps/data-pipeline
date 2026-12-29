# Youth Board of Cyprus funding

The [ONEK funding site](https://youthfunds.onek.org.cy/en/) publishes
grants and information sessions. The source entry is
[Youth Initiatives](https://youthfunds.onek.org.cy/en/services/youth-initiatives/).

## Coverage

The public WordPress API supplies full announcement text, dates, links and
category IDs. The collector reads every posts and categories page and checks
the API totals. It compares all post links with the paginated
[announcements archive](https://youthfunds.onek.org.cy/en/nea-anakoinoseis/).
On 28 December 2026 the API and both archive pages agreed on all 24 notices.
The RSS feed covered only ten. The API did not expose programme tables.

The [programme directory](https://youthfunds.onek.org.cy/en/programmata/)
links to the application grids and applicant groups. The collector reads every
grid. Activity dates identify the edition when a heading is stale. Joint
Green Volunteering action tracks with one submission window share a round.
The calendar uses the public listing form and its current nonce. Pagination
ends at an explicit empty page. The calendar and the event API both returned
zero listings during the route check.

The collector counts identical API rows and repeated archive links once.
After a local failure it finishes known pages and details within the
publisher's limits. Conflicting rows, missing pages and unresolved coverage
gaps prevent publication.

## Records

Programme, edition and round determine the existing SHA-256 identity. Stable
publisher URLs identify events and unmatched notices. Dated changes apply to
the matching call. An explicit closure retires that round. A generic programme
badge does not cancel a future application period. Result lists, beneficiary
reporting instructions, retrospective events and test descriptions are excluded.

The collector keeps future calls and date-only deadlines through the closing
day in Cyprus. Activity dates never supply a submission cutoff. Unknown
deadlines and future windows use unknown status. Applicant groups are reported
in the summary. Citizenship remains unspecified. Records link to ONEK and
attribute the publisher. No open licence is claimed.

Previously published calls with a deadline remain marked expired after closure
until six calendar months after that deadline. If a matched closure leaves
the round undated, the collector uses the last published record for that
exact ID, including its original deadline. Date-only deadlines use
`Asia/Nicosia`. A renewed call takes precedence. The published count includes
retained records.

## Refresh

The ordinary Action runs at 20:34 UTC, on scoped main pushes and by manual
dispatch. The `youthopps-onek-publisher-v1` queue serializes runs. Each run
checks robots with YouthOppsBot before collection. One budget covers redirects,
retries, HTML, API requests and the calendar POST. The minimum gaps are
12.2 seconds after requests and 30 seconds between inventory pages.

Timing is restored from the main workflow backup and source metadata. A small
timing backup is uploaded before publication credentials are created. A complete
scan publishes the data and metadata together. A failed or blocked scan
preserves the last good records and success time and reports the failed step.
The first unsuccessful refresh leaves an absent source absent.
