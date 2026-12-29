# Australian National University international admissions

The [international applications page](https://study.anu.edu.au/apply/international-applications)
lists direct undergraduate and postgraduate intakes. The December 28, 2026
check found no advertised admissions API, RSS or Atom feed. The sitemap
advertised in robots.txt provides URL discovery. Embedded Drupal settings
describe the course catalogue, with no semester deadlines. The course pager
belongs to that catalogue. Robots disallows query URLs.

The calendar contains all semester choices and their application panels
on one page. The collector matches those sets on each refresh. A missing
panel, ambiguous date or incomplete applicant scope fails the refresh.
Each record links to ANU and uses the existing year and semester ID.
The December 28 check found four open intakes across 2027 and 2028.

Australian and New Zealand citizens, Australian permanent residents and
permanent humanitarian visa holders fall outside this route. ANU directs
Australian Year 12, IB Diploma and New Zealand NCEA applicants to UAC.
Programs with additional selection criteria can have different deadlines.
Offer acceptance dates and individual courses fall outside this inventory.

Date-only deadlines include the entire Canberra day. Explicit closing times
use the stated offset or Canberra local time. Complete refreshes retain
previously published intakes as expired for six calendar months after
their deadline, even if the panel disappears. A renewed intake takes
precedence. Explicit closure expires a published intake immediately. Use
the application deadline in its panel or the same intake's published
deadline if ANU removes the date. Exclude unseen expiries and withdrawals
without a verified deadline. Content changes update the modification time.
Ordinary refreshes advance the last-seen and last-checked times.

The Action runs daily at 03:55 UTC with manual dispatch and scoped main
pushes. The shared ANU queue serializes runs. Each run reads robots.txt
first and applies at least 12.2 seconds between requests and 30 seconds
between inventory requests. Publisher rules, active quotas and cooldowns
can extend these waits. The Action saves operational timing before obtaining
publication credentials and restores it alongside the last metadata.

Complete scans publish the data and metadata pair atomically. Failed or
blocked scans retain the last successful data and success time and report
the failure in metadata when a prior successful pair exists.
