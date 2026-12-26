# Harno scholarships and academic grants

The Estonian Education and Youth Board (Harno) publishes academic funding
in English and Estonian. Source `ee-harno` starts at the
[international scholarships listing](https://www.harno.ee/en/scholarships-and-grants/scholarships-studying-and-working-estonia/scholarships-international).

## Active publisher refusal

The [October 21, 2026 job](https://github.com/YouthOpps/data-pipeline/actions/runs/39579458718/job/119153148873)
reported HTTP 403 on a content request. The
[original state](https://github.com/YouthOpps/data-pipeline/actions/runs/39579458718/artifacts/12335609167)
recorded `blocked=true` and `in_flight=false`. The
[trace review](https://github.com/YouthOpps/data-pipeline/issues/512#issuecomment-7388841286)
correlates the observation with the final request to the Estonian Ustus Agur
scholarship detail. The response body and the scope of the refusal are unknown.
The earlier municipal grant refusal concerned a separate, excluded programme.

The [latest verified legacy job](https://github.com/YouthOpps/data-pipeline/actions/runs/51940588807/job/160589992570)
and [owned state](https://github.com/YouthOpps/data-pipeline/actions/runs/51940588807/artifacts/17908878702)
retain the refusal. No publisher-supported alternative covers the full
inventory. The English translation cannot establish permission. The access
step stops before robots or any other publisher request. It reports
`state=blocked` and `status=fail`. A successful metadata update preserves the
21 records and the October 20, 2026 success and check times. These records
describe the last successful collection, with no present-day availability
claim.

Recovery requires reviewable publisher authorization or evidence resolving
the scope of the refusal. The hold in the source and retained metadata
requires explicit review before any request. See [#512](https://github.com/YouthOpps/data-pipeline/issues/512)
and [#703](https://github.com/YouthOpps/data-pipeline/issues/703).

## Collection after supported access

1. The shared HTTP client requests `/robots.txt` over HTTPS with
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)` and reuses the response.
2. The current bot group and any explicit legacy YouthOpp group must permit
   each target, including pagination queries and redirects. A refusal or
   genuine verification challenge blocks the run.
3. Harno's HTML contains the award details and regional panels. The
   [prior coverage review](https://github.com/YouthOpps/data-pipeline/pull/311)
   recorded 30 canonical pages and 70 raw offers. Those observations
   establish the historical route. The collector follows funding navigation,
   English and Estonian variants, programme details, policy links and
   pagination until the queue is empty. Canonical aliases share a page.
   A repeated continuation, incomplete page, conflicting identity or more
   than 180 visited and pending URLs fails the refresh.
4. Publication validates and formats the source records, then commits
   `datas/ee-harno/data.json` and `metadata.json` together. An incomplete
   collection preserves the previous data and success time. Failure writes
   only metadata when a previous successful pair exists. A complete inventory
   can yield zero current offers.

One publisher budget covers robots, redirects, retries, details and
inventory pages. The response gap is at least 12.2 seconds. Inventory
requests wait at least 30 seconds from the previous inventory completion.
The shared default permits five starts per rolling minute. Longer publisher
delays and active cooldowns take precedence. HTTP 429 stops collection and
retains the longer of Retry-After or 30 minutes doubled per repeated strike.
The response and inventory gaps also double after throttling.

## Programme and deadline mapping

The collector reads the international, language, Estophilus, Kristjan Jaak,
EKKAV, Nordplus and other academic schemes, including distinct offers in the
[foreign scholarship panels](https://www.harno.ee/valisriikide-stipendiumipakkumised).
It excludes navigation pages, recipient stories, historical contracts,
municipal allocations, youth-service grants and external referrals. PDF
conditions remain linked for review. The primary programme section supplies
application windows and closures. Estonian notices take priority for Kristjan
Jaak, EKKAV and Estophilus. Matching translations supply supporting evidence.
Eligibility and host countries use the programme's own conditions.

Explicit closing instants use the stated Estonian time and daylight saving
rules. Date-only deadlines remain eligible through the closing day in
`Europe/Tallinn`. Incomplete dates stay unknown. A programme with several
windows remains eligible until all known closing dates have passed unless
the publisher explicitly closes it. Kristjan mobility rounds retain distinct
identities. The collector preserves existing aliases and programme hashes.
Publication carries forward creation and first-seen timestamps by ID.

## Production

[fetch-ee-harno](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ee-harno.yml)
runs daily at **04:56 UTC**, on manual dispatch and on main pushes affecting
the source folder or its workflow. Runs serialize within
`youthopps-ee-harno-publisher-v1`. The collection step has read access to
the source snapshot. Only the publication step receives the data-source App
token. The runner-local handoff is removed after publication. The Action
reports the outcome, coverage, retained count and revision when available.
