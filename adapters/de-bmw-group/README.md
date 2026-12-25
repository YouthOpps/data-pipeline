# BMW Group public youth vacancies

> **Current execution:** run [fetch-de-bmw-group](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-de-bmw-group.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes minimal facts from the official [global career page](https://www.bmwgroup.jobs/en.html): native vacancy IDs, titles, original links, publication calendar dates, locations, legal employers, job fields and publisher career types. Summaries are brief original wording. It does not copy job descriptions, images or marketing prose, and does not collect applications or personal information.

## Inventory and original links

The page's own `jobfinder.min.js` builds the literal public HTML continuation route from `data-jobfinder-path`, with `filterSearch`, `rowIndex` and `blockCount`. The reviewed route returned the requested 50 rows without truncation; using 50 reduces requests compared with the UI's five-row default. The parser validates every expected page length, advertised total, unique native ID and canonical link. It does not guess a private API.

The four native youth filters are Apprenticeship, Internship, Recent Graduate and Talent Programs. The publisher's General career category is excluded. Dual study and vocational training follow the publisher's Apprenticeship classification; no title keyword is treated as independent proof of applicant eligibility. Working students follow the publisher's own career type. The global page must have no regional prefilter. Country facets are dynamic,
not a promise that GB and IE must always appear. The original fixed GB+IE
assertion stopped collection when IE disappeared from the current taxonomy.
Issue [#391](https://github.com/YouthOpps/data-pipeline/issues/391) research
verified the actually linked global route and the UK page's `location=GB`
prefilter. Its complete current global pass contained 503 youth vacancies;
the UK youth filter returned zero. An empty regional response is not positive
material-subset evidence. The older Dublin native ID 195517 was absent from
that complete current listing. These observations do not establish an expiry
date or independent worldwide coverage beyond the advertised global jobfinder.
No unadvertised IE filter is queried, and country absence alone never deletes
a record. Successful replacement still requires two equal complete frontiers.

Every run traverses the complete filtered inventory twice and requires exactly equal native basic facts across both frontiers. A changing total, duplicate, missing row, changed taxonomy or mismatch stops the refresh. The 5,000-item ceiling is a fail-closed safety bound, never a truncation point. There is no proven update/removal feed or stable change cursor. A publication-date ordering cannot cover older edits/removals, so every run retains complete reconciliation rather than stopping at a known ID.

IDs are `de-bmw-group-<native numeric job ID>`, validated case-insensitively after native assignment. Original links use the exact publisher-provided `/en/jobfinder/job-description-copy.<ID>.html` path. Actual sampled Singapore and Ireland pages confirmed the native ID/title/publication-date/location correspondence. Individual rich descriptions are not needed for this factual index and are not crawled during collection.

Source publication dates remain calendar dates; no midnight or publisher timezone is invented. Deadlines, application status and citizenship eligibility remain unknown. Destination countries are assigned only when the exact native location label maps to one country in the publisher's own location taxonomy. Ambiguous or missing mappings remain empty. Earlier research observed an ambiguous Dublin mapping. Current research has no Dublin facet. Neither city names nor employer names resolve missing or ambiguous country evidence; any such listing remains included with its literal location. Titles use `und`; generated summaries are English. Publisher country DE identifies the source operator, not vacancy location or applicant citizenship.

## Access and publisher conditions

All physical publisher requests use exactly `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`, normal inherited proxy settings and verified TLS. Only `www.bmwgroup.jobs` is allowed; redirects must remain on that host. The accepted native robots response was a single explicit text/plain HTTP200 with only a sitemap declaration. A missing/duplicate or unsupported MIME and HTML markup, including a policy-looking line inside HTML, retain pending ownership instead of granting access. Empty or comment-only plaintext remains valid. Advertised and applicable legacy protective product groups remain enforced if present. Stronger Crawl-delay/Request-rate limits prevail. Robots-only 4xx except 429 means unavailable REP; robots 429/5xx/TLS failures stop. Content 401/403, visible challenges and genuine denial bodies retain hard holds. No identity change or access workaround is used.

The [global terms](https://www.bmwgroup.jobs/en/general/terms-of-use.html) identify local career-page responsibility and the applicant tracking system. The [global disclaimer](https://www.bmwgroup.jobs/en/general/legal-disclaimer.html) reserves copyright in expressive objects and grants no intellectual-property licence. The [UK recruitment legal notes](https://www.bmwgroup.jobs/gb/en/legal-notes.html), which cover the shared UK/Ireland page, state:

> No person may copy, modify, transmit, distribute, display, reproduce, publish, license or create works from any part of this material or otherwise use it for any public or commercial use without the prior express written permission of BMW.

They also state that the website is for personal use only. These clauses are real; their application to a separately written minimal factual title/date/location/link index remains unresolved. The approved product scope permits that bounded factual indexing without treating absence of a licence or generic protected-material wording as a categorical prohibition on all facts. This is not legal clearance or a claim of publisher permission. No distinct express automated-collection or factual-metadata prohibition was found in the reviewed bodies. All three reviewed policy bodies are fingerprinted; a changed body stops for review rather than silently treating new conditions as accepted. On mismatch the collection error identifies the reviewed URL and SHA-256 of the normalized main text. This lets a reviewer check that a later policy capture matches the version observed at failure. The 27 November disclaimer matched the complete previously reviewed wording after excluding a screen-reader link hint (“opens in a new window”). Fingerprinting excludes only that exact hint inside an explicitly associated new-window link and still checks the complete policy text. Attribution and direct native source links remain in output.

## Pacing and retained state

Restore scans the complete BMW workflow history. The reviewed 27 November 2026 attempt 45965303770 timed out reading GitHub metadata before publisher access. Only this exact attempt, with its verified empty artifact inventory and immediately preceding exact state owner 45923888649, uses the [reviewed pre-access handoff](https://github.com/YouthOpps/data-pipeline/issues/494). Other missing state continues to stop collection. [The subsequent official disclaimer check](https://github.com/YouthOpps/data-pipeline/actions/runs/45967296430) recorded two closed HTTP 200 responses. The first production handoff retains all five original start observations and four research reservation/actual-start observations, together with the strongest completion and waiting times.

One shared serialized family, `youthopps-bmw-group-publisher-v1`, controls all publisher requests. Physical starts are at least 12.2 seconds apart, with at most five starts in a rolling 60 seconds and a conservative wait after the previous response completes. Inventory pages, including the home inventory configuration, wait at least 30 seconds after the preceding page completes. This separate page guard does not slow every policy/detail request to 30 seconds. Stronger persisted limits prevail.

429 stops the current run, doubles both actual retained physical/page gaps and persists at least 30 minutes of cooldown without a valid stronger Retry-After. Repeated 429 increases cooldown exponentially. A timed 429 alone does not create a permanent hard hold: a later bounded run can retry after the embargo at the slower retained pace. Content denials remain hard holds, including a clear human-verification challenge inside a 429 HTML response; its adaptive embargo is retained too. Every observed Retry-After field contributes its supported positive delay or timezone-aware future date to the retained MAX. Malformed, stale or negative fields do not weaken the known embargo. Positive overflow, unsupported time magnitude or ambiguous combined dates preserve pending ownership and stop before body reading; known status restrictions and other supported header values are already durable. Cooldown continues to increase beyond the ninth event; unsupported extreme counter states fail before another request rather than overflowing or resetting history. Research history is merged into native state without resetting starts, completion, embargoes or stronger intervals.

Collection has a fixed 25-minute phase, with a 30-minute workflow job and daily 18:05 UTC schedule. A traversal preflight includes both complete frontiers and a 120-second reserve. Slower retained post-429 pacing can make a complete traversal infeasible; the adapter fails closed rather than increasing caps, dropping pages or claiming every later attempt must succeed. The source App token is created before collection; the normal bounded collection remains within its lifetime.

Production restores the newest actual completed family attempt before reading publication data. Exact attempt endpoints and exact jobs establish completion and head identity, including previous completed attempts of queued older-run reruns. Mutable update times do not establish chronology. Missing/expired/ambiguous state fails closed, including failed attempts before first successful publication. Restoration merges the full MAX budget and retained holds; trusted state is exported even if a later snapshot read fails. A first family run requires explicit reviewed full-native-state bootstrap approval and complete workflow-history proof; an empty/default seed is refused. Inert pacing artifacts contain no records or credentials.

## Test, expiry and publication

The sole live test performs a complete real nonpublishing collection and emits the full JSON array to stdout:


It refuses inherited publication credentials. Keep the full output in RAM for validation and the actual current website consumer; normalized dataset files do not belong in development workspaces.

The main-branch workflow publishes using:

```sh
python -B adapters/de-bmw-group/adapter.py --publish
```

Only this source's `datas/de-bmw-group/data.json` and `metadata.json` are atomically updated. A complete successful refresh replaces the whole source snapshot, preserving stable creation/first-seen timestamps for existing IDs. Explicit expired deadlines are removed before publication; date-only unknown-zone deadlines remain through the latest civil timezone's end of date, while unknown deadlines imply no expiry. All-expired validated raw data may publish an atomic empty success envelope. A failed/incomplete retrieval preserves last-good data and success time; a first failure creates no placeholder source pair. Large snapshots use digest-verified Git blobs, and compare-and-swap branch updates protect concurrent publications. Native tests do not prove production publication; maintainer merge and actual immutable pair/artifact verification remain separate.

## Durable continuity repair — issue #391

The same publisher family and collection-lock inode remain authoritative.
Schema 3 records a durable `in_flight` reservation before every physical
request and before applying a cached robots policy. It clears that reservation
only after complete response processing, restrictive policy persistence and
successful response closure. A partial read, unknown transport failure, TLS
failure, interrupted close or uncompleted persistence keeps the reservation
or invalidates the current owned journal. Restart cannot substitute a weaker
artifact or a blank state. Current parent, inode, byte generation and the
original held lock are checked throughout writes and cleanup. These are
advisory-lock ownership checks, not filesystem compare-and-swap guarantees.

This repair supersedes the historical header-only 429 stop from #328. The
adaptive cooldown and status-based refusal are durable before any header
parsing. All duplicate Retry-After fields are then assessed, and supported
stronger MAX values are durable before reading at most 64 KiB of a 429 body.
Unsupported positive values cannot erase a known 403 hold or the doubled
current 429 gaps, strike and minimum cooldown. They leave the request pending. Only a completely read, assessed
and closed response can settle its reservation. A genuine visible challenge
retains a hard hold as well as the timed embargo; an incomplete body or close
remains pending. Robots-specific 4xx semantics do not weaken content refusal
handling. Applicable legacy bot groups and stronger REP constraints remain.

Only the exact last authenticated six-key owner, run 43998513268 attempt 1,
artifact 14290823021, can cross the legacy decoder. Its immutable ZIP digest,
producer head and typed state are pinned. The locally migrated journal must
match the exact settled research bytes. The migration retains MAX constraints
from all 41 captured research journal witnesses, the original owned state,
and the union of 22 actual durable starts. Both one-use research guards and
complete capture digests remain in provenance. Missing historical access,
hold and 429 information stays explicitly unknown. No unknown owner, missing
artifact, different legacy journal or pending modern state receives a fallback.

The artifact API redirect is accepted only to an HTTPS subdomain of
`blob.core.windows.net` or `actions.githubusercontent.com`. Every subsequent
storage hop must remain within those supported signed-storage families.
Credentials, explicit ports, trailing-dot hosts, deceptive suffixes and other
public publisher hosts are rejected before their destination request. Ordinary
infrastructure API calls use only `api.github.com` and cannot follow redirects.
Storage requests carry no API authorization header.

New owned artifacts have nine strict keys: the existing ownership fields plus
producer head, adapter digest and state digest. Restoring them authenticates
both the immutable producer source and the complete state. Partial writes,
failed fsync, replacement journals, lost locks and output failures block a
healthy handoff. Private output descriptors remain retained through readiness
signalling and cleanup, so a later failure invalidates only owned output.

The 25-minute collection cap is unchanged. A nonrenewable 29-minute outer run
bounds metadata, collection, publication and export within the existing
30-minute Action. Absolute alarms interrupt slow-trickle bodies; cancellation
also interrupts blocked closure/finalizers, retaining pending ownership.
Local access requires an existing owned family directory and a nonempty
owned journal before remote restoration; neither a lost whole local namespace
nor a missing journal may be rebuilt from an older artifact. The existing
parent descriptor and original journal generation remain pinned across startup,
so removal, atomic replacement or in-place mutation during metadata retrieval
cannot turn into a new initialization grant or replace stronger local limits. This adapter supplies no fresh-local
bootstrap. Normal hosted ephemeral initialization still requires verified
remote ownership and the approved final MAX handoff. Local access additionally
requires the exact disabled workflow and terminal family history.
The unchanged original native test obtains this lifecycle through `collect()`.

The original native test of source `62a1a11e` completed two fresh 11-page
frontiers with exactly equal material facts for 501 current listings. All 28
physical responses were HTTP200; all 164 durable journal witnesses and the
complete current consumer output were verified. There was no actual expired
subset. Later Retry-After and robots-representation protections use qualified
reuse of that accepted run: its responses had no Retry-After and its sole REP
response was supported plaintext. Actual-function private-journal controls
exercise the new restrictive paths, and full captured-input replay preserves
all 501 material records. This is not a second native run or production proof.
The final hosted handoff is activated by the [exact independent maintainer
decision](https://github.com/YouthOpps/data-pipeline/issues/391#issuecomment-6947746096)
committed in the source. Its exact 2,284-byte typed
MAX combines the original owned state, all 41 research journal witnesses and
all 164 native witnesses. Its 50 starts are actual durable reservations;
28 physical and 26 cached-policy native episodes have complete settlement
proof. Unknown historical constraints and research provenance remain intact.
This seed cannot replace a missing, expired, ambiguous or newer untrusted
owner. The newest authenticated owner is mandatory, and its additional holds,
pending ownership and stronger constraints survive MAX merging.

Private controls exercised four real restore/write/prune/export cycles,
including the exact original six-key ZIP followed by modern nine-key exports.
All 656 writer operations stayed within the original 16 KiB limit: the largest
complete envelope was 2,784 bytes. Existing rolling-window pruning retained
bounded future exports; no pruning semantics were relaxed. These are inert
transport controls, not additional publisher requests or production proof.
Source facts, IDs, dates, unknown deadlines and the sole live test remain.

Published metadata uses `display_name` = **BMW Group**; source identifiers,
legacy names and attribution remain unchanged. Success and failure metadata
both retain that label.
