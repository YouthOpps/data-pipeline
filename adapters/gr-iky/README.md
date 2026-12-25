# IKY financial programme facts

> **Current execution:** run [fetch-gr-iky](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-gr-iky.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Indexes minimal facts from the Greek State Scholarships Foundation’s
[scholarship catalogue](https://www.iky.gr/ypotrofies/). This is a programme
overview index. It does not claim that a programme currently accepts
applications.

## Access and reuse scope

The [site terms, §3 Άδεια Χρήσης](https://www.iky.gr/oroi-proypotheseis-xrisis-istoselidas-iky/)
reserve use of protected site content, including partial or summarized content,
without prior permission. The Greek clause says prior permission, not explicitly
written permission. Applicability to a bare factual title, basic publication
field and original-link index is unresolved; this adapter does not claim legal
clearance or an open licence. It excludes descriptions, announcements, images,
PDFs and publisher-written summaries. Its English summary is our own short
statement about the catalogue entry.

Seven bounded research requests preceded implementation. The public catalogue
and one literal programme HTML page returned 200. A documented WordPress pages
API request returned **401**; its underlying cause/body was not retained. That
exact refusal is preserved. The API, the entire `/wp-json/` namespace and all
query-based routes including `rest_route` remain prohibited. There is no API
fallback, retry, authentication, alternate host, cache or identity workaround.

A source-local, separately reviewed migration may annotate only the exact
original held snapshot. It retains `blocked=true`, the original full state,
original raw bytes, exact refused URI and scoped-review evidence. It never
clears an unknown or mixed publisher hold. Only the previously advertised
literal financial programme HTML paths, the catalogue and robots route are
eligible. Every physical publisher GET and every redirect target is checked
before transport. New catalogue URLs stop collection for review. Any future
HTML 401/403 or genuine challenge produces a global HTML hold. Ordinary 429
remains a timed slowdown; an actual human-verification challenge additionally
retains the global hold. Unknown/incompatible state remains refused.

The [maintainer’s scoped HTML review](https://github.com/YouthOpps/data-pipeline/issues/40#issuecomment-6195556550)
released one non-publishing native collection after independent design and
runtime review. That complete test passed with 29 genuine programme records,
two identical complete catalogue frontiers, and the actual website consumer
accepting 29 raw, 29 expiry-filtered and zero valid all-expired records.
Thirty-two measured physical starts used the advertised identity, with minimum
12.5336-second spacing and at most five starts per rolling minute. The catalogue
completion-to-closing-read gap was 404.744 seconds. No protected API, query,
asset or unadvertised programme route was requested during that test.

After that live test, only the denial-text reader’s hidden DOM handling was
corrected. All 32 retained actual response bodies preserve the same old/new
guard decisions. Inventory, normalization, pacing and publication are unchanged;
no second publisher crawl was performed. Attribute and inline-CSS checks are not
a full external-stylesheet rendering engine.

The [first-production MAX approval](https://github.com/YouthOpps/data-pipeline/issues/40#issuecomment-6196309193)
binds the complete known budget and original scoped API refusal after a fresh
complete workflow-history review found no earlier IKY family run. The seed
retains all stronger observed timing constraints, measured rolling starts,
original raw refusal evidence and the mandatory fresh 60-second startup quiet.
Earlier policy-only observations remain evidence; missing historical headers
are not invented. Production execution and live website visibility remain
unverified until the maintainer’s merge and resulting Action complete.

## Inventory and factual provenance

The unique `nav.ypot-mn` menu supplies eight financial programme branches.
`Προβολή/Δημοσιότητα` and category/menu placeholders are excluded. Repeated
programme links across funding branches are unioned before retrieval. Each
programme must have a unique native `h1`, native `body.page-id-*` identifier and
matching canonical URL. IDs are `gr-iky-<native-page-id>`.

Only a canonical-bound `WebPage.datePublished` with an explicit timezone is
used as publication time. Modification dates are not publication dates.
Application status, deadlines, host countries and citizenship eligibility stay
unknown unless separately proved; publisher country `GR` is not eligibility.
Native menu branches classify scholarship programmes and financial/award
support. All records have `kind=programme-overview`.

The complete catalogue is read before and after all approved programme pages;
any difference stops publication. Safe incremental coverage is unproved: page
modification time does not establish complete membership or deletions. A known
programme cannot be a pagination stopping rule. No RSS, post archive, PDF or
unapproved endpoint substitutes for the catalogue.

## Pacing, state and publication

The advertised user agent is `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
Requests use normal TLS validation. Publisher starts are serialized at least
12.2 seconds apart, with at most five starts per rolling minute. Complete
catalogue reads additionally wait at least 30 seconds after the preceding
inventory completion. Stronger robots, Retry-After, retained interval and
embargo constraints win.

The family remains `youthopps-iky-publisher-v1`, using the same state path and
stable state/collection lock inodes. Normal atomic JSON state replacement may
rotate the JSON inode. No new namespace or fresh-budget reset releases a hold.
429 ends the current run, retains an initial minimum 30-minute cooldown that
grows exponentially, and doubles both retained physical and inventory gaps.
Malformed Retry-After uses that fallback. Later runs fast-fail until the known
embargo ends. Repeated slowdown can exceed the unchanged 15-minute collection
budget; completion is not guaranteed and no partial inventory is published.

Production must restore the newest actual completed family attempt using exact
attempt jobs, including prior attempts of queued older reruns. Missing, expired,
ambiguous or incompatible state fails closed. First production requires a
separate approved full native MAX bootstrap; the exact approved state and
public evidence are configured in the matching workflow.
Trusted state is exported even when collection fails. Source data and metadata
publish atomically to only this source’s pair. Collection failure preserves
last-good records, and a successful refresh removes expired old records.

## Commands

Run without `DATA_SOURCE_TOKEN` for the one complete live, non-publishing test:


The test writes the genuine complete records JSON only to stdout. Keep it in
RAM; do not save a normalized dataset. Importing the test with a publication
token present refuses before collection.

Authorized production uses only:

```sh
python -B adapters/gr-iky/adapter.py --publish
```

The matching workflow uses a staggered daily schedule at **20:11 UTC**, manual
dispatch and source-filtered pushes to main, with serialized family concurrency.
Its application command is only the authorized production command above.
The public source metadata uses `display_name="IKY"` on success and failure;
the source ID remains `gr-iky`. The current website consumer replay accepts all
29 actual native records, filtered/empty cases and last-good failure metadata.
This replay is not another publisher collection. The maintainer owns merge and
first-production verification.

## HTTP 429 HEAD refusal handling

On HTTP 429 only, a genuine initial, unsuppressed HEAD title containing
`Access denied`, `Just a moment`, `Attention required` or `CAPTCHA` retains
an access hold alongside the existing adaptive cooldown. Ordinary rate-limit
warnings remain timed restrictions. Hidden, footer/navigation, nested, second
or post-body HEAD titles do not supply this additional refusal evidence.
A bounded obvious-HTML prefix also qualifies this 429-only check when the
response MIME is absent or wrong; ordinary successful-response handling is
unchanged. Existing access holds, stronger embargoes, retained state and request/page
spacing remain preserved.

This conditional maintenance uses actual-function inert transport controls
and qualified prior complete native evidence; it does not claim a new live
collection or alter source facts, identifiers, expiry, publication, caps or
schedules. No publisher request or production Action validates this fix.

For publisher rate/denial errors, the existing adaptive 429 state and actual
content 401/403/451 holds are saved before the bounded response read; a failed
save stops the request path. Thus a body-read failure cannot defer the first
durable cooldown save. Literal robots 451 remains unavailable REP, while
robots 429 keeps its timed backoff. Existing scoped refusal distinctions,
including any reviewed API-only annotation, are retained.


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

### Current journal generation and owned IO maintenance

The #295 Group C maintenance keeps the existing state schema, seed markers,
source inventory, factual normalization, date precision, expiry, publication
and workflow schedule. Journal reads and writes now use an owned retained
read/write descriptor under the existing stable state.lock. Current parent,
named inode and byte generation are checked before and after IO and again
before opening a publisher request. Writers serialize in RAM and rewrite only
that held inode; a changed current file is refused instead of overwritten.

A genuinely new publisher namespace can be initialized only within the original
validated incoming-state restore. Merely computing a path or finding a
preexisting directory with missing journal/lock files does not grant
initialization. Collection-lock identity is captured at acquisition; journal
and collection releases are attempted independently. Cleanup preserves an
active primary exception and refuses a healthy handoff after an IO failure.
Export keeps the original six-key envelope and upload contract, with acquired
writer/reader/parent identities retained through cleanup. It adds no workflow
readiness-signal dependency.

This intentionally replaces atomic journal replacement with in-place
persistence: a crash or failed write can leave empty or partial bytes and
sacrifice availability. Such bytes are refused rather than reconstructed from a
weaker snapshot. Locks are advisory; these checks are not filesystem
compare-and-swap and do not authenticate an arbitrary same-user writer ignoring
the locks. If both persistence and invalidation fail, this unchanged schema has
no durable pending barrier for a later process; that separate #273 limitation
remains. Existing actual holds are never cleared.

Validation for this maintenance is bounded ordinary private-namespace execution
and whole-source static comparison. All original non-IO functions and
state/seed/refusal literals are unchanged; the narrow main-finally wrapper only
coordinates export and IO cleanup. Earlier complete successful native evidence
remains historical qualification, not a native run of this maintenance. The
original four raw-body services have expired, so no fresh full original-record
or body replay is claimed. A separately pinned current published snapshot can
be checked with the current consumer; it is not proof of current upstream
accessibility or a replacement for the original full native evidence.

IKY keeps the original API 401 refusal and its raw provenance, blocked flag and
exact reviewed HTML-only annotation. The API routes remain prohibited. The
existing route allowlist, future HTML denial hold, refusal-scope validator and
all original scope approval literals are unchanged.

The maintenance checks comprise 48 ordinary private contexts across the
four-source group, plus whole-source AST protection. At immutable data snapshot
5e7f5f11aa7698844b54ce30be12f55318425fe0, this source has 29 published records;
the unchanged adapter expiry filter retains 29, and the pinned consumer accepts
the complete published pair, its expiry-filtered pair, a derived valid-empty
pair and failed-metadata last-good retention. These current published checks do
not replay expired original native raw bodies or assess current publisher
content.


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


### Interrupted journal writes

Each in-place truncate and partial write is acknowledged only after its exact
bounded bytes and full inode generation are checked. The next mutation and
failure cleanup require that same acknowledgement. A stronger same-inode update
observed during a write is preserved; the process latches publisher access
closed instead of continuing or truncating that update. These checks retain the
existing 16 KiB journal bound, state schema, MAX restrictions and publication
behavior. They detect observed generation changes; they are not filesystem
compare-and-swap operations.

A physical publisher request writes a pending marker before opening the connection.
The marker is cleared after a closed, assessed response and a successful
completion write. A failed restrictive write or response close leaves the
reservation pending. The collector refuses a new request while either its
local or restored state has a pending reservation. Earlier journal versions
without the marker remain readable with their existing restrictions.

The source can retain an independently accepted terminal state from its isolated native test. With an approved handback, the first normal restore authenticates the retired test owner and its archives against the existing production predecessor. Later restores must retain the native refusal scope, timing floors and still-live starts. The original API refusal remains enforced.
