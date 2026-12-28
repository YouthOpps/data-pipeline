# Procter & Gamble US early-career opportunities

The [US careers sitemap](https://www.pgcareers.com/us/en/sitemap.xml)
lists individual requisitions alongside editorial pages. The
[route assessment](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7447427445)
identified the sitemap and the embedded JobPosting data as the complete
public route. Each run reads every advertised job and checks the sitemap
again for additions, removals or changed URLs before publication.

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
