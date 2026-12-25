# Study in Denmark

> **Current execution:** run [fetch-dk-study-in-denmark](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-dk-study-in-denmark.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


The independently runnable stdlib adapter collects seven genuine named funding
frameworks substantively described by the official Danish ministry publisher.
It excludes directory-only data, university/course clones, images and applications.


The sole live collection test emits complete actual JSON on stdout and diagnostics
on stderr. It never publishes or requires a publication token. Only the matching
main-branch Action publishes this source's data/metadata atomically.

## Inventory and identity

Six own scholarship-page frameworks: Danish government scholarships, Nordplus,
Erasmus, Erasmus Mundus/Joint Master Degree, Fulbright Denmark and Danish State
Educational Support (SU). The own PhD/research page additionally gives a named
Industrial PhD grant, including applicant, employment, purpose and procedure.
These are seven actual programme identities, with original publisher URLs;
shared article URLs do not erase distinct named frameworks.

The complete fresh source research inspected 14 own HTML pages, robots and the
advertised sitemap index/918-route child. The full news SSR inventory contains
22 actual news identities plus two images; the visible ten cards alone would
be incomplete. All 22 descriptions concern admissions, guidance, residence
rules, culture or rankings. The complete current-event query is checked on every
refresh, including its loaded status, total, every item and aware start/end dates.
Only positively identified academic admissions information with no funding or
other opportunity signal is excluded; funding-like and unclassified events stop
for factual review. Event IDs and counts are not pinned. Master's,
exchange and summer-school leaves add no new funded award: Erasmus is deduplicated,
unnamed bilateral exchanges and degree/course guidance are excluded.

There is no external provider/university catalogue enumeration. University grant
allocations, available courses, countries, generic PhD degree structures,
Aarhus scholarship examples, salary examples, old open days and job-bank links
never become synthetic current awards. The statutory free-tuition rules are
ordinary legal fee treatment, separate from government scholarship eligibility.

## Countries and eligibility

Known Danish hosts are government scholarships, Erasmus, Erasmus Mundus,
Fulbright, SU and Industrial PhD. Erasmus's own exchange leaf explicitly offers
incoming study in Denmark, requiring higher education enrolment in the student's
country of residence. Broader abroad scope is preserved: DK is a known host, not
an assertion that Denmark is the whole scheme's only destination. Mundus's
other European partner country is unspecified. Nordplus states Nordic/Baltic
mobility without a complete named country list; its host list remains unknown.

All positive citizenship lists remain empty. Government scholarship explicitly
requires citizenship outside EU/EEA/Switzerland, full-degree enrolment and a
time-limited education residence permit. Its introductory Swiss wording conflicts
with the specific exclusion: the explicit eligibility bullet controls and the
conflict is retained. Exclusions also include artistic admission, legal claim
to Danish-citizen rights, SU eligibility and the narrowly specified §9c(1)
child/parent §9m residence condition. This is not exclusion of every resident.
The tuition page's different §9m/§9a rules are not merged into these conditions.

Nordplus affiliation and Erasmus's students-from wording are not citizenship
whitelists. Fulbright's own exact descriptor is American scholar or master's/PhD
postgraduate; the paragraph does not define a passport/residence test. SU residence
and possible equal status under Danish/EU rules do not prove every foreign student
qualifies or create DK-only nationality eligibility.

Industrial PhD's private company applies to Innovation Fund Denmark on the
candidate's behalf; the employed researcher is beneficiary, and university
PhD enrolment follows grant success. Pay follows the company agreement. The
page's DKK32,567 Copenhagen average faculty-funded salary, DKK50,000 general
tuition fee and generic 3+5/4+4 examples are not this award's benefits or promised
eligibility. No precise grant amount is invented.

## Dates, source changes and permitted access

All seven are genuine framework overviews with no dated own call: deadline null,
status unknown. Annual allocations, recurring admission deadlines and execution
year never become application closing dates. No current open award is claimed.

Each of 14 required pages must be complete and match reviewed material conditions
or actual own navigation/news inventory. Full news item totals must agree with
the complete embedded actual inventory. Current events use the classification
above instead of requiring an empty query. Admission dates in the application
article remain distinct from award deadlines; degree structures and general PhD
funding context do not create additional named award identities.
The advertised sitemap index and relevant own funding/policy route inventory
must match; unrelated course/image changes are excluded. New rights statements,
linked terms/licences or changed ministry attribution fail closed. Unrelated
call-to-action programme counts and protected image metadata are omitted from
factual fingerprints, so volatile UI is not mistaken for an award condition.

[Cookies](https://studyindenmark.dk/privacy) is cookie information, not a content
licence. The government footer is provenance, not blanket copyright permission.
No express factual extraction/reuse restriction was found in inspected actual
source pages/navigation/sitemap. Publish attributed original factual summaries
and links; no images, protected full prose or claimed open licence. No publisher
contact or application submission was performed. Malformed internal backend links
are not requested or published; every record points to the actual public source.

All source requests share a durable publisher-family allowance: at least
12.2 seconds after the previous physical completion, at most five starts in a
rolling 60 seconds, including redirects, retries and overlapping paths. Each
physical inventory attempt waits at least 30 seconds after previous inventory
completion. Robots, retained holds and longer Retry-After remain effective;
normal identifying user agent, TLS and session proxy are preserved. Publication
runs for this source are serialized; do not overlap a local source test with
remote runs.

First failure creates no source folder. After success, fetch/parse/validation
failure preserves last-good data and the success timestamp, recording sanitized
failure metadata when possible. Atomic, non-forced source-scoped commits preserve
sibling updates and refuse to overwrite newer concurrent data of this same source.

## Bounded child-sitemap recovery

During independent QA, one complete source test failed child-sitemap validation
with invalid/external locations. The failing XML was not retained, so its exact
cause is unknown. One authorized diagnostic at the identical endpoint then
returned valid XML with all 918 locations on the reviewed HTTPS source origin.
This does not prove which values were invalid or establish an IP/proxy cause.

The runtime permits one same-endpoint re-retrieval only after invalid/malformed
child XML metadata, delayed at least 30 seconds. Ordinary publisher completion
spacing stays at least 12.2 seconds; a longer shared Retry-After deadline still
wins. Both attempts must pass complete strict XML/origin and reviewed
funding/policy inventory validation.
A repeated invalid result fails closed. Valid changed funding/policy inventory,
HTTP refusal and HTML/XML challenge documents fail immediately without this
retry. Foreign/internal locations are never accepted or fetched. Diagnostics
contain counts and up to three scheme/host classes only, without userinfo, paths,
queries, full XML or claimed original failure cause.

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
access; restrictive rate and delay directives remain effective. The modern
publisher protocol preserves all known legacy restrictions and
explicit unknown ancestry; it does not create permission or erase holds.
Existing disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **08:47 UTC** (`47 8 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

### Pagination spacing

Inventory attempts wait at least 30 seconds after previous inventory physical
completion, including redirects and retries. Exact inventory roles are the
scholarship entry, home, study-options, institutions, news, events, study-types
and both sitemap documents. Privacy, tuition/application guidance, PhD,
masters, exchange and summer article details use normal physical spacing;
literal robots is not inventory. A longer retained page gap still wins. The
complete original fourteen-page/frontier, record parsing and publication are
preserved; no URL-prefix shortcut, first-known ID or page truncation is added.

## Workflow concurrency

`youthopps-dk-study-in-denmark-publisher-v1` serializes runs of this source. Up
to 100 pending runs are retained (`queue: max`); active runs are not cancelled
(`cancel-in-progress: false`). Unrelated publisher families may collect and
publish in parallel. Existing source-only atomic publication rebases on
unrelated repository updates, uses up to three publication attempts, and never
force-overwrites newer data.

## Publication error diagnostics

Failed GitHub publication reports retain the HTTP method, a recognized API
route without its query, status and bounded attempt count. If checking the
remote outcome also fails, both failure contexts are retained. Diagnostics do
not include credentials, headers, response bodies or signed URLs. The existing
three-attempt limit, current-head and source-pair conflict checks, atomic writes
and successful collection/publication behavior are unchanged. This diagnostic
maintenance does not establish the underlying cause of older generic failures.

## Source display name

Published metadata uses `display_name` = **Danish Ministry of Science, Higher Education and Digital Affairs** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Bounded publication error categories

GitHub publication failures retain the known route, HTTP status and bounded
attempt count. A bounded JSON error view emits only fixed known message/code
labels; arbitrary bodies, headers, credentials, URLs and query values are never
copied into diagnostics. The non-fast-forward label requires the exact known
GitHub message on an HTTP 422 PATCH of the main reference; HTTP 422 alone does
not establish a conflict. Malformed, ambiguous or unknown errors remain
unclassified. These diagnostics do not prove the cause of historical failures.

Collection, source fields, access holds, pacing, the existing three publication
attempts, source-pair checks and non-forced atomic writes are unchanged by those
diagnostic categories. Those categories alone add no retry delay, workflow
activation or publication test.

## Bounded publication-conflict retries

Hosted publication proves the exact current job, run attempt, source workflow,
matching head/workflow SHA, main branch, assigned runner and UTC start before
data-source access. A fresh GitHub Date maps the existing 30-minute job bound
to one conservative monotonic deadline; retries cannot renew it. The pinned
App token is minted after job start and expires after one hour, so no token
renewal is needed. Missing or inconsistent proof fails closed.

Every guarded publication call and the current-job proof call on the reviewed
Ubuntu/Python path has a total alarm guard of at most 30 seconds, plus a
remaining-time socket timeout, including its bounded body read. Existing or
unsupported timers stop before transport. Writes and retry waits stop 60
seconds before the job deadline, final outcome reads stop 30 seconds before
it, leaving a cleanup/export allowance. These publication reserves do not
guarantee export after an overlong collection, runner death or an
uninterruptible native call; the existing job timeout remains the outer bound.
No API call receives a fresh deadline.

Only an actual, classified non-fast-forward reference response can retry,
after checking that the desired outcome has not landed and this source pair is
still unchanged. The first two retries add 1–2 and 2–4 seconds after the
ordinary GitHub pacing gate, before reserving the actual request start, within
the existing three attempts and original write deadline. Authentication,
non-CAS and unclassified failures stop without another write attempt. Terminal
publication errors latch a per-process write stop, including later
failure-metadata fallback; bounded read-only outcome checks remain available.
Source-pair changes stay protected; reference writes keep force:false. Source
collection, fields, pacing, schedule and the 30-minute job cap are unchanged.
Validation uses inert external controls; no source fetch, GitHub test write or
production invocation is claimed.


### Earlier received-publisher-429 maintenance

A received publisher HTTP 429 now retains the original valid `Retry-After`
MAX and source-local persistence before rejecting the response without reading
its body. A response or pacing-state cleanup error after that status is known
remains nonretryable, rather than entering the ordinary connection retry.
The default `api.github.com` publication response path is unchanged. Normal
responses, the existing two-attempt connection bound, discovery, records, REP,
pacing limits, state schema, deadlines and schedules are unchanged.

This is a narrow error-path correction, not a modern pacing migration. It
does not add adaptive gap doubling, a minimum exponential 1,800-second hold,
pending ownership or hosted owned-state continuity. Existing storage limits
and unlogged historical access remain; a failed persistence operation cannot
be described as a durably retained hold. Validation uses bounded private
ordinary controls and exact normal-function AST comparison. No new publisher
request or genuine native run is claimed for this maintenance change.

That earlier maintenance retained the original local host JSON, lock and fsync
behavior, without adding hosted owned-state handoff. The modern implementation
below supersedes that transport and continuity boundary.


## Modern durable pacing: offline implementation, not access approval

Issue #327 adds a source-local schema-3 publisher journal, pending policy and
physical request identities, exact completion accounting and source-owned
hosted artifacts. Every physical attempt reserves pending state before wire;
all header/body/REP decisions and resulting restrictions must be durable before
matching settlement. One outer policy owner also covers the unchanged complete
reader and source-policy validation, including bounded child XML recovery.
Actual content 401/403/451 and genuine visible challenges retain scoped holds.
Ordinary 429 is a timed restriction: before ANY body read, persist its count,
MAX embargo of at least 1,800 seconds (even with a shorter valid Retry-After),
and double BOTH CURRENT physical/page gaps. Longer or stronger limits remain.
Then explicitly close before entering its response context, and stop without
reading that body or starting another publisher request. Any close failure
stays pending/sticky; failed persistence preserves its primary exception while
attempting guarded close. Hidden or unrelated page chrome, invalid Retry-After
alone and ordinary timed 429 do not invent an access hold.

Verified literal robots HTTP 4xx except 429 is REP-unavailable; it does not
clear valid known Disallow or stronger delay. Robots 5xx, TLS/DNS errors and
timeouts are unreachable: stop or retain valid applicable cached constraints,
never treat that as unrestricted access. Current YouthOppsBot-specific rules,
else wildcard, intersect actual legacy Youthopp-specific rules where present.
Longest matching rule and Allow ties apply; selected finite decimal numeric
limits combine by MAX. Applicable unsupported numeric policy stays pending.
Cached decisions and redirects retain their actual target/policy provenance.

The original two-attempt/four-hop source bounds remain. Ordinary recovery now
requires a typed temporary connection failure inside an actual opener with no
response. TLS, storage, received HTTP and partial-body failures cannot become
ordinary retries. The original XML-only child recovery still gets one same-
endpoint re-read after at least 30 seconds; HTTP/challenge/substantive policy
changes do not gain it. User-Agent, HTTPS/proxy and five-MB limits remain.

All reservation/restriction/completion or unassessed-calculation failures are
sticky for the process. Durable unsettled, missing/empty/corrupt mature state
refuses fresh-process access and cannot be healed by an older healthy artifact.
The locked retained-RW journal binds the original parent, inode, generation and
collection authority; cleanup acts only on verified owned descriptors and
preserves primary errors and unrelated objects. A torn in-place journal fails
closed rather than providing an atomic availability guarantee. Opportunity
publication remains atomic and source-scoped.

The old directory is `dk-study-in-denmark-pacing-{uid}` under the configured
temporary root. Its normalized publisher host JSON itself is flocked; GitHub
has its own separate host bucket. ROOT inspected the original and modern
namespaces read-only; both were absent,
which does not establish zero historical restrictions. Both historical rate
and policy unknown flags remain true. The modern family is
`youthopps-dk-study-in-denmark-publisher-v1`. ROOT approved the finite LOCAL
boundary and all 27 exact prior run/attempt/job pins. At that LOCAL binding
stage the HOSTED initial transition remained None; that approval alone did not
release a native run or publication.
Every authenticated prior attempt contributes its own complete job inventory,
including older attempts of reruns. An exact run-ID pin matches only its own
attempt/head; additional attempts use explicit `run_id:attempt` keys, with
normalized duplicates refused. A full job digest binds every finite pin.
Both LOCAL and HOSTED access recheck the complete restored wrappers and exact
attempt/job proofs after startup quiet and before the first publisher opener.
All other nonterminal publishers, including queued ones, refuse access. A
new wrapper, changed job/attempt/head or changed workflow mode fails closed.
Later local and hosted runs require their newest exact-owned pacing artifact
and merge every stronger local/maintenance limit. No generic missing-artifact
fallback, old reset or silent hold clearance is allowed.

The existing 1,800-second job and original GitHub six-second/Retry-After
transport, exact current-job proof, 30-second per-call timer, jitter, three
classified CAS attempts and write/read cutoffs are retained. New internal
collection/whole allocations are 1,200/1,740 seconds within that SAME job;
restoration up to 180, initial snapshot up to 120, publication/failure reserves
180/180 and export 30 consume one nonrenewing deadline, never add to it.
Restoration precedes initial data-source snapshot; persistent failure ownership
begins before fallback reads. Existing publication alarms are clamped, not
competed with by an enclosing timer. These are new allocations, not measured
collection fit. App token creation/lifetime and the 08:47 UTC cron are
unchanged.

The actual workflow has a mandatory four-key maintenance packet on BOTH first
and later hosted paths plus exact-attempt artifact export/readiness. Its public
evidence and state remained null during initial offline QA, so that stage was
not production-ready. The original sole live test remains unchanged. That
implementation stage established no publisher request, actual namespace,
genuine native collection, fresh source facts or production success. Complete
native source clauses, raw/filtered/actual-expired/valid-empty consumer cases
and observed constraints then required separate ROOT release and independent
evidence. Older seven-record metadata was not new body provenance.


## Approved LOCAL continuity boundary

[ROOT approval](https://github.com/YouthOpps/data-pipeline/issues/327#issuecomment-6213730922)
binds workflow `378390319`, all 27 authenticated exact attempts and their full
job inventories, and a six-key LOCAL transition. All 27 actual job-completion
upperbounds are retained as conservative timing observations; they are not 27
measured publisher requests. No prior publisher starts were recovered from
the absent legacy directory. The full pin digest is
`36230108096442d22f8648d60d2e8ec8e0ca3a72e4ca17745a08752c756470be`.

The prospective schema-3 state has a 12.2-second physical floor, 30-second
inventory floor, and a separate observation-plus-60-second quiet guard. Job
completion upperbounds also conservatively bound completion fields. Both
unknown histories remain true. The initial false pending flag, null owners
and zero new-transition strikes do not prove historical settlement, an absent
old hold or a lifetime zero count. LOCAL initialization still verifies actual
absence and complete fresh metadata; any changed namespace or history stops.
The newest approved prior run is `38763419182`, attempt 1. Later mature runs
require exact newest-owned continuity, not this finite missing-state bridge.

The original test and workflow, all runtime algorithms, and the external
observer were unchanged by that LOCAL literal binding. At that stage, no
original native test or publisher request had run for the candidate. Actual
source facts, graph/expiry/current-consumer qualification, dependency binding
and a separate ROOT original-native release then remained required. That LOCAL
boundary did not approve HOSTED publication.


## Historical ROOT-approved HOSTED transition (#327)

[ROOT approval](https://github.com/YouthOpps/data-pipeline/issues/327#issuecomment-6214619603)
binds the six-key HOSTED publisher-absent transition. It preserves all 95
reviewed timing observations without age folding, both unknown histories, and
the actual settled flight/request identities. The prospective HOSTED MAX has
compact NO-LF SHA-256
`a99f07b096fad88ebe26be5542e16dcdf1e3c09d07f8d84f559da6007f9ee413`.
LOCAL inode authority is not transferred and the approved LOCAL marker remains
unchanged. The original native retained 17 responses and seven current records;
this literal binding performs no new collection or native run.

[Supplemental workflow approval](https://github.com/YouthOpps/data-pipeline/issues/327#issuecomment-6214649525)
binds the required four-key maintenance environment packet to that same
evidence URL and exact 95-observation state. That historical environment-packet
transition is superseded by issue401: the current source accepts only the exact
actual owned-state restoration and keeps the new native MAX handoff OFF until
independent live review. It cannot fall back to that earlier transition.
Other workflow settings and the original test remain unchanged.


## Received-response failures (#343)

A received publisher response must enter, finish its bounded body read, and
close successfully before it can return data or permit a retry or redirect.
A response entry, body, or close failure stops this process before another
publisher opener. A body error remains the primary cause when closing also
fails. Healthy responses, original pre-response retry bounds, complete
collection, and publication transport remain unchanged. HTTP 429 still stops
before reading its body and retains the existing adaptive spacing and
cooldown. For a known HTTP 429, header constraints are saved before response
entry can fail; a failed entry or close remains distinct from a healthy
timed stop.

Response failures also latch the existing source failure guard; completion
must not settle a failed response or clear its unresolved owner. This repair
does not replace the source's existing journal schema or restoration rules.

External inert controls exercise the actual transport and callers without
publisher access. They do not establish a new complete live collection,
production publication, or a cause for any historical publisher failure.

### Hosted job observation failures

Before publisher-state restoration, the exact current run identity remains
mandatory. A queued, requested, waiting or pending run is observed at most four
times with two-second gaps using fresh GitHub metadata. Every observation must
retain the expected source, workflow, run, attempt and commit identity; terminal
or unknown statuses fail immediately. Existing execution and job-start deadlines
are never extended. Job metadata is still validated exactly once; this change
does not add retries to the separate publication deadline proof. The bounded
run observation tolerates transient status propagation without claiming
that the historical failed responses were captured or proven stale.

Deadline-proof failures identify the rejected validation stage without logging
credentials or response bodies. Missing newest pacing artifacts still fail
closed; this change does not recover an earlier artifact, reset request history,
clear publisher holds or certify production recovery. See issue #358.

## Issue401 continuity recovery

The last owned production state is run39128750508/1, artifact12137342762,
a 646-byte ZIP with SHA256
`864face5ba6a31748b137c15b7e4f4e48ad3a851e8dc48465dbeb2a9011e045e`.
The complete 59-run history and 29 exact subsequent artifactless failures were
reviewed against full job logs and immutable source/workflow code. Three job
proof failures occur before restoration; 26 newest-artifact errors occur before
publisher initialization. The historical metadata subcondition remains unknown.
These finite reviewed facts are source-bound pins, not a duration heuristic.
The initial reviewed MAX also retains all 95 timing observations and every
stronger constraint from the original workflow maintenance packet, plus the
four retained starts in the actual latest owner: 99 known timing observations,
not a count of physical publisher requests. The original workflow MAX has
canonical SHA256 `a99f07b096fad88ebe26be5542e16dcdf1e3c09d07f8d84f559da6007f9ee413`.
Its obsolete environment packet is removed; historical no-access workflow
proof and the new fixed producer workflow have separate immutable blob pins.
Their log digests remain immutable review evidence; healthy future runs do not
need to download expired historical logs. Changed jobs, heads, code, workflow,
artifacts or missing ancestry stop restoration. No generic latest-success
fallback exists.

Only that exact original seven-key owner may migrate. Subsequent artifacts bind
repository, run, attempt, source, producer head, actual adapter digest, complete
state digest and state in a nine-key envelope. Restoration selects the newest
authenticated actual owner and preserves stronger MAX, pending ownership,
retained holds and unknown history. Administrative gap completion bounds can
increase not-before/observation bounds; they never become physical receipts.
The source-committed full-native production handoff remains OFF pending a new
complete native collection and independent review. Environment bootstrap or
maintenance values cannot approve it.

Local collection requires an existing safe family namespace, stable lock and
original journal generation before any metadata read. Missing mature state is
never reconstructed. A separately reviewed one-use initializer may admit the
exact actual owner to this machine; a sibling claim survives directory loss.
Hosted fresh state still requires authenticated restored ownership. Startup
waits60 real monotonic seconds, independent of wall-clock changes, and checks
that floor immediately before each publisher opener. Only an attempt1 failed
job strictly shorter than 58 seconds, with exact current immutable adapter and
fixed workflow plus complete zero-artifact/sole-job proof, can establish a
future pre-access failure. Reruns and unproved gaps cannot use that exception.

All Retry-After fields preserve their maximum supported restriction. Received
429 status constraints double the CURRENT physical/page spacing and persist
the strike/fallback before header/body failures. Content refusals retain holds
before response entry or unsupported header assessment. Incomplete bodies, closure failures,
positive numeric overflow and unsupported REP representations retain the
pending owner and sticky access gate. Robots 200 requires supported plaintext without tag-like HTML/XML markup;
mixed date/numeric Retry-After fields remain pending rather than trusting a
permissively parsed date prefix;
valid fractional publisher delays remain stronger constraints. Source and
publication alarms repeat cancellation while response cleanup unwinds, so a
slow close cannot consume unlimited lifecycle headroom after the first alarm.
This strengthens transport without changing the original source graph,
identifiers, expiry semantics, source factual summaries, test or daily cron.

## Reviewed catalog deferral and local continuity

A recognized event-purpose/award review or changed application/degree-context
fingerprint still fails the refresh and preserves the previous publication.
When the exact outer policy owner has a clean assessed physical receipt, no
unsettled response, no retained refusal, healthy descriptors and successful lock
release, that narrowly typed catalog deferral can finish its transport journal.
Other parse errors, body/close failures, pending requests, commit failures and
changed journal ownership retain the existing sticky failure protections.

The first issue #401 native attempt failed on a current MSc information meeting;
its original failure and all 17 responses/86 journal witnesses are retained.
Offline review of those complete inputs also identified two changed general
application/degree context fingerprints. Their admission and degree information
was reviewed without changing the seven funding summaries or inferring award
deadlines. That replay is not a successful native test. ROOT then accepted one finite
administrator repair of the same failed inode, retaining both old claims, all
constraints and 133 distinct historical/reservation/actual-start observations.
The separately authorized original native2 test passed with seven raw/current
records, 17 physical responses and 87 journal witnesses; its complete inputs and
current consumer were independently verified. The first native remains failed.
A mature missing or invalid journal still cannot self-bootstrap.

A healthy retained cooldown or known guard that cannot fit the remaining phase
defers before reserving an owner or opening a request. The typed deferral is
raised only after the retained journal generation and lock exit are verified;
the exact healthy bytes remain eligible for owned export. Pending/refused state,
exhausted strikes, generation changes and lock failures remain hard failures.

## Hosted producer handoff

[Accepted native2 evidence](https://github.com/YouthOpps/data-pipeline/issues/401#issuecomment-6952200367)
binds the exact source, original test, observer, complete receipts and healthy
final state. The separate
[final producer approval](https://github.com/YouthOpps/data-pipeline/issues/401#issuecomment-6954162466)
is committed in `_HOSTED_HANDOFF_DECISION`; the matching workflow job's explicit
boolean gate is enabled. The source pins the reviewed active workflow blob,
separately from the old historical maintenance workflow. Workflow enablement,
merge and production verification belong to a separate maintainer.

The reviewed 3,750-byte native MAX retains 167 known timing observations: 99 old
observations plus 17 journal reservations and 17 actual wire starts from each
native attempt. These are 34 actual physical requests across two attempts, not
167 physical requests. All numeric constraints, both unknown-history flags and
original failed witnesses remain represented. The exact original 646-byte owned
archive accepts only its seven-key legacy envelope. Successor producers require
nine-key source/head/adapter/state digest provenance and the full native floor;
a missing stronger constraint or observation fails closed.

The exact legacy bootstrap may adopt the reviewed native lifecycle. Newer owned
state keeps its own lifecycle even when its clock values are older than the seed.
Pending requests and actual refusals remain pending/refused. Every hosted journal
save reapplies the reviewed MAX before writing, including after ordinary rolling
window pruning; first-owner export reapplies it as well. A later missing owned
artifact never falls back to the legacy archive or to the native seed alone.

A received 429 first durably records its new strike, every representable doubling
of the current physical/page intervals and the minimum 1,800-second embargo.
Only then does it calculate exponential stronger constraints, retaining each
representable MAX independently. An unsupported value leaves the response
unassessed and the owner pending; it cannot discard already known constraints
or admit another request after restart.

Combined Retry-After syntax may still require review, but every recognizable
complete HTTP-date and numeric component is assessed and its positive MAX saved
before that refusal. A known-status failure before response entry still invokes
bounded response close, preserving the primary error and all pending constraints
even when close itself fails or exceeds the operation deadline.

HTTP dates accept the complete IMF-fixdate, RFC850 and asctime forms, including
asctime's space-padded single-digit day. UTC is implied only by that exact
asctime form; arbitrary naive dates and email-parser prefixes are not accepted.
RFC850 two-digit years use the HTTP 50-year interpretation. All three forms are
recognized independently in combined fields before preserving positive MAX.

## First automatic production failure and bounded repair

The first automatic run after PR #412, `44128201202/1`, failed before publication
proof entry and before any publisher request. Its 70-second job duration alone
does not prove no access: the exact immutable source, job, workflow, full log
digest and traceback establish that restoration completed and the entry-anchored
30-second proof phase rejected entry before `publication_window` or `run_body`.
The original native2 PASS and first production FAIL remain separate outcomes.

The publication job proof now runs before restoration, within its original
entry-anchored budget. All existing run/job deadlines and downstream collection,
publication, failure and export reserves remain unchanged. Healthy settled export and workflow-output signaling
track their own exceptions. An inherited caller error neither poisons an
otherwise completed artifact nor hides a descriptor close failure at the output
boundary. Genuine export I/O, ownership, generation,
close and output-signal failures still deny artifact readiness.

Only this exact additional failed owner is eligible for a finite no-access
exception, with its own immutable active-workflow binding; the original 29 pins
keep their old workflow binding. The separate
[finite recovery approval](https://github.com/YouthOpps/data-pipeline/issues/401#issuecomment-6956101679)
is committed in `_PUBLICATION_FAILURE_RECOVERY_EVIDENCE`. Its only administrative
MAX extension is job-end plus 120 seconds in `not_before`, with the job-end
observation.
The 167 native timing observations, original `f0cf…` native floor, unknown flags,
request identities and actual completion receipts are retained. No physical
request, reservation, receipt, strike or rate change is invented. An unknown newer
missing owner never falls back to the old archive.

Private integration exercises the actual `main --publish`, original job proof,
restoration, phase wrappers, run body and first export with inert publication
callbacks and virtual 30.001/62/179-second restoration. It reproduces the original
failure and checks healthy-error export plus real write/close/generation/signal
fault denial. These are offline controls, not a new native or production run.

## Failed policy evidence retention

A policy failure now attempts to retain its exact schema-validated failed RAM
snapshot in a bounded GitHub job-log envelope after the original journal
invalidation, or after verifying the original retained pending owner. Failed
invalidation prevents logging. The envelope binds the run, attempt, source revision and state
digest. It preserves pending ownership, MAX limits, holds and unknown-history
flags without claiming that the snapshot was durably committed or that response
assessment completed. The strict state schema contains timing and transaction
identifiers, not publisher response bodies, headers, URLs or credentials.

This review-only evidence is not accepted by normal state restoration. A log
write failure does not interrupt the original invalidation or reopen access.
Healthy collection, expiry filtering, publication and owned artifact export are
unchanged. This is prospective diagnostic custody for issue #554, not recovery
of the missing December 3 state: full original response inputs and decisive
assessment evidence are still required where they were not retained. The source
must remain failed until an independently supported continuity resolution and
successful normal publication and live indexing exist.

## State handoff after interruption (#365)

The authenticated run listing supplies each latest attempt. Older attempts
still require their own metadata. Every attempt retains exact job validation
and the closing inventory check. Historical transition pins are unchanged.

An interruption in the hosted setup before collection emits a bounded
`publisher_preflight_interrupted` line in the job log with the run, attempt,
workflow, source digest, revision and observation time. Independent review
must verify the full job and artifact history before using this evidence.
The log cannot replace an owned journal or clear earlier access restrictions.

If an upload fails, Actions retries only the very same attempt's file and
artifact name once. It never overwrites an existing artifact. A failed
collection still fails the job. No old snapshot is used as a new allowance.

## December 25, 2026 request history

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one new production history after [run 51619320057](https://github.com/YouthOpps/data-pipeline/actions/runs/51619320057).
The 24 subsequent failed runs since [run 46822260377](https://github.com/YouthOpps/data-pipeline/actions/runs/46822260377)
have no complete request history. Their responses remain unknown. The first
main push or manual refresh checks the exact run sequence, jobs and missing
terminal archive before reading ZIP 15577260521 as a restrictive floor.
It preserves the original owner, known starts, limits, denials, rate history
and any active backoff.

Existing startup spacing and publisher policy checks still apply. Later
attempts use their own production history. A new missing archive cannot
repeat this transition. Collection, expiry and atomic publication are unchanged.

The hosted scanner checks all 100 frozen workflow records by run ID, attempt,
revision and conclusion. It reads the boundary jobs and every later attempt
individually. The full digest is mandatory at cutover. Once a later producer
exists, its ordinary owned archive is required. Old records may then expire
without retaining their jobs or ZIPs. A new attempt on an old run still blocks.
The original 30 administrative job pins and timing bounds remain active.

### Inventory review on 25 December

[Issue #659](https://github.com/YouthOpps/data-pipeline/issues/659) extends
the boundary once for [failed run 51767498211](https://github.com/YouthOpps/data-pipeline/actions/runs/51767498211/job/160036817797).
The producer checks the exact failed job, code, missing archive and both
December boundaries before restoring the original archive. Later runs must
restore their own authenticated predecessors.

The news inventory changed. The failure log records a completed physical
request and the outstanding policy owner `cfb496c10fa381096e3cdd9d899279fe`.
The original [2 December ZIP](https://github.com/YouthOpps/data-pipeline/actions/runs/46822260377)
and the log contain 171 observations each with 167 in common. Startup verifies
the logged state digest and keeps all 175 distinct starts, the final physical
receipt and the strongest known limits. The unacknowledged policy owner stays
in historical evidence. The latest authenticated policy lifecycle is unchanged.

A news mismatch still fails the refresh. It can retain a journal only after
the full policy and request checks succeed, the physical receipt belongs to
the current flight and both original locks remain healthy.

No content change is accepted automatically. Previous published data remains
available when the source needs editorial review.
