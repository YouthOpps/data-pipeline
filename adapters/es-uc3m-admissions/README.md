# UC3M international undergraduate early admission

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-es-uc3m-admissions.yml)
runs daily at 03:43 UTC, on scoped main pushes and by manual dispatch.
The publisher queue is `youthopps-uc3m-publisher-v1`.

The source covers the English early admission route for applicants from
non-Spanish secondary education systems. The [calendar](https://www.uc3m.es/bachelor-degree/admission/application/international-students/early-admission/deadline)
provides the application windows. The [eligibility page](https://www.uc3m.es/bachelor-degree/admission/application/international-students/early-admission/what-is)
describes the candidate and degree restrictions. Other admissions routes
are outside this scope. Individual degrees can close earlier.

The collector checks robots and the [general conditions](https://www.uc3m.es/inicio/informacion-legal/condiciones-generales-uso-portal-uc3m)
before reading the admissions pages. The previous review found no express
prohibition on this factual collection. The summary uses original wording
and links to UC3M. The 28 December 2026 check found no advertised API,
RSS or Atom feed, embedded JSON or pagination on either admissions page.
The calendar listed one window from 5 October 2026 through 2 April 2027,
with no older open cycle. The foundation programme is a separate route.
The eligibility page excludes 4U Alliance and international dual degrees.
The two public HTML pages supply the dates and criteria.

The cutoff year identifies each cycle. Date-only deadlines run through
23:59:59 in Europe/Madrid. After a complete scan, the shared writer keeps
previously published cycles as expired for six calendar months after their
deadline, even if they disappear from the calendar. A revised deadline
for the same cycle takes precedence. The published count includes retained
cycles. The formatter skips unseen past cycles, preserves discovery times
and advances the change timestamp only when content changes. Missing
essential evidence fails the refresh.

The shared budget uses a 12.2-second completion gap and a 30-second
inventory gap, with stronger publisher limits taking priority. The Action
restores publisher timing from metadata and its main workflow backup.
It uploads only timing before requesting publication credentials.

A complete scan updates the source pair atomically. A failed or blocked
scan preserves the records and last successful refresh, updating only
metadata for an existing pair. The Action reports the failure.
