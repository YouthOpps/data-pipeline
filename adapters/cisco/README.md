# Cisco US early-career vacancies

> **Current execution:** run [fetch-cisco](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-cisco.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone source reads Cisco's complete advertised global-English sitemap
index and every advertised child partition. It selects job URLs with explicit
whole-word internship, graduate, apprenticeship or co-op titles, retrieves every
selected detail, and includes only actual US locations from the publisher's
JobPosting data. It does not claim coverage of youth-eligible jobs lacking those
explicit title signals or of a separate regional inventory.

## Access and source evidence

The official entry-level hub is
<https://careers.cisco.com/global/en/entry-level-careers>. The directly retrieved
robots document advertises <https://careers.cisco.com/global/en/sitemap_index.xml>
and separately a Canadian-French index. The selected English inventory's three
actual partitions contained 1474 unique locations on December 5, 2026. All 31
whole-token youth job candidates must receive detail classification; these are
observed counts, not runtime limits. Discovery evidence and exact owned-state
provenance are recorded in [issue 236](https://github.com/YouthOpps/data-pipeline/issues/236).

The declared identity is `YouthOppsBot/1.0 (+https://youthopps.org/bot/)` with normal
TLS. Current robots excludes application, authentication and tracking routes;
none is needed. The actually captured programme and job pages contained no
terms-link anchors or express automation prohibition. This is a limited factual
catalogue assessment, not legal clearance or a copied-description licence.
Only titles, minimal factual fields, original summaries and official links are
published. Full descriptions, images, applications and applicant data are not
republished. Genuine new refusals or challenges stop collection and persist.

## Scope and factual interpretation

Native numeric job identifiers are verified against the URL and the structured
employer identifier; final IDs are `cisco-<native-id>`. Mutable titles do not set
identity. Each child sitemap must contain unique locations, and the index must
list each partition once. If different partitions list the exact same location,
the collector counts it once and fetches each candidate detail once. Distinct
URLs sharing a native ID fail even if one title is outside the youth scope.
Changed sitemap types, missing detail schemas or inconsistent inventory fail
without partial output.
Both complete sitemap traversals must yield the same entire in-scope native-ID/URL
mapping. Added, removed or changed youth candidates fail; unrelated non-youth
churn is counted diagnostically after both inventories are fully validated.
The first actual native run observed one unrelated removal and one unrelated
addition while all 31 candidate mappings remained identical; comparing all global
URLs was unnecessarily broader than this source. No publisher-backed
change feed or safe early-stop boundary is established, so collection is full.

Potential-only registration advertisements are excluded. Both inspected PhD
internship and hardware co-op samples explicitly said the exact role might not
be open; accepting registrations does not turn them into confirmed vacancies.
The collector reads JSON-LD scripts regardless of MIME case or parameters,
including arrays, explicit graphs and type lists. Only identical JobPosting
objects may repeat across scripts or nodes. Conflicting postings and duplicate
JSON keys stop the refresh. Missing structured data requires review even when
the page displays a closure message. Diagnostics include the requisition ID,
bounded numeric application counters and a visible closure-message flag.

For remaining candidates, the captured current `phApp.ddo.jobDetail` must agree
with the structured identity and report `postingStatus: OPEN`, with an exact
native-ID application action. A matching application explicitly marked CLOSED
is excluded. Missing or unknown statuses stop the refresh.
The advertised Workday action is inspected as
text only; the collector does not request it. This check does not override the
potential-only exclusion.

US location comes from actual `jobLocation`, never a title or company-address
assumption. Unknown nationality or visa eligibility remains unknown; the source
does not advertise sponsorship. Non-US roles and unrelated senior jobs are
excluded. Explicit `datePosted` and timezone-qualified `validThrough` are retained;
missing deadlines are not invented. Collection fails if no genuine in-scope
vacancy remains, rather than fabricating a successful empty refresh.

## Continuity and execution

The original Cisco publisher family remains unchanged. The reviewed research
projection retains the entire original acknowledged journal, both unknown-history
flags, all request reservations and actual physical starts, all limits and MAX
embargoes. The 11 actual research requests contribute 22 conservative start
observations, not 22 physical requests. The latest actual archive must be decoded
and its owned final journal were verified before the first approved native run.
That run completed 40 successful publisher responses and retained 62 conservative
starts, with no pending transaction or hold, but failed the overbroad reconciliation.
The next explicitly approved native attempt restores that exact latest owned
native artifact, including all MAX/history, instead of falling back to research.
Missing, expired, changed or mismatched latest native state fails closed.
A failed native run supplies continuity, never production qualification.
A new runner is never a new allowance.

The source-local journal and owned artifact enforce at least 12.2 seconds after
physical completion, at most five starts per rolling minute, and a separate
30-second inventory completion gap. Details use the physical guard. Received 429s
double retained physical/page gaps and retain strikes plus the maximum embargo
before body reading; ordinary limits remain timed while real challenges remain
held. Pending or missing state cannot fall back to an older healthy snapshot.
Native collection has no publication credential and must execute on the exact
independently approved GitHub Actions branch. Production restores only the exact successful native successor bound in the
source, before its own fresh complete collection. The successful native2 run
[47573620165](https://github.com/YouthOpps/ai-workspace/actions/runs/47573620165)
retrieved all 40 responses, classified all 31 candidate details and produced two
current US vacancies. Its actual website-consumer checks retained both IDs, and
its retired owned artifact preserves all 102 conservative starts. No production
or live-index result is implied by this native qualification.

The production schedule is daily at 14:47 UTC, source-filtered main pushes and
manual dispatch, serialized within its publisher family. The 55-minute job and
55-minute adapter limit include a 45-minute full-collection phase, leaving time
for state export and atomic publication. State is retained for 90 days.

## Validation and publication

Run the sole genuine nonpublishing test from the approved hosted context:


The test emits the complete actual nonempty collection as one JSON document;
diagnostics stay on stderr. Independent native QA must verify all candidate
classification, actual website-consumer compatibility, original response and
state evidence, and timing before production handoff. Research success is not
native-test or indexing success.

Authorized production uses only:

```sh
python -B adapters/cisco/adapter.py --publish
```

After complete validated retrieval, expired records are removed from the next
atomic source data/metadata pair. Known creation/first-seen timestamps survive;
unchanged material keeps its update timestamp. Unknown deadlines remain current.
A genuinely nonempty raw collection whose records all expired may produce a
validated empty replacement. Any failure preserves last-good data and success
timestamps; it is not an expiry-only publication. No direct data-source edits
are part of this adapter.

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

Production clears stale records when the complete job inventory stays nonempty and stable across the opening and closing reads, and every candidate falls outside the US early-career scope. Missing, malformed or changing inventory preserves the last successful data. The original nonpublishing qualification test still requires an eligible opportunity.
