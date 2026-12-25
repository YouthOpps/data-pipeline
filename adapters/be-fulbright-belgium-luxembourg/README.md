# Fulbright Belgium and Luxembourg

> **Current execution:** run [fetch-be-fulbright-belgium-luxembourg](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-be-fulbright-belgium-luxembourg.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This source indexes award facts published by the Commission for Educational
Exchange between the United States, Belgium, and Luxembourg on
<https://www.fulbright.be/>. The stable entry is the
[Belgian/Luxembourgish awards directory](https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/).
The issue's original [2027–28 announcement](https://www.fulbright.be/news/2027-28-competition-open/)
established the initial competition. Its application period has since closed;
current availability is re-read from the commission, not inferred from that news.

## Access, attribution and scope

Normal verified HTTPS works. On 15 October 2026 both official robots routes
returned HTTP 404, replacing the earlier recorded upstream certificate failure.
The adapter retrieves robots during every complete collection; HTTP 4xx other
than 429 means the REP file is unavailable, consistent with RFC 9309 section
2.3.1.3. It never treats a denied award page as an unavailable robots file.
HTTP 5xx, transport/TLS failure, explicit robots disallow and rate-limit responses
remain failures. Applicable new and legacy product groups must independently
permit access; the strongest applicable crawl delay/request rate is retained.

The published privacy and cookie notices concern visitor data; the footer states
all rights reserved. No broad content licence is claimed, and no source-specific
automation prohibition was identified on these routes during development. The
index contains titles, factual conditions, amounts, dates, original links and
brief original English summaries. It does not redistribute full descriptions,
images, testimonials, contact details, applicant data or application forms.
Original commission/university terms remain authoritative.

Every physical HTTP request declares:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The [bot page](https://youthopps.org/bot/) describes the crawler and human-reviewed
contact/removal process. This identity never clears a prior refusal or backoff.

The initial complete own-site inventory yielded **42 raw records** before
expiry cleanup:

- Four outgoing tracks: graduate study, doctoral research, postdoctoral
  research/lecturing, and SUSI secondary-educator institutes.
- Five incoming routes: U.S. student study/research, scholar research/lecturing,
  English Teaching Assistantships, Inter-Country Lecturing, and Specialist
  institutional projects.
- All 31 named LL.M. partner-institution sections, including their actual
  amount/tuition conditions. These are automatic consideration within Fulbright
  selection, not 31 separate guaranteed grants. University admission is separate.
- The two explicitly named Harvard Boas awards: Graduate Study and International
  Legal Studies, with distinct full/need-based partial funding.

The [partner directory](https://www.fulbright.be/grants-for-belgian-and-luxembourgish-citizens/fulbright-partner-awards/)
and the two citizenship directories are read completely. Literal own-site award
links are followed; a new unsupported track fails for review rather than being
silently omitted. Partner sections are discovered from actual headings, not a
fixed list of institutions or stored descriptions. The initial outgoing directory
is checked again before accepting a complete collection.

External Schuman, IIE/U.S. Student, U.S. Scholar and university catalogs are
explicitly delegated sources; their separate worldwide award inventories are
not claimed as part of this `fulbright.be` source. Their official links remain on
the commission's original pages. Generic study advice, news, testimonials,
alumni profiles, donation pages and FAQ pages do not become opportunities.

## Identity and factual interpretation

IDs use the source slug plus the commission's numeric WordPress page ID. The
31 partner records also use each actual Elementor heading component's native
ID; Harvard's two named programmes have fixed `graduate-study` and
`international-legal-studies` suffixes. Identity never depends on row order or a
mutable display title. Final IDs are ASCII alphanumeric kebab-case and duplicates
are rejected case-insensitively after all native assignments.

Outgoing citizen eligibility is BE/LU; SUSI specifically requires Belgian
citizenship. Incoming student/scholar/ETA routes concern U.S. citizens. The two
institutional project routes do not pretend that host location is individual
citizenship eligibility. Destination and publisher country remain separate.
Postdoctoral and institutional routes are identified accurately rather than
advertised as unrestricted student applications. Programme overviews retain
unknown availability when no current dated application channel is established.

The outgoing directory identifies the cohort and whether its call is open or
closed. An open banner supplies its explicit closing date and must agree with
each current application label. On 2 December 2026 the banner read
“2027-28 Application Call Closed”; all three degree/research pages and Harvard
Boas also explicitly said “CALL CLOSED”. Their dated examples associate that
exact cohort (2027–2028) with 1 December 2026, so the closed-call date is read
from matching current detail statements, never from the collection year.
Contradictory cohorts, open/closed labels, missing dates or differing award
dates fail the replacement. Each of the three degree/research pages independently states
noon CET: **2026-12-01T11:00:00.000Z**. Harvard's current 2027–28 application
channel states the same calendar date, but no explicit timezone; its deadline
is therefore **2026-12-01**, without an inferred clock or offset. The year comes from the dated open banner or matching-cohort closed-call
statement, never collection time alone. The final directory recheck must retain
the same cohort, phase and advertised outgoing inventory.
Explicitly closed calls carry `application_closed: true` and a clear closure
sentence in their summary. A call whose conservative date-only expiry has not
yet passed uses `status: unknown`, not `open`; already expired records retain
`expired`. SUSI remains an undated programme overview, with its own
“Competition Closed” fact when present. No closure date is invented.
SUSI, incoming annual periods and undated partner offers do not inherit this
closing. In particular, “April till mid-October” without a year is not a precise
current deadline. Rolling institutional routes have no fabricated closing date.

The short original summaries identify the programme and core eligibility;
partner funding figures are parsed from their actual source sections.
All full conditions and separate university deadlines must
still be checked at the original publisher. No image or copied long description
is included. Summary length is validated at the website's 600 UTF-16-unit limit.

## Schedule, pacing and complete refresh

The workflow runs daily at **08:50 UTC** (`50 8 * * *`), a fixed randomly selected
slot distinct from the existing source, website and workspace sync timetable.
Main merges affecting this source also start publication, and manual dispatch is
retained. The repository/main guard and serialized source queue remain active.

A shared, locked `fulbright.be` publisher-family budget spans www/non-www names,
requests, explicit redirects, retries and local overlapping runs. Request starts
follow the preceding response completion by at least 12.2 seconds, with at most 5 in a rolling minute; the lock
remains held through response completion and the following gap. Stronger robots
limits and Retry-After are honored. Required-page 401/403 refusals persist.
A 429 stops the current job and retains the maximum of a valid Retry-After
embargo and a 30-minute minimum that doubles on subsequent 429s. A short
valid header cannot replace this exponential minimum.
Each 429 also doubles the currently retained physical and page gaps, including
already stricter publisher limits, and doubles the exponential minimum.
Longer valid Retry-After is retained. Malformed, nonpositive, nonfinite or
unrepresentable timing is ignored before budget mutation; a 429 uses its
existing exponential fallback. Existing content holds and stronger embargoes
are never cleared.
A later job can retry after the embargo with the slower retained spacing;
there is no immediate same-job retry or identity change.
Robots-only unavailable 4xx does not become a general content-access refusal.

The three complete award-directory partitions and the closing inventory check
have a separate completion-to-next-page guard of at least 30 seconds within a
serialized collection. It does not promote all detail requests to a permanent
30-second native interval. Individual award, policy and redirect requests keep
the native allowance. No JavaScript, assets, applications or external catalogs
are retrieved. The collection limit is 15 minutes and the Action limit is
30 minutes; the observed inventory is small enough for the one-hour publication
token without increasing caps or weakening completeness.

The workflow authenticates its own complete workflow history and restores only
the exact latest prior run-attempt's inert publisher-state artifact. It never
falls back to an older cache. Missing, expired, ambiguous or invalid state after
any observed attempt fails closed for administrator recovery, including before
the first successful publication. An authenticated first-ever run can bootstrap
only if no source snapshot exists. Trusted timing is restored before the
GitHub data snapshot read, so a transient GitHub failure still retains state.
A new-source seed remains marked pending and cannot make publisher requests
until snapshot absence is confirmed; an existing source rejects that seed.
Bootstrap preserves every field of the
reviewed genuine native publisher journal (including prior starts, stricter
limits, embargoes and historical diagnostic notes), MAX-merges local state,
and adds a startup quiet period of at least 60 seconds. Its reviewed marker
and native-journal SHA are embedded source-local; no fresh allowance replaces
known state. State is retained after success or failure;
a failed state upload makes the next attempt fail closed. The artifact contains
only publisher timing/access state, no normalized opportunities or credentials.
Clear HTTP200 access challenges also create a retained access hold. Recovery
never authorizes clearing an access hold without resolving its cause.
During development the existing diagnostic history/backoff is handed over under
the same publisher allowance; historical TLS evidence is retained.

No verified change feed or modified-since semantics cover older edits and
removals. Therefore every run fully reconciles the own-site inventory; there is
no unsafe known-ID stop, publication-date cutoff, delta watermark or extra cache
of normalized opportunities.

## Validation and publication

Run the sole live, non-publishing test:


It retrieves and validates the complete nonempty raw inventory and emits one
JSON document to stdout, with diagnostics on stderr. It never reads publication
credentials or writes data files. The adapter/test/README folder is independently
copyable and uses only Python's standard library.

Production uses only:

```sh
python -B adapters/be-fulbright-belgium-luxembourg/adapter.py --publish
```

After complete raw validation, supported passed application deadlines are removed
from the replacement dataset. Explicit offsets retain their real instant;
unknown date-only zones wait until the date has ended worldwide (UTC−12).
Unspecified or ambiguous deadlines, old publication dates and upstream absence
are not inferred expiry. A valid nonempty raw refresh can publish an empty
successful array when every dated record has expired; later reads accept that
empty snapshot. Raw empty/incomplete/invalid retrieval remains failure.

Data and success metadata are committed atomically only to
`datas/be-fulbright-belgium-luxembourg/{data,metadata}.json`. Success replaces this
source's complete prior dataset, so old expired records cannot persist. Existing
creation/first-seen timestamps are retained. Conflicts rebase only if this
source's prior pair is unchanged; another source is never modified. Fetch,
parse, validation or publication failure preserves last-good data and the last
success timestamp; a first failure creates no published source folder. Tests and
implementation review never invoke production publication.

## Redirect access checks

A visible publisher verification or denial body is checked before following a
content redirect, including HTTP 3xx responses. An ordinary redirect without a
challenge continues through the existing host, TLS, pacing and retry guards.
Existing refusal holds, retained rate limits and source publication behavior
remain in force. This conditional-path correction does not clear an access hold
or certify a new publisher collection.

## Source display name

Published metadata uses `display_name` = **Fulbright Belgium and Luxembourg** for the visible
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

After collection the adapter reads a fresh main snapshot before writing. It
stops if either source file changed and accepts an already committed desired
pair without writing. This avoids starting from a stale parent when unrelated
producers publish during collection. The [December 19 run](https://github.com/YouthOpps/data-pipeline/actions/runs/50500553365)
lost all three previous reference races despite completing collection.

Only an actual, classified non-fast-forward reference response can retry,
after checking that the desired outcome has not landed and this source pair is
still unchanged. Up to five retries add randomized delays of 1–2, 2–4,
4–8, 8–16 and 8–16 seconds after the ordinary GitHub pacing gate, within
six total write attempts and the original write deadline. They reuse the
validated payload without making further publisher requests. Authentication,
non-CAS and unclassified failures stop without another write attempt. Terminal
publication errors latch a per-process write stop, including later
failure-metadata fallback; bounded read-only outcome checks remain available.
Source-pair changes stay protected; reference writes keep force:false. Source
collection, fields, pacing, schedule and the 30-minute job cap are unchanged.
Validation uses inert external controls; no source fetch, GitHub test write or
production invocation is claimed.

## Minimum 429 cooldown preservation (#317)

The publisher-only 429 branch retains the maximum of its valid Retry-After
and existing exponential 1,800-second minimum. Short, equal and longer
headers, absent or invalid timing, repeated strikes and stronger retained
embargoes are checked with actual request/save/close functions on private
files and inert response IO. The response still stops before body reading.
Current gap doubling, existing stronger MAX, access holds, state schema and
all non-429/default GitHub paths remain unchanged.

This is a narrow conditional correction, not a modern protocol migration or
a newly observed publisher 429. Existing source/native evidence remains as
documented above; this maintenance establishes no new complete upstream or
current-facts evidence chain. No publisher request, genuine native test,
workflow operation, actual namespace access or owned ZIP download is used.

## Retained journal IO authority (#295)

Publisher and service pacing retain their original read/write descriptors,
private parent directory, named inode and fully acknowledged byte generation
through reservation, response completion, hosted restore, bootstrap confirmation,
export and final program cleanup. The separate collection lock retains its
original descriptor, parent/name identity and write-only access mode through
unlock and close, including a final request guard; its six-second entry and
exit waits remain unchanged. A same-inode edit, replacement name, missing
mature publisher journal, changed access mode or IO failure stops subsequent
requests and writes instead of overwriting stronger state. Authenticated initial
restoration and the existing reviewed first-publication bootstrap remain the
only hosted initialization paths; an older artifact cannot repair missing
known-mature local state. The original unbounded journal reader, publisher
validator, service schema, six-second collection entry/exit waits and native
request/backoff arithmetic remain unchanged.

Commits serialize before mutation, verify authority, completely write, sync and
read back the retained file before acknowledging its new generation. An
uncertain partial write remains a failure. Failed authority latches before
fallible cleanup and invalidates only a retained owned export inode; replacement
paths and recycled foreign descriptors remain untouched. Request cleanup
preserves a primary transport/body failure. Final cleanup failures are fatal
on an otherwise successful run, including the real script's successful exit.

Private actual-function controls exercise these IO paths, inert response IO and
the original ZIP decoder without contacting publishers, reading an actual owned
artifact, resetting a real namespace or invoking Actions. Existing documented
native evidence qualifies unchanged collection behavior only; these controls
are not a new native collection, publisher access grant or production result.

## Closed-cycle recovery (#539)

[Bounded research](https://github.com/YouthOpps/data-pipeline/actions/runs/46838526135)
read eight known official pages and robots under the exact latest owned state.
All nine responses and 18 matching state writes were captured for independent
review. The source-specific maintenance handback MAX-merges the authenticated
terminal pacing state after the ordinary newest-owned-artifact decoder. It
preserves inherited history, refusals and stronger constraints; it does not
claim to migrate this legacy source to a different transport protocol.

The December 1 noon CET calls expire independently of Harvard's date-only
December 1 deadline. The latter remains through the existing UTC-12 boundary,
which ends at December 2 12:00 UTC. Explicit closure does not change that
conservative cleanup rule, and complete fresh retrieval remains mandatory.

The first complete native attempt
[46842072585](https://github.com/YouthOpps/data-pipeline/actions/runs/46842072585)
failed because the QA URL allowlist contained the published canonical `/eta/`
while the official inventory advertises `/eta`. The observer rejected that
request before the opener. Ten actual responses and all 22 persisted writes
were retained; this failed attempt is not a passing collection. The corrected
observer admits both exact official paths, preserves the ordinary redirect
checks, and validates every captured advertised URL before another full test.
Its continuation starts from the failed attempt's exact retained terminal MAX.

The corrected [complete native test](https://github.com/YouthOpps/data-pipeline/actions/runs/46844008743)
passed with all 18 physical responses and 36 exact state writes. It produced
42 raw records and 39 after the three expired CET-dated calls were removed.
The current website consumer accepted all raw records, all current records and
the derived valid-empty envelope with exact ID equality. Boas records remain
until the existing date-only boundary; their explicit closed status and SUSI's
undated closure are represented without inventing a timezone or deadline.
The final source handback retains this accepted native terminal state and all
previous diagnostic constraints. The first observer failure remains separate
from this passing collection; no state was reset between attempts.

## December 19 pre-collection interruption

[Attempt 50501658747/1](https://github.com/YouthOpps/data-pipeline/actions/runs/50501658747/job/155826151458)
at `4eebe423db6b4cf51b6d00919eb150666799d261` ran for 19 seconds and returned
`Workflow pacing state unavailable`. That message originated exclusively in
`workflow_api` during history or archive inventory reads in
`restore_publisher_state`, before snapshot access and collection. No publisher
request was possible on this path. The original error did not expose a status.
The original checkout has these SHA-256 evidence digests:

- Adapter `3bf9300d825d5dfcfa4b3b041b1b82ae4ee7940adbc7552aaac781b2218c536c`
- Workflow `434fc7aff003c03dff39bdbfd024a142e4e3d90cbde346fdfae247d6d2ec3145`
- GitHub connector job log (UTF-8 including BOM, one final LF) `dccb5e17feb605ccf982d18caa83ec4b1868a1db8188748c04a80733def84d86`

Only this exact newest interruption with zero artifacts can use the immediately
preceding [attempt 50500553365/1](https://github.com/YouthOpps/data-pipeline/actions/runs/50500553365/job/155822727828).
The adapter verifies both exact jobs and binds the previous archive ID
17315345705 and digest. Its original owner, history, limits and holds remain
intact. A new 60-second quiet floor is applied. Any further missing state
remains a failure. Only this recovery checks the additional job metadata.

GitHub metadata reads report sanitized HTTP status and explicit quota exhaustion.
One bounded retry handles connection resets, timeouts, transient server responses
or a documented primary quota reset within 90 seconds. Explicit Retry-After
responses stop the current attempt. Publisher requests are unchanged.
