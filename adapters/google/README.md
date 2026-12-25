# Google student and early-career programme information

> **Current execution:** run [fetch-google](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-google.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This source collects 15 substantive Google programme information pages. It does
not collect the worldwide Google vacancy inventory or claim that a programme's
individual applications are currently open. Each record links its actual Google
page and uses an original factual summary of benefits, entry conditions and any
published date conflicts. Publisher country `US` identifies Google LLC; it does
not limit applicant nationality.

The official starting site, <https://buildyourfuture.withgoogle.com/>, directs
visitors through its own literal script to Google's current student site:
<https://www.google.com/about/careers/applications/buildyourfuture/>. Twenty
Google HTML inputs retain the complete visible material, literal links and form
and filter controls, including all hidden cards: one scholarship, three programme
cards, twenty apprenticeship cards and eight early-career cards. Three internship
information tracks are covered without claiming exhaustive vacancies. One paid
apprenticeship overview represents all twenty tracks, rather than creating fake
individual listings from shared search links. Military-transition SkillBridge and
the experienced career-break gCareer route are excluded.

The original redirect shell, its exact reviewed literal script and Google terms
are also required. The collector strictly JSON-decodes the first HTML string of
the observed `ds:0` callback; it never evaluates scripts or calls guessed APIs.
Material changes, missing inputs, access challenges or a changed finite frontier
fail closed. Google's optional outer closing HTML tags are not mistaken for an
incomplete response; the embedded programme document must be complete, and HTTP
length/body limits remain enforced. The original redirect shell and JavaScript may return the observed `gzip`
content encoding. Reviewed publisher routes may
use one complete gzip member; compressed and decoded bodies are each bounded to
eight MiB. Invalid checksums, truncated streams, concatenated members, trailing
bytes and unknown or combined encodings fail closed. Both encoded and decoded
publisher bytes count toward the operation's 64-MiB aggregate byte ceiling;
request, phase and body limits remain unchanged.

Fresh robots policies are checked on all three required origins. The bounded REP
matcher preserves queries and percent octets, supports wildcards and longest
matching rules, and favors Allow on equal specificity. This prevents Python's
standard robotparser from incorrectly treating Google's `Disallow: /?` as a ban
on every path. Actual candidate-preparation, connection and job-result pagination
exclusions remain enforced. Stricter rate extensions require fresh review.

Google terms prohibit automated access contrary to machine-readable instructions.
This source republishes original factual summaries and links, without claiming an
open content license. The Ireland scholarship's complete eligibility is delegated
to IIE; IIE's terms prohibit automated extraction. No IIE facts, forms or FAQs are
collected. The record retains only Google's EUR 5,000/year for two years, selection
basis and October 5, 2026 closing, and explicitly leaves complete minimum
eligibility unverified. Other delegated application, research, account and
administrator sites are links only.

Explicit closed or past calls are marked expired. Yearless recruitment seasons
have no invented deadline. Contradictory or unverified availability stays unknown.
The US Legal Summer Institute's 2027 closing date is retained with its conflicting
cohort and eligibility statements. No timezone, nationality restriction or current
vacancy is inferred.

## Collection and continuity

Complete reconciliation remains necessary: Google supplies no verified change
sequence covering additions, updates and removals across these programme pages.
A known record is not a stopping boundary. The normal frontier remains all
23 guarded inputs, including the 20 programme/directory HTML documents, redirect
shell, literal script and terms, plus three fresh robots origins. No application,
account, delegated IIE or worldwide vacancy endpoint is added.

Every physical start, including robots, redirects and the existing single
bounded HTTP 503 retry per input, shares the exclusive
`youthopps-google-publisher-v1` family. Starts wait at least 12.2 seconds after
physical completion, with at most five starts in a rolling minute. The student
root, scholarships, programmes, apprenticeships, internships and early-career
hubs additionally wait thirty seconds after inventory completion. Details and
literal robots requests retain physical purpose even inside an inventory unit.

Schema 3 records a durable policy owner and a distinct reservation for each
physical request. Header, body, framing, REP and factual-policy failures leave
the corresponding owner unresolved. A received 429 commits its strike,
representable doubled CURRENT physical/page gaps and at least 1,800 seconds of
MAX cooldown before stronger exponential arithmetic, context entry or any
header/body callback. Every representable stronger restriction survives an
unsupported calculation. Repeated and combined numeric Retry-After fields use
MAX; ambiguous combined dates and unsupported positive values remain pending.
A fully read and closed ordinary 429 remains timed; a primary visible challenge
also retains a hold. Known content 401/403/451 holds persist before response
entry. A failure to retain them cannot become a healthy completion.

Literal robots 4xx other than 429 means unavailable REP for that origin. A
status or ordinary denial page does not create a global content hold or reuse
another response's provenance. Explicit human-verification challenges in any REP
response retain a durable hold and leave the received request pending; they
cannot enter the unavailable-REP cache or establish healthy completion.
Robots 200 requires explicit text/plain, complete non-markup REP and the existing
query/percent-octet/wildcard matcher. Decisions retain their actual target,
policy-body digest and physical receipt. Unreviewed rate extensions, denied
routes or policy failures stop the collection. Bounded REP parser errors identify
the failing check, line and token class without copying publisher text.
Numeric product names and slash-separated numeric versions remain separate
groups only for unambiguous other crawlers. Invalid wildcard, ambiguous
YouthOpps or oversized product tokens stop the policy check. Both YouthOppsBot
and YouthOpps checks and the global rate-directive stop still apply.
Every consecutive user-agent in a group shares its rules, including those
after position 32. Blank lines and comments do not end a group.
The entire file is bounded to 65,536 bytes and 2,048 lines. Each token is checked individually. The 100-group and 512-rule
limits still apply.

An unresolved logical owner with a trusted physical journal produces a
`google-pending-review-<attempt>` diagnostic archive. A completed REP transport
also retains its request ID, URL, target, status and body SHA-256 when matched
to that journal. These diagnostic files cannot substitute for normal pacing
archives. Integrity failures do not export an untrusted journal. Generic
copyright notices alone do not become an access prohibition.

Responses accept one supported chunked transfer coding only when the standard
HTTPResponse actually dechunks it and no Content-Length is present. Duplicate,
stacked or ambiguous framing, incomplete chunks and oversized bodies fail
closed. The existing single-member gzip decoder, eight-MiB encoded and decoded
limits, and 64-MiB combined collection ceiling remain. Complete headers, body and
closure share the earliest operation/phase deadline. Repeated cancellation
alarms also interrupt a close after a body timeout; a timeout never establishes
an assessed response.

The 100-start, 900-second prepublication, 1,290-second operation, 180-second
publication/failure and thirty-second export caps remain. The job stays thirty
minutes and the daily UTC slot remains 16:09. Stronger restored constraints or
network delay can exceed these budgets; the adapter fails without reducing
spacing, source coverage or restrictions.

## Local preparation and owned restoration

A mature local family must already contain its nonempty verified journal.
Missing directories, missing/empty journals, unsupported history and unresolved
owners never create a fresh allowance or adopt an older remote snapshot.
The original parent, directory, journal generation and kernel flocks remain
pinned through metadata and source access. Unknown existing journal bytes are
preserved for review. Separate retained descriptors protect the original lock
descriptions from close/reuse. The four legacy research files, when present,
remain unchanged and locked through the entire execution; new or changed legacy
history also requires review.

Local collection requires the exact paused workflow, a separately reviewed
machine/source/state-bound initialization claim and one exclusive native claim.
The original initialization was an external, one-use administrative action;
the adapter has no bootstrap switch and initialization is now disabled. A separate ROOT orchestration gate requires the
initializer subprocess to exit zero with its exact success JSON. ROOT verifies
the outer process's zero exit and exact final JSON before accepting its outside
success-proof digest for launch. Healthy-looking state and claim files alone do
not establish initialization success; an exception never permits a retry.
The pause is checked before history restoration
and again after the sixty-second monotonic startup quiet immediately before the
first publisher wire. Publication credentials are refused locally.

The initial #407 proposal preserves the exact 505-byte owned ZIP from
[run 43985597132/1](https://github.com/YouthOpps/data-pipeline/actions/runs/43985597132),
artifact 14284968983, and the obsolete workflow's known MAX state. Its seventy
observations are five owned starts plus 65 workflow observations, not seventy
new physical requests. Both rate and policy history remain explicitly unknown;
zero newly observed strikes does not declare earlier history known. The initial
proposal alone did not establish an actual initialization or native test; the
separate observed failed attempt is recorded below.

Restoration exhausts exact attempts and actual completed job identities,
ordering them by job completion rather than mutable update timestamps. The
newest applicable exact owned artifact is mandatory. Missing, expired,
incomplete or mismatched state cannot select an older success. Only the exact
reviewed legacy owner accepts its seven-key envelope. Modern nine-key envelopes
bind repository/run/attempt/source/head, canonical state SHA-256 and immutable
producer source SHA-256. Future modern owners use their own bound identities.
GitHub API and signed-storage origins are strict; storage and publisher requests
never receive API/publication credentials or cookies.

## Factual review and native evidence

The known APM material guard remains active. A structurally complete APM page
with its recognized heading and positively assessed transport can raise a narrow
factual-review deferral. The refresh still fails, and no new record material is
published. Only a matching, fully closed physical receipt and healthy retained
journal/locks permit that deferral to finish its logical owner. Changed identity,
access-policy language, malformed input, missing receipts, pending requests,
namespace changes and storage failures retain the failure barrier. Other parser
errors have no immunity. This does not replace actual APM factual review or
permit a blind hash update.

The original single test remains
`python -B adapters/google/test_adapter.py`. A reviewed local attempt emits the
complete actual fifteen-record raw result as one stdout JSON document, with
errors on stderr and no publication credentials. Private controls and synthetic
consumer-readiness cases are not a passing native test. Each controlled attempt
retains actual inputs, journals, output and its immutable outcome in RAM; a
failed test remains failed. A further attempt requires separate review and
continuation, not reinitialization or an automatic retake.

## Publication

The unchanged sole workflow command is
`python -B adapters/google/adapter.py --publish`. It mints the existing scoped
publication token immediately beforehand and uses serialized, source-only,
atomic GitHub commits. The obsolete environment maintenance state is removed.
The replacement source-committed hosted MAX gate remains OFF until a separate
public decision accepts complete actual native evidence and all retained
constraints. That decision is distinct from permission to initialize locally.

After successful nonempty retrieval and validation, expired records are removed
from the complete next dataset and data/metadata are committed together.
A legitimately filtered-empty result publishes an empty dataset with success
metadata. Missing or ambiguous deadlines do not expire records. A failed
fetch, review, validation or publication preserves last-good data and its
successful timestamp; only failure metadata is updated when safely possible.
Pending or untrusted state never exports a valid stale pacing artifact.

References: [repair #407](https://github.com/YouthOpps/data-pipeline/issues/407),
[prior native/MAX decision #219](https://github.com/YouthOpps/data-pipeline/issues/219#issuecomment-6197983326).


## Actual failed APM review and proposed native continuation

The first original #407 test failed on source `8c457df4` and observer `72efac03`.
It received eleven complete HTTP 200 responses, retained fifty exact journal
witnesses and captured ten guarded documents before the APM material guard
raised its factual-review deferral. No records or successful collection were
emitted. All physical responses were durably reserved, assessed and closed;
the final journal stayed healthy and both legacy unknown flags remained true.
That failed test is not relabelled as a passing test.

The complete actual APM material now explicitly closes U.S. internship and
graduate applications for 2027 cohorts. London internship dates and Bengaluru
graduate dates remain yearless; the page does not announce 2027 London/EMEA
graduate intake information. The summary preserves those distinctions. India
is added from Bengaluru recruitment and its India application filter. The
existing United States, United Kingdom, Germany, Switzerland and Japan entries
are independently supported by current recruitment or placement statements.
A Paris travel example does not add France. Overall programme status remains
unknown and the scalar deadline remains null. The other nine captured material
guards and the fixed source frontier were unchanged; at that stage thirteen
remaining inputs and two robots origins had not been collected. The second
failed test below reduced the unreceived guarded inputs to seven.

Only the prior-snapshot validation route accepts the exact previously published
APM summary and five-country material together. Mixed old/new summary and
countries, changed unrelated fields or other modified profiles are refused.
Fresh raw collection and output remain strict against the current profile.
A successful refresh preserves original creation/first-seen timestamps and
advances the APM material update timestamp; failure preserves the original
last-good pair.

The separately authorized second test consumed its own exclusive successor
claim on the original namespace without rerunning initialization. Its complete
ninety-two-observation starting MAX was seventy earlier values, eleven first-test
reservations and eleven first-test physical starts, not ninety-two new requests.
Original initialized and first-native claims, the original outside zero-exit
initialization proof and the failed RAM capture were preserved. The launcher
verified source/observer dependencies and the paused exact workflow history, and
persisted the child PID before release. The result of that second test follows.

## Second failed native and typed material review

The separately authorized second original test used source `a45b191b` and
observer `0a702333`. The corrected APM material passed, then the Americas Sales
Associate (ASA) guard failed. Seventeen complete HTTP 200 responses, seventy-four
exact journal witnesses and sixteen guarded documents were retained. No records
or successful collection were emitted. The original test remains failed.
Seven guarded inputs and two other robots origins remain unreceived.

The complete current ASA document retains the same programme heading. All sixty
material text items, seven literal links and thirty-seven controls support the
existing U.S. summary, quarterly starts, two-year rotations, degree or equivalent
experience and track-specific one-year experience requirements. The page states
applications are open and links two jobs; their vacancy conditions were not
fetched. Programme status remains unknown and the scalar deadline remains null.
Only the reviewed material guard changes. No historical ASA body exists to
support an exact old/new DOM difference claim, and the fetch frontier is unchanged.

Material changes on a configured embedded programme or directory input now raise
a typed review deferral only when the exact nonempty heading still matches and
neither the embedded document nor the visible outer document contains
recognized automation or access-policy vocabulary. Any such vocabulary retains
a hard barrier, including crawl/spider/scrape/automation mentions, permission,
approval, consent, authorization, licensing, prohibition or restriction language.
This conservative gate does not infer permission from nearby words; unfamiliar
negation, conditional language or distant clauses cannot relax it. A false
positive requires manual review. A factual deferral still fails collection and
requires factual review. A logical policy owner may complete only when the error's exact
configured target and physical receipt match the last closed, positively
assessed response, the current policy owner and durable journal. Original
journal, collection flock, namespace and exclusive-claim verification remain
mandatory. A changed heading, legal-policy HTML, redirect HTML or script,
missing/malformed bytes, automation restriction, physical request pending, hold,
wrong receipt, IO/close failure or generic adapter error retains its barrier.
No generic pending-state reset or blanket parse-error exemption is introduced.

The persisted ASA failure predated the typed handling: its last physical
request was assessed and closed, while its logical policy owner remained
pending. The separately reviewed repaired administrator helper settled only
that logical owner on the original journal inode under [ROOT decision
6960520829](https://github.com/YouthOpps/data-pipeline/issues/407#issuecomment-6960520829).
Its original child exited zero with exact canonical JSON and empty stderr.
ROOT independently observed its post-finalizer RAM success and exact durable
outside proof. The original journal now contains the complete 126-observation
MAX: ninety-two earlier values, seventeen second-test reservations and seventeen
second-test wire starts. Only the complete observation union, `in_flight=false`
and the exact completed logical owner changed. Every physical receipt, timing
bound, unknown flag and old claim was retained; no publisher HTTP or native
collection occurred during settlement. The earlier interrupted helper outcome
remains unqualified and preserved; it was not treated as successful from a
healthy-looking file.

The repaired helper's entrypoint does not catch its own successful `SystemExit`.
An actual read-only authenticated workflow scan took 87 metadata calls and
74.4 seconds, exceeding the old 50-second administrator window; the separate
administrator-only window now accommodates all three full scans. Collection
pacing/deadlines are unchanged. The outside supervisor exposes success only
after the actual child result and all proof writes, readbacks and descriptor
finalizers complete. Its own close failures, including under inherited caller
exceptions, remain failed even if proof bytes exist. The helper and its failed
predecessor remain outside the delivered standalone adapter.

## Verified original hosted test and production continuity

Live tests and production collection run through GitHub Actions. The earlier
local native proposal is preserved as history. The first hosted original test
received a current Google Terms of Service document that differed from the
older full-page hash. Its 25 complete responses and all original acknowledged
state were preserved. The signed zero-publisher settlement closed only its
pending logical terms owner and retained its original physical receipt. The
Terms guard now compares the complete substantive terms, their links and
access controls, with unrelated page chrome excluded. The rest of the
publisher scope and guards remain unchanged.

The second original hosted test succeeded in [run 44194838216/1](https://github.com/YouthOpps/data-pipeline/actions/runs/44194838216/job/134433403271).
It covered 23 guarded source inputs and three robots origins, including the
complete literal redirect script. Independent replay privately checked the
actual source material, all 26 physical requests and 107 acknowledged state
writes. The current website consumer accepted 15 original records and the
13-record expiry-filtered snapshot. No publication took place in that test.

The successful temporary workflow is retired. The 228-observation reviewed
production floor preserves all 176 earlier observations, the new original
reservations and the independently measured physical opens. These are timing
observations with distinct provenance. The first normal producer verifies
the exact retired native workflow, run, job and authentic artifact metadata.
It verifies and decodes the oldest currently owned production archive and
adopts the exact stronger reviewed floor without dropping completed owner
fields. Subsequent runs restore their own latest exact producer artifact.
The adapter preserves the fixed reviewed history and uses the rolling minute
for request pacing. A lost artifact, changed current owner, blocked state or
unresolved transaction stops the next attempt rather than falling back.

The existing production workflow still runs the original publishing command
and publishes the exact source data and metadata together. Its normal
`google-pacing-state-<attempt>` artifact is the sole mature producer handoff.
The temporary QA and administrator workflows are outside the product changes.
Local and hosted startup verify access authority again after metadata and the
startup quiet period before the first physical publisher request.

## Publisher state continuity (#365)

[Run 44830490246](https://github.com/YouthOpps/data-pipeline/actions/runs/44830490246)
reached the publisher and left no admissible terminal state. This change
cannot reconstruct that history. Deleting catalogue rows cannot replace a
publisher journal. Missing, unresolved and mismatched owners still stop access.

Authenticated run inventories supply the current attempt metadata. Exact job
completion times determine order and the full run projection is read again to
detect concurrent changes. Older reruns retain their own attempt checks.
The export step verifies the current runner and executing file against the
already authenticated owner without depending on live GitHub metadata.
If the artifact upload fails, one further upload uses the same file and
attempt name without overwrite. Failed runs remain visible.

A failed publishing preparation with zero recorded starts emits a bounded
review receipt in the job log. It identifies the source, run, attempt, head,
adapter digest and source frames without raw exception text. The receipt is
never accepted as pacing state or permission to skip an earlier attempt.

## December 25, 2026 request history

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one new production history after [run 51668147346](https://github.com/YouthOpps/data-pipeline/actions/runs/51668147346).
The 36 subsequent failed runs since [run 44633700508](https://github.com/YouthOpps/data-pipeline/actions/runs/44633700508)
have no complete request history. Their responses remain unknown. The initial
handoff checked the run sequence and terminal jobs before using the known
limits from ZIP 14581849060. This one-time transition has been consumed.
The scanner checks the frozen records by run ID, attempt, revision and
conclusion. It checks the most recent completed attempt of each later run.
Old records may expire. A new attempt on an old run still blocks.

## Google policy and material review on December 25, 2026

[Issue #658](https://github.com/YouthOpps/data-pipeline/issues/658) tracks
an initially unresolved policy decision across two completed requests. The
[first producer](https://github.com/YouthOpps/data-pipeline/actions/runs/51767498349/job/160036817490)
could not parse a product token on line 271. The
[second producer](https://github.com/YouthOpps/data-pipeline/actions/runs/51770129326/job/160045241591)
received the same HTTP 200 body and reached the former group limit on
line 302. Neither request established permission to fetch content.

The [third producer](https://github.com/YouthOpps/data-pipeline/actions/runs/51771369210/job/160049277659)
completed that fresh robots review and reached content. A subsequent
material parser rejected duplicate attributes after the physical response
closed. Its separate policy decision remains unknown. The sole archive
17843143125 binds this historical decision to the exact code, terminal job,
attempt, member and journal. The historical owner
`6014819ea5719e84e9e774de1e02e4ed` is never credited with completion.

A main push consumed that verified transition on a clean runner. The 236 reservations, last assessed
physical receipt, previous completed decision, unknown history flags and
strongest limits survive. The next request waits at least a full inventory
interval after the earlier job ended at 10:39:51 UTC and observes the normal
startup quiet period. When access is clear, each subsequent producer must supply its own ordinary
authenticated pacing archive, including after a zero-request snapshot stop.

Fresh target-specific robots decisions, complete response assessment,
document boundaries, challenges, metadata, headings, visible access
language and durable receipt ownership precede closure. Only unqualified
`all`, `index` and `follow` crawler directives pass without review on
programme pages. Terms and redirects still require their exact checks.
Ambiguous embedded access language requires the exact previously reviewed
material and heading. An outer access notice always stops collection.

For a policy-clear embedded page the normal pacing journal closes before
editorial validation. Duplicate attributes still stop collection and log
only the configured URL and response SHA-256. A changed material fingerprint
still requires factual review. Neither failure publishes changed records or
initiates an automatic retry. A separate policy or transport failure keeps
its own hold or unresolved owner.

## Pending permission review

[Run 51773240844](https://github.com/YouthOpps/data-pipeline/actions/runs/51773240844/job/160055416816)
reached material that requires access review under
[issue #658](https://github.com/YouthOpps/data-pipeline/issues/658).
The response was assessed, but the applicable permission remains unresolved.
The evidence does not establish a specific target, a new prohibition or
permission to retry.

The production adapter verifies the newest completed collector, its source,
job and sole review archive. Original ZIP 17843383379 contains the pending
journal with 242 starts and no robots receipt. A verified successor carries
the same serialized journal and explicit original provenance inside its own
`google-pending-review-1` archive. It reports failure with an unknown catalog
count. No collection, data-source read, publication, ordinary pacing output
or new request reservation occurs.

Missing, altered or expired latest evidence stops the handoff. No older
archive can replace it. A scheduled or manual run cannot resume collection.
A separately reviewed policy decision and explicit transition are required.
