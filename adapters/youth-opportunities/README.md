# Youth Opportunities

> **Current execution:** run [fetch-youth-opportunities](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-youth-opportunities.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Indexes the complete publisher-maintained [Browse Opportunities inventory](https://www.youthop.com/search/). Every current page and every native call ID is reconciled with the official public compact WordPress API. The homepage's latest posts and the entire historical WordPress archive are different inventories. There is no age filter, record cap, first-known-ID stop, or title-year exclusion.

## Factual scope and access

This is a minimal factual index: canonical title/link, all publisher category memberships, visible Browse location, supported closing instant/status, attribution and an original brief summary. It copies no full articles, images or eligibility prose. It does not infer age or nationality from titles, publisher location or a broad region label. Country-code filters remain empty when complete normalized country evidence is unavailable.

Bounded normal-TLS bot discovery on 15 October 2026 verified robots, the literal current Browse page and a compact public GET restricted to known native IDs. The current first page contained 15 genuine cards and declared 28 pages. These observations are not a hardcoded total: the native full scan must prove its actual current terminal page, total and unique IDs afresh.

The compact route `https://www.youthop.com/wp-json/wp/v2/posts?include=<native-ids>&per_page=100` supplies native IDs, titles, one primary category, region and `has-deadline`/`deadline` fields. Browse semantic cards supply canonical URLs, the complete `category-<slug>` memberships, titles, locations and explicit closing instants. Fresh taxonomy pages map every category slug and primary ID/name. The adapter cross-checks titles, taxonomy and active closing instants across these representations and reconciles exactly every requested/returned ID, with publisher API page capacity 100, not a total-inventory limit. It fetches **no individual article details**.

The visible Browse card is the authoritative location display. A missing visible location stays null/unknown; compact `region` never fills it or supplies country-code filters. A bounded fresh paired observation on 15 October 2026 found native ID 57093, [FIELD REPRESENTATIVE – Stephen Lewis Foundation 2026](https://www.youthop.com/miscellaneous/field-representative-stephen-lewis-foundation-2026), displayed as `Multiple Region` in its semantic Place/name span while the same ID/title's compact `region` was `Multiple Regions`. Requiring these display strings to be identical falsely rejected a genuine call. This fresh diagnostic explains the mapping defect; it is not a recovered payload or a successful retake of the earlier failed full native test. All other ID/title/taxonomy/deadline and completeness guards remain enforced.

This deliberately replaces the former rich detail path. Compact/Browse responses do not establish publication dates or full eligibility: new `published_at` is null, previous eligibility prose is replaced with an original short summary of freshly verified classification/location/deadline availability, and unproved eligibility stays unknown. Old rich fields are never copied into fresh records or called newly checked. Existing IDs and creation/first-seen history remain preserved. The ordinary native field validator retains valid legacy snapshots, while fresh factual validation rejects stale rich fields.

Robots is checked for the actual bot product token, retaining applicable legacy product-specific restrictions and stronger delays. Exact source requests, including research, robots and redirects, use `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`. The [bot page](https://youthopps.org/bot/) identifies the project. Reviewed routes are public and require no login or JavaScript execution. Normal TLS is always verified. The [publisher policies](https://www.youthop.com/policies) provide disclaimer/privacy information; no express copyright licence or publisher endorsement is asserted. No contact submission or permission request was made.

Robots-only 4xx except 429 mean unavailable REP, including checked same-host redirects. Robots 429, server/network/TLS failures and applicable rules remain stopping constraints. Actual content 401/403/451 or explicit primary-content challenges persist a protective hold. Visible challenges are checked on every content response before following redirects or handling status/backoff. Ordinary footer/navigation/aside/noscript/script/template notices, hidden DOM text and raw challenge-script markers alone are not proof of a real content refusal.

## Inventory, identity and dates

Traverse every fresh taxonomy partition and declared Browse page, requiring consistent page counts and full intermediate native pages. Exclude only an explicit Google Ads widget with no native ID, canonical URL or visible text. Native cards must be published posts with one semantic title, all category slugs and an original canonical URL. Duplicate IDs, unknown/missing taxonomy, partial pages, inconsistent source facts or a changing first-page recheck fail the whole refresh.

Request compact batches only for the exact freshly collected IDs. Require exact native-ID set equality, matching titles and primary taxonomy, consistent terminal API headers, complete category memberships and matching active closing facts. Missing, extra or duplicate compact entries fail; order may differ. At the earlier 417-card size this requires five compact batches instead of 417 article requests: about 36 source requests including robots, taxonomy, all 28 pages and the recheck, rather than 448. This is a planning example, not a fixed count or a claim that the final native test has passed.

IDs remain `youth-opportunities-<positive ASCII native post ID>`. Snapshot reads alone may accept legacy colon IDs; fresh data and publication reject them. A successful complete atomic refresh migrates matching legacy identities while preserving creation/first-seen times. Mixed-format duplicates fail, and failed refreshes leave old data unchanged.

Affirmative `has-deadline` flags (`true`, `1`, `"1"`) activate the publisher Unix closing instant, which must agree with the Browse card's aware `startDate`. Unknown flags or malformed active epochs fail. Disabled/missing flags (`false`, null, `0`, `"0"`, empty string) mean no active deadline, even when an old residual epoch exists; a conflicting displayed closing instant fails. Null/ambiguous deadlines stay unknown and are not expired by age. For example, the current compact/Browse representations for [International Physics Competition 2026](https://www.youthop.com/miscellaneous/join-now-international-physics-competition-2026) agree on `1793577540`, or `2026-11-01T23:59:00Z`. Region/location labels do not establish applicant nationality.

Complete daily reconciliation remains necessary: no publisher guarantee covers older edits, reopening, removals or ordering through an incremental watermark. Fewer physical requests come from a compact complete representation, not stopping early or dropping old calls.

## Pacing and retained state

All physical publisher starts are at least 12.1 seconds apart, with at most five per rolling minute. Every physical inventory attempt—taxonomy, Browse including its recheck, compact batches, checked redirects and same-page retries—starts at least 30 seconds after the preceding inventory attempt completes. This separate guard does not permanently increase detail spacing. Stronger existing limits win; completion extends quiet time.

A 429 stops the current run, persists at least 1,800 seconds of exponential cooldown and honors a valid longer numeric/HTTP-date Retry-After. Each strike doubles the **currently retained** physical/page gaps: 12.1/30 becomes 24.2/60; already stricter 100/300 becomes 200/600. Unusable, stale, negative or unrepresentable Retry-After never establishes an access refusal on any status; existing stronger embargoes and independently proved denials remain. A real visible challenge accompanying a 429 retains both the cooldown and protective hold. Later bounded ordinary attempts retain slower pacing.

Private owned no-follow journals and lifecycle locks serialize local work. Hosted runs restore the strict latest actually completed family attempt's source/run/attempt-bound inert artifact before source/snapshot reads, and export trusted state in finally. Older-ID queued reruns retain their exact preceding completed attempt; chronology uses attempt-scoped job completion, never mutable run update times. The current exact run/attempt must be present, and completed jobs must explicitly match their run ID, attempt, immutable head and branch. Restoration takes MAX of limits/history/backoff and OR of real holds, plus 60 seconds of startup quiet. Missing/corrupt/mismatched/ambiguous state fails closed. An existing legacy native ledger is rejected intact pending reviewed migration, never bypassed with a fresh allowance.

The sole initial pre-artifact transition is pinned to exactly seven reviewed completed attempts. Latest attempt **38763419724/1**, head `f77eed642c4544bbeed009440c406064a4f5c6ad`, was cancelled before execution: its sole job 116520331641 completed at **15 October 2026 15:49:53 UTC**, with runner ID zero, no steps, no artifact and an empty attempt-log archive. Runtime restoration checks the exact seven run/attempt/head identities and the canonical full latest jobs-inventory digest, not merely an older successful run. The last publisher-executing prior attempt, 38720084082/1, ended at 12:23:41 after collecting all 417 calls and then failing publication on a source-pair conflict; newer-ID success 38721259301 ended earlier at 11:34:33. The newly cancelled attempt is included rather than silently skipped.

Pre-migration hosted rate headers and strike history could not be recovered. `rate_failures` therefore counts only newly observed strikes, never lifetime zero history. A typed `legacy_rate_history_unknown` flag starts true; old states missing the field upgrade to unknown/true. MAX/OR merging, same-run handoffs and every mature pacing artifact preserve that unknown history. An explicit false value in another valid state cannot clear a known true flag. Initial transition approval must carry true and the full retained actual native MAX state, plus the latest cancellation/quiet boundary. The [maintainer’s exact seven-attempt full-MAX approval](https://github.com/YouthOpps/data-pipeline/issues/188#issuecomment-6196810011) binds this initial workflow transition to that reviewed state and the latest cancellation/quiet boundary. Every different/subsequent completed attempt requires its exact artifact, never a fallback to this historical transition.

## Run, budget and publication

```sh
python -B adapters/youth-opportunities/adapter.py --publish
```

The sole native test performs complete real nonempty collection, validates every record and prints one complete JSON document to stdout, with diagnostics on stderr. It has no publication credential, mock or dataset output files. Development never dispatches production Actions.

The daily slot remains **12:35 UTC** (`35 12 * * *`), with scoped main-merge/manual triggers and the same publisher-family queue. The job cap remains **180 minutes**. Collection permits at most 160 minutes, reserves at least 20 minutes of actual job budget for state/token/publication, and checks complete remaining workload using retained physical/page gaps and observed response margin. No caps are raised and no successful partial result is allowed. Historical size estimates only bound planning; the fresh source traversal determines real scope. Slower retained limits that cannot fit fail closed before an unfinishable crawl.

Variable Browse response times and future inventory growth can consume a one-hour token minted before collection. The source-local `YO_PHASE=prepare/publish` flow therefore mints its source-scoped App installation token only **after** collection. Prepare restores pacing and reads a public immutable source-pair baseline without a publication credential, then stages one private 0600, no-follow ephemeral RUNNER_TEMP outcome bound to repository/source/main/run/attempt/head/code hash, completion/freshness, bounded count/body and digest. It contains no credential. Fetch failure stages an explicit failure, not partial successful records.

Publish revalidates the whole actual raw collection and exact handoff identity, reads a fresh snapshot and rejects source-pair changes since the baseline while allowing unrelated repository changes. It evaluates expiry at actual publication time, retains matching creation/first-seen and truthful collection check times, and atomically updates only `datas/youth-opportunities/{data,metadata}.json` through the optimistic non-forced Git ref path. Temporary handoffs are always removed, never uploaded or committed; the only artifact contains inert publisher state.

Complete validated raw data is cleaned of expired old/current records before successful atomic replacement. All-expired valid raw data produces a readable empty successful snapshot. Empty/partial raw retrieval fails. Fetch/token/publish failure preserves last-good data and last-success time; when possible, an explicit prepared fetch failure records failure metadata but still fails the job. First failure creates no source folder. Missing/invalid handoffs cannot write data. Trusted pacing is exported even after snapshot/auth/token/publication failure; inability to save failure status is reported honestly.

## Source display name

Published metadata uses `display_name` = **Youth Opportunities** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.


### Completion persistence and artifact failure

A failed publisher-completion state write makes this process unhealthy. It
refuses further source requests and collection reentry, and cannot export an
apparently valid pacing artifact containing older state. Export invalidates
a safely owned prior artifact through its pinned descriptor before unlinking;
unsafe files, symlinks and hardlinks are preserved and rejected. The new output
descriptor remains open through serialization and any workflow readiness
signal, so a later failure truncates it before attempting removal. No state
history, actual access hold, collection scope or pacing limit is reset.

This conditional safety repair is checked with offline actual-function failure
controls. It does not claim a new publisher collection, fresh complete current
consumer replay, or certification of other legacy pacing/rate-limit behavior.
Historical native proof is reused only for unchanged normal collection, facts,
normalization, validation, expiry and publication functions; retained record
and dependency limits are documented in the linked maintenance issue.

### Unassessed response failures (#285)

A received response whose body or assessment fails stops this collection. A
certificate/TLS error or local file/permission failure also stops it rather than
being retried as an ordinary connection fault. Ordinary typed pre-response
connection failures retain the previous bounded retry behavior: at most two
actual attempts. A fully assessed ordinary HTTP 429 remains a timed backoff;
its counter, doubled current physical/page spacing and stronger Retry-After
are saved before reading its body.

Only these unresolved failures add the optional v1 field
`unassessed_response_failure: true`. This is a technical recovery requirement,
not evidence that the publisher denied access. False or malformed values are
invalid. Local state, owned artifacts and prepared outcomes retain the marker
by OR/presence during MAX merging; an older unmarked state cannot clear it.
The request gate refuses marked state even after a timed embargo ends. A
marked success handoff cannot publish new records; a genuine prepared failure
can still report failure metadata while preserving last-good data. A process
with a failed assessment cannot resume collection or export an older apparently
healthy artifact. A later trusted export preserves the marker explicitly.

Healthy v1 state keeps its existing shape and serialization. An older state
without this optional field does not prove that no earlier unassessed failure
occurred. This narrow repair does not supply a crash-safe pre-wire transaction
protocol, recover unknown historic responses, or solve all restart and failed
storage cases tracked in #273. No reviewed access hold or known timing/history
constraint is cleared.

Validation uses private actual-function response, persistence, handoff and
inert ZIP controls with no publisher requests or real journal changes. The
prior genuine complete 420-record native evidence is reused only for unchanged
normal inventory, source facts, normalization, expiry, snapshot and publication
functions. This maintenance does not claim a fresh native collection or a new
complete current-consumer replay.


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

## Retained journal generation — issue #295

The local publisher journal now retains its original read/write descriptor and
parent identity through the collection. Reads, reservations, commits and the
last check before the publisher opener verify the complete acknowledged byte
generation. A changed inode, directory, descriptor or stronger same-inode
journal stops access instead of allowing a stale write. Only a complete owned
in-place write, fsync and matching readback acknowledge a new generation.
Original schemas, initialization rules, limits and source behavior are retained.

Collection and output cleanup retain acquired descriptor identities, preserve a
primary body error and refuse to close an unrelated recycled descriptor. An
owned output descriptor remains available through lifecycle cleanup so a fatal
journal or close failure can invalidate that original inode without mutating a
replacement pathname. In-place interruption may sacrifice availability; these
advisory identity checks are not filesystem compare-and-swap or authentication
against arbitrary same-user mutation. The separate cross-restart limitations
and pending-transaction work in #273 remain unchanged.

This is a partial IO-only repair within #295. Private actual-function controls
exercise healthy state, generation changes, retained output invalidation,
partial and failed writes, descriptor reuse, primary errors, ordinary responses
and the existing header-only 429 stop. They make no publisher request and do
not establish a fresh native collection, current facts, complete body replay or
production publication. Original raw captures were lost during a cloud
replacement; historical native references retain their original qualifications.

## State handoff after interruption (#365)

A transient GitHub gateway status (502, 503 or 504) without Retry-After
permits one metadata retry. Publisher requests are unaffected.
Only the prepare phase can emit a preflight interruption receipt. The late
publication phase cannot certify what happened during collection. A retained
unassessed publisher response continues to prevent publication.

An interruption in the hosted setup before collection emits a bounded
`publisher_preflight_interrupted` line in the job log with the run, attempt,
workflow, source digest, revision and observation time. Independent review
must verify the full job and artifact history before using this evidence.
The log cannot replace an owned journal or clear earlier access restrictions.

If an upload fails, Actions retries only the very same attempt's file and
artifact name once. It never overwrites an existing artifact. A failed
collection still fails the job. No old snapshot is used as a new allowance.

[Run 50510290175](https://github.com/YouthOpps/data-pipeline/actions/runs/50510290175)
failed before a trusted state or handoff was available. Preparation now
revalidates the private handoff after journal cleanup. Only its explicit
handoff signal permits token creation and publication. A successful prepare
without that signal fails the job independently. A failed prepare with a
valid failure handoff can still record failure metadata.

Upload requires a verified export from the last phase that actually ran.
A missing, invalidated or replaced file is never announced. A preflight
failure with no verified export remains a failure and skips the unrelated
publication and upload steps. No missing artifact releases earlier holds.

## December 25, 2026 request history

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one new production history after [run 51649702928](https://github.com/YouthOpps/data-pipeline/actions/runs/51649702928).
The 40 subsequent failed runs since [run 43750065747](https://github.com/YouthOpps/data-pipeline/actions/runs/43750065747)
have no complete request history. Their responses remain unknown. The first
main push or manual refresh checks the exact run sequence, jobs and missing
terminal archive before reading ZIP 14176390487 as a restrictive floor.
It preserves the original owner, known starts, limits, denials, rate history
and any active backoff. The old unassessed-response flag remains recorded in that archive. Only the new operational budget omits this historical flag and raises the minimum physical interval from 12.1 to 12.2 seconds.

Existing startup spacing and publisher policy checks still apply. Later
attempts use their own production history. A new missing archive cannot
repeat this transition. Collection, expiry and atomic publication are unchanged.

The hosted scanner checks all 79 frozen workflow records by run ID, attempt,
revision and conclusion. It checks the boundary jobs and the most recent
completed attempt of each later run. The full digest is mandatory at cutover.
A later producer must provide its own archive. Old records may then expire
without retaining their jobs or ZIPs. A new attempt on an old run still blocks.
