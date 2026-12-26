# Fulbright Bulgaria

The Bulgarian-American Commission for Educational Exchange publishes awards,
applicant programmes and training in English and Bulgarian. The source starts
from its [research grants directory](https://www.fulbright.bg/en/research-grants-for-bulgarians/).
The [production workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-bg-fulbright-bulgaria.yml)
runs daily at 02:56 UTC, on relevant pushes to main and by manual dispatch.
The publisher queue serializes runs. Each job has 30 minutes, including a
60-second startup delay and up to 1,200 seconds for publisher collection.

## Collection

1. Check HTTPS access with the identifying YouthOppsBot request for
   `https://www.fulbright.bg/robots.txt`.
2. Apply the current and any explicit legacy YouthOpp rules to each target
   and redirect, including pagination queries. Exclude PDFs, policy and
   application forms, private paths and unrelated destinations.
3. Read the English homepage, research directory, Bulgarian and US applicant
   directories, other programmes, conference listings and news. Follow
   pagination and programme links in HTML and Divi's inert
   `et_link_options_data` JSON. Retain the known Bulgarian programme leaves
   and the Opportunity Funds alias. Revisit prior public programme routes
   and check pagination separately for each listing. Verify news calls on
   their own detail pages. General announcements, grantee stories, reports,
   orientation and advising services without a structured programme are
   outside scope. The historical research covered 39 tracks. Current results
   come from the pages retrieved on each run.
4. Format and publish the complete source pair in
   `YouthOpps/data-source/datas/bg-fulbright-bulgaria/`. The GitHub App
   write token is created after collection. The runner-local handoff is
   removed after publication. A failed or blocked collection retains the
   previous data and success time and updates only existing metadata.

The shared request budget includes robots, redirects and retries. Respect
the strongest applicable delay and quota, a minimum 12.2 seconds between
response completion and the next request, five starts per rolling minute
and a minimum 30 seconds between inventory completion and the next inventory
request. A 429 stops collection before reading the body. Both spacing floors
double, and the next request waits for the longest applicable cooldown,
including an escalating minimum of 30 minutes. Known restrictions survive
in source metadata. A refusal or genuine verification challenge blocks the
run. A transport or parsing failure leaves the prior dataset intact.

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
Explicitly closed calls, expired deadlines and demonstrably past editions
are excluded. Local course schedules use Europe/Sofia. A complete inventory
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
exclusions, publication revision and any retained count.
