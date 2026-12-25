# CampusBourses / Campus France

> **Current execution:** run [fetch-fr-campus-france](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-campus-france.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes minimal public financial-support programme facts from
[CampusBourses](https://campusbourses.campusfrance.org/?lang=en). It publishes
individual programme overviews, not the homepage or a directory record. A
programme's presence does not establish a currently open application round.

## Public access and factual scope

The public application previously named `js/ilangular.b81726ae.js`. The current
homepage must name exactly one primary bundle on the original HTTPS origin.
The legacy entry is `js/ilangular.<eight lowercase hex digits>.js`.
[Run 50501222723](https://github.com/YouthOpps/data-pipeline/actions/runs/50501222723)
identified exactly two new local script references, `polyfills-EZ4WMEN6.js`
and `main-PNGZRVIY.js`. For this layout the original client entry must have
an eight-character uppercase alphanumeric suffix and a matching single
polyfills reference. Only the main script is read. No code is executed,
no imported modules are retrieved and no new service route is admitted.
The reviewed configuration, taxonomy and terms remain mandatory before
catalogue access. Off-site scripts, conflicting attributes,
non-root bases, query strings and unreviewed route changes stop collection.
The adapter reads the script as text only. The legacy client's literal `iwConfig`
names `https://bourses-api.campusfrance.org/`; `programWS.getPrograms` retrieves
`sgetgrants/en` anonymously. The legacy share function constructs
`https://campusbourses.campusfrance.org/ws/cfgrant.php?id=<bourseId>_en`.
A real share page confirmed its programme title and native canonical programme
link in October. No private endpoint, authentication, browser impersonation or bypass is
used. The adapter checks the reviewed application script and support taxonomy
before collection.

Output contains native IDs, factual titles, native support-type labels,
verified catalogue references and an independently written short summary. Publisher
`synthese`, descriptions, images and detailed conditions are not copied.
Titles can remain French when the English catalogue provides a fallback;
title language is `und`, while the original summary is English.

Research on 15 October 2026 returned HTTP 200 for the public application,
script, catalogue and programme share page. UI and API robots endpoints returned
404, classified as unavailable REP rules, without inventing a disallow. Main-site
robots returned 200 and permitted the reviewed legal route. Actual content
401/403 and visible primary human-verification/denial messages retain a hard
hold. All requests use exactly
`YouthOppsBot/1.0 (+https://youthopps.org/bot/)`, normal TLS and the configured
network proxy. Identity rotation and access-protection bypass are prohibited.

### Terms evidence and unresolved scope

The [main-site CGU](https://www.campusfrance.org/fr/conditions-generales-d-utilisation)
expressly identifies `https://www.campusfrance.org/fr` as the « Site » and its
services. Under **PROPRIÉTÉ INTELLECTUELLE** it says:

> Les bases de données figurant sur le Site sont protégées par les articles
> L.341-1 et suivants du Code de la propriété intellectuelle et est sanctionnée
> toute extraction ou réutilisation qualitativement ou quantitativement
> substantielle du contenu des bases de données.

Under **LIENS**:

> Les Utilisateurs du Site ne peuvent établir de lien profond en direction de
> ce Site sans l’autorisation préalable et écrite de Campus France.

The applicability of those main-site clauses to this sibling CampusBourses
service remains unresolved. Complete catalogue extraction would matter if that
database restriction applies; public technical access is not a reusable licence.
No express CampusBourses-specific automated factual-index prohibition or
applicable reuse licence was found in the reviewed public application. The
user/maintainer authorized this bounded minimal factual index under the project's
current policy; this is neither publisher authorization nor legal clearance.
The main legal page's normalized main-body fingerprint is checked each run;
changes stop collection for review. A clearly applicable restriction or actual
content refusal must be preserved.

## Inventory, facts and reconciliation

The anonymous response supplies its complete `count` and `programs` array;
the public client filters and paginates that array locally. No server continuation
or known-ID early stop is used. Two complete inventories must have equal
membership, titles and selected support types. Every array must equal its
advertised count, have unique positive native IDs and recognized support types;
empty, malformed, moved or oversized inventories fail without partial output.
The 5,000-item safety bound fails rather than truncates.

The native `IwType` taxonomy includes Study, Research, Internship, Travel and
partial fee waivers. All entries are financial support programmes: research
support is categorized as `grants`, other support as `scholarships`, with both
when native Study and Research types coexist. An internship scholarship does
not assert the existence of a separate internship vacancy. No regional filter
or arbitrary sample excludes programmes.

Stable IDs are `fr-campus-france-<bourseId>`. Final validation rejects
case-insensitive duplicate IDs and checks the programme-overview scope,
support labels and exact lookup instructions for the shared catalogue URL.
Legacy share URLs still require the matching ID when reading older snapshots.
Record identity does not depend on title, URL or inventory position.

The catalogue's `endAt` has not been proved to be an application deadline;
`updatedAt` is not a publication date. Both published/deadline fields remain
null, status remains `unknown`, and eligibility, destination countries,
location and funder institution remain unknown. Publisher country FR describes
Campus France, not programme destination or eligible nationality. No unsupported
inference is made from titles or `countryListId`.

There is no proven change feed or safe modified-since/removal boundary. Every
refresh therefore retrieves and reconciles the complete current catalogue.
Per-record check/seen timestamps reflect successful collection; creation and
first-seen timestamps survive unchanged records. Supported expired deadlines
are removed only after successful full validation and before atomic publication.
Ambiguous or missing deadlines never imply expiry. A valid all-expired dataset
publishes empty success; failed/empty retrieval preserves last-good records and
the previous success timestamp.

## Pacing, schedule and durable state

Daily schedule: **14:38 UTC**, plus filtered main-branch merge and manual
triggers. GitHub can delay schedules. Production is serialized by publisher
family `youthopps-campus-france-publisher-v1`, with an exclusive local collection
lock and stable journal lock. Both actual flock and Linux OFD ownership are
verified before publisher access.

The schema-3 journal records logical policy ownership and each physical request's
reservation, actual close and assessed completion. A request is admitted only
from a settled owned generation. Publisher starts remain at least 12.2 seconds
apart, no more than five per rolling minute, with stronger retained constraints
and a 30-second inventory completion guard. All publisher origins share that
budget. Literal REP routes are assessed before content, using the current and
retained legacy product tokens. An unavailable ordinary REP 4xx does not invent
an allow rule or a content denial; human challenges and applicable restrictions
remain barriers. Successful REP bodies require the reviewed plain-text grammar.

A received 429 durably doubles both gaps and retains at least 30 minutes of
exponential cooldown before parsing additional constraints or reading the body.
IMF-fixdate, RFC850 and asctime dates are accepted; ambiguous combined fields
retain any independently known longer limit and leave the owner unresolved.
Unsupported arithmetic, framing, incomplete bodies, unassessed policy and
read/close failures prevent healthy settlement. Applicable content refusals and
human challenges retain their hold. Legacy rate/policy uncertainty remains
explicitly unknown and is never cleared by this migration.

The collection cap remains 900 seconds; the job remains 20 minutes. The bounded
process reserves publication and export time, proves the current hosted job
before long restoration, and applies repeating deadlines through response close.
Retained slow spacing may exhaust these caps. An exhausted budget is a failure,
not permission to shorten a guard or retry the source.

Before publisher access, the full workflow-specific run/attempt/job history is
validated and the newest qualified owned state is authenticated. The
workflow listing supplies each latest attempt's explicit identity, status and
start time. Earlier attempts use the numbered endpoint. Every completed attempt
still requires the full, paginated exact-attempt job inventory. The latest job
completion determines ordering. Before accepting this history, the adapter
reads the listing again and rejects changed runs, attempts, heads, start times,
statuses or conclusions. For 68 runs on one list page this saves 66 GitHub API
requests. Publisher timing, scope and archive requirements are unchanged.

Issue #417
permits only the exact 24 immutable pre-request failures between the last owned
artifact and this migration. Their exact job, head, source/workflow and retained
log pins are checked; an unexpected attempt, artifact or changed owner blocks
recovery. The first historical failure occurred at completed-identity metadata
validation. Its hidden underlying API subcause is unknown.

Issue #543 separately pins the December 2, 2026 attempt `46883050285/1`,
which stopped in owned-archive download before journal initialization or any
publisher path. Recovery requires its exact source/workflow blobs, job identity
and completion, retained log digest and continued zero-artifact inventory.
It is not a general missing-artifact exception: the preceding actual owned
archive is still authenticated, every retained constraint is preserved, and
the failed job end plus 120 seconds remains an administrative MAX bound.
The #417 decision and original historical pins are unchanged.

The original 427-byte owned archive from run `40005091304/1` is accepted only
with its exact owner, archive/state digests and head. The conservative migration
floor joins all 11 historical owned states, all seven historical workflow seed
states, and 24 job-end plus 120-second administrative bounds: **47** distinct
observations. These bounds do not pretend to be additional publisher requests.
Stronger current state, pending owners, holds and both unknown-history flags are
preserved. Missing, empty or malformed established local state cannot bootstrap
itself. A separate source/machine/state-bound exclusive initializer and distinct
outside zero-exit success witness require maintainer review before first local
use; one-use initialization/native claims cannot be reset by the adapter.

Future owned envelopes bind head, immutable adapter bytes and exact state bytes.
A narrowly typed pre-request metadata-failure receipt carries **no state or
allowance**. It is emitted only before any possible source open or journal
mutation, with healthy infrastructure closure and independently proved absence of the whole
local family before and after export under the same temporary parent. An existing
family object, including unknown bytes, pending work or stronger retained state,
blocks a zero-state receipt. A future consumer must prove the
full chronology back to an authenticated older owned state. Missing evidence,
unknown gaps or a possible publisher path cannot use that receipt.

Artifact-service connection/time-out failures and HTTP 429/5xx now use this
existing receipt path when all of its pre-request guards hold. Both the initial
GitHub redirect response and signed archive response track closure failure;
an unhealthy close prevents receipt export. HTTP 403, unsafe redirects,
malformed ZIPs, owner/code/hash mismatches and corrupt state remain fail-closed.
No automatic publisher retry or relaxed artifact validation is added. The
December 2 log suppresses the underlying download cause, so that historical
incident is classified only as a proven pre-request failure, not as a proven
HTTP status or network error.

Only a missing or ambiguous public bundle, a new main bundle awaiting route
review, explicit financial-support taxonomy guards and a fully assessed
catalogue containing a possible direct link may settle a clean semantic
deferral. Their exact homepage, script or inventory receipt,
logical/physical owners, durable generation, locks, constraints and close must
all be verified. Generic parser errors, changed routes/legal scope/frontiers,
retained holds, pending physical work and IO failures remain conservative.
A failed factual review preserves last-good records while healthy owned pacing
can still be exported; it cannot silently reset the publisher journal.

### December homepage review for #365

[Run 49531476772](https://github.com/YouthOpps/data-pipeline/actions/runs/49531476772)
stopped at the single homepage bundle-name check after the robots and HTML
responses. Owned archive 16874172338 contains the complete assessed inventory
request receipt. Its request and completion IDs match. The semantic check left
the outer transaction open before the application script was requested.
The original workflow and adapter are bound to commit
`4fd2f17b0a35a73cf87bb1013b5a636e1cf00857`.
The original decoded Actions log SHA-256 is
`b670313064d98579bddb4260076c7f389e83bc966ac7aebb6da82b7f5eb06a66`.

The exact next [job](https://github.com/YouthOpps/data-pipeline/actions/runs/49740972423)
failed merging that state before any access. [Run 49919182102](https://github.com/YouthOpps/data-pipeline/actions/runs/49919182102),
[run 50135841895](https://github.com/YouthOpps/data-pipeline/actions/runs/50135841895)
and [run 50368891047](https://github.com/YouthOpps/data-pipeline/actions/runs/50368891047)
each stopped on missing predecessor artifacts during restoration. The adapter
checks this exact job sequence, immutable code and workflow, empty artifact
inventories and the owned archive and state digests. It binds the original
receipt to the original owner, settles only that reviewed outer check in a
copy, and raises completion and delay floors conservatively. Any new owner,
unassessed receipt, hold or altered evidence invalidates this migration.
The existing route, policy, taxonomy and two complete inventory checks still
apply. No current publication is inferred from this historical receipt.

[Production attempt 50500662550](https://github.com/YouthOpps/data-pipeline/actions/runs/50500662550)
restored the reviewed state above, then received an assessed homepage with
no unique reviewed bundle. Archive 17314783263 retains a completed physical
inventory receipt, job 155823053643 and head
`aaacaa62c1293d8851e6e31d517d735ba35d13ca`. The two reviewed attempts have
distinct exact receipt hashes. Only the exact second owner following the
original chain may complete that outer semantic check. Future missing bundle
checks fail collection and report only counts and up to twelve bounded local
script paths. They cannot follow any new path. A settled homepage must be
bound to the actual inventory receipt, exact original URL and healthy owned
journal. A complete new main script may emit bounded public route labels,
module names and support-type matches for review. A route mismatch stops the
refresh without contacting the catalogue. It can settle only the exact healthy
script receipt. Policy, refusal, transport, foreign paths or ownership failures are
never classified as a bundle review.

[Run 50503825146](https://github.com/YouthOpps/data-pipeline/actions/runs/50503825146)
verified the public main script and the API host, catalogue label and six
support labels. It did not confirm the prior programme link. Until the new
contract is reviewed, the collector reports bounded route names, public query
parameter names, identifier counts and candidate support-type IDs. It omits
parameter values, source text and publisher responses. These diagnostics
cannot authorize a new endpoint, change a record or relax the policy checks.

[Run 50504316363](https://github.com/YouthOpps/data-pipeline/actions/runs/50504316363)
confirmed a single catalogue label, four references to the native identifier
and no literal router path. For this application the adapter also compares
bounded allowlisted field sequences, template placeholders, query key usage
and adjacent category IDs in memory. A nearby field is a review clue only.
The diagnostic discards literal parameter values and never follows routes.
A changed client cannot supply a new published link by inference.

[Run 50504752024](https://github.com/YouthOpps/data-pipeline/actions/runs/50504752024)
confirmed the new public application, original API origin, catalogue route,
native ID fields and six support labels. Its search-sharing control is not
evidence of an individual programme link. For this exact application revision
(`d95525b67c4e9078df7bae26868d07572a280ca40787fedbee3a606ca6a21ee5`),
each ID and English label must occur together in one unambiguous object.
[Run 50510383863](https://github.com/YouthOpps/data-pipeline/actions/runs/50510383863)
rejected a flat-object interpretation. A single six-entry array may include
nested translation objects. Each record must still carry its own scalar ID
and exactly one reviewed English label. A label in a neighbouring row,
duplicate candidate arrays or a changed mapping cannot authorize collection.
Only the existing English catalogue endpoint is admitted, subject to the same
terms and publisher access checks. No replacement service is inferred.

[Run 50510900803](https://github.com/YouthOpps/data-pipeline/actions/runs/50510900803)
verified the six-label map and reached HTML at the historical share URL.
[Run 50511510531](https://github.com/YouthOpps/data-pipeline/actions/runs/50511510531)
found only a generic shell there, with no matching title, canonical URL,
Open Graph destination or programme anchor. The current share control
exposes a search, without proof of a link to a single programme.

For the exact reviewed application and bundle, programmes without a
publisher-supplied direct destination link
to the English catalogue entry actually fetched by the collector. The summary
asks visitors to look up that programme by title. No search string or deep
link is invented. The public catalogue still supplies each programme title,
native ID and support types. These must agree across both full inventories.
A nonempty destination field or a possible programme link in either inventory
stops publication for review. The previous historical share probe is retired.
The legal-page fingerprint, service, exact route and ownership checks still
apply. A catalogue-location deferral requires the healthy receipt for the
exact inventory request and cannot clear any refusal or pending request.

[Run 50512268069](https://github.com/YouthOpps/data-pipeline/actions/runs/50512268069)
reported a possible link in the inventory. Each subsequent scan separates
structured route fields, standalone URLs, catalogue-host references and
embedded HTML anchors. Only external references within descriptive prose
are treated as incidental. They are never followed, copied or used as
programme links. Relative links, bare anchors and possible direct destinations
stop publication. Diagnostics report counts by known field role and shape
without disclosing arbitrary keys, query values, destinations or source prose.

[Run 50512833076](https://github.com/YouthOpps/data-pipeline/actions/runs/50512833076)
found one standalone URL in a title. The previous published programme
`fr-campus-france-1745` identifies that exact
[Sciences Po destination](https://www.sciencespo.fr/students/fr/financer/bourses-aides-financieres/bourse-care/).
Only when the same native ID and exact URL occur together in both current
inventories is that link used, with a neutral title derived from the host
and path. The collector does not contact Sciences Po. All other fields
and programme links remain subject to review. This exception makes no
claim about the destination's current availability or applicant eligibility.

## Run and publication

```sh
python -B adapters/fr-campus-france/adapter.py
```

The sole live test requires a complete nonempty real collection, validates it
and prints the entire actual JSON array to stdout without writing records or
publishing. It refuses `DATA_SOURCE_TOKEN` before importing the adapter.

Only the maintainer-merged workflow runs:

```sh
python -B adapters/fr-campus-france/adapter.py --publish
```

Publication changes only
`YouthOpps/data-source/datas/fr-campus-france/{data,metadata}.json`, atomically
and with source-scoped GitHub App credentials. Restore/trust happens before
snapshot reads, and owned pacing or an eligible typed receipt is exported in `finally`, preserving failure
exit status. First failure creates no placeholder pair; later failure preserves
exact last-good data and success time, recording failure metadata when possible.
The metadata attribution identifies CampusBourses / Campus France. Tests and
static QA do not certify production publication.

## Validation evidence

The complete native non-publishing test on 15 October 2026 passed with **378**
real programme records, two matching complete inventories and no duplicate IDs.
The current website consumer accepted all 378 raw records, all 378 records after
expiry filtering, and the valid filtered-empty envelope in RAM. Actual wire
instrumentation observed eight publisher requests, a minimum 12.986-second
physical start gap, at most five starts per rolling minute and at least
30.049 seconds from inventory completion to the next inventory request.
Every actual output title, ID, share URL and support-type label was also compared
against the retained complete real catalogue response.

An earlier native attempt stopped safely on main-site robots HTTP 503; a bounded
normal diagnostic recovered HTTP 200 with unchanged rules before the successful
full retry. That failure is retained as a failure, not presented as successful
collection. Robots 5xx/network errors stop the run; no unrestricted fallback is
invented. Supplemental zero-publisher controls cover malformed counts, duplicate
IDs, changed types, full-state MAX restoration, redirects, retained denial,
recoverable/adaptive 429, exact-attempt chronology, expiry boundaries, atomic
empty success, first/later failure preservation and finally-export exit status.
These controls do not constitute production publication evidence.

## Redirect access checks

A visible publisher verification or denial body is checked before following a
content redirect, including HTTP 3xx responses. An ordinary redirect without a
challenge continues through the existing host, TLS, pacing and retry guards.
Robots-only handling is limited to the literal `/robots.txt` route on every
hop. A robots redirect to a content route stops before requesting that target;
its response is never treated as unavailable REP or a replacement robots policy.
Existing refusal holds, retained rate limits and source publication behavior
remain in force. This conditional-path correction does not clear an access hold
or certify a new publisher collection.

## Source display name

Published metadata uses `display_name` = **Campus France** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Hidden page content

Challenge detection reads visible content and preserves nested suppression.
Hidden attributes, `aria-hidden="true"`, inline display/visibility declarations and
script/footer/navigation decorations do not create an access hold. Block starts
close an open paragraph in HTML button scope, without losing suppression from
an outer hidden ancestor. This is a bounded text inspector, not a full HTML5
renderer or external stylesheet engine. Explicit
visible child visibility and void elements retain their DOM behavior. Genuine
primary verification or denial text still stops content access before a redirect,
including HTTP 200, 302 and human-verification 429 responses. Existing holds and
rate-limit budgets remain retained; this correction does not clear old state or
certify a new publisher collection.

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


## Current continuity maintenance — issue #417

Owned journal reads accumulate legal short reads and verify both metadata and
acknowledged bytes. Writes acknowledge each truncate/partial-write generation;
a changed current inode or observed stronger in-place update is preserved and
refused. Original retained descriptors, parent identity and actual lock owners
are checked before each request and export. Own close failures propagate even
when a parent exception is active. Unsafe foreign paths are preserved; an
unhealthy export is invalidated only through the original acquired authority.
These checks are advisory and observational, not filesystem compare-and-swap.

The earlier #295/#328/#361 repairs and their original qualification remain
historical context. This migration supersedes their legacy schema, six-key-only
export and header-only 429 descriptions. It does not identify the hidden
historical metadata subcause, certify renewed publisher access, or treat the
historical 378-record collection as fresh production proof.

OFF readiness uses actual functions with disposable private journals and inert
HTTPResponse producers: all 24 immutable prewire boundaries, the real 427-byte
archive through returned and HTTPError 302s, full family ownership/MAX history,
both taxonomy guards and conservative peers, all three HTTP-date forms, framing,
transport/body/close/persistence faults, original main proof/restore/export,
source-bound one-use initialization and outside success/launch boundaries.
Current website-consumer positive, empty, expired and wrong-source readiness
initially used explicitly synthetic records. The first original test invocation
stopped on extra harness arguments before its test method could run. The
unchanged source and sole test were then exercised with the corrected observer,
which tracked the adapter module imported by the test itself.

The original non-publishing test on 17 November 2026 collected 379 records in
eight complete physical responses and five logical reads. The website consumer
accepted all 379 current records. Full replay of the captured logical bodies
reproduced the material records, and all 19 acknowledged journal writes matched
their requested bytes. No actual record in this collection was expired; the
observer also exercised the valid empty consumer case. The minimum physical and
inventory gaps were 12.206 and 30.009 seconds, with at most five starts in a
rolling minute.

The hosted floor preserves 63 distinct observations: the prior 47, eight
durable reservations, and eight actual physical starts. The retained local
journal has four rolling starts after pruning; it is not the source of the full
history by itself. This floor retains existing unknown history, the strongest
scalar constraints and the last settled owner. The local initializer grant is
disabled in the hosted change. Production requires a separate maintainer
decision and the usual oldest-to-newest ownership checks against the latest
authenticated predecessor.

### Scoped hosted native review for #543

The sole original nonpublishing test may run on the separately reviewed
`qa/campus543-native` branch only under its finite authority. The adapter checks
its real GitHub run, attempt 1, single `native` job, branch and workflow identity;
immutable source, original test, observer and workflow bytes; an unexpired grant;
and exactly one run in that QA branch's workflow inventory. Publication tokens
and `--publish` are refused. This does not impersonate a main-branch run.

Production must be manually paused, with its complete attempt history terminal.
The normal owned-state restoration still runs, including the exact #543 gap
proof and authentic predecessor. The adapter repeats pause, genuine QA identity
and predecessor checks immediately before the first publisher opener, after the
existing startup quiet period. Source concurrency remains shared with normal
production. The source's bounded finalizer exports its genuine QA-owned terminal
state before closing journal descriptors. A separate independently reviewed
terminal-state handback is required before production resumes; a passing
collection alone does not authorize restoring the pre-QA allowance. The one-use QA authority is retired in the production candidate.

The authorized hosted native run `47061396947/1` completed on December 3, 2026
with 379 complete raw and current records. All eight physical responses and
19 successful journal writes were retained for private independent review;
actual raw/current IDs matched the pinned website consumer. No actual collected
record was expired; the valid-empty consumer case remained a separately labeled
check. Minimum observed physical/inventory gaps were 12.2167/30.0254 seconds.
The actual terminal journal matched the genuine QA-owned exported envelope.

Production handback binds that exact run, successful job, immutable producer,
owned archive digest and terminal-state digest. On the first resumed production
restore, the original authenticated predecessor and the actual QA archive are
both verified. The QA terminal state is merged first, and historical floors
retain their original observation chronology while being combined. Only the
final merge into the owned journal advances observation time. Newly authorized
empty journal creation starts from the verified incoming state itself, rather
than a fresh empty budget. Existing newer journals retain their own identities
and stronger constraints; established empty/missing journals remain errors.
This preserves actual request/flight IDs as
well as numeric restrictions. A later normal owner must start after the QA job
finished and retain its constraints; the immutable accepted floor continues to
join MAX values and request history without requiring a perpetually retained QA
archive. Missing, changed, pending or downgraded evidence stops access. This
handoff does not make a missing newer production artifact eligible for fallback.
