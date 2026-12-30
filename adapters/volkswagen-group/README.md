# Volkswagen AG youth opportunities

The [ordinary production workflow](../../.github/workflows/fetch-volkswagen-group.yml)
runs daily at **00:10 UTC**, on relevant main pushes and by manual dispatch.
The existing publisher concurrency group serializes these jobs onto standard
GitHub-hosted Ubuntu runners. No paid service or separate test workflow is used.

## Scope and policy

This source indexes Volkswagen AG's advertised German individual student,
internship, doctoral, dual-study, apprenticeship, graduate and legal-trainee
vacancies. The English search partition is also traversed for native JobID
aliases. Other Group brands, experienced/management roles and the
robots-disallowed HRD apprenticeship portal are outside the source scope.
The collector does not request HRD content, sign in, submit applications,
collect profiles or bypass publisher restrictions.

The authoritative public search routes are the native Volkswagen AG filter
advertised by the [German](https://www.volkswagen-karriere.de/de.html) and
[English](https://www.volkswagen-karriere.de/en.html) career sites. The
[career terms](https://www.volkswagen-karriere.de/de/nutzungsbedingungen.html)
and [job-portal terms](https://jobs.volkswagen-group.com/content/Nutzungsbedingungen/?locale=de_DE)
are independently consulted for explicit current restrictions, not indexed
or used to discover job links. The reviewed May 2026 career and January 2026
portal terms prohibit systematic **commercial** use without consent. This
noncommercial index publishes minimal factual recaps and official links, not
creative descriptions or images. A general copyright statement or revised
layout is not a new prohibition. Actual applicable access and reuse refusals
stop the affected collection.

## Four production stages

1. [HTTP access](../../common/http_access.py) checks each required origin with
   a paced robots.txt GET. All physical requests identify
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
2. [Robots](../../common/robots.py) checks the actual route, including query,
   before each content request. Current bot and explicit legacy YouthOpp
   rules both apply. Required access refusals and challenges block collection;
   a missing robots file (404 or 410) permits access. Explicit listing
   nofollow and detail noindex instructions are respected.
3. [get_data](get_data.py) follows native pagination for the official German
   and English search partitions. Advertised totals, ranges, page numbers
   and distinct rows establish completeness; a verified explicit empty
   result is permitted. Every individual detail is read, including native
   non-youth roles and English aliases. There is no fixed historic count or
   whole-document fingerprint. Literal posting URLs and native
   `customfield1` (JobID), `facility`, location and career-level fields identify
   the opportunity. Only genuinely published German locations are retained.
   Native list and detail titles must agree after normalizing soft hyphens.
   A known non-youth career level excludes a posting only after validating
   its native JobID, company, canonical URL and title. Location completeness
   remains required for every eligible record; bounded location counts and
   scope diagnostics identify discrepancies without logging page prose.
   Native expired-posting notices and direct HTTP 410 detail responses
   confirm withdrawals. A matching German URL marks a previously published
   dated record as expired with its original deadline. After a local request
   or parsing failure the collector continues with known permitted pages
   and details in both languages. It counts identical cards once and checks
   the distinct URLs against each advertised range and the full inventory.
   Conflicting cards, a 404 or an exhausted retry leave a coverage gap
   and prevent publication. An unexplained missing
   detail, incompatible scope or incomplete inventory fails rather than
   replacing good records. English aliases share the German JobID and career
   level; eligible aliases must also agree on location. Raw current facts are handed to publication
   only within the running job.
4. [publish](publish.py) retains the original
   `volkswagen-group-<24 hex>` SHA-256 identity over
   `volkswagen-group|<native JobID>` and the existing first-seen dates.
   For Studierende, Abschlussarbeit or Masterarbeit in the title takes
   precedence and maps to training. Other titles beginning with the word
   Praktikum map to internships. The evidence retains the native career level.
   It maps the native career-level field, publishes concise German factual
   summaries and compatible objective qualification/document requirements,
   including semantically named eligibility sections; missing expected
   qualification content fails. It retains all supported dates and links. German date-only application
   deadlines remain valid through the publisher's Europe/Berlin day. A
   posting publication date is not a deadline or an invented timestamp;
   absent deadlines stay unknown. The shared publisher keeps previously
   published JobIDs as expired for six calendar months after their deadline,
   even if the listing disappears. Current renewals take precedence.
   The workflow reports the confirmed stored count, including expired records.
   The [shared publisher](../../common/data_source.py) atomically writes
   only `datas/volkswagen-group/{data,metadata}.json`. A partial or failed
   collection preserves the previous records and success/check times.

One [shared rate timer](../../common/rate_limit.py) spans both origins, every
request, redirect and bounded retry: at most five starts per rolling minute,
at least 12.2 seconds after completion, and default 30 seconds between inventory
requests. Current stricter publisher restrictions and Retry-After apply.
A 429 records the next permitted time and stops collection; without a usable
Retry-After the fallback starts at 30 minutes and doubles on recurrence.
Only limited cooldown state is carried in metadata. Collection has 120
minutes within the existing 155-minute job; publication credentials are
created only after collection.

## Recovery evidence

[Issue #545](https://github.com/YouthOpps/data-pipeline/issues/545) records the
older missing-state producer and preserved 134 records. The latest legacy
[run 51767498313](https://github.com/YouthOpps/data-pipeline/actions/runs/51767498313)
instead failed after the English career homepage's whole-page fingerprint
changed. The actual settled terminal review and successful export in that
run show `blocked=false`, `in_flight=false`, no denied or pending policy
target, no active rate restriction, 12.2-second and 30-second pacing, and
`not_before` 2026-12-25 10:07:19.706 UTC. This past deadline has expired.
As authorized in [#668](https://github.com/YouthOpps/data-pipeline/issues/668),
missing historical request logs no longer block a new starting history;
any known active refusal or cooldown remains effective. Historical ZIPs,
fixed document hashes and review-only receipts are not runtime gates.
The prior production inventory was 138 German rows and 4 English aliases
with 134 qualifying JobIDs, not a required count for future runs. The current
ordinary Action must independently demonstrate current complete collection,
atomic publication and website consumption.
