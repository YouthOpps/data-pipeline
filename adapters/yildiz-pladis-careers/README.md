# Yıldız Holding / pladis public careers

> **Paused:** [fetch-yildiz-pladis-careers](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-yildiz-pladis-careers.yml) remains paused under [#540](https://github.com/YouthOpps/data-pipeline/issues/540). Resume only after publisher-supported access and a reviewed complete collection plan. Earlier test commands and run evidence describe historical revisions.

The [#850](https://github.com/YouthOpps/data-pipeline/issues/850) publication path
requires the shared retention helper from #846. After complete reconciliation,
it preserves JR identities and first-seen timestamps and counts every published
record. Previously published vacancies with actual deadlines remain as expired
for six calendar months after expiry. Failed scans preserve the last good data.

Under [#1002](https://github.com/YouthOpps/data-pipeline/issues/1002), a
confirmed unavailable JR posting retains its original deadline. If the prior
record lacked a deadline, the collector uses the verified `validThrough`.
Unseen and undated closures are excluded. A complete empty inventory still
passes prior dated history through the shared retention policy.

The collector retries a settled HTTP 408 or 5xx once with the same pacing.
It continues independent details after an unreadable entry or a repeated
transient detail failure. Any unresolved gap prevents publication. A pending
transaction, access refusal, challenge or quota stop ends collection immediately.

Development issue: https://github.com/YouthOpps/data-pipeline/issues/379.
Independent review accepted the complete native evidence and qualified defensive
and hosted-readiness changes. The exact native-final hosted handoff is activated
under https://github.com/YouthOpps/data-pipeline/issues/379#issuecomment-6947045123.
Production begins only after maintainer merge; no production run is claimed here.
The retained-origin decision is
https://github.com/YouthOpps/data-pipeline/issues/379#issuecomment-6942223770.
The initial native failure and subsequent bounded research remain preserved.
The independently authorized third attempt completed the original full native
test: fresh robots, opening sitemap, all 100 advertised details and closing
sitemap; 103 HTTP-200 responses and 412 durable journal witnesses. Its 15 output
records passed the actual website consumer. Full captures, all claims and final
pacing state remain retained; no subsequent source request has been made.

Independent material review then found two classification omissions: an explicit
zero-to-two-year applicant requirement and a junior title. The updated classifier
replays all 100 genuine documents to 17 valid raw/current consumer records. This
is offline correction evidence, not a native pass of the changed classifier.
The subsequently reviewed fourth original full native completed successfully:
103 HTTP-200 responses, all 100 current advertised detail documents, 412 durable
journal witnesses and 17 raw/current records through the actual website consumer.
Its source, full RAM capture, exact final state and all four claims remain
retained. Claims are never reset or deleted; no further collection is authorized.

## Source and factual scope

The official public Workday site is
https://pladis.wd3.myworkdayjobs.com/pladis_Careers. Its robots file explicitly
allows this site and advertises its `siteMap.xml`. The observed sitemap contains
100 unique public detail URLs. This is an observed count, not a truncation cap or
a guarantee about future inventories. Every advertised detail must be read;
a second sitemap fetch must reconcile the complete inventory. No documented
change feed or update-order guarantee establishes safe incremental collection.

One source covers this shared tenant, preserving each actual hiring employer.
Observed employers include İzsal A.Ş.–Yıldız Tech, Koninklijke Verkade NV and FMC.
The separate Godiva site is excluded. No guessed API, authentication, application
submission, copied full description or publisher image is used. Minimal factual
summaries link back to each original vacancy. Public visibility is not a blanket
reuse licence or legal clearance.

Explicit internship/apprenticeship, graduate/trainee and junior/Jr titles establish
youth classification. Applicant-requirement sections also qualify when they
explicitly admit zero-to-one/two years of experience, require no previous
experience, or welcome recent/new graduates. Company history, staff training,
mentoring duties and negated eligibility do not establish candidate eligibility.
Senior, lead, manager, supervisor, head and director titles remain excluded.
A requirement for some prior experience alone (including one year or a one-to-three
year range) does not establish this explicit entry-level scope. No native ID is
allowlisted. Other experienced vacancies and generic talent pools remain excluded.
Native JobPosting IDs produce stable `yildiz-pladis-careers-JR…` identifiers.
Conflicting duplicate native IDs stop collection; URL suffixes do not silently
change actual native identity. Nationality, pay and eligibility are not inferred.
Missing deadlines remain unknown. A timezone-qualified deadline uses its exact
instant; an unqualified date is conservatively retained through the final
possible local end of that date (UTC−12). Complete successful refresh validates
the complete inventory before reconciling expiry and preserving existing first-seen
timestamps. Failure preserves last-good publication. The activated hosted handoff
retains the exact independently reviewed final-native state and constraints.

## Retained corporate refusal and scoped proposal

Research completed 15 physical starts under the shared family
`research-yildiz-pladis`. The exact current 1,061-byte held journal is retained by digest
`a9d3c5bf2d02207ec5b7ed96334ad8c8f4c2ab173d3604b8b13634e8c97704cd`.
This is the file after append-only explanatory `hold_evidence`, `research_only`
and `native_adapter_acceptance` metadata was added. The physical history,
completion, pending/block, pacing/backoff and unknown-history values were not
changed. Raw bytes from immediately before that metadata addition were not
separately saved; no byte-identical instantaneous-failure snapshot is claimed.
The final actual content request to
https://www.pladisglobal.com/working-pladis returned HTTP 403 with visible
CloudFront “Request blocked”; body SHA-256:
`3cdc549d2ae80cc100900700437f14d0e7e6ea00121ddcd8f41add02e6919a33`.
That entire corporate origin and its apex alias remain denied. The proposed
migration admits only previously observed, distinct public Workday service
routes; it does not retry or retrieve the refused corporate material.

The first two raw response bodies were lost during a research decoder correction:
Yıldız robots HTTP 200 and pladis corporate robots HTTP 403. Their statuses and
request starts are documented in tool history, not claimed as complete retained
raw captures. The corrected 13 later responses remain in private RAM evidence.
The helper refused every uncached request after any unresolved block; its full
sequence and final captured content 403 establish the single content-hold
transition. Unknown historical provenance remains unknown; no fresh allowance
is created. The exact source and independent scope decision must be reviewed
before enabling any further request.

Yıldız corporate terms state: “It is forbidden to make changes to, copy, lease,
lend, transmit, or publish the content of this website.” This is a corporate-site
clause, not evidence of a global Workday automation ban or permission. The actual
Workday samples contain preferred-recruitment-supplier terms for submitting CVs
and paying recruitment fees; this index does neither. The samples say “For our
Privacy policy please click here” as plain text, without a linked static privacy
document in the retained HTML. Its contents have not been reviewed or invented.

## Runtime status

The draft retains original journal bytes, all original starts, MAX restrictions,
unknown history, the corporate block and separately appended future refusal
events. New content denials are persisted before body reads and remain global
across process restart. The physical budget is at least 12.2 seconds after
completion, at most five starts per rolling minute; sitemap inventory attempts
also retain a separate 30-second completion gap. Received 429 doubles both
current gaps and persists its exponential embargo before reading a bounded
response body. A visible challenge adds a separate retained global event;
body/framing/closure failures keep the pending transaction unresolved. Only
404 and 410 indicate missing robots rules. HTTP 401, 403, 451 and verified
challenges stop access. A missing detail (404 or 410) is obsolete only when
the closing sitemap drops it and all other entries reconcile exactly.

The initial local transport has a nonrenewable 50-minute collection deadline,
including startup quiet, physical pacing and inventory guards. The sole native
main thread uses a one-shot real-time alarm set to the remaining absolute budget,
so a slowly trickling response cannot extend collection through repeated idle
socket timeouts. Deadline interruption retains the unresolved pending state.
Cancellation has a separate 250-millisecond grace to interrupt a stuck response
close; this never grants additional collection time. The alarm is then removed
before durable finalization, and any interrupted request remains held across
restart. An already active unrelated process alarm is rejected.

The observed
100-detail inventory needs roughly 25 minutes at normal response latency.
Growth or stronger backoff that cannot fit causes an incomplete-refresh failure;
no record-count cap, shorter gap or deadline extension permits partial acceptance.
Waits loop after early wakeups, and the actual opener boundary independently
rechecks monotonic startup and all applicable spacing floors. Cached robots
assessment owns a durable pending transaction before `can_fetch` runs. Conflicting
length headers and length/transfer-encoding ambiguity fail closed. The Linux
private journal verifies its original exclusive `flock` through kernel descriptor
lock information on every authority check; inode identity alone is insufficient.

Local execution requires independently reviewed machine-bound state installation and
actual GitHub evidence that this exact source workflow is absent or disabled,
with no hosted history requiring restoration. Coordination is checked again
after startup quiet before the first publisher request. Existing hosted history
currently fails closed. Runtime never creates a missing journal or state directory
from older research bytes. A separately installed private directory under
`/workspace/work` holds the approved transition. Before publisher access, runtime
creates a durable one-shot native claim which is never automatically removed.
A later process refuses that claim even if a failed completion left parseable
settled JSON. A later native or hosted handoff needs independent review of this
attempt's exact retained state. Original 15 starts remain retained; newer starts
outside the rolling window may be compacted without changing pending state,
events, embargoes, intervals or unknown history.

Hosted artifact restoration, final owned-state export,
publication and the daily Action require independent review before activation.

The native command is `python -B test_adapter.py`, with a read-only
`GITHUB_TOKEN` and no `DATA_SOURCE_TOKEN`. The retained one-shot claim currently prevents any unreviewed
repeat collection. Inert private
controls are not the native test and do not establish current full inventory.

The private native observer keeps full raw and filtered records in RAM. It runs
the actual website consumer with an in-memory data-file boundary and verifies
exact identifier/source sets for both stages, including a valid filtered-empty
result. Readiness controls reject wrong input/metadata sources and bind the
reviewed consumer commit plus data module and discovery dependency digests.
No complete record payload is written to a temporary data file by that observer.

## Missing employer and Dutch internship facts

A real active `Marketing Stagiair` JobPosting has an empty
`hiringOrganization.name`. The index keeps `organization: null` and explicitly
states that the hiring employer was not specified in the vacancy metadata; it
does not assign the portal brand as the employer. Its real description identifies
a third- or fourth-year university/HBO student placement. Dutch Stagiair,
Stagiaire, Stagiair(e), the publisher-observed spelling Stagair, and Stage titles require explicit student/placement facts;
word boundaries and senior/head/internal-role exclusions prevent broad matches.
All 29 complete detail documents from the failed attempt replay successfully
offline, including the four resulting factual records through the actual
website consumer. This replay is not a successful full native collection.

Any local continuation must match the exact prior state, immutable original
claim, original outcome and fixed target manifest, retain every prior constraint,
and create a distinct exclusive claim. Missing/changed claims, unresolved
requests, new refusal events, changed family or generation, a different purpose,
and repeated invocation fail closed. The old claim is never removed or cleared.

The remaining-detail research completed with 72 HTTP-200 responses (robots and
71 job details), 288 raw journal witnesses and no new refusal event. All 100
unique captured detail URLs equal the original sitemap inventory. The extra
`Trade Marketing Stagair` record explicitly describes a student placement;
its title spelling is handled without broadening generic stage-manager or
internal/senior-role matches. Every later local attempt retains both prior
claims and binds the latest exact state. Disabled continuation cannot fall back
to initial collection against a noninitial state, even if an old marker is lost.

## Hosted continuity and publication

The daily Action is scheduled for 06:23 UTC, with manual dispatch and pushes to
main affecting only this adapter or workflow. It serializes the original
`research-yildiz-pladis` family without cancelling an active attempt. Only the
source App token can write `YouthOpps/data-source`; workflow metadata uses the
read-only Actions token. The sole application command is
`python -B adapters/yildiz-pladis-careers/adapter.py --publish`.

The source duplicates the established owned-artifact protocol locally. Complete
workflow/run/attempt/job inventories authenticate the current execution and order
previous attempts by actual job completion. A new runner restores the newest
owned ZIP artifact, validating repository, run, attempt, source, head, immutable
adapter code, API ZIP digest, canonical state digest and retained refusal state.
Missing, malformed, expired or ambiguous newest artifacts never select an older
state. An artifactless attempt can be crossed only when its sole failed job was
attempt 1, finished in less than 58 seconds, has a complete empty artifact
inventory, and ran byte-identical current source and the fixed reviewed workflow.
This proves that the actual 60-second monotonic prewire guard could not have
completed. Unknown history or a later rerun remains restrictive.

An explicit public maintainer handoff binds the exact final native state as the
first hosted generation and as a retained MAX lower bound in every subsequent
restoration. It does not reset unknown history, original denial, newly observed
refusals or unresolved requests. Every request still passes the original scoped
transport. New 429 responses persist increased gaps/embargoes before reading and
assessing the response body. New access refusals remain global barriers.

The runner creates a private exclusive flock journal from authenticated remote
state. The artifact export pins its original parent and file descriptors,
acknowledges fsync/readback and enables upload only after success. An export error
invalidates only its verified owned inode and disables upload. Valid pending or
held states are exported as restrictive evidence; they never authorize the next
run. A lost or interrupted journal cannot export an old settled snapshot.

Collection has its nonrenewable 50-minute hard deadline and cancellation guard;
the hosted lifecycle is bounded to 55 minutes, with at least two minutes reserved
from collection for finalization/publication. The 60-minute job includes setup
and artifact upload. This fits the one-hour publication token lifetime. Neither
a longer embargo nor a growing inventory truncates coverage: exhaustion fails
without replacing last-good data.

Publication updates only this source's data/metadata pair through a non-forced
atomic Git commit. A conflict rereads the branch and retries only when this
source's pair is unchanged; another source's updates are retained. Ambiguous
writes are verified before any retry. First-run failure creates no published
files. After first success, failure preserves data and the previous success time,
recording sanitized failure metadata when it can be atomically saved. Successful
refresh validates the reconciled inventory before applying the shared retention
window. The success message counts the final dataset, including retained history.

The fourth local native continuation was separately reviewed and consumed once.
It bound the third native's exact final state and all three immutable prior claims,
then exclusively created `local-attempt-4`; it cannot run again. Its reserved RAM observer binds before collection,
reports bounded progress, and withholds incomplete capture endpoints until the
original test, consumer checks and final journal capture have completed. A new
initializer, state reset or automatic retake is prohibited.

## Bounded coordination and verified infrastructure

Nested publisher/coordination operations share only the exact live owned alarm
handler and timer. They retain the earliest fixed deadline without renewing it on
nested exit; unrelated or replaced process timers are rejected. A timeout marks
all active participants interrupted and preserves the original pending journal.
Only the root alarm scope restores the process timer after bounded cancellation.
Local initial coordination starts after fixing the collection lifecycle deadline;
its complete API sequence and each first-access recheck have a separate fixed
maximum 120-second phase, including body reads and response closure.

Authenticated artifact redirects may target only GitHub's supported signed
`*.blob.core.windows.net` or `*.actions.githubusercontent.com` storage. The actual
infrastructure HTTP boundary enforces the same restriction and sends no token to
storage. Corporate, Workday and arbitrary public-looking destinations are rejected
before a destination request, so artifact handling cannot bypass retained source
refusals or publisher pacing.

A robots HTTP-200 response must be supported plain-text REP, with valid known
syntax and properly grouped path/rate directives. Genuine empty and comment-only
REP documents are valid. HTML, error prose, malformed/orphan directives and
unsupported pacing syntax remain unresolved, with durable pending retained;
they are never interpreted as a verified unrestricted policy. HTTP-4xx robots
handling and new content/human-challenge refusals retain their existing rules.

## Qualified defensive-path correction after native4

All 103 actual native4 responses had no Retry-After field. A subsequent inert
negative control found that an unrepresentably large positive value could be
ignored. The corrected defensive branch first persists known HTTP429 doubled
current interval/page-gap/strike/embargo or a known content refusal, then processes
every repeated Retry-After field. Supported seconds and HTTP dates contribute
their durable maximum in either order. An unrepresentable positive value preserves
pending even when another field is valid; all other known field constraints are
still retained before stopping without body processing. Body/close failures also
retain pending and deny a fresh restart. This correction is separately reviewed
against actual transport controls; it is not misrepresented as another live run.

## Positively unstarted queued siblings

A newer queued sibling is excluded from completed publisher ancestry only after
authenticating the current in-progress sole collect job. The sibling must be
attempt 1, created strictly after the current job started, with exact canonical
repository/head-repository/main/workflow identity, complete zero-job and
zero-artifact inventories, and immutable source/workflow bytes identical to the
current reviewed implementation and shared-family concurrency definition. Only
`queued` is supported; `waiting`, older entries, reruns, ambiguous or missing
metadata, different code and any existing job/output remain restrictive.

The queued identity snapshot is revalidated after startup quiet before the first
source opener; job appearance, removal, identity/code/workflow change or a changed
completed-owner history stops collection. A queued sibling supplies no state,
completion timestamp or pacing receipt. In particular, GitHub can populate
`run_started_at` for an actually jobless queued run, so that field is not used as
proof of publisher execution. The observed IBM queued metadata established only
API shape; it grants no access or history exception to this Workday source.

### First production failure diagnostics

Automatic run `44077427023` failed before its first source publication. Its
verified owned artifact `14325167809` retains state digest
`39d0a7f13d0f30d13b614cb65eebb9a41f21e36090bff0902b0c8b2498deb870`:
settled pending flag, no additional refusal events, and all original restrictions.
No data or failure metadata pair existed. The original generic error concealed
the collection exception; these facts do not establish a particular HTTP or
parsing cause. This artifact, rather than the older local native state, remains
the authoritative hosted continuation input.

Failures now emit one bounded JSON diagnostic to stderr even before the first
successful publication. It identifies the phase, exception class, authored
validation message, and (when a source request exists) native job ID, URL digest,
actual HTTP status and bounded response-body digest. External exception messages,
raw bodies, URLs, authorization values and signed artifact links are withheld.
Failed refresh metadata uses the same safe error details when last-good data
exists. No partial first snapshot is published; the original exception still
fails the job and the owned pacing export runs unchanged. Diagnostics add no
requests, retries, state reset or continuation exception.


## Current workflow visibility

Issue #520 addresses a GitHub history listing that temporarily omitted the
already authenticated current run. Hosted preparation makes at most three
complete inventory observations before processing exact attempts. Persistent
absence still fails. Each observation re-reads the entire listing, and malformed
or truncated pages still fail immediately. The normal exact-attempt checks,
quiet-floor proof, owned artifact selection, history fence and all publisher
restrictions continue to apply.


## December 3 security challenge and restrictive custody

The complete hosted native test in [run
47180620437](https://github.com/YouthOpps/data-pipeline/actions/runs/47180620437)
failed on its first physical request, the Workday robots endpoint. The complete
closed HTTP 429 response carried `cf-mitigated: challenge` and primary visible
“Security Check” content. It is an actual access protection, not merely an
elapsed rate-limit embargo. The previous visible-text patterns missed it. There
were no subsequent publisher requests and this is **not** a passing collection
test.

The narrowed detector requires that response header and visible body text
together. Hidden/script/template/navigation/footer text, a title-only phrase,
or the phrase without the challenge header do not establish this new case.
Existing refusal patterns remain effective. A matching refusal is persisted
before response settlement; the ordinary 429 backoff is still saved before
reading the response body.

A finite handoff authenticates failed QA run `47180620437`, attempt 1, exact
head `53cc99a2aa7d77f4e3f19f2d5cf447f67e7eb8d3`, its collection job and
executing-source digest. The actual owned artifact `15762818675` has ZIP
SHA-256 `30e5ecc28059ef0f8c74bee315810b75072aa0f9ee96849f5a459466c7e72d46`; the
complete original state remains embedded unchanged and hash-bound as
`79361d55f00688002d86a873bb0249666dc7f81f3a28afd2050f8e8605bb332d`. The
separately retained encrypted capture `15762708770` has ZIP SHA-256
`2b9c24f80c12f89dca1f210e2e569837d7faa7045b984722cd394b0230960768`. Independent
inspection binds the complete challenge body SHA-256
`d01ace1a9b64e30f73eecdb9aa982f3fb8506779357f0ab9224657cbac39dcc3` to that
actual response; no raw response bodies, cookies or client identifiers are
included here.

The handoff preserves all original corporate-denial evidence, unknown history,
actual starts/completions, pending barriers and MAX values. It adds one
`visible_refusal` event for the actual Workday robots response at its recorded
completion. The retained 195.2-second physical interval, 480-second inventory
gap, four strikes and embargo through December 3 23:04:35 UTC are not reduced.
The new event prevents further publisher access even after that time. It is
never interpreted as permission to retry, use another identity or retrieve an
equivalent route.

First normal custody requires the exact previous normal owner, authenticated
current QA evidence and non-overlapping chronology. The temporary QA workflow
must be retired and its complete run inventory must contain only the exact
reviewed first attempt; a rerun or additional QA attempt fails closed. These
checks repeat after evidence restoration. Missing, expired or
modified evidence fails closed. A genuine normal owned successor containing the
exact refusal preserves the complete reviewed floor by MAX/event/history union
without perpetually depending on expiring QA artifacts. No original pending
state is cleared. This guard/custody change does not recover current
collection, claim successful publication or complete issue #540. The
prospective long-runtime/App-token changes remain separate and unaccepted for
complete collection.

When a sitemap location is rejected, its one-based XML entry position and
SHA-256 of the stripped UTF-8 location are included with the validation reason.
A reviewer can compare these with a separately authorized inventory capture.
The candidate location is never requested by the rejection handler. The full
URL and publisher content stay out of logs and public failure metadata.
