# TU Graz master's selection calendar

The [English admissions page](https://www.tugraz.at/en/studying-and-teaching/studying-at-tu-graz/prospective-students/admission/masters-programme-with-admission-procedure)
covers applicants who need the separate selection procedure at Graz University
of Technology. It lists programmes, exemptions and document requirements.
General enrolment, exempt routes, funding and the application portal are outside
scope. Eligibility depends on prior studies and programme rules, so the record
uses Austria as host and leaves eligible countries unspecified.

## Coverage

The official page contains the full calendar in one unpaginated document.
The December 2026 host check found no advertised API, RSS or Atom feed with
registration periods. Embedded JSON-LD describes breadcrumbs and the web page.
No complete XML, sitemap or public JSON calendar was identified. The visible
academic-year headings and registration rows supply the dates. Each refresh
rereads the whole page to catch edits, overlapping periods and removals.

The 2027/28 section listed only the selection commission's ranking result.
The 2028/29 section listed registration and document upload from 15 October
through 15 December 2027. Ranking and administrative dates do not set deadlines.
Only a registration notice can close a cohort. Portal maintenance is separate.
An unreadable registration row, conflicting ranges or a missing current
calendar fails the scan. An explicit closure marks a previously published
cohort as `expired` using the listed deadline. If the notice replaces the
dates, the same cohort's published facts and deadline carry forward. A closure
without a verified deadline or a matching prior record is excluded.
A complete scan can return zero current records.

IDs use the source slug and academic year, such as
`at-tu-graz-msc-selection-2028-29`. A forthcoming window has status
`unknown`. It becomes `open` on the first day and stays open through the
last day in Europe/Vienna. Refreshes preserve creation and first-seen times.
Only content changes advance `updated_at`.

After a complete scan, the shared writer retains previously published cohorts
as `expired` through the Vienna calendar day six months after their deadline,
even if the calendar drops them. Revised deadlines take precedence and a
renewed window returns to the current list. Unseen past windows are skipped.

## Operation

[The source workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-at-tu-graz-msc-selection.yml)
runs daily at 19:49 UTC, on scoped main pushes and by manual dispatch.
The TU Graz queue serializes publisher access. Collection checks robots and
each target with YouthOppsBot. It respects refusals, indexing directives,
publisher delays and quotas. Default spacing is 12.2 seconds after each
request and 30 seconds before another inventory request.

Each request allows up to four attempts for transient connection, transfer
or gzip errors and HTTP 408, 429 or 5xx responses. Each attempt observes
publisher timing, including Retry-After and quota resets. Retryable failures
double the physical gap with a minimum of 60 seconds and a cap of five
minutes on increases. The saved 300-second gap from the December 30 robots
disconnects and any longer restrictions take precedence. Even the final
failure contributes to saved timing. Certificate verification failures,
refusals and challenges stop collection immediately. The calendar requires
a usable robots result, including a confirmed 404 or 410.

The workflow restores timing from the latest trusted main workflow artifact
and source metadata. It uploads operational timing before creating a write
token. The runner passes the formatted result to publication locally.
Success atomically updates the source pair. Failure preserves the last good
data and success time, updating only existing metadata when available.
An initial failure leaves the source absent.

[Source scope](https://github.com/YouthOpps/data-pipeline/issues/422) ·
[Robots disconnect](https://github.com/YouthOpps/data-pipeline/issues/657) ·
[Calendar migration](https://github.com/YouthOpps/data-pipeline/issues/756) ·
[Transport recovery](https://github.com/YouthOpps/data-pipeline/issues/1211)
