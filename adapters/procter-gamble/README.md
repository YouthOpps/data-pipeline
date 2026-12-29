# Procter & Gamble US early-career opportunities

The [US careers sitemap](https://www.pgcareers.com/us/en/sitemap.xml)
lists individual requisitions alongside editorial pages. The
[route assessment](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7447427445)
identified the sitemap and the embedded JobPosting data as the complete
public route. The available evidence identifies no API or feed covering
all US requisitions and their eligibility details. The sitemap supplies
IDs and links. The job pages supply status, workplace and eligibility.

Each run reads all advertised jobs and checks the sitemap again. It drops
removed IDs and fetches additions, changed URLs and unresolved details
through the same publisher budget. A 410 confirms withdrawal. A 404
requires another read if the sitemap still lists the job. After at most
three detail passes, any outstanding job in the latest sitemap fails the
refresh. An empty inventory or a scan without readable details also fails.
Identical links count once. Malformed entries and conflicting links leave
the other jobs eligible for collection. The final sitemap must resolve
those gaps. A damaged gzip response leaves the detail pending for the
next pass if the sitemap still lists it.

The formatter checks the embedded job's requisition number, employer
and open status. It uses JobPosting and the canonical link when
available. The embedded job supplies the details when JSON-LD is absent.
The US workplace and P&G's Job Segmentation field identify entry-level
jobs and internships, including student aviation seminars. Titles and
explicit entry-level hiring statements also cover co-ops, apprenticeships,
student programmes and the FIRST doctoral recruitment conference.

The source retains role-specific sponsorship and applicant information.
It reads explicit application dates such as the FIRST rolling admissions
cutoff. Missing deadlines stay unknown. Date-only validity runs through
the publisher's day in Cincinnati. Explicit offsets determine the instant.
When a previously published job reveals an elapsed deadline, the formatter
passes its ID, deadline and expired status to shared publication for the
six-calendar-month retention window. Confirmed closures and withdrawals
retain the known deadline even when the job closes early and disappears
from the next sitemap. A current listing takes precedence. Publication
age never sets expiry.

The [ordinary workflow](../../.github/workflows/fetch-procter-gamble.yml)
runs daily at 16:47 UTC, on scoped main pushes and by manual dispatch.
The publisher queue serializes runs. Each run starts with robots and uses
the YouthOppsBot identity. It waits at least 12.2 seconds after requests
and at least 30 seconds between inventory reads. Publisher restrictions,
rate headers and active waits can extend those gaps.

The workflow restores timing from the latest trusted main workflow
artifact and source metadata. It saves timing before requesting a
publication token. An incomplete scan, access refusal or parsing error
preserves the previous records and success time. A complete refresh
updates the source pair atomically. Requisition IDs, creation dates and
first-seen timestamps survive refreshes. Only changed content advances
the update time.
