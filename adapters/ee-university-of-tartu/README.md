# University of Tartu exchange application rounds

> **Current execution:** run [fetch-ee-university-of-tartu](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ee-university-of-tartu.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone standard-library adapter collects the official
[open-calls table](https://ut.ee/en/open-calls) and the linked
[dated partner exchange calls](https://ut.ee/en/competitions-ut-partner-universities)
and [ENLIGHT course notice](https://ut.ee/en/news/enlight-short-term-blended-mobility-courses).
It checks publisher robots and permitted HTTPS routes before retrieving public
content. Publisher physical requests wait at least 12.2 seconds after completion,
with at most five starts per rolling minute, shared local state and retained
backoff. Inventory exchanges have the separate 30-second completion guard.
Public access is not an open licence. Original notice links, University of
Tartu attribution and bounded factual summaries are retained. It never signs
in, accesses SoleMOVE applications or crawls external course destinations.

The current-call and announced upcoming-round tables determine inventory.
Evergreen scholarship directories and historical partner accordions are outside
that inventory. Every current exchange destination must have a matching dated detail;
ENLIGHT heading links expand into individual course records, with duplicate
and full-link coverage checks. Unknown current-call routes or changed content
boundaries fail instead of publishing a partial inventory.

[Run 50351580470](https://github.com/YouthOpps/data-pipeline/actions/runs/50351580470)
encountered an unrecognized current route. Current rows can use the same
official ISEP and combined AEN, REARI-RJ and MAUI links as the
[announced rounds](https://github.com/YouthOpps/data-source/blob/main/datas/ee-university-of-tartu/data.json).
These retain their link-set/year identity and require a complete deadline.
Partner links with accordion IDs must resolve to matching dated details on
the single official partner page. Every linked destination must be retained.
The adapter never requests fragments or follows new programme URLs.
Unrecognized routes still fail, with bounded official route paths in logs.
[Run 50500512146](https://github.com/YouthOpps/data-pipeline/actions/runs/50500512146)
failed the current-row evidence check. Identical link-and-label repetitions
within a row count once. Missing optional target or funding notes make
no claims. A labelled programme and verified deadline are mandatory. The sole
four-dash placeholder may use simple formatting or typographic dashes.
Other unresolved rows report structural counts without source prose.

[Run 50500943892](https://github.com/YouthOpps/data-pipeline/actions/runs/50500943892)
encountered seven distinct links in a row without a shared deadline. Only
explicit links to individual partner accordions can omit the shared date.
Each must resolve to one nonempty detail with its own complete deadline and
known host country. Missing destinations and conflicting parent dates fail.

[Run 50501453054](https://github.com/YouthOpps/data-pipeline/actions/runs/50501453054)
resolved none of seven fragments as direct panel IDs. A fragment may also
identify the unique wrapper containing one button. Its control must identify
the actual nonempty panel. Dated titles can use an optional colon, date
punctuation or the short label “deadline”. Ambiguous destinations still fail.
[Run 50503760692](https://github.com/YouthOpps/data-pipeline/actions/runs/50503760692)
resolved all seven buttons but found no matching dated heading. A linked
panel can supply its own explicitly labelled application deadline in English,
day.month.year or ISO format. Multiple different deadlines, yearless dates
without complete evidence, missing countries and mismatches still fail.
The current section may be titled “Competitions currently open” or “Application
rounds currently open.” The publisher's four-dash row explicitly reports zero
open rounds. The adapter can still index officially announced upcoming rounds
with unknown application status and the publisher's exact date precision. If
both inventories contain no records, the existing nonempty validation preserves
the last-good data and reports a failure.

Stable IDs hash the source slug and exchange title/year identity or ENLIGHT
course URL, truncated to 24 hex characters. Upcoming rows use the set of official
programme links and application year. The parent deadline and dated
partner heading must agree. ENLIGHT's abbreviated closing year comes from
its article publication year. The previously listed ENLIGHT round gave a
15 November deadline in its 8 October 2026 article and the open-calls table.
The adapter represents that deadline as the calendar date `2026-11-15`.
The shared index applies its UTC closing-calendar-day convention to date-only
deadlines.
University student affiliation is not citizenship: eligible-country arrays
remain empty. Exchange host countries come from explicit destination headings;
ENLIGHT named host institutions remain attributed summary evidence without
inferred country codes. Categories distinguish study mobility, the explicitly
named research grant and the Erasmus+ traineeship.

Run from this folder:

```sh
python -B adapter.py
python -B adapter.py --publish
```

The sole live test emits the complete nonempty raw collection as JSON, validates
all records and uses no publication credentials or dataset files. Production
alone obtains DATA_SOURCE_TOKEN and publishes this source's data and metadata
atomically under `datas/ee-university-of-tartu/` with nonforce Git-tree updates.
First failure creates no folder; later failure preserves the last-good data
and success timestamp while recording failure metadata when safe. Matching
identities retain creation/first-seen timestamps in the complete replacement.

## Expired-record cleanup

Publisher calendar closings retain date-only precision. The record remains
open and eligible throughout that UTC calendar date; it expires once the next
UTC day begins. Publication or event dates never authorize removal.

After a complete nonempty retrieval passes validation, the successful refresh
removes records with verified past application deadlines before preparing the
single atomic data/metadata publication. The next dataset fully replaces the
old dataset; old records are never merged back, including expired old IDs
still returned by the publisher. Status, record age, absence from a response
and missing or ambiguous deadlines do not establish expiry.

The UTC closing-day convention replaces the old date-only UTC-12 cleanup
grace and the parser's unsupported end-of-Tallinn-day timestamp. A genuinely
supported aware timestamp retains its exact cutoff and is removed afterwards.
Missing or unsupported dates remain unknown; they do not imply expiry.

If every validated retrieved record has expired, publish an empty data array
and success metadata atomically, with record_count zero. An empty or invalid
upstream collection still fails. Later runs accept this valid empty prior
pair; failures preserve it and its last-success timestamp, updating only safe
failure metadata. No cleanup write precedes successful collection, and no
other source's files are touched. The live test remains a complete raw
nonpublishing collection; production publication is reviewed statically.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the advertised
product token. Applicable current and legacy product groups must both permit
access; restrictive rate and delay directives remain effective. Publisher
family and per-host namespace identities are preserved. The durable pacing
migration below changes request spacing and backoff without clearing known
constraints. Existing disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **12:02 UTC** (`2 12 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

There is no numbered next-page continuation, but the complete inventory consists
of the open-calls hub and every currently listed permitted child hub: the partner
destination list and/or ENLIGHT course list. Each physical inventory exchange,
including retries and redirects, has the separate 30-second completion guard.
Literal robots requests keep the physical 12.2-second budget, and linked course
and PDF destinations are not fetched. No page or known-ID stop truncates scope.

## Workflow concurrency

`youthopps-ee-university-of-tartu-publisher-v1` serializes runs of this source.
Up to 100 pending runs are retained (`queue: max`); active runs are not
cancelled (`cancel-in-progress: false`). Unrelated publisher families may
collect and publish in parallel. Existing source-only atomic publication rebases
on unrelated repository updates, uses up to three publication attempts, and
never force-overwrites newer data.

## Source display name

Published metadata uses `display_name` = **University of Tartu** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.


## Durable access state and first transition

All access-state logic belongs to this standalone adapter. Schema 3 explicitly
records an unsettled transaction before a physical request, retains constraints
before a bounded body read and settles only after the complete response and REP
assessment have been successfully persisted. Current and retained legacy robot
groups must independently permit the target; stricter crawl delays and request
rates are retained. Literal robots-only 4xx responses other than 429 are
unavailable rules, while content refusals and genuine visible/HEAD challenges
remain access holds. Hidden/chrome text and informational denial instructions
do not alone create a hold.

HTTP 429 stops the current collection and durably increases both physical and
inventory gaps by doubling their current values, retaining at least the
exponential 30-minute cooldown and any stronger valid Retry-After. Historical
headers and strike counts that were not logged remain unknown. An invalid
header alone does not invent an access hold. The original healthy two-attempt
connection-error retry and four-hop redirect bounds remain; a persistence,
policy, refusal or rate-limit failure cannot use that retry as a bypass.

LOCAL collection requires the exact source workflow manually paused before
history/state initialization and again after startup quiet immediately before
the first publisher request. It reads fresh complete exact-attempt history
without pretending to be a hosted run. Existing configured GitHub read access
may work without a separately exported token; hosted runs require their normal
workflow token. Neither route gives publisher authentication or changes TLS.

The latest applicable completed attempt is selected by authenticated exact job
completion, not mutable run timestamps. New attempts require their exact owned
artifact, head, digest and source binding. Missing or malformed newest state
fails closed; it never falls back to an older allowance. A deleted journal in
a previously initialized directory cannot be recreated from an older artifact.
Only a genuinely new directory can initialize, and its creation proof is
cleared before the first journal fsync even when durability fails.

The original verified parent directory is retained and state IO uses relative
file descriptors with no-follow, ownership, mode, link and identity checks. A
legitimate atomic journal replacement within the same parent remains valid;
failure invalidation checks the current inode as well as retained lock handles.
Unsafe files and FIFO paths are refused without hanging or modifying them.
Any request or restrictive/completion persistence failure is sticky through
same-process re-entry; a pending state prevents fresh-process older-state
recovery. Safely owned stale output is invalidated through validated descriptors
before failure signals, including signal-open/write and unlink errors.

A received response remains pending until its complete bounded body and applicable
policy have been assessed. Partial or failed bodies retain timing and an
unresolved pending transaction, even after a 429 cooldown ends. TLS verification
errors also stop without retry. Only ordinary failures before a response is
received retain the original bounded connection retry. These distinctions are
verified with private actual-function controls, not fresh publisher requests.

The reviewed legacy evidence currently contains 11 terminal workflow wrappers:
10 executed successful jobs and one exact cancelled attempt with no jobs. The
cancelled attempt has no invented job-completion time. All 10 actual logs are
retained privately with hashes, and the old local namespace was inspected
read-only and found absent. Absence is not zero history. The proposed one-off
transition retains all executed completion upper bounds, explicit unlogged
unknowns and a fresh startup quiet guard. The separately approved LOCAL
transition supports the one genuine non-publishing native test; it does not
approve production. The counter starts only at migration, never at zero
historical strikes. Any new or unpinned zero-job attempt fails closed.

## Bounded execution and evidence limits

The existing daily 12:02 UTC slot and 30-minute Action cap are unchanged. A
stronger 1,740-second application bound reserves 240 seconds for publication,
120 for safe failure reporting and 30 for inert-state export after collection
ends no later than 1,350 seconds. Individual network timeouts cannot exceed
30 seconds or the remaining phase. No publisher collection occurs while the
source lacks its separate exact access approval. Production requires its own
reviewed full-native-state transition and maintainer handoff.

A successful supported graph has two or three content units, nominally up to
six publisher requests including robots. The unchanged retries, redirects and
uncached policy checks have a conservative loose bound of 192 physical
attempts. That worst case cannot be guaranteed to fit the job cap; slow or
stricter-policy runs fail closed and retain last-good data rather than raising
limits or dropping inventory. Historical published counts of 17 or 23 are
observations, not a fixed target or evidence that a current full native passed.
Full collection remains necessary because no publisher change cursor or
older-update/removal feed proves a safe incremental boundary. The sole genuine
native test completed on its original frozen source. Independent review and
separate production approval remain delivery gates for this corrected source.

## Genuine native evidence and date-only correction

The maintainer released exactly one original non-publishing native test at
source `a44ca5dd`, after the reviewed LOCAL transition and fresh workflow pause.
It passed with all 17 raw records and all 17 current filtered records. Six real
publisher exchanges include three robots responses, the hub, a literal ENLIGHT
redirect and the final article; the hub currently contains only that ENLIGHT
row. Every one of the 17 UUID course links was represented, without fetching
external course pages. All actual headers, bodies, stdout and 22 successful
state-save snapshots are retained privately for review.

The original test emitted unsupported end-of-Tallinn-day timestamps. After
complete actual source inspection, four pure date/status/validation/cleanup
helpers were corrected and applied to the entire retained input offline. This
is qualified reuse of the genuine original native evidence, not a new live test
at the corrected source hash. All 17 identities and other non-temporal fields
remain identical. UTC closing-day, offset-aware exact-instant and null/invalid
date controls accompany the complete current-consumer replay. No publisher
request or source journal write was made for this pure correction.

The source-local owned-artifact guard additionally pins its original private
output directory and current file identity. All artifact operations are
descriptor-relative, so a replacement parent is refused without truncating
or unlinking unrelated replacement files. Safely owned stale JSON is truncated
and synced before readiness-signal I/O; independent signal and unlink attempts
remain available after cleanup faults. This also covers failures before envelope
creation and after a new envelope is installed. Nonblocking regular-file checks
refuse unsafe files and FIFOs without hanging. These error-only guards reuse the
independently reviewed issue #282 pattern and private actual-function tests;
normal collection, publisher pacing and journal state are unchanged.

### Journal generation maintenance (#292)

Publisher state reads and writes use the same retained RW descriptor that owns
the exclusive journal lock. Parent/name/inode/generation checks surround reads
and commits, precede the publisher opener, and bind the state artifact export.
Failure cleanup truncates only the original verified owned FD, never a reopened
current pathname. A stronger replacement keeps its bytes; a closed or recycled
FD cannot redirect writes or cleanup to an unrelated file.

Commits serialize before mutation, truncate and fsync the held FD, handle short
writes, then fsync and verify complete bytes. An interrupted commit may leave
empty or partial state. It is deliberately unavailable to a fresh process and
cannot be healed from an older owned artifact or a fresh allowance. Any
validation, serialization or persistence failure is sticky. The protocol relies
on the existing exclusive lock; it does not authenticate arbitrary same-UID
writers that ignore that lock and rewrite the same inode.

Private actual-function replacement/IO/re-entry/export controls and offline
replay qualify this conditional change. The retained genuine native made six
physical requests, including repeated robots requests, across four distinct
URLs; all six retained bodies/header sets and all 17 records were replayed.
The previously reviewed date-only correction remains separate from that native.
No new crawl is claimed. Normal source facts, full frontier, expiry, physical
and page guards, historical MAX/OR constraints, artifact schema, publication and
workflow remain unchanged.

Offline implementation approval: [issue #292, maintainer decision](https://github.com/YouthOpps/data-pipeline/issues/292#issuecomment-6205456320).

Journal and collection-lock release failures also latch failure. Otherwise
healthy contexts raise so the existing owned-artifact cleanup invalidates output even
after readiness was signaled. An already-active body error is preserved; a
recycled unrelated descriptor is neither closed nor modified. Collection lock
identity is captured by the actual acquisition path, not inferred at cleanup.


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

## Reviewed continuity repair — issue #419

This revision supersedes the header-only 429 behavior described above. Every
received publisher body, including robots and 429 responses, is bounded and
assessed before a matching physical receipt can settle its owner. Current 429
count, minimum 1800-second embargo and doubling of the retained interval/page
gap are committed before fallible Retry-After parsing or historical exponential
floors. All three complete HTTP-date forms are supported. Ambiguous combined
Retry-After fields retain the positive MAX and leave the transaction pending.
Duplicate Content-Length, conflicting transfer framing, unsupported coding,
truncated bodies, unknown response outcomes and close/IO failures remain barriers.
Ordinary robots 403 unavailability differs from an explicit human challenge.

The finite recovery covers exactly nineteen proved pre-request missing-owner
attempts, October 30 through November 17, following owned attempt 40927206756/1.
It authenticates the complete forty-five-attempt ancestry, exact jobs, immutable
producer source/workflow and each missing artifact inventory, then decodes the
real nine-key artifact 12921456341 (1059-byte ZIP). An unexpected missing owner
still stops restoration. This does not identify or claim to fix the hidden
metadata subcause of the first historical failure.

The explicit schema-3 transition preserves the full original research
provenance, all forty-six known historical/native timing observations and every
retained MAX/OR constraint. Job completion bounds extend administrative quiet
and observation time only; they are not physical request starts or receipts.
`legacy_429_history=unknown`, `legacy_hold_history=unlogged_fields_unknown` and
unlogged historical owner/receipt uncertainty remain explicit. No old UUID or
completed receipt is invented. Schema 4 gives only newly admitted physical,
policy and logical work exact owners and matching receipts. Every intended
compiled competition semantic guard may settle its own logical owner only when
all physical/policy work is assessed and no persistence/refusal barrier exists.
The parser, record schema, competition frontier and publication behavior remain
unchanged; a changed current-call table still fails collection.

A narrowly typed metadata transport/status/JSON failure may produce a distinct
no-effect artifact after clean execution closure. It contains no pacing state
or allowance. Its exact run/head/source code and original artifact digest are
authenticated before traversal to the preceding owned state. Untrusted metadata,
pending/stronger state, any existing output/family namespace, any publisher entry,
journal commit or cleanup fault cannot be covered by that receipt. Exclusive
flock authority, the original temporary root/private parent and exact journal
bytes are checked around access/persistence/export; foreign generations remain
untouched.

The local family was absent at audit. Ordinary startup cannot bootstrap it.
Initializer, first-native and hosted-producer approval markers are all `None`.
The explicit initializer requires a reviewed machine/source/state-bound packet,
refuses an existing family or retained outside authority, and preserves a one-use
native claim. A fixed sibling authority retains the original temporary parent,
family, journal, initializer receipt and lifecycle-lock identities. Moving the
family and copying its initial bytes cannot create another allowance. A separate
one-use controller records the original initializer subprocess exit and complete
JSON before an outside success proof; healthy files after a failed close are not
success. The maintainer supplies that exact observed proof digest to a separately
PID-gated native launcher. Its outside one-use claim and pipe-delivered original
claim identity survive a family move. Source and observer preflight verify this
authority before metadata, claims and every wire. An independent localhost RAM
observer must match the exact source/test/controller and process before native
access. Its external controller records full response segments,
physical owners, journal acknowledgments, logical inputs, original stdout and
final durable bytes, and survives success or failure. It never initializes state.

Private controls exercise the authentic ZIP through both returned and raised
302 branches, full finite bridge drift negatives, real retained-FD faults, all
sixteen original semantic guards, long restore/main/export boundaries, typed
receipt barriers, initializer/readiness negatives and RAM failure lifetime. The
original live test is unchanged and has **not** been run for this revision.
Publisher access, initialization, workflow activation and merge require the
maintainer's separate readiness decision for [issue #419](https://github.com/YouthOpps/data-pipeline/issues/419).

## Announced upcoming application rounds

The factual catalogue also includes the official open-calls hub’s announced
upcoming application rows. These programmes are for University of Tartu students.
Each official grouped row retains its programme links, published target group,
support and application period. Month-only dates stay verbatim in the summary
and have a null deadline. An explicit day retains its exact date. Every
upcoming record has unknown application status and an upcoming tag. No application
opening is inferred from a future deadline. IDs use the official link set and
application year, independent of row order and mutable titles.

The retained genuine 17 November response has zero current rounds and ten
announced upcoming rows. Nine specify only a month and year, and Erasmus+ studies
specifies 8 March 2027. This historical replay established parser semantics. Fresh hosted collection
46414817937 subsequently passed the original native test and actual website
consumer with ten raw/current records and zero rows for its empty control. The original current-call parsers and their established identities are
preserved.

Native official programme URLs and partner accordion UUID fragments identify
announced rows. The link set plus application year rejects repeated identities
within a complete table. Publisher titles and row order do not define IDs.
The explicitly named Utrecht research grant is classified as grants, Erasmus+
traineeship as internships, and study mobility as training.

## Settled research continuation

The exact 17 November hosted research archive 14374890675 contains the complete
settled successor to the paused 45-attempt production ancestry. Its SHA-256 is
`7a751454f36ab667338715463476fa6a524d86451931e54694a478a47da76de0`.
The authentic schema-4 terminal retains 48 timing observations, all legacy
unknown-history markers, research provenance, restriction maxima and completed
physical, policy and logical receipts. Twelve journal acknowledgements and both
HTTP 200 responses are retained. The native collection failed only on the old
table-heading semantic guard. This archive establishes access-state continuity,
not successful source collection.

The source authenticates the exact run 44185051793/1, job 134399227862, source
head, latest research attempt, artifact identity and digest before admitting
this successor. The transition applies only while the production ancestry is
exactly the reviewed 45 attempts ending at 44169842563/1. New owned production
artifacts continue through the ordinary exact-owner decoder. The older expired
issuer ZIP is not substituted with an invented state. The complete successor
already preserves its known MAX values and all uncertainty. The hosted producer handoff retains the independently reviewed fresh terminal
from run 46414817937/1, artifact 15375929097. It has 50 timing observations,
two HTTP 200 responses and twelve journal acknowledgements, with all prior
restrictions and unknown-history flags preserved. The genuine current hub now
specifies six exact 14 January 2027 deadlines, one 8 March 2027 deadline and
three month-only deadlines. All ten announced records retain unknown status.
Local activation remains OFF. Normal production and live publication are
verified separately after merging.

Fresh native evidence: [issue comment 7277992621](https://github.com/YouthOpps/data-pipeline/issues/419#issuecomment-7277992621).
Independent terminal acceptance: [issue comment 7278058702](https://github.com/YouthOpps/data-pipeline/issues/419#issuecomment-7278058702).
