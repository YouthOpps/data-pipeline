# Fulbright Bulgaria

The Bulgarian-American Commission for Educational Exchange publishes awards,
applicant programmes and training in English and Bulgarian. The source starts
from its [research grants directory](https://www.fulbright.bg/en/research-grants-for-bulgarians/).
The [production workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-bg-fulbright-bulgaria.yml)
runs daily at 02:56 UTC, on relevant pushes to main and by manual dispatch.
The publisher queue serializes runs. Collection starts after a 60-second
delay. Publisher requests use a 30-second socket timeout. The shared
five-hour window includes startup, access, pacing, retries and collection.
A request reserves its socket timeout before starting. If the
remaining budget is insufficient, the collector hands off completed tracks
and the strongest next permitted request time. Publication runs separately.
The Windows host check uses the same collection and formatting functions.
From the repository root, set PYTHONPATH to that root and run
`python -B adapters/bg-fulbright-bulgaria/main.py verify` without credentials.
This mode keeps the snapshot and formatted records in memory.

## Collection

1. Check HTTPS access with the identifying YouthOppsBot request for
   `https://www.fulbright.bg/robots.txt`.
2. Apply the current and any explicit legacy YouthOpp rules to each target
   and redirect, including pagination queries. Exclude PDFs, policy and
   application forms, private paths and unrelated destinations.
3. Read the English homepage, research directory, Bulgarian and US applicant
   directories, other programmes, conference listings and news. Follow
   pagination, including Divi's arrow-prefixed Older Entries links, and
   programme links in HTML and Divi's inert
   `et_link_options_data` JSON. Retain the known Bulgarian programme leaves
   and the Opportunity Funds alias. Revisit prior public programme routes
   and check pagination separately for each listing. Verify news calls on
   their own detail pages. The homepage advertises the WordPress API.
   For Bulgarian Leaders, use its public page by slug when the API index
   advertises that query. Check the published status and canonical link,
   strip Divi markup without executing it and read the programme facts.
   Missing optional API routes fall back to permitted programme HTML.
   General announcements, grantee stories, reports,
   orientation and advising services without a structured programme are
   outside scope. The historical research covered 39 tracks. Current results
   come from the pages retrieved on each run. The archives expose article
   order and the API lookup selects a single page by slug. Neither guarantees
   descending application deadlines or where undated calls appear. Follow all
   safe pages and apply deadline filtering locally.
4. Format and publish the source pair in
   `YouthOpps/data-source/datas/bg-fulbright-bulgaria/`. The GitHub App
   write token is created after collection. The runner-local handoff is
   removed after publication. Extract each track as its detail arrives and
   validate formatted tracks independently. A complete scan replaces the
   inventory. A partial scan overlays verified tracks, preserves unseen rows
   and keeps the last full success time. An isolated failure leaves other
   routes available. An origin refusal stops requests. Partial, failed and
   blocked outcomes use status fail and leave the Action failed after
   publication. A failed timing restore skips publisher access and retries
   the snapshot read for expiry cleanup.

The shared request budget includes robots, redirects and retries. Respect
the strongest applicable delay and quota, a minimum 12.2 seconds between
response completion and the next request, five starts per rolling minute
and a minimum 30 seconds between inventory completion and the next inventory
request. A 429 stops collection before reading the body. Both spacing floors
double, and the next request waits for the longest applicable cooldown,
including an escalating minimum of 30 minutes. Known restrictions survive
in source metadata. A refusal or genuine verification challenge blocks the
run. A detail page still returning a server error after one retry moves
to the end of the queue for one final attempt at least two minutes later.
After a local page failure, collection continues with other known permitted
listings and details. A malformed card or pager link leaves a coverage gap
while valid links on the same page still enter the queue. Repeated links
to the same programme share one detail request. A news or conference page
with only previously seen programme links signals a coverage gap.
A complete scan can remove a detail returning 404 or 410 if no scanned
page links to it. Missing listings, unavailable linked details and other
unresolved gaps preserve unseen records. Conflicting tracks are
omitted from the partial update. Missing links alone cannot close a track.

## Records

Stable IDs are the first 24 hexadecimal characters of SHA-256 over the
source slug, a vertical bar and the applicant track. The original 37 tracks
first appeared on 9 October 2026. Opportunity Funds and EducationUSA group
advising first appeared on 14 October 2026. The published history supplies
those dates when an earlier track returns. Current records retain their
existing creation and first-seen timestamps.

Separate Schuman variants, US graduate awards, core and Flex scholar funding,
Specialist and teaching-assistant roles, alumni grants and dated course
editions retain distinct tracks. Benefit amounts and eligibility come from
the applicable sections. Citizenship follows explicit passport requirements.
Institutional roles, residence, programme location and refugee alternatives
do not establish a passport whitelist.

Only application closings become deadlines. A known closing instant retains
its offset. A date without a documented timezone remains eligible through
the end of that day at UTC−12. A missing or yearless deadline stays unknown.
The shared writer removes expired records immediately on every attempt,
including failures with no new records. Newly discovered calls due today
or within the next three local calendar days are excluded. Existing calls
remain eligible until their deadline. On incomplete scans, a shorter or
missing deadline cannot replace a known later closing. A closure needs
matching track and period evidence, such as the same deadline, academic
year or course edition. A renewed call takes precedence.
Local course schedules use Europe/Sofia. A month-only course
remains eligible through its stated month without inventing a day or
application deadline. A complete inventory
may yield zero current opportunities.

## Migration evidence

[Issue #402](https://github.com/YouthOpps/data-pipeline/issues/402#issuecomment-8094392698) records
the [last successful publication](https://github.com/YouthOpps/data-pipeline/actions/runs/39744537884)
and subsequent pre-access failures, including the
[missing-artifact failure](https://github.com/YouthOpps/data-pipeline/actions/runs/44072465587).
A later HTTP 200 response used chunked transfer encoding. The retired reader
rejected its framing before reading the body. The missing body remains
unassessed. The current workflow starts a fresh timing history under
[#668](https://github.com/YouthOpps/data-pipeline/issues/668) and preserves
known restrictions. Standard HTTP decoding handles a single chunked body.
Ambiguous framing, incomplete bodies and failed response closure stop the
scan. The production summary reports the result, page and record counts,
exclusions, publication revision and stored count.

On 27 December 2026 the linked Bulgarian Leaders HTML page returned HTTP
500. The advertised WordPress page lookup returned a single published
record with the same canonical URL and the closed 2026–27 round. The
homepage advertised no RSS or Atom feed. Robots advertised a sitemap
index. The grant directories and listing archives supply the inventory,
including calls that do not appear in recent news.
