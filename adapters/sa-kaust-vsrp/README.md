# KAUST Visiting Student Research Program

The [KAUST project search](https://admissions.kaust.edu.sa/internship/search)
lists individual research internships. The [program overview](https://admissions.kaust.edu.sa/study/internships)
describes general eligibility. Records link to KAUST's project pages.

The search page exposes a server-rendered grid with client-side filtering.
The page advertises no project API, feed or structured project export.
Its embedded JSON describes personalization. The collector reads every card,
including older projects, then checks each public project page for an application
link, closure notice or deadline. It does not visit the application portal.
The grid must close within the completed page. Any advertised total must match
the cards. A pagination control or incomplete page stops replacement.

On 28 December 2026 the single grid contained 125 unique projects dated
October 2020 through December 2026, with no advertised total or next page.
All 125 project headings matched. Of these, 124 linked to the VSRP application
portal. The carbon-based nanoparticles project lacked that link but remained
listed with full details. No page showed a deadline or closure. A missing
button alone leaves availability unknown.

Project IDs use the first 24 hexadecimal characters of the SHA-256 hash of
the official URL. A complete refresh removes withdrawals, closed projects and
elapsed deadlines. Date-only deadlines run through the end of the day in
Saudi Arabia (UTC+3). A publication date or internship duration cannot establish
a deadline. The formatter preserves creation and first-seen dates, advances
last-seen and last-checked dates and changes updated dates only on content edits.

The [ordinary workflow](../../.github/workflows/fetch-sa-kaust-vsrp.yml) runs
daily at 14:28 UTC in the shared KAUST queue. It checks robots first and spaces
requests by at least 12.2 seconds after completion, with at least 30 seconds
between inventory requests. Longer publisher delays take precedence. The workflow
restores timing from the latest trusted main run and source metadata, then saves
the resulting timing before requesting publication credentials.

A partial inventory, missing required detail page or refusal preserves the last
successful records. When a previous pair exists, failure updates only metadata.
Successful publication replaces both source files in one commit.
