# Procter & Gamble US early-career opportunities

The [US careers sitemap](https://www.pgcareers.com/us/en/sitemap.xml)
lists individual requisitions alongside editorial pages. The
[route assessment](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7447427445)
identified the sitemap and the embedded JobPosting data as the complete
public route. The available evidence identifies no API or feed covering
all US requisitions and their eligibility details. The sitemap supplies
IDs and links. The job pages supply status, workplace and eligibility.
The sitemap provides no application deadline order or placement of undated
jobs. The collector checks every eligible detail and filters locally.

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

Each detail is formatted before the next request. An isolated read or
parse error leaves that job pending. A changed URL invalidates the earlier
detail. An incomplete scan keeps independently verified records and the
previous unexpired rows for unseen IDs. A later sitemap omission leaves
verified offers and extensions intact until coverage is complete.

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
The shared writer removes elapsed deadlines and confirmed closures on
every attempt. New entries due today or within three more local days are
excluded. Existing entries stay through their deadline. On incomplete
coverage, a shorter or missing deadline cannot displace an active
extension. An open posting can reopen an expired job without a new date.
A closure must match the prior URL and any supplied posting period.
A later open posting can restore eligibility.

The [ordinary workflow](../../.github/workflows/fetch-procter-gamble.yml)
runs daily at 16:47 UTC, on scoped main pushes and by manual dispatch.
The publisher queue serializes runs. Each run starts with robots and uses
the YouthOppsBot identity. It waits at least 12.2 seconds after requests
and at least 30 seconds between inventory reads. Publisher restrictions,
rate headers and active waits can extend those gaps.

The single collection worker uses the shared five-hour window for access,
robots and collection. Requests reserve their 90-second timeout and any
required wait. The workflow combines the trusted main artifact with source
metadata and saves the strongest wait before publication. A failed timing
restore stops access and leaves the previous artifact in place.

Publication runs outside the collection window. Partial, blocked and failed
attempts preserve the last full success, report failure and clean expiries
even with zero progress. The shared writer updates the source pair
atomically and preserves creation and first-seen timestamps.
