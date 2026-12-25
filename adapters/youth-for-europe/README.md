# Youth for Europe

> **Current execution:** run [fetch-youth-for-europe](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-youth-for-europe.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Standalone factual discovery from [Youth for Europe](https://youthforeurope.eu/), operated by Associazione Joint. The current official [global Explore inventory](https://youthforeurope.eu/explore/?type=general&sort=latest) replaces the assigned `/all-the-opportunities/` URL, which currently serves a page-not-found template despite HTTP 200.

## Access and reuse evidence

Reviewed on 14 October 2026: [robots.txt](https://youthforeurope.eu/robots.txt) has only MSNBot/bingbot five-second crawl delays, no rules excluding this adapter. The linked [privacy policy](https://youthforeurope.eu/privacy-policy/) concerns personal data, accounts and cookies; it contains no automated-access prohibition. Homepage, browse and account navigation disclosed no separate general reuse terms. No open content license is claimed. The adapter publishes attributed titles, original publisher links, native IDs/types, and explicitly labeled factual dates/locations/eligibility; summaries stay empty, and descriptions, images, personal contact details and downloadable documents are not republished. It does not submit forms, register accounts, load tracking assets or retrieve third-party resources.

The advertised [REST index](https://youthforeurope.eu/wp-json/) exposes no public project collection. The advertised [RSS feed](https://youthforeurope.eu/feed/) contains blog articles and testimonials, not the opportunity inventory. Collection therefore uses the public native global browse and public project details. Robots are checked before every endpoint; denials, HTTP errors, broken native markup and incomplete pagination fail closed. Requests, redirects and retries share persistent source/host pacing and process serialization: at least 12.2 seconds between actual physical starts and at most five starts per rolling minute. Retry-After and stricter robots delays remain binding. The original publisher journal path/inode and lifecycle lock remain in use; state is extended, never discarded to obtain a fresh allowance.

## Inventory and provenance

The browser's `case27-explore-configuration` supplies `is_global`, selected type/page, native card HTML, total record count, total pages and page size. All counted pages are collected using the browser's one-based `pg` parameter; duplicate IDs, missing cards, inconsistent totals or ignored pages are failures. Global browse covers every native type, including international volunteering even though it has no separate tab. During research the native type tabs contained ESC 1, internships 2, youth exchanges/jobs/training/au-pair 0; global browse contained all six projects, including three international volunteering projects. These are observations, not pinned IDs or inventory hashes. New projects are discovered automatically. Blog posts, testimonials, informational programme pages, advertising and forms are excluded because they are not native opportunity cards.

IDs are `youth-for-europe-<publisher postid>` (compatible with downstream safe-ID paths) and remain stable across URL changes. Each detail must match the native card's ID, title, type and canonical URL. Detail JSON-LD supplies publication time. Categories use native types: ESC/international volunteering → volunteering; internships → internships; youth exchanges/training courses → training; jobs/au-pair → jobs; unfamiliar types → other with unknown classification.

Only labeled application closing dates in `DD/MM/YYYY` become deadlines. Starting/ending dates are never substituted. Date ranges, multiple closing dates and ambiguous values stay unknown. Explicit labeled location country names support host codes; unfamiliar country names stay unspecified. Remote opportunities retain the publisher's listed address as location but have no inferred host country. A volunteer profile explicitly requiring EU citizenship supports the EU-27 eligibility set; general European/non-French European wording, age requirements or silence do not imply a country list. Publisher country is unspecified because the reviewed pages do not explicitly establish it. No unsupported deadline, age or geographic fact is invented.

## Expiry and publication

Raw collection must be complete, valid and nonempty before any expiry filtering. A date-only deadline remains open through its closing day. The publisher supplies no application timezone, so cleanup waits until that date has ended in UTC−12, the last civil offset; no publisher timezone or exact closing instant is asserted. Missing or ambiguous deadlines remain eligible for retention.

A successful refresh atomically replaces only `datas/youth-for-europe/data.json` and `metadata.json`; expired previously published records cannot survive that replacement. All-expired valid raw collection produces an atomic empty dataset and success metadata. Subsequent snapshot reads accept that empty publication, while an empty raw retrieval remains a failure. First failure creates no source folder; later fetch/parse/validation/publication failures preserve last-good records and success timestamp. Failure metadata is attempted only when a prior source snapshot exists. Conflict handling never force-overwrites a newer source snapshot. Production publication is authorized by the maintainer merge, not by a collection test.

## Run and validate

Python 3.12+ and the standard library are sufficient for the standalone adapter.
Run live publisher collection and the original test through the reviewed
GitHub Actions workflow.

```sh
python -B adapters/youth-for-europe/adapter.py
```

The sole live test collects real nonempty records and emits the complete validated JSON array on stdout; test diagnostics go to stderr. It neither requires publication credentials nor writes datasets. The ordinary adapter command prints run metadata without publication. The matching main-push/manual/daily workflow's only application command is:

```sh
python -B adapters/youth-for-europe/adapter.py --publish
```

`DATA_SOURCE_TOKEN` is required only for publication and is scoped to the data-source repository. Do not invoke production Actions as an implementation test.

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
pacing and backoff use the current stricter limits documented below; the durable budget identity is preserved. Existing
disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **05:40 UTC** (`40 5 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

### Pagination spacing

Inventory page continuations and partitions wait at least 30 seconds after the
previous inventory page finishes before fetching the next page in this process.
This includes taxonomy/listing pages where applicable. The existing native
transport still enforces its physical-request allowance across retries, redirects
and detail requests, with stricter publisher limits and retained backoff taking
precedence. The page guard does not raise the durable request interval for all
subsequent article/detail requests or reset existing budget/refusal state.
Inventory scope, parsing, validation and atomic publication are unchanged.

## Workflow concurrency

`youthopps-youth-for-europe-publisher-v1` serializes runs of this source. Up to
100 pending runs are retained (`queue: max`); active runs are not cancelled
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

Published metadata uses `display_name` = **Associazione Joint** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Durable pacing migration and bounded runtime

This issue preserves the complete global browse and every individual detail,
with all existing labeled factual fields, stable IDs, expiry rules and atomic
source publication. After collecting details, a second complete browse must
match the first exact native IDs, titles, URLs and types. Count/page consistency,
duplicates or changed closing coverage fail rather than publish a partial index.
No safe incremental cursor is established, so every run reconciles the full scope.

The 15 October 2026 research recorded six distinct projects. The 17 November
2026 [hosted frontier diagnostic](https://github.com/YouthOpps/data-pipeline/actions/runs/44192484351)
recorded one global page, twelve distinct projects and a native page size of
twenty. That observed inventory requires fifteen base requests including
robots, both browse passes and all twelve detail pages. Each refresh derives
counts and URLs from the publisher and checks the whole frontier with the
current retained physical and inventory pacing.

The application has a nonrenewable 45-minute deadline. Collection has a
29-minute phase, ancillary phases retain 180-second limits, and trusted-state
export retains 30 seconds. The frontier estimate uses the existing 90-second
publisher socket timeout per request, adds physical completion pacing and any
inventory gap that the request order does not already cover, and reserves 120
seconds. Hard application and phase deadlines still bound elapsed time.
The pre-minted App token has its existing one-hour lifetime and the outer job
has its existing 180-minute cap. The adapter fails a refresh when complete work
cannot fit, recording required and remaining time and the outstanding inventory
and detail counts. Daily refresh remains at 05:40 UTC.

Detail documents are collected through checked transport and held in memory.
The complete closing browse must agree with the opening inventory before
record validation begins. A malformed detail fails the refresh after the full
safely available input is captured. An access refusal or unsafe transport
response stops requests immediately. The heading comparison excludes a single
corroborated publisher verification badge, while checking the native title,
post ID, type, canonical URL and required field markup against the source.

Every 429 stops the current collection after persisting at least 30 minutes of
cooldown, exponentially increasing for new repeated observations, with any
longer valid Retry-After or known embargo retained. Both the current physical
interval and current inventory gap double, including already stricter values.
Malformed, negative, nonfinite or stale timing cannot poison state; fallback
still applies. An active retained 429 embargo fast-fails without new traffic;
after expiry a bounded retry retains the slower gaps. A 429 alone is timed,
not a permanent content refusal. Supported 503/transport retry policy remains
bounded by the same nonrenewable phase. Every physical inventory retry or
redirect also waits the retained page gap after the preceding response/error
completes; detail requests retain their separate physical budget. Bounded body
inspection precedes content redirects and the 429 error: a clear human-verification
429 retains both timer and hard hold, while ordinary rate text remains timed.
Body-read failure cannot erase an already retained 429 timer. Robots purpose is
limited to literal `/robots.txt` at every hop, including redirects. Actual content 401/403/451, clear primary
human-verification/refusal and valid robots Disallow retain a hard hold.
Robots-only 4xx except 429 is unavailable REP rather than a content refusal;
robots 5xx/network/TLS failure does not become unrestricted permission. Normal
TLS, final advertised User-Agent, proxy and authentication headers are preserved.

The original local journal had only starts, interval and until. Its known eight
starts remain preserved through the approved two-request research extension,
which retained inode 1097 and added both actual new starts. The richer state
records completions, inventory timing, actual hard holds and newly observed 429
strikes; `legacy_429_history: unknown` explicitly distinguishes unlogged past
state from the new counter. Missing old fields do not establish that past
Retry-After, strikes or refusals were absent. No old headers are claimed restored.

Five original hosted attempts have no artifacts. Their complete exact run/head,
job and log history is reviewed. Actual exact-job completion makes
[run 38720083972](https://github.com/YouthOpps/data-pipeline/actions/runs/38720083972)
the latest successful legacy attempt, after the higher-ID
[run 38721259339](https://github.com/YouthOpps/data-pipeline/actions/runs/38721259339)
failed earlier during publication. Run IDs and mutable update times do not
establish chronology. The first hosted transition requires all five exact
legacy identities and job inventories, zero original artifacts, and a separate
maintainer-approved full actual native/local state marker. The [maintainer-approved full-state marker](https://github.com/YouthOpps/data-pipeline/issues/201#issuecomment-6195962246)
carries canonical state SHA-256
`d283961f45b0736dfcb6277acf41ddfd292a85548d61bd47c12279c1b22da224`.
Its 24 conservative old/research/reservation/wire events represent nine native
physical requests plus known prior history, not 24 native requests. The original
native journal SHA-256 is
`9410451e53ea7c957d482cb5a8efd1f2c263b671ff353ef31157d233d17c18f3`;
the carried absolute completion/page guard is 1792078256.588203. Runtime adds
fresh startup quiet and preserves all stronger constraints. This state-only
approval does not enable or dispatch production.
Unknown/changed history or missing marker is not a fresh bootstrap allowance.

After the migration, the newest completed exact attempt must have its own
trusted owned artifact; missing/corrupt/expired latest state never falls back to
an older attempt or the legacy marker. Queued/current older-ID reruns retain
exact prior-attempt source/head/workflow binding and actual job chronology.
Restore occurs under the original lifecycle lock before source-snapshot reads
or publisher access. Full numeric restrictions merge by MAX, starts by union
and actual refusals by OR, with at least 60 seconds of startup quiet. Trusted
state exports atomically in finally, including snapshot/auth/collection failure,
while preserving failure exit status. Artifacts contain no records or secrets.

The sole complete nonpublishing native test on 15 October 2026 passed at
source revision SHA-256 `05428dde79bad163f5dff22708b5ac5f6c58fb133a55cf7ea7ac936eb0404496`:
six actual raw records, five retained after expiry, and a controlled valid empty
envelope all passed the actual current website consumer in RAM. Nine physical
requests had a measured minimum gap of about 12.671 seconds, at most five starts per rolling minute,
and a 94.731-second first-to-closing inventory completion guard. All actual
source bodies and complete stdout were retained in private RAM, without datasets
or publication credentials in files. The original journal inode 1097 survived.
A subsequent artifact-only transport parameter correction, import ordering and
prose spacing do not change the default publisher path; complete actual-response
replay and independent owned-ZIP transport controls qualify that evidence reuse.
Independent final code acceptance remains required; maintainer state approval
and local success do not certify hosted publication.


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

The existing raw journal remains its flock inode in the shared temporary
directory; no private-owner/0700 condition is imposed on that shared parent.
Hosted first-restoration O_EXCL creation is restricted to the existing verified-
incoming boundary. Shared-directory existence alone cannot prove source
maturity; already-restored or LOCAL missing state is refused. This does not
introduce a new historical namespace or schema transition proof.

The historical six-raw/five-filtered complete native receipt and its exact
earlier source remain historical evidence. This maintenance reuses unchanged
current normal collection/factual AST and does not claim fresh full raw-body or
original-native replay.

A separate current immutable PUBLISHED snapshot qualification at
data11536bfa/websiteaa265850 used consumer2fabcc52: 5 published and 5 expiry-
filtered records, derived empty and last-good failure cases passed. This checks
published contracts and consumer compatibility, not current upstream facts,
access or original full-inventory completeness.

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


### Interrupted journal writes

Each in-place truncate and partial write is acknowledged only after its exact
bounded bytes and full inode generation are checked. The next mutation and
failure cleanup require that same acknowledgement. A stronger same-inode update
observed during a write is preserved; the process latches publisher access
closed instead of continuing or truncating that update. These checks retain the
existing 16 KiB journal bound, state schema, MAX restrictions and publication
behavior. They detect observed generation changes; they are not filesystem
compare-and-swap operations.

## Reviewed hosted recovery and next production owner

The unchanged original live test and the pinned website consumer passed on
[GitHub Actions](https://github.com/YouthOpps/data-pipeline/actions/runs/44200113341).
The recorder verified all fifteen HTTP 200 response bodies and closures,
opening and closing roster equality, a minimum 12.202-second elapsed
response-to-next-start gap and the original journal acknowledgments. The
original test returned twelve valid records. The current website consumer
accepted all twelve raw records and 10 after deadline filtering.

The first reviewed production continuation restores the exact newest known
production pacing archive, then authenticates the retired successful QA run,
job, immutable source and owned artifact and carries forward all stronger
publisher restrictions and 76 known timing observations. Later refreshes
restore their newest authentic production artifact. They require the exact
already-reviewed continuation on that owner's immutable source and refuse
lost timing state. The first handoff uses the separate maintainer approval
that bound this source and its genuine QA lineage.

If a browse page has no native inventory configuration or more than one, collection stops. Failure metadata gives the configuration count, requested inventory type and page, and a SHA-256 fingerprint of the decoded HTML encoded as UTF-8. The response text is kept out of the public error message.

## Robots response investigation — issue #524

The 28 November production attempt received nonempty robots text without a
user-agent group, and preserved twelve last-good records. The original body
was not retained, so its exact cause remains unconfirmed. A separately reviewed
single-request GitHub Actions observation used the original transport and
retained state. It returned HTTP 200 and a 92-byte valid robots document with
only MSNBot and bingbot groups. The unchanged parser accepted it for YouthOpps.
No policy rule was relaxed. Future invalid responses report classification,
character count and SHA-256 without copying the response into public metadata.

The producer imports the exact reviewed observation's timing through
`YFE_ROBOTS_RESEARCH_HANDOFF`. It authenticates the retired single-use research
workflow, exact job inventory and artifact digest, and merges the full retained
constraints by MAX and request-start union. Subsequent producer revisions must
carry the same marker and retain the resulting bounds. The prior unknown 429
history, refusal state and stronger pacing remain effective.

Research https://github.com/YouthOpps/data-pipeline/actions/runs/46164244636
retained encrypted headers/body, complete state snapshots and actual transport
receipts in artifact 15271221284 with SHA-256
`bc32ffbf0ad761fd3a974a605c9da736705712c04352e2dff990cea0d7d6622d`.
This scoped maintenance preserves opportunity parsing, identity, publication
and expiry. A fresh complete production refresh and live indexing remain the
acceptance evidence for recovery; the single robots observation is not a full
native collection.

The first resumed producer accepted the opening inventory and all fourteen
details, then received malformed HTML for the closing inventory. Its exact
body was not retained. A second bounded inventory observation returned a valid
fourteen-record page. The subsequent original native test completed both
inventory passes and all fourteen details, retaining seventeen HTTP 200
responses, their headers and actual closure timings before interpretation.
Its fourteen raw and twelve expiry-filtered records passed the current website
consumer by exact ID set, together with empty and wrong-source controls.

The final continuation authenticates that full native owner and carries the
MAX and start union of every intervening retained observation. Full input
capture https://github.com/YouthOpps/data-pipeline/actions/runs/46166570202
is retained in artifact 15271898476, SHA-256
`4b65864b485ace27c35ee0e83d0a1263a9d580a608fa375c40b35ae94cff202b`.
Header-only encrypted envelopes include the full headers and an empty body;
their zero body-byte counters do not indicate missing headers. The exact old
malformed response remains unconfirmed. This continuation does not relax the
complete closing-inventory comparison or robots assessment.

### Malformed robots response diagnostics

The 29 November scheduled refresh received an HTML robots response without a
user-agent group. Issue #532 adds the number of HTML title elements, a fixed
recognized error-title label, and the normalized title length and SHA-256 to
the existing failure message. Unknown or ambiguous titles use `unrecognized`.
Arbitrary title text and response bodies are not logged. Labels describe only
the failed response and do not change access decisions. All malformed-policy
rejection, transport, pacing and collection behavior remains in force. The
original failed HTML was not retained, so its exact cause remains unknown.
