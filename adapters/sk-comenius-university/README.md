# Comenius University — FMFI public opportunities

> **Current execution:** run [fetch-sk-comenius-university](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-sk-comenius-university.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone standard-library adapter covers the Faculty of Mathematics,
Physics and Informatics (FMFI) public current funding, mobility, educational
and job navigation. The assigned source is the [extraordinary scholarship
call](https://zona.fmph.uniba.sk/detail-novinky/back_to_page/fmfi-uk-zona/article/vyzva-na-podavanie-ziadosti-o-jednorazove-mimoriadne-stipendium-call-for-applications-for-ex-9/).
Coverage does not extend to all Comenius faculties, generic news archives or
all historical grants. Source-specific documentation belongs here; the
repository root README is unchanged.

## Public access and factual reuse

All 39 runtime inputs are literal public routes on `zona.fmph.uniba.sk`.
Its [robots file](https://zona.fmph.uniba.sk/robots.txt) contains the unknown
field `~User-agent: *`, with no valid agent groups or disallow rules. Ignoring
that field under the robots standard permits public fetching; it is not an
open-content licence. University copyright and linked privacy notices are
not permission claims. Summaries are brief original factual descriptions,
with attribution, not copied publisher prose, images or applicant documents.

University-root and `fmph.uniba.sk` robots returned HTTP400 during research;
no content on those hosts, alternate host or repaired guessed route was
used. Their unavailable policy/material destinations limit coverage.
The current scholarship PDF is actually linked on the permitted zona host;
its URL was not rewritten from a denied host.

The own FMFI job notice supplies independent factual evidence. The external
[Growni terms](https://growni.sk/vop), section IV, restrict its content to
personal use, so no Growni content or derived-only fields enter collection.
No SAIA, ministry, ticket platform, MSForms, login or applicant-form HTTP is
performed. SAIA remains the named administrator of the NSP notice. Public
application destinations are links only; no contact or submission occurs.

## Finite inventory and exclusions

The 15 identities are eight distinct standing mechanisms in the current
[June2025 scholarship code](https://zona.fmph.uniba.sk/fileadmin/fmfi/fakulta/legislativa/Stipendijny_poriadok_FMFI_UK_uplne_znenie_jun2025.pdf),
the actual 2026/27 extraordinary call, one October2026 NSP call covering both
mobility directions, the expressly expired 2025/26 SMS edition, an SMT
placement overview, the STEM teaching job, a public educational science
talk, and a limited tuition-reduction recommendation overview.

Standing mechanisms are social, field, merit, exceptional achievement,
pregnancy, own-source one-off, social support and doctoral funding. They
are programme overviews with unknown status and no absolute deadline,
not invented open application rounds. Article12 is the actual call's
mechanism, not another award. Recognition routes in Articles15–17 belong
to Article11. The repayable loan, sports support lacking essential delegated
conditions, and hypothetical corporate contracts are excluded.

The dedicated student opportunity page has three cards; the doctoral page
repeats NSP and the talk. Aliases deduplicate. Dedicated mobility navigation
excludes the 2022 graduate call, teacher referral/old selected-person notice
and incoming registration administration. All eleven staff-grant indexes
are read: ten cards on pages0–9 and seven on page10, exactly107, with a
literal terminal101–107of107. Historic2016–25 details are outside the stated
current-edition boundary. The two 2026-labelled VEGA/KEGA details contradict
their older body years/deadlines and lack current official corroboration;
they are excluded rather than repaired with invented dates.

Each successful collection checks the complete 39-input whitelist. HTML
fingerprints bind visible facts and literal anchor/link destinations,
including canonical aliases, materials and pagination. On the three known
student/scholarship/doctoral hubs only, strictly identified rolling widgets
repeat monthly-calendar events. Exact observed alias, full-title and display
text mappings prove each omitted duplicate against its unique retained
monthly counterpart; removal of these duplicates is harmless. The whole
monthly calendar and all nonduplicate facts/links remain guarded. A shared
election URL with a different voting-stage title is retained, not treated
as a duplicate. Unknown entries, missing counterparts or altered widget
structure fail closed. Robots and PDF bytes are bound exactly. Changed facts, links, missing material or access
refusals fail safely for reviewed updates, rather than produce replacement
clones. These conservative guards can also reject benign publisher changes.

IDs use the source slug and stable reviewed mechanism/call/offer keys.
Original Slovak/bilingual titles are preserved; formal code article headings
use PDF page anchors. English factual summaries stay within600 UTF16 units.
All passport arrays remain empty: residence and affiliation are not
citizenship. FMFI study benefits and the actual Slovak job/talk have SK
hosts; mixed/outgoing mobility and unspecified funded activities have no
inferred host countries. Publisher SK never establishes a destination.

## Dates, benefits and material uncertainty

Only three records have absolute date-only application cutoffs: October18,
2026 extraordinary call; October31,2026 NSP; February15,2025 expired SMS.
The own calendar's23:59 and NSP's16:00 have no stated timezone, so neither
becomes fabricated UTC. Status on a date-only closing day is unknown.
Publication wall-clocks, award/payment months and the October16 science
talk's18:00 event time are not application deadlines. The announced
April30,2027 NSP round is not another normalized record.

EUR10,000 is the presumed whole extraordinary-call budget, not a personal
award. NSP amounts/durations and travel payment are not guaranteed; the
incoming original acceptance-letter procedure prevents claiming every step
is exclusively online. SMS's EUR674/606 rates and four funded months belong
to2025/26, with partial/zero grants. SMT's2023 rates/current central terms
are unverified; year-round application and previous-spring selection text
conflict. The job pays **from** EUR25/hour and is flexible part-time
October2026–May2027. The public science talk is free but needs registration.

Standing summaries retain means-testing, residence/protection routes,
cohort rankings/ECTS and automatic versus discretionary awards. Field
funded categories/allocation are unknown; the visible incompatible-award
clause conflicts with a deletion footnote. Merit October15 applies only
to the external-bachelor first-master exception and wrongly names the field
award; it is not universal. Pregnancy support starts27 weeks **before
expected delivery**, with residence/no statutory pregnancy-benefit conditions.
Doctoral grades6/7 are tariffs, not euro amounts; normal duration/no prior
PhD and defence/end/overrun/48th-stipend/interruption limits remain explicit.

Tuition coverage is only the current faculty recommendation table: conditional
ground-specific25–100% cost reductions, dean recommendation/rector decision,
not cash or automatically added percentages. The70% threshold concerns
annual tuition, not income. The current amendment10 label links instead to
amendment9; the actual2026/27 fee annex does not prove complete current rules.
Neither the older15-day process nor comprehensive statutory entitlement
conditions are asserted as current. This limitation remains in the record.

## Durable controls and publication

Controls are deliberately duplicated locally, without cross-adapter imports.
The shared `youthopps-uniba-publisher-v1` budget/collector lock retains all
research/test/production starts, at least six seconds apart and at most ten
in a rolling minute, including robots, redirects and the single HTTP503
retry after thirty seconds. HTTP401/403/429 stop collection; Retry-After
embargo persists, malformed backoff blocks access. Proxy, CA and TLS trust
are inherited. Sanitized diagnostics omit signed URLs, headers and secrets.

Production uses serialized family concurrency and complete actual repository/
main run history, including failed/cancelled attempts. IDs are validated
before filtering; only count drift allows at most three rescans. The newest
completed attempt requires its exact bounded inert `uniba-pacing-state-N`
ZIP/JSON artifact, with schema/repository/source/run/attempt/digest binding.
Restoration merges maximum embargo, blocked OR and last ten unique starts,
plus a sixty-second startup margin. No active family run may overlap.
First-family bootstrap is allowed only after complete history proves no
completed family run; it never repairs missing/expired newest state.
Hard cancellation/runner loss can prevent artifact export; recovery then
requires separate reviewed evidence. Timing state never contains records.

The workflow mints a restricted publication token immediately before the
sole command, with a30-minute workflow limit. A true main-thread POSIX alarm
bounds the process to1290 seconds: operational work ends by1260, reserving
30 for trusted export. Prepublication900/publication180/failure180 phases
are clipped to the original absolute deadline, including blocked reads,
backoff, parsing and output between phases. No alarm renewal/JIT crypto.
CAS may time out before all attempts; failure has its own clipped reserve.
Finally export preserves the original result/error and releases locks.

Only `datas/sk-comenius-university/{data,metadata}.json` is published through
atomic source-scoped Git-tree commits/nonforce CAS. Validate the complete
previous own pair before failure writes. Reconcile uncertain exact-pair
writes before failure metadata; never overwrite newer own data. First
failure creates no folder; subsequent safe failure preserves last-good
data/success stamp. Invalid/foreign prior pairs do not authorize writes.
Collection-end checked timestamps follow all retrieval and validation.

Run the one real nonpublishing test, retaining complete JSON only in memory:


It performs one collection, validates all retrieved records and emits actual complete JSON.
It receives no publication credentials. Production is separate, after
maintainer merge through the own filtered push, manual dispatch or schedule:

```sh
python -B adapters/sk-comenius-university/adapter.py --publish
```

Author/static/live tests do not prove deployed publication. Maintainer
source/site Actions and complete consumer verification remain required.

## Expired-record cleanup

The three absolute application cutoffs remain date-only. The publisher's
unstated-zone wall clocks do not become inferred UTC deadlines. Event and
payment dates never authorize removal.

After a complete nonempty retrieval passes validation, the successful refresh
removes records with verified past application deadlines before preparing the
single atomic data/metadata publication. The next dataset fully replaces the
old dataset; old records are never merged back, including expired old IDs
still returned by the publisher. Status, record age, absence from a response
and missing or ambiguous deadlines do not establish expiry.

For a supported date-only closing without a documented timezone, UTC-12 is
used only as a conservative global certainty bound, not an inferred publisher
timezone: retain the record throughout its possible local closing day, and
remove it only once that date has ended everywhere. Aware timestamps are
retained at the exact cutoff and removed afterwards.

If every validated retrieved record has expired, publish an empty data array
and success metadata atomically, with record_count zero. An empty or invalid
upstream collection still fails. Later runs accept this valid empty prior
pair; failures preserve it and its last-success timestamp, updating only safe
failure metadata. No cleanup write precedes successful collection, and no
other source's files are touched. The live test remains a complete raw
nonpublishing collection; production publication is reviewed statically.

## Reviewed source change on 14 October 2026

The three current student, doctoral and scholarship hubs changed their rolling
upcoming-event widgets as earlier seminars and the election stage passed.
Every currently omitted rolling entry was compared with a unique retained
monthly-calendar entry by its complete title, literal publisher alias and
shown text. The exact three maps and complete hub fingerprints were refreshed
after reading all current hub facts and links; none of the monthly facts,
nonduplicate entries, application details, material inputs or required 39-input
frontier was removed. Scholarship means-testing, residence/protection routes,
merit rankings/ECTS and the qualified October 15 exception remain as documented.
The reviewed finite 15-identity source partition remains unchanged; general
research/news announcements and academic staff recruitment outside the named
STEM teaching offer remain outside this bounded inventory. No fingerprint
failure is suppressed; future unreviewed changes still fail safely.

The complete 39-input frontier was then retrieved under the existing request
budget. Seven further changed HTML inputs were reviewed before refreshing exact
guards: the extraordinary call entry, STEM job, NSP notice, public ESET talk,
VEGA/KEGA notices and sitemap. The actual scholarship remains the 2026/27
bachelor/master call closing October 18 with a whole-call EUR 10,000 presumed
budget, not an individual award. NSP still closes October 31, with the
incoming original-letter delivery requirement. The STEM offer remains from
EUR 25/hour and October 2026–May 2027; the October 16 talk is free but requires
registration, and its event time is not an application deadline. VEGA/KEGA's
conflicting historic body years/dates still exclude them. Current sitemap
routes retain the same bounded programme frontier. All 15 profile facts and
required 39 routes remain unchanged; material PDF and other unmodified guards
retain their existing exact fingerprints. No content or access refusal is skipped.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the advertised
product token. Applicable current and legacy product groups must both permit
access; restrictive rate and delay directives remain effective. Native
pacing, backoff and durable budget identities remain unchanged. Existing
disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **01:13 UTC** (`13 1 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

The current collector has no paginated inventory to delay. Its existing request
pacing and publisher restrictions remain in force; this source changes only its
daily automation schedule.

## Workflow concurrency

`youthopps-uniba-publisher-v1` serializes runs of this source. Up to 100 pending
runs are retained (`queue: max`); active runs are not cancelled
(`cancel-in-progress: false`). Unrelated publisher families may collect and
publish in parallel. Existing source-only atomic publication rebases on
unrelated repository updates, uses up to three publication attempts, and never
force-overwrites newer data.

## Source display name

Published metadata uses `display_name` = **Comenius University** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.



## Journal ownership maintenance (#295)


Journal reads and commits retain the genuine current read/write file descriptor
under the original flock authority. Parent, current pathname, acquired
identities and observed generations are checked before use, publisher opening
and owned export. Writes serialize in memory, then truncate/fsync and fully
write/read back that original inode. A changed object is preserved and access
stops; no stale pathname is reopened for destructive cleanup.

IO failures latch independently of existing transport flags. Diagnostic state
copies are best effort after the latch. Journal, lock, collection, artifact
writer/readback, output and parent descriptors retain acquisition identity
through cleanup. Both independent lifetime releases are attempted; a primary
error is preserved and a healthy close failure cannot return a healthy owned
export. Genuine verified incoming-state restoration is the only new-journal
initialization authority. Missing mature state is not an empty-state reset.

In-place interruption can sacrifice availability: empty or partial mature state
stops. Advisory locks and observed identity/generation checks are not filesystem
CAS or arbitrary same-user authentication. Existing schemas have no new durable
pending barrier; total persistence plus invalidation failure across restart
remains separate #273 work.

Original facts, IDs, graph, parser, dates, expiry, metadata, publication,
retry/redirect/REP/status interpretation, actual holds, schema, seeds, approval
markers, timing floors, caps, tests and workflow remain unchanged. This is
conditional IO maintenance, not pacing modernization, access approval or hold
recovery.

The source workflow remains disabled. Existing restrictions, refusal states and
exact reviewed recovery fingerprints remain binding; this maintenance authorizes
no publisher requests or production recovery.

No complete original successful native/independent full-record chain is
established by this maintenance. Existing published counts or production success
do not replace that missing evidence, and no original raw-RAM availability or
replay is invented.

The current immutable published pair was absent at data11536bfa. Absence is not
a valid empty source result or successful consumer/native proof. No dataset was
fabricated or published.

Validation is limited to bounded ordinary private
entry/restore/request/export/lifecycle and original retry/redirect/legacy cases,
plus whole-source protected business-AST and original envelope/literal
comparison. No advanced descriptor campaign, publisher/native request, actual
journal operation, ZIP download or workflow action is performed by the author.
Independent exact-revision review is required before delivery. Refs #295. Issue
#295 remains open.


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
