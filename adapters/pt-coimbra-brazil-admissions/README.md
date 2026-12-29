# University of Coimbra undergraduate admissions

The [Brazil-facing calendar](https://brasil.uc.pt/) lists undergraduate
application rounds. The university describes ENEM access for Brazilian
students with a secondary school diploma and a qualifying exam from the
last five years. Requirements vary by route and degree. The records use
Portugal as the host and leave nationality eligibility unspecified.

## Coverage

The 28 December 2026 host check found one calendar on the canonical page.
It advertised no API, RSS or Atom feed, JSON data, sitemap or next page.
The visible tables give the application dates directly. The collector reads
each academic year and its undergraduate rounds, excluding postgraduate
tables, results, enrolment and individual course links. Missing application
periods or conflicting dates fail collection.

The check found four 2027/28 undergraduate periods and three postgraduate
periods. The undergraduate windows were 14 December to 26 January,
15 February to 14 April, 19 May to 19 July and 6 to 13 August.
The first round opened in 2026 and all four deadlines fall in 2027.

The source, starting year and round label identify each record. English
titles and summaries credit the University of Coimbra. Future rounds and
the extraordinary round have unknown status because availability can
depend on the degree. Date-only deadlines include the full Lisbon day.
An explicit local time ends the round at
that instant. Publication retains previously published rounds as expired
for six calendar months after their deadline, including revised deadlines
and elapsed rounds that disappear from the calendar. Renewed rounds use
the current window. An explicit closure applies only to the matching
published year and round. The calendar's dated window takes precedence.
If the dates disappear, publication uses the prior verified deadline.
Conflicting round entries fail collection. Unseen closures, unseen elapsed
rounds and withdrawals without a verified deadline are excluded.
A refresh preserves creation and first-seen
dates and changes the update time only when content changes.

## Workflow

The [source Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pt-coimbra-brazil-admissions.yml)
runs daily at 19:46 UTC, on scoped main pushes and by manual dispatch.
The publisher queue serializes runs. The collector checks robots with
YouthOppsBot before the calendar and honors restrictions and rate headers.
The minimum gaps are 12.2 seconds after each request and 30 seconds between
inventory requests. Transient connection errors, server errors and 429
responses allow one paced retry. A refusal or challenge stops collection.

The Action combines prior metadata and the latest trusted timing record.
It uploads timing before requesting publication credentials. Complete
results update the source pair atomically. The final count includes all
stored rounds, including retained expiries. Failed or blocked collections
retain the previous records and success time, updating only existing
metadata. A first failure leaves the source absent.
