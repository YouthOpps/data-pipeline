# Bosch career programme overviews

> **Current execution:** run [fetch-de-bosch](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-de-bosch.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter covers 18 independently reviewed student and graduate programme
identities on permitted official Bosch pages. It is a bounded programme overview,
not the worldwide job inventory. Current vacancies, enrolment and deadlines are
not established: every overview has unknown status and no application deadline.

## Coverage and identity

Global Junior Managers Program; six India programmes; Singapore Junior Managers
Program, PhD, internships and final theses; one shared students@bosch identity;
three US graduate/internship/co-op programmes; Canada's Graduate Specialist
Program; Africa's Graduate Experience Program and South African learnership
framework. The last two are named frameworks, not invented current courses.

Country JMP pages repeating generic global text are aliases. India and Singapore
have distinct entry terms. US internship and co-op sections share a page but have
different stable identities. students@bosch conditionally considers STEM students
and can invite strong interns; this does not establish a universal STEM-only rule.
Host-country information is separate from nationality eligibility. The US graduate
programme requires indefinite US work authorization and offers no future
sponsorship; citizenship is not inferred.

Known English job/country routes disallowed by robots are excluded without an
identity or alternate-language workaround. Japan's robots route returned 302 to a
404 page; no body or redirect was followed, and the programme remains excluded.
One premature prohibited jobs request during research was retained unused; its
body supplies no programme facts. Ordinary copyright reservations provide no
licence; the adapter uses short original factual summaries and direct attribution,
without copied protected prose, images or vacancy content.

## Collection and safety

The fixed finite frontier has 49 nominal physical requests: 27 full accepted
programme, parent and legal documents; six allowed-origin robots files; sixteen
excluded-country robots files only. Full visible prose, links and controls are
fingerprinted. Material, entry-condition, legal or frontier change fails the whole
collection for review instead of publishing stale recipes or a partial subset.
Every origin's fresh robots is inspected before a dependent document.

Standard-library-only operation uses normal verified TLS and inherited proxy/CA
configuration. One persistent Bosch family serializes all 22 origins. Physical
publisher starts follow the preceding response completion by at least 12.2
seconds, with at most five starts per rolling 60 seconds. The eight programme
inventory hubs have a separate 30-second completion guard, including their
first request, physical redirects and any supported retry. Details and robots
retain separate physical accounting. Bosch's original transport has no
transient-status or connection retry; this migration adds none.

The collector retains a 60-second startup embargo and all stronger constraints.
A received 429 doubles CURRENT physical and inventory gaps and persists the
strike plus the MAX of existing embargo, at least 1,800 seconds with repeated-
strike exponential growth, and a longer valid Retry-After before reading the
bounded body. It stops this collection. A genuine challenge also retains an
access hold; malformed Retry-After alone creates none. Existing actual holds
are never cleared. Content 401/403/451 remains a refusal. Literal robots-only
4xx other than 429 is unavailable REP, not a fabricated global content hold;
robots 5xx, TLS failure or 429 stops. A prior target denial survives unavailable,
stale or unscoped policy. Only fresh valid applicable policy explicitly
allowing that target can supersede it; historical denial evidence remains.

Every physical and cached-policy transaction durably records its owner before
assessment. Only complete matching response/policy constraints, completion and
current-owner receipt can settle that owner. Unresolved or failed persistence
remains fatal; an older settled artifact cannot clear it. Applicable exact
current-product groups, or their wildcard fallback, intersect independently
with exact legacy-product restrictions, including decimal delay/rate values.

Collection retains all original caps: 64 starts, 8 MiB per response, 64 MiB
overall. Before the first new native, the maintainer approved 1,800 seconds
for collection, a 3,420-second whole entry and a 60-minute job to accommodate
slower traffic. Publication and failure handling each retain 900 seconds;
export retains 120. These phase caps are not independently additive: they
share the original whole deadline and its 300-second overlap. If collection
uses 1,800 and publication 900, at most 600 remains for failure handling before
export. The job retains 180 seconds outside the entry for setup/other overhead.
The original unconditional target-plus-120 admission guard applies to BOTH
source and phase, even without a wait, with a current-time recheck before a
wire. No phase renews the whole deadline.

The nominal 49-input zero-response-time plan reaches 692.4 seconds including
startup, plus the original 120-second admission reserve. Under the unchanged
64-start cap, 15 permitted extra inventory redirect hops yield a static last
start at 1,142.4, or 1,262.4 including reserve. The advance source allocation
leaves 537.6 seconds beyond that broader planning floor for restore, full
history, snapshot, response/close/IO and parsing. It is not measured complete-
native fit or a guarantee for arbitrary stronger policy/network delays.
Exhaustion fails without truncation, partial success or automatic post-failure
allowance. Original start/byte/redirect/no-retry caps remain unchanged.

## Running and publication

Run the sole actual nonpublishing test with
`python -B adapters/de-bosch/test_adapter.py`. It emits the complete actual JSON
on stdout, diagnostics on stderr, and writes no normalized dataset. It requires
no publication credentials. Static/offline checks do not establish a live pass.

Production uses only `python -B adapters/de-bosch/adapter.py --publish` after merge.
It atomically publishes only `datas/de-bosch/{data,metadata}.json` in data-source.
A first failure creates no folder; later failures preserve last-good data and
successful timestamps while recording safe failure metadata when possible.
Unchanged substantive records retain their update timestamps; last-seen uses
actual collection start and last-checked uses completion. Current availability
remains unknown rather than falsely marking these programme overviews open.

The workflow retains its historical first-family bootstrap value for provenance;
it does not authorize this mature protocol transition. Before any publisher
access, complete exact-attempt run/job/artifact inventories authenticate the
newest actual completed job and owned artifact, source revision and digest.
Missing, expired or ambiguous state cannot permit an older fallback. LOCAL
execution requires fresh manually paused workflow/no-overlap checks before
initialization and again after quiet, immediately before first publisher wire.
HOSTED execution authenticates the standard matching workflow/current job and
source before a genuinely new ephemeral namespace may be initialized.

New state schema 3 and owned envelope schema 2 retain the original 16 KiB state/
decoded-envelope and 32 KiB ZIP bounds. At the initial offline stage, finite
LOCAL, HOSTED and mature-LOCAL transition literals remained None; that stage
authorized no migration, hold release or first access. Actual namespace schema,
full constraints and optional read-only research roots required separate root
observation and explicit typed MAX/provenance approval. Later LOCAL and HOSTED
approvals are recorded below; the mature-LOCAL reentry literal remains None.
Optional missing legacy paths remain unknown, not a fresh zero budget. Their
original read-only lock order and stronger interval/embargo/hold MAX survive.

Historical policy maps use strict seven-item tuples. An allowed-map origin key
reconstructs only its duplicated origin; a denial-map target hash reconstructs
only its duplicated target. Every complete eight-field observation roundtrips
without losing owner, body hash, decision, delay or rate. Targets are bound to
all 49 exact original routes and origins; a robots-purpose denial is invalid.
Allowed history is one canonical-min, nonauthoritative whole witness per
origin, never current permission or settlement. Every target still receives
its own fresh or cached policy assessment under pending ownership. All scoped
denials and stronger global restrictions remain. The separate full current
receipt must be durable before settlement. Source-generated full 22-origin/
27-document history fits the byte bound in ordinary synthetic capacity checks;
unsupported or oversized input fails closed instead of dropping restrictions.
The uploader accepts only healthy current-owned settled state.

## Review evidence

Issue: https://github.com/YouthOpps/data-pipeline/issues/119 . Complete precode,
all 18 full-field factual recipes, full metadata/current-consumer memory proof,
country exclusions and legacy preservation were independently accepted. Source,
offline adversarial checks and two separate actual collections still require
independent validation before PR/release; production and website visibility require
post-merge evidence. No live collection or publication is claimed by this file.

Pacing artifacts are exported only after healthy durable state has been verified. The uploader requires a positive output from the current collection step, using GitHub Actions’ fresh per-step output file. A failed completion-state write cannot authorize upload of an older artifact.

## Expired-record cleanup

The currently reviewed Bosch programme overviews have null application
deadlines. They remain eligible; general programme age and vacancy availability
never become fabricated cutoffs.

The complete fresh inventory is fetched and validated before cleanup. The next
source-scoped atomic data/metadata publication replaces the prior dataset rather
than merging its rows, so expired previously published records cannot survive
that successful replacement. Current records and records with missing or
ambiguous deadlines remain eligible; status alone does not determine expiry.

Offset-aware deadlines expire only after the stated instant. A date-only
deadline with no documented publisher timezone remains eligible through that
date in every civil timezone: cleanup uses the conservative UTC-12 calendar
boundary, without guessing a publisher timezone or an unstated closing hour.
The source recipes and their original deadline fields remain unchanged.

A valid nonempty fresh inventory may produce an empty cleaned dataset; that
empty result is published atomically with success metadata. An empty upstream
collection still fails validation. Fetch, parsing, validation and publication
failures preserve the last-good dataset (including a prior empty success) and
success timestamp; cleanup never performs a separate deletion or writes another source.
The sole live test validates the complete nonpublishing inventory, including
closed records needed to verify source completeness; publication alone applies
the deadline filter after that validation.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the advertised
product token. Applicable current and legacy product groups must both permit
access; restrictive rate and delay directives remain effective. Publisher family identities and stronger retained restrictions survive the
#322 pacing migration. Existing disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **10:58 UTC** (`58 10 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

The fixed collector has no discovered pagination. Its eight overview hubs
are inventory-purpose inputs under the separate 30-second guard; this does not
add pages or change the daily schedule.

## Source display name

Published metadata uses `display_name` = **Bosch** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

### Journal integrity maintenance

Refs #295. Issue #295 remains open. This source-local journal integrity
maintenance retains an owned read/write journal descriptor under the existing
separate state.lock. It checks the verified parent, current journal/lock names
and byte generation before and after IO and immediately before a publisher
opener. A replaced or stronger changed journal is refused instead of
overwritten; a separate process-local fatal flag cannot be cleared by a later
healthy finalizer.

Only the original verified incoming-state restore can authorize genuinely new
publisher-directory initialization. An existing directory with missing or
invalid mature state does not become a fresh budget. IO writes serialize in
RAM, then truncate, sync, completely write, sync and verify the original held
inode. In-place interruption may leave empty or partial bytes and sacrifice
availability; such state is rejected. Advisory locks and observed generation
checks are not filesystem compare-and-swap or authentication of arbitrary
same-user writers ignoring locks.

Acquired collection, state, artifact writer/reader and parent descriptors
retain their actual identities through cleanup. Both independent
collection/journal releases are attempted, an active primary exception is
preserved, and healthy close failure refuses a valid owned export. The current
named artifact parent and collection lock are checked. The original artifact
envelope and source-specific readiness contract remain; sources without
readiness signaling gain no new output dependency.

Every original schema field, seed/approval literal, parser, complete inventory,
normalizer, ID, date/expiry rule, metadata/publication function, request
timing, retry/redirect/status/REP interpretation and workflow is retained. In
particular this maintenance does not raise the legacy six-second physical floor
or modernize rate handling. These schemas have no durable pending barrier:
total persistence plus invalidation failure across a process restart remains a
separate #273 gap.

Acceptance evidence for this maintenance is explicitly limited to existing
byte-matched private journal findings, bounded ordinary private contexts and
static business-AST protection. Original full native acceptance has not been
established by this maintenance, and no expired or available original raw RAM
replay is invented. A pinned current published snapshot/current consumer check,
when provided, is separate evidence; it does not prove the original full raw
inventory, current publisher facts or current access permission. No publisher
collection is performed for this IO-only patch.

Bosch additionally preserves the original two optional read-only legacy journal
paths, their exclusive locks, exact legacy schema/eleven-start allowance and
MAX merge rules. It records genuine acquisition identities and file generations
without writing legacy bytes or changing missing-path behavior. The existing
interval field, six-second fallback and startup quiet period remain unchanged.

## Slower pacing implementation — issue #322

This is offline implementation evidence only. All 49 input fingerprints and 18
profile recipes, identifiers, status/deadline semantics, original parsing,
expiry, metadata timestamps, GitHub publication, credential environment and
CAS behavior remain unchanged. Original expiry helpers take an ISO reference
clock; they do not take an aware datetime. The matching workflow still provides
DATA_SOURCE_TOKEN and GITHUB_TOKEN; no new maintenance variable is required.
The original nonpublishing test is unchanged. The workflow changes only its
separately approved timeout; identity, credentials and daily schedule remain
unchanged.

Ordinary synthetic transport/history/ZIP/phase checks supplement static whole-
source parity; they are not upstream collection or factual acceptance. No
complete original successful native/body ledger chain or current publisher
access is claimed. No new native, production run or automatic repeat is
authorized. A separately released complete original native must establish all
49 actual materials, all 18 complete records, current consumer behavior and
actual physical/completion timing within the approved source budget before
release can be considered. Existing failed evidence must remain distinct.

The existing workflow obtains its App installation token after setup and passes
DATA_SOURCE_TOKEN unchanged. This source has no VW-style just-in-time renewal.
A standard one-hour installation token is compatible in principle with a job
bounded to one hour after job start; actual token lifetime and setup headroom
still require verification before production. No new credential environment
variable or publisher request is introduced by the advance allocation.

### Finite LOCAL absence capability — inactive

The separately reviewed root observation found all three exact LOCAL roots
absent. Absence means unknown ancestry, not an empty historical publisher
budget. A dedicated `_REVIEWED_LOCAL_ABSENCE_TRANSITION` remains null; the
existing three transition literals also remain null. This offline capability
confers no access, initialization, age-fold or native execution approval.

A future explicit source-specific public boundary must bind the complete root
observation, exact newest owned legacy envelope/producer provenance, full MAX
seed, all three unknown-history flags and the external twenty-observation
ledger. Those observations are nine owned starts and eleven actual terminal
job completion upper bounds, not twenty physical requests. The proposed strict
age fold requires separate root approval; prospective false/null owner fields
never establish historical settlement.

The dedicated LOCAL entry rejects a null literal before metadata or namespace
operations. A released entry would recheck paused complete history and exact
owner, retain the original mounted temporary ancestor, verify all three absent
components, and claim the modern directory by exclusive mkdir. It never adopts
or removes an existing/partial namespace. Creation uses exclusive owned files
and nonblocking collection-then-state locks. Under both original exclusive
locks it repeats the fresh provenance checks before the first commit. Durable
pending initialization is followed only by its matching durable settlement;
this policy-only owner is not a physical start. Interrupted claims stay held
for separate review. At least sixty seconds of startup quiet and the original
postquiet owner/identity gate precede any publisher opener.

Private ordinary contexts and exact core-AST comparison qualify this inactive
implementation only. Original HOSTED and mature LOCAL restore behavior, all
normal parser/frontier/date/publication code, test and allocated budgets remain
unchanged. Full original native facts and empirical full-frontier fit remain
unresolved. The capability is not a generic missing-state bootstrap or a later
modern-LOCAL/old-owned reentry exception.


### Header-only 429 stop — historical offline stage

A received publisher 429 now persists the current-gap doubling and stronger
rate-limit embargo, then stops before any body read. Successful response close
is required before that stop can settle its owner. Persistence or close errors
remain unassessed, pending and sticky, with no retry or subsequent opener.
No new challenge is inferred from an unread body; retained holds remain.
This narrow error-only change supersedes earlier conditional 429 body checks.

Whole original-core AST parity and bounded private ordinary transport cases
qualify the change; prior ordinary 429 body-inspection expectations are
historical. At that stage, four transition literals remained null. No complete
original native,
actual publisher access, empirical full-frontier fit or public initialization
boundary is established by this guard. At that header-only stage, all other
functions, schemas, seeds, parser/facts/IDs/dates, phase allocation, original
test and workflow remained
unchanged from the separately reviewed offline finite-absence implementation.


### Durable one-time LOCAL claim — historical inactive stage

The finite absence grant additionally requires a separately root-selected
64-hex nonce and fresh evidence that its exact source-owned claim name is
absent. The dedicated literal remains null; no real nonce or public boundary
has been granted. Before family mkdir, the source exclusively creates a
0600 claim outside that family leaf, writes and fsyncs its bounded canonical
scope hashes, verifies exact bytes and fsyncs the retained temporary ancestor.

The source retains the original claim descriptor/name/bytes through exclusive
precommit and postquiet checks. It never removes, replaces or resets the claim.
An existing empty, partial or complete claim consumes that nonce even after
the whole family leaf is deleted. Interrupted initialization remains held for
separate root review. The claim is not a physical request, historical policy
permission or proof that missing legacy pending fields were settled.

This closes family-only deletion reuse while the claim survives. It does not
claim filesystem CAS, arbitrary same-UID writer authentication, survival after
both objects are deleted, or a global power-loss guarantee. Availability may
be sacrificed. Private ordinary actual-entry/cold-process checks and scoped AST
comparison qualified that inactive stage only. At that stage, MAX/unknown
ancestry, parser/frontier/facts, original test, budgets and all four null release
literals remained protected; actual namespace/claim observation, public
purpose/age-fold approval and a separate genuine native release were pending.
The following section records the later LOCAL approval; at that historical
stage, the separate native release remained pending.


### Approved prospective LOCAL boundary — historical pre-native stage

Root approval [6213077821](https://github.com/YouthOpps/data-pipeline/issues/322#issuecomment-6213077821)
binds only the dedicated fourth LOCAL absence literal to its exact old cd4d
baseline and fresh ad8cb280 claim-absence receipt. The other three transition
literals remain null. The twenty-point historical ledger and explicit age fold
retain their original attribution; absent legacy pending is unknown, never
historical settlement. The three legacy unknown flags remain true.

The fresh helper's observation-derived completion upper bounds are not new
measured response completions. Root explicitly requires actual initialization
clock at least 1792144800.5362496. Existing initialization applies current time
and a new sixty-second embargo twice, then checks exact history/claim again
after quiet before first wire. This bounds current restrictions without
relabeling old observations or changing the reviewed baseline.

The claim has not been created and the original full native has not run.
A separate exact ROOT execution release and fresh consumer/source bindings
remain required. Public LOCAL purpose/age-fold approval does not authorize
HOSTED publication or demonstrate empirical full-frontier fit. Original test,
workflow, functions, parsers, graph, budgets and transport remain unchanged.


### Reviewed HOSTED production boundary

ROOT approval [6213889587](https://github.com/YouthOpps/data-pipeline/issues/322#issuecomment-6213889587)
binds only the reviewed HOSTED transition to its authenticated legacy owner,
complete history and conservative full MAX seed. The previous LOCAL approval
and its genuine original native remain attributed to their exact source. That
native retrieved all 49 inputs and produced all 18 records; subsequent pure
replay qualifies the unchanged parser and facts. Earlier statements that the
native had not run describe those historical offline stages.

All 353 persisted saves, 49 physical responses and 50 exactly settled logical
owners retain their original attribution. The full 118 typed timing
observations and approved age folding retain their separate acceptance; those
observations are not 118 physical requests. This literal
changes no function, fact, date, graph, budget, LOCAL grant or workflow. The
existing four-key BOSCH_PACING_BOOTSTRAP workflow value remains byte-for-byte
unchanged. This modern source does not read that historical environment value;
it is not a missing-value runtime gate. The HOSTED literal is a distinct modern
transition governed by authenticated owner, history and current-job checks.
Actual production delivery remains pending maintainer enable-before-merge and
the sole automatic run, owned-artifact QA and website verification. No further
native collection is claimed or authorized by this configuration change.


### Mid-commit journal generation protection (#295)

Each successful truncate or partial positional write is acknowledged only after
reading back its exact expected complete bytes and stable inode generation.
The next write, synchronization check and final readback require that last
acknowledgement. A stronger same-inode update during a write is preserved:
the process fails closed, and failure cleanup cannot truncate a changed
generation merely because this writer previously started a commit. Interrupted
owned bytes can still be invalidated through the retained verified descriptor.
This is checked descriptor I/O, not a filesystem compare-and-swap guarantee.

Private actual-function fault controls qualify this bounded I/O repair. Existing
public native evidence retains its original revision and date; no new publisher
requests, original expired raw-body replay, publication or production run are
claimed. Collection, facts, identifiers, deadlines, expiry, state schema,
pending transactions, MAX constraints and workflow behavior are unchanged.

## Publisher state continuity (#365)

[Run 39629473148](https://github.com/YouthOpps/data-pipeline/actions/runs/39629473148)
reached the publisher and left no admissible terminal state. This change
cannot reconstruct that history. Deleting catalogue rows cannot replace a
publisher journal. Missing, unresolved and mismatched owners still stop access.

Authenticated run inventories supply the current attempt metadata. Exact job
completion times determine order and the full run projection is read again to
detect concurrent changes. Older reruns retain their own attempt checks.
The export step verifies the current runner and executing file against the
already authenticated owner without depending on live GitHub metadata.
If the artifact upload fails, one further upload uses the same file and
attempt name without overwrite. Failed runs remain visible.

A failed publishing preparation with zero recorded starts emits a bounded
review receipt in the job log. It identifies the source, run, attempt, head,
adapter digest and source frames without raw exception text. The receipt is
never accepted as pacing state or permission to skip an earlier attempt.

## December 25, 2026 request history

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one new production history after [run 51635538909](https://github.com/YouthOpps/data-pipeline/actions/runs/51635538909).
The 65 subsequent failed runs since [run 39449673588](https://github.com/YouthOpps/data-pipeline/actions/runs/39449673588)
have no complete request history. Their responses remain unknown. The first
main push or manual refresh checks the exact run sequence, jobs and missing
terminal archive before reading ZIP 12278408106 as a restrictive floor.
It preserves the original owner, known starts, limits, denials, rate history
and any active backoff.

Existing startup spacing and publisher policy checks still apply. Later
attempts use their own production history. A new missing archive cannot
repeat this transition. Collection, expiry and atomic publication are unchanged.

The hosted scanner checks all 82 frozen workflow records by run ID, attempt,
revision and conclusion. It reads the boundary jobs and every later attempt
individually. The full digest is mandatory at cutover. Once a later producer
exists, its ordinary owned archive is required. Old records may then expire
without retaining their jobs or ZIPs. A new attempt on an old run still blocks.

### Inventory review on 25 December

[Issue #659](https://github.com/YouthOpps/data-pipeline/issues/659) extends
the boundary once for [failed run 51767498202](https://github.com/YouthOpps/data-pipeline/actions/runs/51767498202/job/160036817542).
The producer checks the exact failed job, code, missing archive and both
December boundaries before restoring the original archive. Later runs must
restore their own authenticated predecessors.

The `input-00` programme HTML no longer matched its reviewed fingerprint.
The entire unexported interval remains unknown. Startup keeps the original
limits and waits beyond the job end and the normal quiet period. Only a
complete HTTP 200 inventory response with a matching allowed policy receipt,
request start, persisted physical completion and healthy owner may preserve
its journal when a content fingerprint changes. The content still fails
validation. Robots changes and incomplete reads require separate review.

No content change is accepted automatically. Previous published data remains
available when the source needs editorial review.
