# FRSE public programmes and calls

> **Current execution:** run [fetch-pl-frse](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pl-frse.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Standalone `pl-frse` adapter for [Fundacja Rozwoju Systemu Edukacji](https://www.frse.org.pl/), the Polish Erasmus+ and European Solidarity Corps national agency.

## Discovery and coverage

Each collection exhausts the advertised pages of the public [funding](https://www.frse.org.pl/finansowanie-projektow) and [competitions](https://www.frse.org.pl/konkursy) catalogues using their public history queries. The [events](https://www.frse.org.pl/wydarzenia-i-szkolenia) catalogue uses one consistent all-filter public calendar frontier, described below. Repeated, empty or excessive pagination fails collection. Funding and event details, current homepage call announcements, related call announcements and linked HTML rules are read dynamically. The general news archive and external aggregators are not enumerated. The official news archive advertised 206 pages during the 2026-12-01 investigation; this adapter does not claim exhaustive news-archive coverage.

Previously published news calls with unknown or not-yet-expired deadlines are also fetched and parsed again on every collection, independently of rotating homepage recommendations. Explicitly closed prior calls are not seeded. Only candidate URLs and categories are carried forward; previous titles, deadlines and other opportunity facts are never copied into a successful replacement. A failed required revalidation preserves the last-good pair, including on HTTP 404.

The first successful revision of this discovery path reads the authenticated immutable source pair at `46da41def9a9e0f91337f8f391a4a91722260e35` to recover all previously published, still-relevant news candidates lost during recommendation rotation. Every candidate still requires current publisher retrieval and parsing. For recovered IDs absent from the current pair, only original `created_at` and `first_seen_at` timestamps survive from the authenticated historical pair; current records take precedence, and recovered records receive fresh semantic/check timestamps. Success atomically records `news_revalidation_version: 1` in source metadata; later runs use the current published frontier without repeating the historical recovery. The nonpublishing test reads the same pinned source inventory with read-only credentials. Explicit results-only retrospective news is excluded; an article with a current public call is retained even when it mentions previous winners.

Jobs are separated by actual FRSE recruitment reference. Named competition anchors become separate opportunities, including the four [Erasmus+ anniversary calls](https://erasmusplus.org.pl/konkursy-40-lat-erasmus), with their independently applicable conditions and dates. Supporting catalogues and regulations are attached to actual calls rather than published as duplicate opportunities. Nomination-only awards, winner pages, charity activities and generic celebrations are excluded with diagnostics. The two available WorldSkills HTML overviews are retained with explicit external-condition limits; no WorldSkills origin is accessed.

Full substantive HTML stays in process memory. `details` publishes categorized short attributed factual extracts, field labels, official links and a digest of complete material, including later conditions. It does not reproduce full articles or rulebooks. Changes beyond the introduction affect the digest and semantic freshness; matching factual clauses also affect extracted fields. Summaries are original templates, not publisher introduction excerpts. Discovery and validation impose no fixed opportunity count. Extracts remain attributed publisher text; no new licence or comprehensive reuse permission is claimed.

## Dates and identities

- Existing IDs hash `pl-frse|<canonical URL>`. Jobs append the literal `FRSE/<number>/<year>` reference; named suboffers include the publisher's fragment. The solidarity-project supporting-organisation view is attached to the original young-group identity, whose canonical page always supplies the title and primary fields.
- Only explicit complete application closing dates are normalized. Partial/yearless dates, event dates, project periods, result announcements and projected schedules do not fabricate deadlines. Multiple different closings stay in `application_dates`, with a null universal deadline.
- Field labels remain part of date context: project duration/completion fields, including BCU's project completion date, cannot supply an application deadline. Recurring course catalogues, annual events, schedules and links to historical editions are classified as programme overviews from their current HTML evidence, not promoted to dated calls.
- Unzoned public-call clocks remain date-only. No timezone is invented; a date-only closing is not expired on that day. Future dates alone do not establish open status. Future closure wording does not establish completed closure. Participant overviews do not inherit the institution's grant closure.
- Publisher country remains Poland. Residence, institution location and affiliation are not passport-nationality filters. Unknown destination and nationality eligibility remain unspecified.
- PDF links are retained, but their contents are not parsed or reproduced. PDF-only conditions and deadlines remain unverified. HTML overview amounts and conditions are source-reported and may be superseded by governing guides; former manually reviewed PDF facts are not silently treated as current. Each record states these limits.
- Successful refresh preserves `created_at`, `first_seen_at`, and unchanged semantic `updated_at`. Every record receives the same collection-completion `last_checked_at`.

### Governing conflicts and migration

Four historically identified conflicts remain explicitly unresolved, not corrected using frozen facts: VET staff courses (overview 2–30 versus previously reviewed guide 2–10 days), EMDM (overview EUR 55,000 versus guide EUR 60,000), Jean Monnet policy networks (Canada/USA versus EU–India), and EMJM's omitted residence-country mobility conditions. Each affected record carries `source_conflicts`, an explicit warning that its overview is not governing evidence, and current guide links discovered from the official documents index. The adapter does not claim that the historical guide facts remain current.

Compared with the former 53 manually summarized records, HTML-only extraction deliberately leaves PDF-only deadlines, benefits and eligibility unverified, does not infer destination countries, and replaces hand-authored factual summaries with live factual extracts and templated summaries. Governing conflicts are not silently resolved in favour of HTML. WorldSkills additions are only FRSE overviews: their record-level limits explicitly leave dedicated eligibility, costs and recruitment dates unverified. No current dedicated-rule verification is claimed.

## Access and reuse

Requests use the six previously reviewed official origins: `www.frse.org.pl`, `erasmusplus.org.pl`, `eks.org.pl`, `etwinning.pl`, `selfieplus.frse.org.pl`, and `eduinspiracje.org.pl`. Robots checks precede access. Privacy/cookie policy guards remain separate from changing opportunity facts; changed legal text or applicable links still require review. Missing or ambiguous legal containers fail closed. Navigation, footers and newsletter forms outside those containers are not access-policy inputs. Privacy notices are not content licences. Records retain source links and FRSE attribution; no photographs, PDFs, applicant submissions or completed forms are published. No permission request or other message was sent.

The scoped policy migration used eight genuine responses that first matched all previous reviewed whole-page hashes. Within the unique `main`, legal selectors are `section.text_desc_box` (eTwinning), `section.standard_text_page` (Erasmus+), `section.text_page` (EKS, Selfie+, EDUinspiracje), and `div.split_view` (FRSE). FRSE's latter container includes the adjacent programme-specific privacy links, not just its `section.about` prose. Scoped hashes bind complete legal text and literal links; no blind whole-page fingerprint refresh was used.

The shared publisher allowance retains at most five physical request starts
per rolling minute, at least 12.2 seconds between starts across origins,
redirects and retries, and a 60-second preparation floor. The same secure
family pacing namespace, collection locks, legacy migration, stronger limits,
embargoes and refusal flags are preserved. Trusted Action state now also
retains future adaptive 429 restrictions. Refusals and unsafe redirects stop
collection. There is one bounded 503 retry, not a whole-collection retry.

## Validation and publication


The sole live, nonpublishing test validates all actual records and emits the complete JSON on stdout, with diagnostics on stderr. Responses and records stay in memory. Checks in that same test perturb a late field of genuine retrieved HTML, verify freshness and distinguish full closing dates from unknown/projected/event/project dates. These checks do not substitute fixtures for real retrieval. The test receives no publication credential and writes no dataset files.

Collection retains its absolute 2,400-second bound and request-start guard. Total execution remains bounded to 2,790 seconds, with separate publication/failure phases and reserved pacing export. An incomplete or oversized frontier fails rather than publishing partial data. If a required detail page returns HTTP 404, stderr lists the referring catalogue, homepage or detail paths observed before the failure. Query parameters are omitted. For the three EDU awards, an exact rules-page 404 requires a unique official catalogue card pairing that rules URL with its overview, current eligibility evidence, and no dependency from another detail. EduInspiracje and EDUinspiracje Media are excluded only for explicit nomination-only eligibility. EDUinspirator self-applicants retain the original award ID and receive the official overview URL, with unverified edition rules and no assertion that applications are open. Explicitly expired dates and closure remain effective. Other missing required rules still fail the collection.

Production remains `python -B adapters/pl-frse/adapter.py --publish`,
atomically publishing only
`YouthOpps/data-source/datas/pl-frse/{data,metadata}.json` with conflict
detection. First failure creates no folder. Later failure preserves last-good
records and success timestamps, updating failure metadata only for an
unchanged validated pair. The matching workflow is unchanged; its old
bootstrap value grants no fallback for this mature family. The newest-attempt
rules below apply. Tests do not exercise publication; production Actions are
not used as tests. Independent review is required before PR handoff.

## Expired-record cleanup


Successful refreshes validate the complete fetched inventory before removing
records with verified past application deadlines. Offset-aware timestamps are
compared as instants; equality with the closing instant remains eligible.
No official timezone is established for date-only deadlines. Cleanup waits
until the date has ended worldwide (UTC−12), a conservative certainty bound,
not an inferred publisher timezone. Explicit publisher offsets take precedence.
Missing deadlines, ambiguous deadlines represented as null, status labels,
record age and absence from a response are never expiry evidence. The existing
publication contract replaces the complete source inventory; old records are
not merged back into the replacement. Known news candidates are re-fetched as
described above; discovery continuity never substitutes old content for fresh
retrieval. Consequently expired old records cannot
survive a successful replacement, including when rediscovered with a verified
past deadline. Current records with missing deadlines remain eligible.

The filtered data (including an empty subset after valid nonempty retrieval)
and success metadata are committed atomically only
under this source's paths. An empty/invalid raw response or fetch, parse,
validation or publication failure preserves last-good data and its success
timestamp; safe failure metadata may be updated. Tests never publish.

## Bot identity

This adapter sends the following identifying HTTP header:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot information page](https://youthopps.org/bot/) explains the project
and provides contact and indexing-removal information. This identity does not
grant source access or clear retained refusals. Robots checks use the
advertised product token. Applicable current and legacy product groups must
both permit access; restrictive rate and delay directives remain effective.
The physical/page limits are described below; backoff and durable family
identities are retained. Existing disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **07:45 UTC** (`45 7 * * *`).
This fixed time was selected randomly within a staggered daily timetable; it
is not randomized again on each run. Main-merge and manual triggers remain
available, so this is one scheduled run per day, not a hard limit on all runs.
GitHub can delay scheduled events; the existing publication concurrency
serializes source jobs when they queue. Existing disabled workflows remain
disabled until their access hold is separately resolved.

### Pagination spacing

All advertised catalogue pages, homepage call discovery and the official
document index wait at least 30 seconds after the preceding physical inventory
response completes. Redirect hops and the existing same-page transient retry
retain this purpose and wait; a 429 never makes another same-run source
request. Cached documents make no physical request or completion update.
Separate detail, policy and robots requests retain the physical floor without
a permanent 30-second detail interval. Stronger retained page gaps take
precedence; the first inventory clock after restoration conservatively covers
that gap across restarts. Complete discovery, parsing, validation and atomic
publication remain unchanged.

## Workflow concurrency

`youthopps-frse-publisher-v1` serializes runs of this source. Up to 100 pending
runs are retained (`queue: max`); active runs are not cancelled
(`cancel-in-progress: false`). Unrelated publisher families may collect and
publish in parallel. Existing source-only atomic publication rebases on
unrelated repository updates, uses up to three publication attempts, and never
force-overwrites newer data.

## Source display name

Published metadata uses `display_name` = **FRSE** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Conditional rate-limit and state maintenance (#220)

Issue #220 changed conditional rate-limit handling and state restoration while
retaining the older normal pacing floors. Issue #224 replaces those floors
with 12.2 seconds, five starts per rolling minute and a 30-second physical
inventory completion guard. Source identity, factual parsing, validation,
complete frontiers, collection/job/token caps and daily schedules are
retained.

A future ordinary HTTP 429 stops the current run. Before reading at most 64
KiB of error evidence, retain at least 1,800 seconds of cooldown, doubling on
each new observed 429, or any longer valid Retry-After/known embargo. Double
the **current** retained physical and inventory intervals with minimums of
12.2 and 30 seconds. Both intervals, the observed new-event count, typed
historical-unknown flag and embargo survive failure/export/restoration.
Completion of the error read retains the stricter physical/page completion
guard too. Existing stronger constraints remain MAX. Unusable negative, zero,
stale, malformed or out-of-range 429 timing is not a new access hold, on any
status. Genuine content refusals remain independent hard holds; valid longer
timing is retained on every status.

The finite schema-1 migration described below preserves the known owned
state without clearing its blocked flag, starts, interval or embargo. A missing
new-event count means no events observed **since this change**, not proof that
no historical 429 occurred. The durable `legacy_rate_history_unknown` boolean
defaults to true for old/missing state and merges with logical OR through
restore/export, so a later process cannot mistake zero new events for known
complete history. Unknown or mixed old holds remain held and require separate
provenance review. Counts beyond the finite 0–100 range fail closed; a retained
count of 100 stops before another source request. Increased gaps may exhaust
unchanged collection limits; a later complete run is not guaranteed.

The source-local visible-text reader also inspects bounded HTML before
redirect follow or ordinary response processing. A genuine visible
human-verification/CAPTCHA challenge or genuine challenge HEAD title retains a
hard hold as well as the timer. Ordinary rate-limit wording, hidden content,
scripts, unrelated footer/navigation/aside notices and a fake body TITLE do
not alone create a hold. The normal source DOM parser is unchanged. A
body-read failure retains the saved timer and makes no same-run retry.

Hosted restoration requires the current run with exact workflow/source/head and
attempt identity. Every completed job must explicitly name the main branch.
Completed attempts are ordered by authenticated exact-attempt
job completion, including the previous attempt behind a queued older-ID rerun
and the current run's previous attempt. Missing/partial jobs, mismatched heads,
ambiguous completion ties or absent current runs fail closed. Mutable run
updated_at is not completion evidence. Restore the newest applicable exact owned
artifact, verify run/head/digest/envelope/source/schema, and MAX merge all
restrictions; a missing newest artifact never permits an older fallback or a new
allowance. Existing first-family bootstrap cannot replace mature state.

Issue #220 validation reused genuine successful native evidence for unchanged
factual behavior; those checks did not establish new physical pacing. The
then-current record consumer and dependency are byte-identical to the current
consumer. Current actual source records and metadata pass complete RAM
loadData checks, with actual filtering, derived expiry/empty controls and
last-good failure preservation separately identified. Original complete native
stdout was not saved or reconstructed from later publication. Actual mature
owned ZIP state was restored through the real downloader/decoder into isolated
temporary state; no live publisher family state was written. Error/chronology
controls are inert and are not historical publisher responses or measured
physical network gaps.

FRSE's prior genuine complete native collection contained sixty records; its
current published snapshot contains fifty-four. The original sixty were fully
validated by the identical record validator at collection time. This change
replays the actual current fifty-four through complete loadData; it does not
claim that all sixty original native records are still retained for replay.

Content HTTP 401/403/451 retains a hard hold independently of Retry-After. For
literal robots.txt retrieval only, every HTTP 4xx except 429 is unavailable
REP and creates no new content hold. Old true/unknown holds remain unchanged.
Robots purpose is checked on each physical hop; a redirect outside literal
`/robots.txt` is rejected before following it. Valid explicit robots rules,
stricter delays and rate restrictions remain effective.

## Physical pacing migration (#224)

The existing secure family path and exclusive collector lock retain all known
request history, embargoes, stronger physical/page intervals, observed new-429
counts, historical-unknown markers and genuine holds. Authentic older 6/12
state remains readable; effective floors are raised with MAX before access.
The bounded legacy ten-entry journal is retained, while the fifth-most-recent
start gates any new request when at least five are still inside a minute.
Completion gates protect actual transport starts, including failed reads and
redirects, rather than relying on reservations alone. New restrictions survive
failure and exact newest-owned-artifact restoration; no older fallback or
fresh allowance is introduced.

Bounded actual HTML is inspected before any redirect follow, including obvious
HTML with a missing or wrong MIME. Ordinary JS/JSON/PDF text is not
interpreted as HTML. The accepted visible-text algorithm excludes
hidden/style/script and unrelated chrome, and distinguishes informational
support wording from a real visible title or primary refusal. A genuine
challenge 429 retains both timer and hold; ordinary rate limiting stays timed.
Body-read failure retains saved timers. Factual HTML parsing and public record
fields are unchanged.

The existing hard collection/run/job limits and one-hour pre-minted App token
are unchanged. Larger complete frontiers, slow responses or stronger retained
backoff can exhaust a cap; such a run fails and preserves last-good data
rather than truncating, raising a cap or resetting state. Earlier
native/consumer receipts establish historical unchanged factual coverage, not
current 12.2/30 timing. This candidate requires independent pre-access review
and a separately released full current native test with complete RAM
response/stdout and consumer evidence before merge; no new native or
production result is claimed here.

### Local and hosted restoration

Every process restores fresh complete source workflow history and the newest
exact owned ZIP before any publisher request, using read-only `GITHUB_TOKEN`
access to Actions metadata/artifacts. Local collection requires all family
runs to be terminal; a queued or active attempt stops it. Hosted collection
retains mandatory current-run/attempt/head validation and exact completed
prior-attempt chronology. Missing mature history, a newer missing/expired
artifact or an identity/digest mismatch fails closed without bootstrap or
older fallback. The existing exclusive collection and state locks protect the
restrictive MAX merge into the original journal. A stronger hosted
hold/backoff therefore also blocks a later local test. Native tests need the
read-only state credential but never a publication token; they still run the
unchanged sole live test.

Local collection also requires the exact source workflow to be manually paused
by the maintainer. Its immutable workflow ID, own file path and
`disabled_manually` state are freshly checked before history and immediately
before the first publisher request after startup quiet. A changed/enabled
workflow stops before that request. This is a first-request coordination guard,
not per-page GitHub polling; maintain the pause for the complete local run.
Hosted workflow behavior and the daily schedule are unchanged.

A failed physical-completion persistence write blocks further source access and
refuses export. Any safely owned stale artifact is invalidated instead of
handing incomplete restrictions to the next runner. This error-only guard does
not change a successful collection or a healthy state export.

## Journal ownership maintenance (#295)

Publisher journal reads and writes retain the acquired original RW descriptor,
parent identity and file generation. They check that authority again before
transport and export. A changed name, generation, lock or descriptor fails the
publisher gate; cleanup never adopts or truncates the stronger replacement.
Serialization, write, fsync and release failures remain sticky for the process.
Cleanup attempts independent original descriptors and preserves a prior error.
Safe owned artifact output is invalidated before best-effort signaling or
unlink; foreign descriptors and unsafe existing output are preserved.

Journal updates now write through the retained, locked inode instead of
replacing it by pathname. This deliberately trades atomic journal availability
for original inode ownership: an interrupted update may leave an empty or
partial mature journal, which fails closed. It cannot be healed from an older
hosted artifact. The actual data publication still uses its existing atomic
GitHub transaction.

Only an actually newly created hosted publisher namespace, during its verified
latest-owned restoration, can initialize neutral state for the incoming MAX
merge. An existing directory with missing or empty state fails closed. GitHub
publication transport does not establish publisher namespace creation proof.

This maintenance preserves source facts, frontier, dates, expiry rules, schemas,
seeds, history pins, pacing limits, retries, publication and workflow settings.
Validation uses actual functions with inert transport and private journals, plus
prior accepted native evidence for unchanged collection functions. It does not
certify a new crawl, production run or every legacy runtime contract. Artifact
output assumes the existing trusted private job/temporary-directory boundary; it
cannot authenticate an arbitrary concurrent same-UID writer forging output.

The earlier native acceptance remains historical evidence. This patch does not
claim a fresh full-body replay from expired RAM or a new publisher request.

Reference: https://github.com/YouthOpps/data-pipeline/issues/295

## Complete calendar frontier and durable continuity (#384)

The implicit events HTML page and the explicit all-filter calendar do not have
the same first page. Mixing the implicit first page with explicit subsequent
pages repeated real cards and correctly failed completeness. Collection now
reads the actual `PioroMyCalendar2` configuration and filter inputs, then starts
at page 1 of that public GET calendar with the same parameters for every page.
It follows the advertised contiguous frontier dynamically; active-page identity,
filter context, total pages and unique card URLs must reconcile. The entry's
separate static programme cards remain included. New advertised pages require
no fixed-count update. Research reconciled 17 calendar links across five pages
and 15 static programme links; those counts are evidence, not production caps.

The calendar request uses the declared YouthOppsBot identity and ordinary
same-origin AJAX headers. Only unexpired anonymous session cookies actually
issued by the public entry are held in RAM and sent to its exact calendar
endpoint. No application/login route, constructor token, XSRF token, private API
or browser identity is used. Redirects cannot forward the cookie elsewhere.
Funding, competitions, governing materials, stable URL-derived identities,
factual parsers and expiry/publication rules remain in scope.

Schema 3 persists `in_flight=true` before every physical publisher request and
before cached REP policy application. Full body assessment and successful
response closure are required before settlement. TLS, incomplete body, unsafe
policy parsing, storage or closure failures retain pending state or invalidate
the original owned journal; another process cannot restore an older healthy
artifact over that uncertainty. Current and legacy REP identities, genuine
refusals, unknown historical access/rate provenance, all stronger MAX constraints
and rolling physical history remain effective. Independent descriptor probes
verify locks during their held scopes without hiding accidental unlocks by
reacquiring them. The collection lifecycle lock remains continuously held.

A received 429 first durably increases its physical/page gaps, event count and
cooldown, then assesses at most 64 KiB of actual response evidence. A visible
challenge retains an access hold as well as the timer. Ordinary assessed 429
stops without another request; incomplete reading or closure remains pending.
This replaces the header-only healthy settlement introduced by #328, which
could not classify a challenge in an unread body.

Only the exact six-key owned artifact 14252313258 from run 43918525358/1,
including its ZIP, producer head and state digest, may use the legacy decoder.
The local migration likewise requires the exact settled research journal bytes.
The reviewed research transition conservatively unions all 22 actual starts,
58 journal observations and existing owned constraints, including reservation
history, and retains the separately assessed closed HTTP 500 provenance. Its
historical failed research guard is never cleared. No unknown pending state is
converted into permission. Future artifacts use the strict nine-key envelope
with immutable producer head, source digest and canonical state digest.

The complete original native test for #384 passed in 1,885.989 seconds and
received independent acceptance in [the issue evidence](https://github.com/YouthOpps/data-pipeline/issues/384#issuecomment-6948839009).
All 112 responses and 643 journal writes were verified. The exact complete
replay yields 69 raw records; the actual website consumer accepts 61 current
records and removes all eight expired records. Production handoff and activation
remain separate review gates. Inert fault controls are not publisher runs.

GitHub metadata transport accepts only `api.github.com`, without redirects.
Artifact download permits only the observed `.blob.core.windows.net` and
`.actions.githubusercontent.com` storage families at the authenticated initial
302 boundary and every later storage hop. Publisher hosts and unrelated public
HTTPS endpoints cannot use this transport to avoid publisher controls. Credentials,
explicit ports (including empty port syntax), trailing-dot hosts, fragments and
suffix lookalikes fail before their opener; storage requests carry no API
Authorization or Cookie headers. The actual owned ZIP and producer/state digest
checks remain mandatory.

Every observed `Retry-After` field contributes its supported future MAX;
duplicate short/long fields and separate HTTP dates cannot hide a stronger
value. Known 429 strike, doubled current spacing and minimum cooldown, or a
known content 401/403/451 hold, are durably written before header parsing.
Supported stronger timing is retained even when another field has an
unrepresentable positive duration. Unsupported positive or ambiguously combined
date fields stop with pending ownership, without reading the body or allowing
an older artifact to clear that uncertainty on restart. Ordinary absent,
malformed nonrestrictive, zero, negative and stale values create no access hold.

A successful robots response must have one explicit `text/plain` content type
and a valid plaintext REP body. HTML MIME, HTML markup hidden among plausible
User-agent lines, missing/ambiguous MIME, junk and unsupported selected timing
remain unresolved pending transactions. They do not invent a content-refusal
hold. Valid empty/comment-only policies and genuine allow/delay/disallow rules
retain their existing meanings. All six captured source robots responses were
text/plain and pass the stricter representation check.

Local startup requires the existing owned family directory and a nonempty
journal before workflow metadata access or namespace setup. It pins the parent
through startup, so removal between that check and restoration cannot become a
new initialization allowance. A wholly missing local namespace, missing/empty
journal, or lost pending/MAX state cannot be recreated from an older artifact.
Fresh hosted runners retain their separately verified owned-artifact path;
this protection does not initialize or reset local state.

The local precheck also retains the original RW journal descriptor and its
acknowledged byte/metadata generation across workflow metadata reads. Replacing
the named journal with a valid older file or modifying its contents in place
cannot make restoration adopt weaker state. The failure remains sticky and
leaves the replacement untouched; existing pending state refuses before any
metadata request.

The complete captured discovery graph requires 106 content requests and six
origin robots checks. Replaying all captured inputs yields 69 raw records,
61 current records and eight expired records. This is offline evidence, not a
successful complete native run: the earlier observable native stopped at its
remaining-budget guard after 96 responses; the first attempt is unverifiable.
Measured response durations, unchanged 12.2-second request spacing and
30-second inventory spacing predict about 1,900 seconds including startup.
Collection now has a 2,400-second bound; the whole run has 2,790 seconds,
retaining the existing publication, failure-state and export reserves. The
Actions job allows 55 minutes. The 120-second physical-request reserve, all
pacing constraints and complete-frontier rejection remain unchanged. These
bounds do not permit truncation or guarantee success if the source grows.

The hosted handoff is committed in this standalone adapter, not supplied as an
initialization environment variable. It is applied only after fresh family
history selects the actual newest owned artifact and the strict decoder verifies
that artifact. An absent, expired, ambiguous or malformed newest artifact still
refuses collection; the handoff never searches backward or replaces ownership.
The exact known legacy six-key owner remains separately pinned. Future owners
require the complete nine-key producer/source/state envelope. Stronger incoming
constraints, actual refusal and unresolved pending state retain their effects.

The handoff unions 515 observed timing/start witnesses from all available
journals, 232 later physical receipts and the earlier reviewed research state.
The first native remains UNVERIFIABLE: only its surviving exact final numeric
state is retained, and lost response receipts are not invented. The second
native's genuine failure and the separately assessed HTTP500 research guard
remain recorded. Unknown legacy access/rate history is preserved. Actual writer,
rolling-window pruning and exported-envelope controls verify this state without
changing the established local namespace.

The old workflow blob is historical provenance only. Hosted startup separately
checks the exact current workflow ID, main workflow reference, executing commit
and committed workflow bytes. The obsolete `FRSE_PACING_BOOTSTRAP` is removed
only because the complete conservative state is now retained in source. The
workflow must remain disabled until independent final handoff review and an
explicit activation decision.

Hosted restoration also has an explicit source-level final approval gate.
`_HOSTED_HANDOFF_EVIDENCE` is `None` until the final handoff decision is recorded
in a dedicated issue #384 comment. The native-test acceptance comment is not
that decision. Missing, malformed or native-only evidence refuses after the
actual owned decoder, before any restored journal write or publisher access.
Disabling the workflow externally is an additional control, not this gate.

Production verifies the newest original pacing artifact before combining it with the reviewed [initial test](https://github.com/YouthOpps/data-pipeline/actions/runs/45966438770), [bounded research](https://github.com/YouthOpps/data-pipeline/actions/runs/45970910663) and [final native test](https://github.com/YouthOpps/data-pipeline/actions/runs/45972134394) timing states. The hash-bound handback preserves the terminal timers, holds, request starts and existing access history.


## Known-news continuity verification (2026-12-01, issue #537)

The sole nonpublishing native run [46599849983](https://github.com/YouthOpps/data-pipeline/actions/runs/46599849983) passed on collection revision `3509b7a0`: 101 physical responses, 577 matching journal writes, minimum completion spacing 12.203913 seconds and minimum inventory spacing 30.004840 seconds. It produced 60 valid raw records and 53 after the existing deadline cleanup. The current website consumer accepted every raw and filtered native ID, the actual expired subset and a valid empty envelope. Complete input and stdout were retained encrypted for independent review. Later temporal-only recovery wiring preserves the same five candidate news URLs; actual-output replay verifies original creation timestamps without another publisher scan. The final committed handback preserves the independently reviewed native terminal state through the existing mature-state merge path.

Compared with the previous 64 published records, the candidate adds the restored eTwinning call and four currently advertised calendar entries, removes the verified results-only recap, and removes 15 entries no longer present in the publisher's complete current two-page dated calendar frontier. The calendar implementation is unchanged. Retained evidence establishes November dates/references for six of those 15 entries; the other nine event dates remain unverified. Their absence is an inventory change, **not verified expiry** or proof of withdrawal from all future calendars. Seven independently deadline-expired raw records are filtered; they were already absent from the previous published pair. News continuity does not claim exhaustive coverage of the 206-page general news archive or change the calendar's advertised current-window boundary.
