# Study in Croatia adapter

> **Current execution:** run [fetch-hr-study-in-croatia](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-hr-study-in-croatia.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Collects the official Agency for Mobility and EU Programmes portal's bounded published scholarship and training inventory. Original English programme/call titles, short authored factual summaries and official own links are retained. Output belongs only to `datas/hr-study-in-croatia/{data,metadata}.json`.

## Reviewed inventory

The [disclaimer incident](https://github.com/YouthOpps/data-pipeline/issues/651)
exposed a gap in redirect diagnostics. If the route guard rejects a publisher
redirect, stderr reports its status, whether it targets the same HTTPS portal
authority and a fixed label for known portal paths. Credential-bearing or
foreign destinations receive the generic label. The log omits URL values,
queries, fragments and response text. The adapter still stops before following
the rejected hop and preserves the previous successful records.

[Run 50511332375](https://github.com/YouthOpps/data-pipeline/actions/runs/50511332375)
verified all three policies and the homepage entry points. Accept the agency
and ministry homepages and the same two social profiles under equivalent
unlabelled links only. They are never requested. All labelled navigation,
programme routes, policy routes, external frames and notices retain their
checks. A discrepancy reports structural facts with query values omitted.

[Run 50510861483](https://github.com/YouthOpps/data-pipeline/actions/runs/50510861483)
verified the cookie statement. Its next input was the existing missing
disclaimer. The short page has a not-found notice, 52 recognized navigation
links, a matching canonical and policy footer, and only the official site as
a main destination. Accept this exact normalized page only with those checks
and no substantive disclaimer or restriction. An actual disclaimer needs review.

[Run 50510397218](https://github.com/YouthOpps/data-pipeline/actions/runs/50510397218)
confirmed the cookie notice heading, canonical, footer and browser guidance.
The word "refuse" matched an overbroad reuse expression. Match only reuse,
re-use and re use for that marker. A policy-specific title without the portal
name also requires at least twenty known navigation links with their labels.

[Run 50505895953](https://github.com/YouthOpps/data-pipeline/actions/runs/50505895953)
could not verify the cookie notice by URL equivalence. If a legal page
differs, check its own purpose, official page identity, static structure,
existing policy routes, application signals and access restrictions. The
disclaimer can qualify only as an explicit missing page, as previously
observed. Policy results are distinct from the original page fingerprints.
A new disclaimer or potential restriction requires review before collection.
Homepage HTTPS preconnect origins are not followed.

Changed programme pages remain blocked. Diagnostics compare known title,
date, quantity, host and subject indicators for independent review. The
diagnostic does not return publisher prose, copy query values, admit a new
destination or replace the reviewed programme facts. There is no reliable
change cursor, so a valid refresh still requires the complete inventory.

[Run 50505382163](https://github.com/YouthOpps/data-pipeline/actions/runs/50505382163)
found a different canonical and preconnect hints on the cookie statement.
An article can match the original reviewed digest using an equivalent
portal self URL and omitting HTTPS preconnect origins. The complete text,
material links, stylesheets and all anchors must still reproduce the exact
previous digest. No new digest is approved by this comparison.

[Run 50504815815](https://github.com/YouthOpps/data-pipeline/actions/runs/50504815815)
identified a changed bilateral article. Check the portal, three policy pages
and homepage before reviewing other inputs. Each changed non-policy HTML
article must pass the existing access notice, footer and complete document
checks before collecting structural indicators. Only these fingerprint
mismatches can be grouped. Any mismatch fails the whole refresh and disables
additional meeting-link retrieval for that run. Transport failures, refusals,
policy changes, missing structure and unreviewed content still stop immediately.
No observed fingerprint authorizes a change to the published records.

[Run 50385330763](https://github.com/YouthOpps/data-pipeline/actions/runs/50385330763)
flagged the portal identity page. The full reviewed text and literal links
are still required. A second comparison handles composed Unicode, discretionary
hyphens and spacing before punctuation in prose only. Other differences
require a separate institutional identity check.

[Run 50500768626](https://github.com/YouthOpps/data-pipeline/actions/runs/50500768626)
reported 57 link entries and no year or application signal. The About page
may also pass a structured check of the publisher, portal, canonical URL,
heading, policy footer, known destinations and link count. New calls,
dates, material changes and unreviewed navigation stop collection. This
check has a separate result and never substitutes a prior digest for new
content. Award, application and programme pages retain their full checks.

[Run 50501311397](https://github.com/YouthOpps/data-pipeline/actions/runs/50501311397)
stopped at the resource-role check. A self-referential alternate link can
identify the same canonical page. Unreviewed roles still fail with bounded
role names, public route paths and HTTPS host names, without query strings.

[Run 50503814357](https://github.com/YouthOpps/data-pipeline/actions/runs/50503814357)
confirmed the About heading, agency attribution, site identity, policy footer,
57 links, an agency reference and a preconnect resource. The exact requested
About page can identify itself by its navigation link if no canonical is given.
Conflicting canonicals still fail. HTTPS origin hints, agency homepage links
and agency email references are never followed. The funding and access
checks remain mandatory.

[Run 50504359228](https://github.com/YouthOpps/data-pipeline/actions/runs/50504359228)
identified the shorter canonical path `/about-us-39/` and the existing
full About navigation link on the same agency article. Recognize the short
path only on the official portal. A plain Croatian mail link is inert and
must carry no query or fragment. No link is followed to verify either fact.

Twenty fixed public HTML inputs, plus complete bodies of newly discovered institutional meeting recaps, cover the funding/exchange/learning pages, five terminal news pages with their complete distinct card inventory, six material news leaves, source identity and legal/FAQ pages. Twelve distinct identities comprise five calls and seven programme overviews:

- Three incoming mobility frameworks covering Erasmus+, CEEPUS and bilateral exchanges.
- One scholarship framework for Croatians living abroad. No destination list or passport rule is inferred from country allocations.
- Two historical bilateral calls. The 2023 deadline is 31 March 2023. No inclusive 2024 closing is inferred from the previously observed exclusive wording.
- Croatia and North Macedonia's education cooperation from 29 September 2024 through 31 December 2028.
- Zagreb biomedical mathematics, dental and medicine notices. Only biomedical mathematics and medicine use their single verified 2026 deadlines. Dentistry retains its separate April application windows without an invented common closing.
- Beginner online Croatian and the Rijeka language school.

[Run 50511850366](https://github.com/YouthOpps/data-pipeline/actions/runs/50511850366)
confirmed all twelve normalized titles on nine official pages, plus the
separate FAQ. Each full page must match its reviewed text and link fingerprint.
Recheck the title inventory, reviewed subject terms, explicit date sets and
selected numeric indicators in the main content, excluding the moving display
date and trivia. A different page or missing fact stops the refresh. Keep
the three previously established deadlines only when each exact closing
is present on its own announcement. Shorter summaries omit earlier details
not reconfirmed in this scan. This scan deferred the institutional meeting
review due to the ten changed pages. The ordinary archive review remains
mandatory before publication.

Generic provider/course directories, six Croaticum catalogue formats, special enrolment quotas, testimonials, statistics, fairs, brochures, apps/resources and unlisted job matching are excluded. Country allocations, examination modes, institution lists and capacity do not create cloned awards. External administrator/application links are routing references; this adapter does not scrape external catalogues or submit forms.

All twelve summaries are English and fit 580 JavaScript UTF-16 units without truncation. Unknown closings and passport eligibility remain unknown. Three unambiguous dated closings are expired; nine records retain unknown availability. Historical editions do not establish a new current call. The news leaves incorrectly display today's date; their six exactly identified display-date fields are ignored, while original indexed dates, every material body/date/amount/condition and literal destination remain guarded. Timezone-less historical publication dates do not become invented UTC timestamps.

## Access and guards

The actual robots policy allows public routes. Portal identity, privacy and cookie statements were reviewed; no factual-summary permission requirement was observed there. The footer Content Disclaimer is a 200 soft404, not a valid licence or permission ban. No open licence is asserted. Use original summaries, source credit and official links; do not copy full articles, images, recipient datasets or application documents.

Each runtime freshly checks the one origin's robots. All physical publisher
requests, including robots, redirects and retries, share
`youthopps-studyincroatia-publisher-v1`: at least 12.2 seconds after the previous
physical response completes and at most five starts in any rolling 60 seconds.
The five news inventory pages additionally wait at least 30 seconds after the
previous physical inventory attempt completes, including redirects and the
existing one bounded HTTP 503 retry. Separate detail and policy requests retain
the physical floor. Stronger known limits, embargoes and actual refusals remain.
No alternate identity, route or transport is attempted after refusal.

HTTP 429 stops the run without retrying that request. Persist at least 1,800
seconds of cooldown, exponentially increasing for each newly observed 429, and
any longer valid Retry-After or known embargo before reading bounded error
HTML. Double the current retained physical and page intervals, preserving
stronger limits. Ordinary rate-limit wording creates a timed restriction;
genuine visible human-verification or challenge HEAD-title evidence retains
both the timer and a hard hold. Malformed, stale or unusable Retry-After alone
never creates a hard hold. Genuine content 401/403/451 and visible challenges
remain held; body-read failure retains already persisted restrictions.

The bounded HTML guard runs before following any redirect, including obvious
HTML served with a missing or incorrect MIME type. Hidden content, scripts,
unrelated footer/navigation and narrowly identified informational instructions
do not alone establish a challenge. Literal robots purpose is checked at every
physical hop; a robots redirect cannot turn content into robots. Robots-only
4xx responses except 429 mean unavailable REP without inventing Disallow or
clearing existing holds. Valid explicit robots restrictions remain effective.

Old schema-1 artifacts remain readable. Optional interval, page interval,
new-event count and typed historical-unknown fields retain all known starts,
embargoes and holds. Missing old counters mean no events observed since this
migration, not zero lifetime events. Restoration MAX merges every timing/count,
bounded unions the last ten starts, and OR merges holds and historical unknown.
Unsupported state fails closed without resetting the original journal. If
physical completion cannot be persisted, export refuses that state and
invalidates any safely owned stale artifact instead of presenting incomplete
restrictions as a valid handoff.

The material guard excludes only the reviewed random `DidYouKnowCnt` trivia sidebar, outside material content with its exact three-child shape, and the six plain `NewsOsobnaDatum` display dates. Literal links inside trivia remain guarded. Unknown counts, attributes, placement, date markup or unrelated text/link changes fail closed for fresh review. No PDF or guessed pager/API is required.

## Collection and publication

```sh
python -B adapters/hr-study-in-croatia/adapter.py --publish
```

The sole live test performs one real nonpublishing collection, validates all twelve records and prints complete JSON to stdout. Hold stdout in memory; do not save normalized records or provide publication credentials to tests. The matching workflow's sole application command publishes this source's own pair atomically.

Twenty fixed HTML inputs, discovered institutional meeting articles and one nominal robots request preserve the complete
reviewed frontier. The homepage verifies the portal identity, the labelled
navigation and catalogue links, the policy links in the footer and standalone
notice text. Responsive menu duplication, CSS build changes and ordinary copy
rotation in the recognized introduction and video cards can vary. New access
restrictions, eligibility or application language in those areas require review.
The five news pages validate their active page, page links and ordered,
non-overlapping card inventory. The archive accepts ordinary movement among
reviewed editorial formats. A new possible application call or unreviewed
format stops collection for a source review. A narrowly identified Study in
Croatia national-meeting headline is only a candidate: its validated archive
route is temporarily admitted through the original public transport and REP
checks, and the complete article must confirm a past institutional meeting.
The title must match the archive; application, scholarship, admission, funding,
registration and other call signals or interactive/application links stop the
run. The CMS display date remains a structurally validated nonmaterial field,
consistent with its known daily rotation on existing articles; archive dates
remain authoritative for inventory chronology. No URL-specific bypass, article
copy or additional record is introduced. The route allowance is removed even
when retrieval fails. Genuine article research
[47184635576](https://github.com/YouthOpps/data-pipeline/actions/runs/47184635576)
confirmed the December institutional recap; this diagnostic is not a complete
native collection or production proof. Each existing programme,
funding and policy page still validates its reviewed material directly. The
November 18 [homepage](https://github.com/YouthOpps/data-pipeline/actions/runs/44244161633)
and [archive diagnostics](https://github.com/YouthOpps/data-pipeline/actions/runs/44248415943)
established these structures.

A 375.2-second baseline nominal pacing estimate includes startup quiet
and inventory spacing before response/history overhead. Each discovered meeting
article adds at least one physical completion gap (currently 12.2 seconds),
plus response and classification overhead, under the same finite phase cap.
The previous actual
collection step was 255 seconds. These are planning evidence, not current
source or runtime acceptance. Redirects, retries or stronger retained limits
can exceed the unchanged cap and then fail closed; no input is truncated.
The complete prepublication phase, including history/artifact restore, remains
capped at 900 seconds with the existing 120-second request headroom guard.
Publication and conditional failure reconciliation each have 180 seconds.
Whole-process cap remains 1290 seconds, nonexport work 1260 seconds, with up to
30 remaining seconds for trusted state export. POSIX main-thread absolute
alarms cover reads, sleep, parse, output and cleanup; expired phases do not
renew. The collector lock stays held through bounded export. The unchanged
30-minute workflow mints its one-hour App token immediately before the command.

Local and hosted collection require complete authenticated family history and
the newest exact owned artifact before any publisher request. Exact-attempt
jobs establish completion chronology, including reruns, with explicit
workflow/source/head/attempt and main-branch binding. Hosted history must
contain its exact current run; local history rejects every active or queued
family attempt. Missing, expired, mismatched or incomplete newest state fails
closed, with no older fallback or mature bootstrap. Artifact digest, source,
run and attempt are checked before restrictive MAX/OR restoration into the
original family journal under its existing locks. A missing local journal
requires the newest owned state and does not establish a new allowance.

The first resumed production attempt validates the retained native owner and
the separately reviewed [production decision](https://github.com/YouthOpps/data-pipeline/issues/450)
inside the standard `--publish` command, before contacting the publisher or
accessing the data-source repository. The [native job](https://github.com/YouthOpps/data-pipeline/actions/runs/44250345680)
completed the original nonpublishing source test and sealed every response
and journal receipt. Its website wrapper failed to resolve the consumer's
checkout path. Independent review replayed the sealed actual output with
that path corrected and verified the full and expiry-filtered records against
the pinned website reader. After the reviewed resume, later attempts restore
the newest exact producer-owned pacing state.

Local collection additionally requires the maintainer to pause this exact
workflow. Its fixed ID, own workflow path and `disabled_manually` state are
freshly checked before history and again immediately before the first publisher
GET after startup quiet. A changed state stops before that request; this is not
per-page GitHub polling. Keep the workflow paused for the entire local run.
The old first-family workflow marker cannot replace mature history. First collection failure creates no source folder. Later failures preserve last-good data and success time, with sanitized durable failure status only when safe. Guarded compare-and-swap protects siblings and newer/uncertain source pairs. Successful collection records attempt start as `last_success_at` and completion as `last_checked_at`. Before collection or writes, an existing source pair must have coherent identity, status, error, record count and aware timestamps; every record must share its metadata check time. Invalid prior pairs receive no failure metadata write.

## Expired-record cleanup

A successful refresh validates the complete nonempty collected inventory, then excludes records whose supported `deadline` has passed before preparing the atomic source data/metadata replacement. Previously published records are used only to preserve matching records' first-seen timestamps; they are never merged back into the replacement. Thus expired old records cannot survive a successful replacement. Missing deadlines, ambiguous clocks, status, age and absence from the response are not expiry evidence.

Explicit timezone-aware deadlines expire strictly after their instant. For date-only deadlines without a documented publisher timezone, cleanup waits until the closing day has ended in every legal timezone: the current date in UTC-12 must be later than the closing date. This conservative boundary retains the full closing day without inventing a publisher timezone; deletion can be delayed up to 26 hours relative to the earliest civil closing-day boundary. Unsupported or ambiguous source clocks remain null deadlines; invalid timestamp fields fail validation before cleanup. If every collected record is expired, the valid nonempty retrieval publishes an empty successful replacement. A later empty upstream retrieval still fails and preserves that last-good pair.

Fetch, parse, validation and publication failures preserve last-good data and success timestamps. Cleanup performs no separate deletion or remote write; publication updates only this source's data/metadata atomically, with the existing concurrent-update protection. The live test collects real inventory without publication; offline boundary checks and static publication review verify cleanup.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the advertised
product token. Applicable current and legacy product groups must both permit
access; restrictive rate and delay directives remain effective. The advertised identity and durable family identity remain unchanged; current
pacing and backoff follow the access section above. Existing
disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **16:45 UTC** (`45 16 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

### Pagination spacing

Each physical news inventory hop waits at least 30 seconds after the previous
inventory attempt finishes, including redirects and the bounded existing 503
retry. Detail and policy pages remain separate under the physical floor.
The twenty fixed inputs and their factual guards, twelve record identities,
validation, expiry and atomic publication remain; institutional meeting
candidates add their complete article retrieval before exclusion.

## Workflow concurrency

`youthopps-studyincroatia-publisher-v1` serializes runs of this source. Up to
100 pending runs are retained (`queue: max`); active runs are not cancelled
(`cancel-in-progress: false`). Unrelated publisher families may collect and
publish in parallel. Existing source-only atomic publication rebases on
unrelated repository updates, uses up to three publication attempts, and never
force-overwrites newer data.

## Source display name

Published metadata uses `display_name` = **Agency for Mobility and EU Programmes** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Journal ownership maintenance (#295)

Publisher journal reads and writes retain the acquired original RW descriptor,
parent identity and file generation. They check that authority again before
transport and export. A changed name, generation, lock or descriptor fails the
publisher gate; cleanup never adopts or truncates the stronger replacement.
Serialization, write, fsync and release failures remain sticky for the process.
Cleanup attempts independent original descriptors and preserves a prior error.
Safe owned artifact output is invalidated before best-effort signaling or
unlink; foreign descriptors and unsafe existing output are preserved.

Journal updates now write through the retained, locked inode instead of
replacing it by pathname. This deliberately trades atomic journal availability
for original inode ownership: an interrupted update may leave an empty or
partial mature journal, which fails closed. It cannot be healed from an older
hosted artifact. The actual data publication still uses its existing atomic
GitHub transaction.

Only an actually newly created publisher namespace, during its existing verified
latest-owned restoration, can initialize neutral state for the incoming MAX
merge. An existing directory with missing or empty state fails closed. GitHub
publication transport does not establish publisher namespace creation proof.

This maintenance preserves source facts, frontier, dates, expiry rules, schemas,
seeds, history pins, pacing limits, retries, publication and workflow settings.
Validation uses actual functions with inert transport and private journals, plus
prior accepted native evidence for unchanged collection functions. It does not
certify a new crawl, production run or every legacy runtime contract. Artifact
output assumes the existing trusted private job/temporary-directory boundary; it
cannot authenticate an arbitrary concurrent same-UID writer forging output.

The earlier native acceptance remains historical evidence. This patch does not
claim a fresh full-body replay from expired RAM or a new publisher request.

Reference: https://github.com/YouthOpps/data-pipeline/issues/295

These existing schemas do not add a durable pending-transaction marker here.
If both the restrictive write and original-inode invalidation fail, a restart
still needs the separate #273 protocol correction. This journal-ownership patch
does not claim to resolve that broader historical persistence limitation.


## Header-only HTTP 429 stop — issue #328

A received publisher HTTP 429 now stops after the existing header constraints
are retained, before reading any response body. The response must close
successfully before this intentional stop is assessed. A close or persistence
failure follows the existing failure handling; they cannot establish a healthy
collection. Previously retained holds, numeric MAX constraints, Retry-After
and unknown history remain. An unread 429 body provides no new challenge
classification.

This paragraph supersedes earlier 429 body-inspection descriptions. This
conditional repair preserves non-429 responses, REP selection, the full
collection/parser/IDs/dates/expiry, GitHub error-body handling, publication,
caps, workflow, state schema and finite migration markers. It does not add
missing pending ownership or upgrade a legacy source to a modern continuity
protocol.

Private ordinary transport/state controls and protected normal-AST comparisons
qualify this change. Earlier genuine native evidence retains its original code
and date attribution; no new publisher collection, current factual review,
complete native replay or production run is claimed. The maintainer alone owns
workflow/state coordination and the maintenance rollout for issue #328.

## Institutional news recovery — issue #550

The complete nonpublishing [native run 47188989790](https://github.com/YouthOpps/data-pipeline/actions/runs/47188989790)
retrieved all 22 required responses, including the new institutional meeting
article, and passed the unchanged sole live test. The current website consumer
validated twelve raw records, nine after expiry cleanup, and the legitimate
empty-publication envelope. The earlier three-request research attempt remains
failed: it completed two responses before the article route was rejected before
transport. The separately authorized one-article research succeeded. Both actual
terminal states are included in the native lineage; neither is erased or
relabeled as a full collection.

The first normal producer after run 47174319568 restores its authentic owned
state and MAX/OR merges the exact successful native receipt. A distinct immutable
maintainer grant must bind that handoff before normal execution. The current
normal run and its actual job must begin after the native completion and grant.
The native artifact's owner, complete member inventory, digest, qualified journal
receipt, source-test success, research lineage and current-consumer assessment
are authenticated. Missing evidence, a rerun or resumed diagnostic fails closed.

After the first successful producer, ordinary newest-owned restoration continues;
later attempts do not depend on expired diagnostic artifacts. Every collector
startup still verifies the finite research/native workflows are retired with
only their reviewed attempts, immediately before its first publisher request
after startup quiet. Both historical research outcomes and the original source
budget remain preserved. Native acceptance is not a claim that normal production
or live publication has completed; those are verified separately after merge.
