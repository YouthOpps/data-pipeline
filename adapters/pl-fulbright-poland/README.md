# Fulbright Poland

> **Current execution:** run [fetch-pl-fulbright-poland](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pl-fulbright-poland.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Collect the Polish-U.S. Fulbright Commission's current programme inventory from
[programmes to the USA](https://fulbright.edu.pl/stypendia-do-usa/) and
[Americans in Poland](https://fulbright.edu.pl/amerykanie-w-polsce/), including
the linked own-publisher programme pages and named partner awards. The assigned
[Junior Research source](https://fulbright.edu.pl/junior-research/) remains the
record source identity. This is programme/call coverage, not a news archive or a
worldwide Fulbright catalogue.

## Access, licence and attribution

The previously reviewed public [robots policy](https://fulbright.edu.pl/robots.txt)
permitted these routes; `/wp-admin/` remained excluded. This migration makes no
new access claim before its separately approved original live test. Each live collection checks robots and
each redirect before following it. No application portal, authentication,
CAPTCHA, PDF, form submission or restricted route is needed.

The publisher footer states that, unless otherwise marked, website contents
are available under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/).
Collection checks that the licence statement remains present. Attribute the
Polish-U.S. Fulbright Commission, link the original programme and licence, and
use the output noncommercially under that licence. This adapter supplies factual
metadata and its own short summaries. It does not reproduce full explanatory
articles, images or third-party content. Linked US Scholar partner titles and
programme facts come from the Commission's own inventory; the external partner
pages are original destination links, not an externally crawled dataset or a
claim that their full content shares this licence. No permission request was
submitted. Published source metadata includes `license`, `license_url`, original
Commission attribution, and `changes` identifying factual selection,
normalization and YouthOpps-written summaries, so recipients receive the
licence and modification indication alongside the source records.

## Complete programme inventory and distinctions

The previously reviewed inventory contained 29 programme/call records; this
is historical coverage evidence, not a fixed current record or HTTP count:

- Fourteen own-publisher detail pages (18 records after the five named
  Schuman variants replace their parent overview): Graduate Student, Notre Dame LL.M,
  Junior Research, Stanford Research, Polish Scholar, Polish Studies, STEM
  Impact, Scholar-in-Residence, outgoing Schuman, BioLAB, TopMinds, and the
  institutional ETA, Specialist and Inter-Country calls.
- Five incoming individual programme sections: US Scholar, US Student, English
  Teaching Assistant, Specialist and US-citizen Schuman.
- Six explicitly named US Scholar partner awards at Polish host institutions.
  These are real separately named programmes, not clones of funded places.

The general US Scholar programme remains distinct from its named partner
awards, as published by the Commission. Incoming individual ETA/Specialist
opportunities and Polish host-institution applications have different applicants
and original section/detail links. Institutional ETA, Specialist, Inter-Country and Scholar-in-Residence use
`kind=institutional-grant`; they are not direct student applications. A US
university submits Scholar-in-Residence requests; Polish nominee recruitment
occurs conditionally if the administrator asks the Commission for candidates.
No current individual nomination call is claimed. Incoming undated programmes,
named partner programmes, TopMinds and the five Schuman variants use
`kind=programme-overview`; current dated rounds retain `kind=opportunity`. BioLAB is one
internship programme across four host institutions. Counts of scholarships,
visits and host places never produce additional records.

Discovery uses the two official inventories' actual linked programme paths.
Programme URLs are normalized to the reviewed canonical own detail paths;
`graduate-student-award` navigation aliases do not produce duplicates. The
reviewed Program TopMinds navigation links topminds.pl; its substantive local
Commission explanation is requested through `/topminds/`, which redirects to
the historical canonical `/topminds-2025/`, without external crawling. Its
programme information is retained as an overview; no 2026 recruitment round is
invented.
Each
programme page's current title and conditions are read independently. There is
no programme-list pagination on these inventories. News, previous results,
webinars, alumni stories, fundraising, application systems, language duplicates
and the global US awards search are excluded. Incoming programme and six partner
facts are already substantive on the Commission's page, so no external global
catalogue crawl is performed. Unknown dates do not remove real programmes.

As researched on 8 October 2026, six calls are open, four are closed, and nineteen
have unresolved yearless/undated calendars. These are observations, not stored
records or fixed expected status counts. All programme data is retrieved live.
The public outgoing overview still says STEM closes 31 October, while the actual
2027–28 STEM programme page explicitly says **30 October 2026 at 15:00 Polish
time**. The current detailed programme notice is authoritative; the adapter does
not copy the stale overview date. Graduate/LL.M/Polish Scholar remain genuine
2027–28 expired calls; planned 2028–29 recruitment is not invented as a new call.

## Dates, eligibility and identity

Explicit Polish closing day/month/year is preserved as `YYYY-MM-DD` when no
clock is given, such as the institutional Specialist deadline, 8 January 2027.
A stated clock with “Polish time” uses `Europe/Warsaw` for that actual date:
13 October 2026 at 15:00 becomes 13:00 UTC, while 30 October at 15:00 becomes
14:00 UTC after the seasonal offset changes. BioLAB's 1 February 2027 at 15:00
also becomes 14:00 UTC. No midnight or end-of-day cutoff is invented. Complete
current notices take precedence over older FAQ/calendar text. Date-only records
are unresolved on the closing day; explicit closed notices remain expired.

Yearless annual windows in Schuman and Inter-Country and the yearless TopMinds
October deadline retain null deadlines and unknown status. A linked historical
edition is not treated as a dated current call. Scholar-in-Residence has real
programme/eligibility facts but delegates dates to its administrator; its dated
status remains unknown.

Polish or US citizenship requirements are separated from physical host country,
institutional affiliation, residence and work/visa authorization. Polish
citizenship is required where the detail actually says so; dual Polish-US
citizenship and US permanent residence exclusions are preserved in the summary.
BioLAB explicitly does not require Polish citizenship, but excludes US citizens
and US permanent residents. Applicants must maintain active Polish
master's/doctoral student status; non-Polish applicants must additionally have
completed a bachelor's degree in Poland. Institutional host calls
do not gain a citizenship restriction. Four named outgoing Schuman variants require EU citizenship, represented by
the 27 EU country codes. The separate NATO Security Studies variant requires
NATO citizenship and a PhD; US citizenship/dual-US citizenship and US permanent
residency are excluded. Its eligibility therefore lists 31 NATO countries
without the US. Each actual named variant has its original heading anchor.
Innovation explicitly describes research in one or two EU states, so no
specific host-country list is invented; US-citizen Schuman research in
the EU has no specific host-country list, so none is invented. TopMinds' Polish
institution/student description does not establish a citizenship restriction.

Stable identifiers use the first 24 SHA-256 hexadecimal characters of
`pl-fulbright-poland|<programme URL>`. US Scholar programme facts preserve PhD/terminal degree and 3–10 months. US
Student requires a bachelor's degree before the grant, before PhD, and a host
invitation letter; ETA requires a bachelor's, before PhD, and explicitly needs
no invitation letter.

Incoming sections use stable original
publisher anchors; partner awards retain their original individually linked
URLs. Award capacity, order, deadlines and academic-cycle title changes do not
change identity. Source URLs in classification evidence provide provenance.

## Test, schedule and publication

```sh
python -B adapters/pl-fulbright-poland/adapter.py --publish
```

The only test performs real non-publishing collection, validates all records,
and prints the complete JSON list to stdout; diagnostics go to stderr. It uses
no mocks, fixtures, output files or publication credentials. The matching
workflow publishes on its own adapter/workflow changes merged to `main`, manual
dispatch, and once daily at 21:30 UTC, with repository/main guards and a source
App token. Its sole application command executes this adapter with `--publish`.
Production Actions are not implementation tests.

Publisher robots, pages, redirects and retries share at least 12.2 seconds
from response completion to the next physical start and at most five starts
per rolling minute. Each physical exchange of the two inventory roots also
waits 30 seconds after the previous inventory exchange completes; programme
details remain on the physical floor. Stricter applicable REP and retained
`Retry-After` constraints dominate. A 429 increases both CURRENT gaps, retains
an exponential cooldown of at least 30 minutes, and stops the collection;
its state is saved before the bounded response body is read. A genuine access
refusal or human-verification challenge separately retains an access hold.
Malformed timing alone does not invent a hold.

An owned pending transaction spans every physical request and all body,
licence and REP assessment, including cached target-policy decisions. Failed
assessment or persistence remains unresolved across process restarts; older
owned state cannot clear it. Original normal typed pre-response connection
retries remain bounded to two attempts. Response/body, TLS, storage and policy
failures are not healthy retries. The original default GitHub transport keeps
its six-second starts, ten-start rolling allowance and Retry-After behavior;
it does not share the publisher's new physical interval.

LOCAL collection requires the exact workflow manually paused before state
initialization and again after startup quiet, before its first publisher wire.
Both LOCAL and hosted modes read complete exact-attempt history and restore
the newest source/head/code/state-bound owned artifact; missing mature state
fails closed. The separately approved finite legacy transition retains unknown
historical access and 429 ancestry. An absent old namespace is not zero history
or a fresh allowance. The modern publisher namespace is separate from the
preserved default GitHub host files. The LOCAL migration literal is bound to the separately reviewed
[initial boundary](https://github.com/YouthOpps/data-pipeline/issues/293#issuecomment-6207427595).
The hosted marker is separately bound to the later
[full native MAX approval](https://github.com/YouthOpps/data-pipeline/issues/293#issuecomment-6207729527).
Neither literal activates a workflow or establishes a hosted publication result.

Success atomically replaces only
`datas/pl-fulbright-poland/{data,metadata}.json`. Later failures preserve last-good
records and the success timestamp, recording failure metadata when safe.
First-run failure creates no published source folder. Failure to persist status
is explicitly reported. The source README is local; root README is unchanged.

## Expired-record cleanup

A refresh first retrieves and validates the complete nonempty publisher inventory.
Only then are records with a verified past `deadline` removed from the next
source snapshot, including expired identities from the previous publication.
The existing full replacement does not merge old records back into the result.
Date-only deadlines remain eligible through their full closing UTC calendar
date; no publisher end-of-day clock or timezone is invented.
Explicit timezone-aware timestamps expire strictly after the stated instant;
missing deadlines remain eligible; unresolved publisher dates stay null.
Invalid normalized deadlines fail validation and preserve last-good data. Status, record age and
absence from a response are not expiry evidence. Publisher inventory coverage
continues to be checked before filtering.

The refreshed subset and success metadata are published atomically within this
source. If every validated record has expired, success publishes an empty array;
an empty raw retrieval still fails validation. Previously published empty arrays
are valid snapshots. Retrieval, parsing, validation and publication failures
preserve last-good data and its success timestamp; safe failure metadata may
be updated. The sole live test remains non-publishing and verifies the complete
raw inventory. Cleanup and failure boundaries are checked separately without
production execution.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the advertised
product token. Applicable current and legacy product groups must both permit
access. Each current identity selects its explicit policy or wildcard fallback;
an explicit legacy group adds its restrictions without displacing that current
policy. Applicable finite decimal delays and request rates remain effective;
unsupported selected numeric policy leaves assessment unresolved. Unrelated
bots' malformed timing is not applied. Publisher pacing and durable state are
updated as described above; source identity and default GitHub behavior remain
preserved. Existing disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **21:30 UTC** (`30 21 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

The two inventory roots have no supported continuation pages, but both are
listing requests and receive the separate inventory-completion guard. Current
root navigation must still account for every supported programme path; a new
programme route requires coverage review rather than silent truncation. No
complete publisher delta/removal signal is established, so a complete supported
refresh remains necessary. The daily schedule itself is unchanged.

## Workflow concurrency

`youthopps-pl-fulbright-poland-publisher-v1` serializes runs of this source. Up
to 100 pending runs are retained (`queue: max`); active runs are not cancelled
(`cancel-in-progress: false`). Unrelated publisher families may collect and
publish in parallel. Existing source-only atomic publication rebases on
unrelated repository updates, uses up to three publication attempts, and never
force-overwrites newer data.

## Source display name

Published metadata uses `display_name` = **Fulbright Poland** for the visible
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
Source-pair changes stay protected; reference writes keep force:false. Those
publication-conflict safeguards alone do not change source collection,
fields, pacing, schedule or the 30-minute job cap. The pacing migration below
has its own separately described scope.
Validation uses inert external controls; no source fetch, GitHub test write or
production invocation is claimed.


## Migration boundaries and finite admission

The original workflow job remains 30 minutes. The prior adapter had no whole
source collection timer; this migration introduces stricter 1,200-second source
IO/wait admission and 1,740-second whole admission, frozen once before history
restoration and the data-source snapshot. Publication and failure reporting each
have a bounded 180-second owner, with 60 seconds for export and 120 seconds of
coordination margin. Actual current-job proof may only tighten these bounds.
These are admission limits and bounded calls, not a claim of hard total parser
wall time or a guarantee that every possible redirect/retry/REP delay fits.
No inventory is truncated or cap raised to force success.

The original publication guard retains its own bounded HTTP alarms. No outer
permanent SIGALRM competes with it. The failure owner begins before any fallback
snapshot, and original atomic three-attempt CAS checks, token identity/window,
last-good preservation and safe failure metadata remain in force. A transient
snapshot failure still exports trusted publisher state. Attempt-owned uploads
contain only inert pacing state, never records, responses or credentials.

Only genuine new namespaces may initialize the explicitly reviewed legacy MAX.
Original/current locked descriptor identity is checked around IO and before
publisher access. Cleanup does not close a reused foreign descriptor or mutate
a stronger replacement generation. Artifact output is safely invalidated before
fallible signal/unlink cleanup; close failures are sticky and preserve a primary
exception. Private controls remain outside the delivered tree. No source
requests, original native test or production Action are part of offline work.

The one original native test at `7eef97a4` passed and emitted all 29 records
from 18 genuine physical responses. Its external observer then failed because
it passed a string to the unchanged datetime expiry API; that failure receipt
is preserved. A separately authorized offline supplement used the correct
datetime contract on all actual retained inputs, reproducing all 29 records
and their fields, with 23 current records, with the actual six expired records yielding an empty subset.
No source request or native test was repeated.

The actual Specialist notice states 8 January 2027 without a clock or timezone;
ETA likewise supplies only 31 January 2026. The original Warsaw date-only
helpers could remove a record during the closing UTC day. The
[reviewed pure correction](https://github.com/YouthOpps/data-pipeline/issues/293#issuecomment-6207613896)
uses UTC calendar status and expiry for date-only values. All eight explicitly
supported zoned instants, 19 null dates, normalized fields and full graph stay
unchanged. The correction is an offline projection of the complete actual
retained inputs, not a second live native claim.


The reviewed production state preserves all 100 known timing observations,
including 28 historical job-completion upper bounds and actual reservation,
opener, wire and response-completion observations from the sole native. These
are not 100 physical requests: the native made 18. All 104 actual save snapshots
and 34 assessed pending transactions were reviewed; historical access and 429
uncertainty remain explicit. Pending false follows those successful settlement
chains rather than blindly discarding historical pending states. The stronger
receipt/final-observation quiet bound is retained. Production and website
verification remain separate maintainer steps; no author dispatch is made.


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


## Exact journal generation authority — issue #295

A validated complete read now acknowledges the original journal descriptor,
pinned parent, metadata generation and all accepted bytes. Every later read,
write, final publisher prewire check and healthy lifecycle close must still
match that acknowledgement. Only this process's fully written, fsynced and
read-back commit advances it. An unseen same-inode replacement, including a
stronger hold or pending state, stops the run without overwriting its bytes.
The existing 16 KiB reader bound, Boolean pending schema, RAM/remote MAX merge,
reviewed legacy boundary and newest-owned restoration markers stay unchanged.

Writes use verified unbuffered descriptors with complete short-write handling.
An interrupted in-place journal commit may leave invalid partial state; cleanup
invalidates only the exact last generation written by this process. This is a
fail-closed availability tradeoff, not an atomic filesystem compare-and-swap.
A changed generation cannot be adopted by failure cleanup. No retry or later
publisher opener is allowed after a persistence or ownership failure.

Export retains the original output and parent descriptors until lifecycle
cleanup. Failure truncates the verified original before fallible readiness or
unlink operations, preserving an independently replaced named output and any
foreign descriptor. Healthy collection/output close failures are fatal; an
existing primary error survives cleanup. If acquisition's first identity query
fails, an unverified descriptor is retained until process exit instead of being
blindly closed. This bounded terminal retention does not permit another attempt
or a healthy export.

The scoped maintenance uses actual private read/write, transport, strict ZIP
restore, legacy bridge, export and lifecycle functions with synthetic metadata
and network denied. It preserves the original native-test and business-function
ASTs, source facts, IDs, expiry rules, workflows and publication contract.
Historical native results retain their original code/date attribution in the
preceding sections; their raw input RAM is no longer available in this session.
No fresh publisher collection, native replay or production run is claimed here.


## Current-attempt visibility recovery

Issue #516 covers scheduled run 46102871211, attempt 1. Its complete job log
ends in the initial family-history scan before budget restoration, publisher
transport or metadata publication. The failure finalizer cannot export a state
because restoration has not succeeded. The exact completed job inventory and
empty artifact inventory are checked before excluding this one attempt from
publisher-state ownership. Its identity remains in the complete history used by
the access fence. A changed attempt, head, job inventory or artifact inventory
fails closed. The newest eligible predecessor must still provide its own valid
artifact, preserving all retained restrictions and history.

A temporarily absent current attempt uses twelve bounded scans with 15-second
spacing inside the existing collection deadline. Every scan discards partial
candidates. A structurally valid, complete page shorter than 100 rows can report
current-attempt absence before fetching historical job inventories. Full and
multiple pages still require the complete scan. Invalid identities fail without
retry. The original response snapshot was not retained, so the precise cause of
the December 2 recurrence is unknown; visibility retries reduce transient
failures but do not establish that GitHub inventory will converge.

Issue #542 additionally admits only run 46930189128 attempt 1 after checking its
exact main head, actual producer digest, completed-job inventory digest and empty
artifact inventory. Its original log stops at the initial inventory scan. The
actual predecessor remains run 46623046365 attempt 1, artifact 15473118640; its
existing journal, restrictions and MAX fields are restored unchanged.

To prevent the same artifact gap recurring, exhausted valid inventory races can
export an owned schema-2 receipt with null state. It is not a publisher budget.
The receipt requires no publisher-path entry, infrastructure response-close
failure, restored or trusted state, journal acknowledgement or budget namespace.
The original collection lock must still be owned and empty. Modern and legacy
budget absence is rechecked after the atomic owned export. Malformed metadata,
persistence failures and missing artifacts do not qualify.

Restoration authenticates every receipt ZIP, exact failed owner/attempt/head and
actual producer source digest before walking to its immediate chronological
predecessor. A missing or invalid predecessor remains fatal. Receipt completion
plus 120 seconds contributes to MAX on the real predecessor state; no state,
allowance, history, pending or hold is invented or reset. Existing artifact
upload and readiness handling retain these receipts even when collection fails.

December 3 offline validation exercised the actual retained predecessor ZIP
through the source's owner/source-blob/state decoder, exact field equality,
owned receipt export and strict ZIP decoding, invalid owners and old producers,
missing ancestry/artifacts, MAX preservation, positive publisher/close/state
latches, namespace symlinks, bounded retry, full-page and multiple-page absence,
and wrong current identity. These checks made no publisher requests. Fresh
hosted native collection, consumer validation and production/live verification
remain required before delivery is marked complete.


### Scoped hosted native acceptance

Issue #542's reviewed `qa/poland542-native` observer has a finite, one-use source
admission. It uses the actual isolated workflow/run/job identity, original native
test and immutable source/observer/workflow bytes, with publication credentials
forbidden. Production must be manually paused and its complete history terminal.
The exact predecessor remains mandatory; a 120-second startup quiet barrier and
pre-request history recheck precede any publisher request. Native cleanup exports
its own authenticated terminal state before closing collection authority. The
coordinator must independently assess that state and hand back its full MAX
before resuming production; older pre-QA state is never a substitute. Readiness
approval does not claim the hosted native test has passed.


The first hosted native attempt 47062496267 failed at the observer's unlisted
`/topminds/` HTTP301 target. Full independent capture review proved 17 real closed
responses and 103 byte-equal writes, followed by one observer assertion before
the underlying redirect opener. The original pending journal and full failed RAM
are preserved. The narrowly reviewed recovery authenticates that exact failed
owner, producer, observer, jobs and capture artifact before settling only the
identified unopened reservation. It retains the full RAM union and adds actual
job completion plus 120 seconds. Existing local pending and holds remain fatal.
The old failed run is not a complete native acceptance.

A new one-use `qa/poland542-native-redirect` observer accepts only fully captured,
closed redirect edges allowed by the original source and preflights unproved
scope before original reservation. It must complete the unchanged original test
and actual consumer checks before terminal-state handback and production resume.

Family inventory now authenticates every exact prior attempt of each bounded
run, including reruns of the current run. Receipt recovery follows the immediate
global chronological predecessor and rejects ties at every visited level.
Missing same-run artifacts cannot be replaced with an older run's state. Offline
full-scan/ZIP/new-journal tests cover multiple same-run receipts, a current rerun,
missing middle artifacts, wrong attempt identity and underlying completion ties.

### Completed native ownership handback

The corrected original native run 47066437756 succeeded: 18 fully captured closed
responses, 104 byte-equal writes, 29 raw records and 21 current records. All eight
actual expired records produced the expected empty consumer input. The complete
retained inputs reparse through the final source with all material record fields
equal; eight collection/schema/expiry/metadata function ASTs are unchanged.
There were no HTTP429 responses, observer errors or invalidations. The physical
completion-to-next-start minimum was 12.202 seconds and inventory minimum 30.003.

The first normal restore authenticates that exact completed QA owner, jobs,
source revision, capture and actual owned terminal ZIP 15698804625. It then
transfers the independently qualified captured RAM MAX/start/history fields and
adds actual job completion plus 120 seconds. Original RAM remains unchanged:
its `in_flight=true` is the historical OR of transient reservations, whereas the
actual current terminal journal is settled. Independent capture review matched
all 18 physical closes to persisted settled completions before the next request.
The handback therefore uses the authentic terminal journal as current flight
authority and never clears incoming or existing local pending state.

Seven final full-restoration controls use the real prior and QA ZIPs through the
actual new journal initializer, local merges and write. They cover stronger local
pending/holds, altered owners/hashes/snapshots and missing terminal artifacts.
The temporary QA source-head binding is removed after decoding. Subsequent real
normal owned states bypass this finite handback, so they do not depend forever
on QA capture retention. Hosted native admission is now OFF. Normal production
and live website/index verification are still required before closing #542.
