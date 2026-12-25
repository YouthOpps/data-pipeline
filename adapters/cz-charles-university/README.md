# Charles University funding

> **Current execution:** run [fetch-cz-charles-university](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-cz-charles-university.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This source starts at the official [Mobility Fund](https://cuni.cz/UKEN-927.html)
and follows its university's bounded
[scholarship](https://cuni.cz/UKEN-1617.html) and student-mobility funding routes.
It collects genuine named awards, funded programme overviews and dated calls.
Public summaries satisfy the website consumer limit of 600 UTF-16 code units.
The Mobility Fund summary retains its eligibility, principal grant amounts and
clock/date precision; detailed category rates and conditions remain in its
classification evidence, attributed to the same verified official page.
External administrators are represented only where Charles University's own
page gives substantive programme facts; their websites are not substituted as
publishers. This is not a crawl of every faculty, course or university archive.

## Access and source conditions

The collector uses normal public HTTPS with verified TLS and an honest project
User-Agent. Official university, Mathematics and Physics, Social Sciences
and Carolina pages were accessible during research. The initial FSV 503 recovered
on one normally paced retry. Applicable robots policies are checked per origin;
blocked paths are not requested. Tracking scripts, login/application portals,
search routes and privacy pages are not collected.

The university and faculty pages carry copyright/attribution notices. No specific
permission requirement for this normal factual collection was identified in the
reviewed public pages. Copyright is not treated as a blanket reuse licence:
records use factual metadata, original concise summaries and short factual
classification evidence, not wholesale reproduction of protected descriptions.

The university links the genuine **STARS scholarship for talented PhD students**.
Its `stars-natur.cz` detail responded HTTP200 with only an 88-byte bot-verification
cookie/reload script. That script is not executed and its verification cookie is
not set. STARS uses only the accessible university's named-award/beneficiary
facts; amount, deadline and unprovided conditions remain unknown. The same hub's
GI Bill entry explicitly identifies FSV participation for **U.S. veterans only**;
it supplies no current call or amount. Veteran eligibility is not converted into
U.S. citizenship.

Requests across all `cuni.cz` faculty subdomains share one cross-process lock,
at least 12.2 seconds between physical starts and at most five starts in any
rolling 60 seconds.
Robots, redirects, retries and the linked German DOCX count toward that allowance;
stricter robots crawl delays and backoff are honored. An overlapping test or
collection must use the same allowance. Network errors and incomplete publisher
responses fail the whole collection.

The scholarship, international, foundations, Germany, Erasmus, Carolina and MFF
inventory hubs additionally retain at least 30 seconds from the previous
inventory response completion to the next physical inventory start, including
retries and redirects. Single-programme detail pages, robots and the linked DOCX
use the physical allowance rather than an artificial pagination delay.

Every 429 saves a doubled CURRENT physical interval and inventory gap, an
increased counter and an exponential pause of at least 30 minutes (or a longer
valid Retry-After) before its body is read; the collection stops. Ordinary rate
limiting stays timed. Actual content 401/403/451 or primary visible verification
retains a refusal. Hidden text, aria-hidden="true", inline display/visibility
suppression and unrelated site chrome do not alone create a refusal. Challenges
are checked before redirect follow; robots purpose requires literal robots.txt
at every physical hop. Robots-only 4xx except 429 is unavailable REP; network,
TLS, 5xx and 429 do not become unrestricted access. Malformed timing alone creates
no permanent hold.

The original local journal path and inode remain authoritative. A separately
reviewed transition must preserve all known legacy job-completion upper bounds,
actual research/native events and stronger timers; unlogged historical holds
and 429 remain explicitly unknown. Missing or corrupt mature state fails closed.
An authenticated main workflow restores the latest exact-attempt owned inert
artifact before its data-source snapshot, and exports trusted state even if that
snapshot or collection fails. Exact run/job/source/head identities, actual job
completion chronology, artifact digest and source-code revision are validated.
Only the explicitly reviewed 31 legacy attempts may use the separately approved
full-native MAX seed; after the first new attempt a missing newest artifact cannot
fall back to an older success. The artifact contains pacing state, never records,
source bodies, headers or credentials. Native tests receive no publication token.

The 30-minute job cap and fixed daily slot remain unchanged. Collection has a
21-minute phase inside a 29-minute execution budget, with reserved export time;
stronger pacing that cannot fit fails without truncation or an automatic recrawl.

## Complete bounded inventory

The reviewed accessible inventory contains **54 records**:

| Own source route | Genuine identities |
| --- | --- |
| Mobility Fund | Autumn2026 call, one record with four mobility categories |
| University scholarship hub | Doctoral studying income; STARS; GI Bill |
| Havel detail | Václav Havel Bursary |
| FSV own detail | FSV UK SCHOLARS annual application |
| International programmes | Aktion; four named DAAD schemes (summer course, all-fields Master's, research grants, cotutelle); Czech-German Future Fund; two BTHA schemes (postgraduate, summer/language); GFPS; KAAD; CERN Doctoral Student Programme; Barrande; CEEPUS; Fulbright |
| Foundations | Sophia; Foundation for the Development of Education; Bakala; Bader; Experentia; SYLFF; Visegrad |
| Japanese programmes | JASSO; MEXT, consolidated across both hubs and their own detail pages |
| Erasmus funding | Base mobility grant with subsistence/travel conditions; supplementary special-needs/limited-opportunity award; international mobility route |
| Carolina | Acute-difficulty bursary; Ukraine-crisis bursary; accommodation bursary; conditional Hlávka support; EU4Belarus |
| Mathematics and Physics | Computer Science tuition BA and MA; Prague Mathematics tuition MA; Prague Physics tuition MA; Computational Linguistics MA; Mathematics PhD financial support; Computer Science PhD employment |
| German bilateral routes | Saarland semester and doctoral; Düsseldorf semester; Hamburg semester and monthly; Heidelberg semester and monthly; Cologne monthly; Bonn monthly; Regensburg analytical-chemistry monthly |

Capacities, covered expense categories, payment stages, country-rate tiers and
faculty conditions are not separate invented awards. The Mobility Fund is one
call with four categories; Japanese and Havel references are deduplicated.
Computer Science BA/MA have explicitly distinct cohorts and award allocations.
Conditional awards retain prerequisites: foundation participation, admission,
financial need or Erasmus eligibility, where stated. Loaned equipment and free
printing are services, not cash scholarships.

Excluded with source provenance:

- The UJOP branch is deliberately excluded: its robots endpoint currently returns
  HTTP400 even with a normal `Accept: text/plain` request and honest project UA.
  Although initial research observed an Ambassador Scholarship detail, those
  cached facts are not represented as a live-verified award. The accessible
  central hub gives only generic foundation-scholarship advice, not enough to
  create that named award. No UJOP page or robots request occurs at runtime;
  reintroduction requires verified policy and fresh review. Other required
  sources still fail closed on any access/parse gap. Metadata discloses this
  excluded branch;54 is the complete reviewed accessible scope, not every
  scholarship ever offered by the university.
- POINT explicitly says it ended after Spring2025/26 and was replaced by the
  Mobility Fund. Its former conditions do not become a current award.
- The International Programmes hub's Institute for Human Sciences card is a
  funder/current-call directory without a named actual award. No umbrella award
  is invented from its indicative funding information.
- Foundation hub lists of additional Czech/international funders and ministry,
  Study in Czechia/Prague portals are directories, not programmes.
- Generic faculty merit-award/fee-reduction advice and legal scholarship rules
  provide context; they do not establish separate named current application
  programmes with beneficiary/benefit conditions. No faculty-by-faculty clones.
- Carolina's equipment-loan link, even when labelled as textbook support by its
  parent page, actually describes six-month equipment lending. No cash award.
- The Mobility Fund's planned Spring2027 round has no established deadline or
  completed call; no separate active application is invented.

Unexpected changes to reviewed programme conditions or inventory fail parsing
rather than publishing outdated amounts/eligibility or silently dropping awards.

The international scholarship page uses a reviewed set of 16 programme and
information cards. The adapter checks each card's facts and linked destinations,
and validates the 14 existing programme records against their own cards. Card
placement, generic link captions and known publication timestamps can change
independently of the facts. Changes to shared guidance, eligibility, award
amounts, application destinations or card membership require review. Review
occurs during page reads so a changed page stops the remaining collection.

The Japanese and Visegrad information cards refer to programmes already
represented through the dedicated detail and foundation routes. The IWM,
Gerda Henkel and Open Society Fund cards point to broader funding information.
The Baden-Württemberg-Stipendium card identifies a scholarship overview with
no dated call. The reviewed records from this page retain their existing scope.
The factual summaries are protected by hashes of their actual scoped publisher
content (tracking/navigation excluded; changing footer timestamps ignored).
Changing a funding condition requires a fresh source review and adapter update.
The Mobility Fund uses four complete material sections: eligibility, deadlines,
application/financial conditions (including all nested funding and payment
paragraphs), and completion obligations. Each section includes its full text and
linked documents. Unexpected sections, headings, conditions or links fail review.
[Run 50450356447](https://github.com/YouthOpps/data-pipeline/actions/runs/50450356447)
flagged the post-mobility obligations. That section can match its original
reviewed fingerprint after Unicode composition, removal of discretionary
hyphens and cleanup of space before punctuation. All linked captions and
destinations remain exact for that comparison. Unresolved changes log counts and bounded deadline
durations and years without reproducing the article.

[Run 50500756573](https://github.com/YouthOpps/data-pipeline/actions/runs/50500756573)
confirmed two links, one 30-day interval and no year in the completion
section. After the Autumn 2026 deadline, the adapter also recognizes this
section by its exact heading, reporting language, interval and two labelled
university HTTPS links. New application, funding, eligibility or access
signals require review. The date, eligibility, application and financial
sections retain their complete checks. No completion instruction is used
to generate an opportunity or to change its deadline.

[Run 50501233775](https://github.com/YouthOpps/data-pipeline/actions/runs/50501233775)
identified a reporting reference to an application and two links outside the
university web domain. A singular administrative application reference
does not constitute a new call. A call to apply, application form, deadline
or new round still blocks collection. University mail links are references
only. They are never fetched. Diagnostics exclude addresses and document paths.
[Run 50503766266](https://github.com/YouthOpps/data-pipeline/actions/runs/50503766266)
reported an 1185-character reporting section with a 30-day obligation and
two references to Charles Abroad and Instagram. [Run 50504346076](https://github.com/YouthOpps/data-pipeline/actions/runs/50504346076)
confirmed the same two hosts, reporting requirement, single interval, no
application deadline, no year and a singular application reference. The
adapter binds the complete normalized section and both linked captions and
destinations to that observation. Any change to that pair or the accompanying
text requires review. Neither site is contacted or indexed. The expired
Autumn call and current application facts remain independently checked.
The verified final contact-only section and changing content footer are excluded;
the contact structure is checked so an added section is not silently discarded.
The 15 October 2026 review verified the inter-university-scholarship funding
exclusion, Category C event/contribution attachments and payment no earlier than
31 December 2026, alongside the existing eligibility and indicative amounts.
Historical HTML was unavailable, so this review does not identify the exact old
textual change or classify the previous fingerprint failure as cosmetic.
The subsequent [17 November 2026 hosted capture](https://github.com/YouthOpps/data-pipeline/actions/runs/44193685930)
verified that the Autumn round had closed on 30 October and that the Spring
round was planned for April 2027 without a published closing date. The observed
application and financial section retained the existing funding amounts,
combination exclusions and payment floor. The conditions check now projects
the complete visible section text and exact linked destinations, including
meaningful link labels. Generic link captions and non-visible presentation
elements can vary. The layout, remaining material sections and published
eligibility, expiry and record identities follow the existing checks.
The collector still retrieves and verifies every required live page each run;
it does not emit a cached snapshot when access or verification fails.

The faculty scholarship index supplies the academic cycle and matching detail
links for five awards. Computer Science Bachelor’s and Master’s share one
document and retain separate records. The collector accepts only the reviewed
same-host detail roles, verifies each linked cycle and reads the application
deadline from each award’s regulation. Each annual occurrence has its own ID;
the ongoing PhD programmes keep their existing IDs. The material review
allows the dates and cycle to advance. It flags a change in award counts,
financial rules, eligibility, renewal terms or application destinations.

The [2027/28 hosted review](https://github.com/YouthOpps/data-pipeline/actions/runs/44247621941)
confirmed four official detail pages with a 30 April 2027 deadline. The five
awards cover EUR 4,200 per year for EU students or EUR 7,500 otherwise.
Computational Linguistics also offers CZK 120,000 per year for living
expenses, subject to the published study-progress conditions.

The [2027/28 FSV review](https://github.com/YouthOpps/data-pipeline/actions/runs/44249892126)
confirmed that the former Development Scholarships URL redirects to the
official FSV UK SCHOLARS programme. The collector reads the canonical URL
directly and checks the introduction, eligibility and financial conditions,
and application material independently. It derives each occurrence’s year,
scholarship and study application dates and payment month from the same
publisher page. Both application routes close on 30 April 2027 for the
2027/28 cycle. The one-time payment of about CZK 75,000 covers living costs
and is due by December 2027 after the stated conditions are met.

The [complete hosted verification](https://github.com/YouthOpps/data-pipeline/actions/runs/44252329453)
validated 54 collected records and 48 current records through the website
reader. It retained all 42 current records from the previous publication
and added the six current MFF and FSV awards. The first production continuation
requires a review of the exact revision and inherits the verified pacing
journal before opening any publisher request.

## Dates, countries and conflicts

Known calendar application dates remain `YYYY-MM-DD` without invented midnight
or timezone. The Mobility Fund's university deadline is **October30,2026,
2:00p.m.**, with timezone unstated: normalized date `2026-10-30`, raw clock in the
summary/evidence. Faculty deadlines20–30October, result November30, participation
confirmation six weeks ahead and payment/report dates are distinct milestones.

Yearless annual dates/months, rolling application lead times and call-publication
milestones remain deadline-null. Genuine programme overviews may have unknown
status. Acute emergency Rector applications explicitly run throughout the
calendar year and are open. Explicit elapsed dated calls still listed by the
publisher retain `expired` status. The MFF and FSV faculties now list their
2027/28 awards in place of the preceding cycle.

The German monthly-call hub's “currently open” statement conflicts with its
actually linked DOCX: applications for2026 stays were due **December8,2025**.
The five monthly university routes retain the actual notice deadline and expired
status. February2026 publication milestones are not semester application dates;
Saarland doctoral mobility dates January–December2027 are stay dates.

The current International Programmes hub quotes Barrande EUR1690/month cotutelle
and EUR1704/month short research; its older own detail quotes EUR1500. Both
provenances are preserved in the summary; no unsupported definitive amount is
selected. Experentia groups doctoral/postdoctoral applicants but also requires
recent completed doctoral qualification; the ambiguity is disclosed.

CU enrollment is neither Czech citizenship nor an automatic Czech host location
for outbound funding. Host countries come from actual study destinations, not
publisher headquarters or applicant countries. Visegrad's named citizen countries
and explicit host list are preserved, including publisher-marked Kosovo (`XK`,
the commonly used exceptional code); home-country study is excluded. Erasmus base destinations are normalized from all33 explicitly named countries
in the rate groups. International destinations are parsed from all three region
lists, deduplicated and mapped with reviewed aliases: publisher misspelling
Bangaldesh→BD, East Timor→TL, Swaziland→SZ, the two Congo names→CD/CG,
Saint Thomas and Principe→ST, and international-law territories→UA/RU.
Declared no-travel countries Belarus/Russia are excluded even though listed.
Territories and exceptional Kosovo retain their supported codes; unknown names
fail parsing. Country rates do not create separate opportunities. GI Bill veteran status and the
Ukraine-crisis bursary do not imply nationality.

## Run and publish

From this folder, run the sole real, non-publishing collection test:


It prints the complete validated JSON collection to stdout. Review every record
in memory; do not commit live output or fixtures. No mocked-data test or shared
adapter helper is required. Running `python3 -B adapter.py` also collects without
publishing. Publishing uses `--publish` and the source-scoped Action token.

The matching `fetch-cz-charles-university` workflow runs once daily at 00:42 UTC, manually, and automatically after a main push touching this adapter folder
or its own workflow. Repository/main guards and source-family publication concurrency
prevent branch publication and overlapping runs of this source. The App token
permits contents-write only for `YouthOpps/data-source`.

After validated nonempty retrieval, filtered results and source metadata are committed atomically only to
`datas/cz-charles-university/{data,metadata}.json`. First failure creates nothing;
after successful publication, failure preserves last-good data and its success
timestamp, recording failure metadata when possible. Successful publication
advances the durable success timestamp. Runtime transport/static review and a
non-publishing live test do not prove production publication.

## Recovering an older published snapshot

Fresh collections, normal validation and replacement publication remain limited
to 600 UTF-16 summary units. Only the read of this source's existing validated
snapshot permits its prior 1,200-character summary bound, so the previously
published 715-character Mobility Fund summary cannot prevent collecting its
corrected replacement. Source, identifiers, URLs, timestamps, categories,
countries, status and record structure retain all existing validation checks.

This read-only compatibility does not authorize publishing a new oversized
summary or ignoring a source failure. A successful collection replaces data and
metadata together with strict fresh validation. Collection failure keeps the
prior data bytes unchanged and can update only failure metadata, preserving the
previous success timestamp. Publication failure uses the existing safe
source-snapshot comparison before attempting metadata-only failure reporting.

## Expired-record cleanup

A refresh first retrieves and validates the complete nonempty publisher inventory.
Only then are records with a verified past `deadline` removed from the next
source snapshot, including expired identities from the previous publication.
The existing full replacement does not merge old records back into the result.
Date-only deadlines remain eligible through their closing date. With no
documented publisher timezone, cleanup uses the conservative UTC-12 calendar: the
closing date must have ended globally before removal.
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
access; restrictive rate and delay directives remain effective. Native
pacing, backoff and durable budget identities remain unchanged. Existing
disabled workflows remain disabled.

## Daily automation

The scheduled refresh runs once daily at **00:42 UTC** (`42 0 * * *`).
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

`youthopps-cz-charles-university-publisher-v1` serializes runs of this source.
Up to 100 pending runs are retained (`queue: max`); active runs are not
cancelled (`cancel-in-progress: false`). Unrelated publisher families may
collect and publish in parallel. Existing source-only atomic publication rebases
on unrelated repository updates, uses up to three publication attempts, and
never force-overwrites newer data.

## Publication error diagnostics

Failed GitHub publication reports retain the HTTP method, a recognized API
route without its query, status and bounded attempt count. If checking the
remote outcome also fails, both failure contexts are retained. Diagnostics do
not include credentials, headers, response bodies or signed URLs. The existing
three-attempt limit, current-head and source-pair conflict checks, atomic writes
and successful collection/publication behavior are unchanged. This diagnostic
maintenance does not establish the underlying cause of older generic failures.

## Source display name

Published metadata uses `display_name` = **Charles University** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.

## Current native verification

One complete original nonpublishing native test of the updated implementation
retrieved 54 genuine records; 43 remained after current expiry cleanup, and the
11 genuinely expired records produced a valid empty subset. The actual current
website consumer accepted all 54 raw records, all 43 current records and that
empty envelope. This empty scenario does not claim the complete source is empty.

The run made 29 physical requests, including actual redirects and the original
linked DOCX. Measured physical starts were at least 12.975 seconds apart, with at
most five in any rolling minute; inventory completion gaps were at least 30.000
seconds. Complete actual response bytes, all headers and stdout were retained
privately for independent verification; no publisher content or record dataset
was added to this repository. Hosted publication remains a separate maintainer
gate using the reviewed complete native pacing state.

The maintainer approved the [complete known native pacing transition](https://github.com/YouthOpps/data-pipeline/issues/215#issuecomment-6198680829).
Its 67 timing observations include historical job completion bounds, research,
wire starts and five exact recent reservations; they are not 67 physical requests.
Twenty-four earlier exact native reservation timestamps were not captured. Each
is conservatively dominated by its independently matched later wire start; this
is not a claim that every intermediate budget snapshot was retained. Historical
429 and hold fields remain explicitly unknown. The first hosted transition
requires the exact reviewed legacy attempts; subsequent attempts require the
latest owned inert artifact. Approval does not assert hosted publication success.

## Local state continuity and failed completion writes

Every local collection now reads fresh authenticated workflow history and
restores the newest exact owned pacing artifact, including failed attempts.
It never invents a hosted run identity. This source's exact workflow must remain
manually paused while local collection runs, and every source run must be
terminal. The pause and unchanged complete history are checked again after the
startup quiet period immediately before the first publisher request. A second
collection entry in the same process repeats these checks.

Only the original exact 31 reviewed legacy attempts may use the authenticated
research-provenance exception. It requires the existing journal, preserves its
current restrictive fields and cannot override a newer mature attempt. Once a
newer completed run exists, its exact owned artifact is mandatory; unavailable
metadata or a missing newest artifact stops local access. Local tests need only
GitHub read access through `GITHUB_TOKEN`, never `DATA_SOURCE_TOKEN`.

If publisher completion cannot be persisted, that process cannot reopen its
publisher gate by restoring an older state. Export safely invalidates an owned
stale output before signaling `pacing_ready=false`; it attempts cleanup even if
signaling fails. A failed deletion leaves invalid output rather than an older
valid envelope. Unsafe paths, symlinks and hardlinks are rejected and preserved.
The next run cannot fall back when its newest required owned state is missing.

This maintenance uses inert actual-function controls, the genuine production
artifact from run 38781817984 and the retained complete native evidence described
above. It makes no new publisher crawl or native-test claim. Source facts,
identifiers, filtering, atomic publication, daily schedule and runtime caps stay
unchanged. Hosted successful requests keep their existing behavior.

## Owned-state export failure guards

The source-local exporter invalidates safely owned stale JSON through a
validated descriptor before attempting any readiness signal. Signal open,
write or sync errors do not prevent independent cleanup attempts. A failed
export also applies this cleanup when state, run identity, implementation
validation or envelope construction fails, including a failure after a new
envelope replaces the old one. A failed signal together with failed unlink
cannot leave valid owned JSON eligible under a prior ready signal when
truncation succeeds; a failed truncation still attempts the false signal and
unlink. Every cleanup failure remains an error rather than an export success.

Artifact operations use the verified original parent descriptor and current
file identity. Replaced parents, symlinks, hard links, unsafe ownership or
permissions are refused without changing unrelated objects. Nonblocking opens
reject FIFO paths before any read can hang. Implementation hashing likewise
requires a safely owned regular file and does not follow symlinks.

[Issue #282](https://github.com/YouthOpps/data-pipeline/issues/282) verifies
these conditional paths with actual-function controls over private inert files.
Existing complete genuine native evidence qualifies only for the unchanged
ordinary collection and data flow; these controls are neither a new publisher
collection nor production execution. Parser, inventory, identifiers, dates,
publication payloads, tests and scheduled workflow remain unchanged. No retained
publisher hold, cooldown or source journal is reset by this maintenance.

## Journal ownership maintenance (#295)

Publisher journal reads and writes retain the acquired original RW descriptor,
parent identity and file generation. They check that authority again before
transport and export. A changed name, generation, lock or descriptor fails the
publisher gate; cleanup never adopts or truncates the stronger replacement.
Serialization, write, fsync and release failures remain sticky for the process.
Cleanup attempts independent original descriptors and preserves a prior error.
Safe owned artifact output is invalidated before best-effort signaling or
unlink; foreign descriptors and unsafe existing output are preserved.

The existing in-place journal format and transaction semantics remain in place.
The guard binds reads, writes and release to the original acquisition rather
than trusting a later pathname or recycled descriptor.

Only an actually newly created publisher namespace, during its existing verified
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

These existing schemas do not add a durable pending-transaction marker here.
If both the restrictive write and original-inode invalidation fail, a restart
still needs the separate #273 protocol correction. This journal-ownership patch
does not claim to resolve that broader historical persistence limitation.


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
