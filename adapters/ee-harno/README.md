# Harno scholarships and academic grants

The Estonian Education and Youth Board (Harno) publishes academic funding
in English and Estonian. Source `ee-harno` starts at the
[international scholarships listing](https://www.harno.ee/en/scholarships-and-grants/scholarships-studying-and-working-estonia/scholarships-international).

## Access and collection

The [October 21, 2026 run](https://github.com/YouthOpps/data-pipeline/actions/runs/39579458718/job/119153148873)
reported a content HTTP 403. The [trace review](https://github.com/YouthOpps/data-pipeline/issues/512#issuecomment-7388841286)
associated it with the Estonian Ustus Agur detail. The response body and
scope were unknown. The [December run](https://github.com/YouthOpps/data-pipeline/actions/runs/52101991007/job/161104869059)
replayed that status before any publisher request. A new run checks robots
after any applicable cooldown. A current refusal stops collection. Evidence
of a continuing prohibition or verification requirement remains binding.

On December 27, 2026 the host received HTTP 200 for robots and read 22
pages, including the English Ustus Agur notice. The Estonian detail at
`/stipendiumid-ja-toetused/stipendiumid-oppimiseks-eestis/ustus-aguri-stipendium`
returned HTTP 403. Collection stopped there. The collector excludes this
route before requests, including encoded forms and redirects.

The permitted follow-up read 25 pages covering 24 canonical URLs. Both
funding hubs linked Ustus Agur. The [English award detail](https://www.harno.ee/en/scholarships-and-grants/scholarships-studying-and-working-estonia/ustus-agur-scholarship-doctoral)
specified EUR 5,000 for ICT-related doctoral research at an Estonian
university and a November 16, 2025 deadline. No newer cycle appeared in
the permitted pages. The refused translation remains unverified.

The host formatted 13 of 76 records in memory. It excluded 35 explicitly
closed and 28 expired calls. All 21 previous IDs appeared in the scan.
Ten retained their first-seen timestamps and eleven had expired.

No complete official API, feed or structured inventory has been verified.
The bilingual funding archive provides programme conditions and regional
offers alongside current and historical application windows.

1. The shared HTTP client requests `/robots.txt` over HTTPS with
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)` and reuses the response.
2. The current bot group and any explicit legacy YouthOpp group must permit
   each target, including pagination queries and redirects. A refusal or
   genuine verification challenge blocks the run. Missing robots (404 or 410)
   permits collection.
3. Harno's HTML contains the award details and regional panels. The
   [prior coverage review](https://github.com/YouthOpps/data-pipeline/pull/311)
   recorded 30 canonical pages and 70 raw offers. Those observations
   establish the historical route. The collector follows funding navigation,
   English and Estonian variants, programme details and
   pagination until the queue is empty. Canonical aliases share a page.
   The collector skips unrelated search, cookie and privacy navigation.
   Identical pager links count once. A malformed link or unreadable page
   leaves other permitted links and queued pages available for collection.
   An unresolved funding link, missing page, repeated cursor or conflicting
   identity prevents replacement of the previous records.
4. Publication validates and formats the source records, then commits
   `datas/ee-harno/data.json` and `metadata.json` together. An incomplete
   collection preserves the previous data and success time. Failure writes
   only metadata when a previous successful pair exists. A complete inventory
   can yield zero current offers.

One publisher budget covers robots, redirects, retries, details and
inventory pages. The response gap is at least 12.2 seconds. Inventory
requests wait at least 30 seconds from the previous inventory completion.
The shared default permits five starts per rolling minute. Longer publisher
delays and active cooldowns take precedence. Allow at least 120 seconds
after a host check before the next run. HTTP 429 stops collection and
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
On a complete refresh, publication retains previously published calls with
elapsed deadlines as expired for six calendar months. For programmes with
multiple windows, the last closing date governs retention. If a closure
omits the deadline, publication uses the previously verified deadline for
that ID. Renewals take precedence. The published count includes retained
records.
Publication carries forward creation and first-seen timestamps by ID.
For returning IDs absent from the current pair, timestamps come from
source revisions `98eb83ef` and `c07de516`. The Kristjan Jaak mobility
notice lists three periods in both 2026 and 2027, each closing at 23:59
Tallinn time. IDs use the local closing day.

## Production

[fetch-ee-harno](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ee-harno.yml)
runs daily at **04:56 UTC**, on manual dispatch and on main pushes affecting
the source folder or its workflow. Runs serialize within
`youthopps-ee-harno-publisher-v1`. The collection step has read access to
the source snapshot. Only the publication step receives the data-source App
token. The runner-local handoff is removed after publication. The Action
reports the outcome, coverage, retained count and revision when available.
