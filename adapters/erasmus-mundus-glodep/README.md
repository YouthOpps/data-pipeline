# GLODEP consortium scholarships

The [admissions page](https://glodep.eu/admission/criteria-and-requirements/)
is the official application calendar. The [RSS feed](https://glodep.eu/feed/)
announces the opening and directs applicants to this page. Its short news
window lacks the full deadlines and eligibility. The advertised WordPress
page API returns a noindex directive. The sitemap lists URLs and the embedded
JSON-LD describes the page. The visible calendar supplies both rounds and the
applicant requirements in one unpaginated document.

The collector compares each intake's application dates with its calendar
entry. It keeps the scholarship round and excludes self-paid admission.
The 2027–2029 intake opened on 5 November 2026 and closes on 31 January 2027.
The later self-paid round runs from 1 February to 15 March 2027. The
consortium describes EMJM funding as potential. The application portal
covers other programmes and is outside collection scope.

IDs use both intake years. The calendar gives no closing time or zone, so
date-only deadlines remain valid through the end of the UTC−12 day.
On successful refreshes, the shared writer retains previously published
scholarships as expired for six calendar months after their deadline.
Early closures use the latest verified deadline. Renewals take precedence.
Previously unseen closed or expired calls are excluded.
Repeated observations preserve creation, first-seen and unchanged update
times. An incomplete calendar or refusal preserves the last good records
and success time. Failure metadata requires an existing successful pair.

The ordinary Action runs at 17:31 UTC daily, on scoped main pushes and by
manual dispatch. It checks access and robots before collection, with at
least 12.2 seconds between requests and 30 seconds between inventory pages.
The shared publisher queue serializes runs. The Action restores timing from
the workflow backup and source metadata, then saves timing before obtaining
a publication token. Successful refreshes atomically update the source pair.
