# General Motors featured US early-career vacancies

> **Current execution:** run [fetch-general-motors](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-general-motors.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone source covers the complete **Latest jobs for students and recent graduates** section of the official [GM Early Careers hub](https://search-careers.gm.com/en/early-careers/). It does not claim coverage of every GM vacancy or every US programme. Every featured vacancy is retrieved and checked against its native ID, canonical detail URL, publisher youth team, structured postal country and current application action. All featured links are reconciled again after collection, without a count or title cutoff.

Only verified US vacancies in the publisher's `Students & Recent Graduates` team become records. Other locations and teams are excluded explicitly. Stable IDs use `general-motors-jr-<requisition number>`. Records contain minimal attributed facts and original summaries and direct visitors to the official vacancy. No application endpoint, applicant data, complete description or image is collected for publication. Country eligibility remains unknown unless the publisher explicitly establishes it. Offset-bearing deadlines support expiry; a closing date without an evidenced timezone is described as a date rather than converted to an invented instant.

## Posting identity diagnostics

When the structured posting fails its identity check, the adapter writes a single diagnostic to stderr. Boolean fields mark differences in the identifier, URL and `mainEntityOfPage`. The title label is `match`, `invalid-type` (including a missing title), `whitespace` (equal only after whitespace normalization) or `different`. It never prints field values.

[Production on December 25](https://github.com/YouthOpps/data-pipeline/actions/runs/51755682047/job/159998773205) rejected a title differing only in whitespace. The identifier and both URLs matched exactly. The adapter now collapses whitespace in the JSON-LD title just as in the visible heading and compares both against the featured card. It rejects non-string titles and changes in wording, case or punctuation. Every identifier, canonical link, URL, team, date, location and application check remains in force. The hub supplies no verified change cursor for edits or removals, so every run still checks every featured detail and reconciles the complete hub.

## Distinct careers service and retained refusal

Research [47575804260](https://github.com/YouthOpps/ai-workspace/actions/runs/47575804260) received an explicit HTTP403 Access Denied response for `https://www.gm.com/user-guidelines.html`. The entire `www.gm.com` origin and apex `gm.com`, including HTTP/HTTPS aliases and legal pages, remain permanently denied. No alternate legal copy, mirror, proxy, identity switch or application route is used.

The independently reviewed `gm-distinct-careers-scope-v1` transition is limited to the separate `https://search-careers.gm.com` catalogue and its literal English vacancy details, after fresh REP assessment. Previously captured canonical hub, native JobPosting and careers-specific Global Candidate Privacy Statement/navigation establish this recruitment service as distinct from the refused corporate legal resource. The unreadable external terms remain unknown; the scope assessment does not invent either legal clearance or a publisher-wide automation ban. Exact scope and provenance are recorded in [issue #254](https://github.com/YouthOpps/data-pipeline/issues/254#issuecomment-7446678238).

The original held journal (`2dd7b5ce6d4e47572a9649533f1c7cede25c1840a029ff21dc7d27bd009daf95`), full closed403 receipt and permanent denied-origin event survive unchanged. Only that exact fully received transaction may be explicitly assessed using its real completion time and transaction IDs. All 20 inherited conservative starts, original publisher family, MAX pacing/embargo constraints and unknown-history flags remain shared. Unknown/additional holds, missing provenance, new content refusals and interrupted persistence remain blocking. No fresh allowance is created for the careers origin.

## Ownership transfer for [issue #649](https://github.com/YouthOpps/data-pipeline/issues/649)

The [hosted controls](https://github.com/YouthOpps/data-pipeline/actions/runs/51757480509/job/160004575326) verified 22 terminal production attempts and 207 retained request starts. The [single authorized observer](https://github.com/YouthOpps/data-pipeline/issues/649#issuecomment-8061415873) checked the retired owners, paused producer, complete history and exact latest archive before restoring the journal. It rechecked coordination after the quiet period. The source retained its corporate refusal, robots observations, unknown history and stronger limits.

The [nonpublishing test](https://github.com/YouthOpps/data-pipeline/actions/runs/51757794829/job/160005588086) received HTTP 200 on all nine requests and reconciled six featured details against the closing hub. Only `JR-202619456` differed in title whitespace. Three US internships qualified and the other three postings were outside the US. Independent review covered all 61 persistence snapshots. Replaying the captured details reproduced the same material fields. The [website consumer](https://github.com/YouthOpps/youthopps.github.io/blob/79db8c4b4eaa778d5419fb5580b2b4ba20e19b4b/scripts/data.mjs) accepted raw, expiry-filtered and valid empty output. This review had no publication credentials.

The [return check](https://github.com/YouthOpps/data-pipeline/actions/runs/51758428050/job/160007646078) verified the retired observer’s attempt, job, archive and journal with 216 starts. On the first production return the adapter requires the exact approval on issue #649, a matching program fingerprint, unchanged production history and both authenticated journals. Later runs must restore the latest owned successor and retain the accepted starts, robots observations and strongest limits. Missing state, unexplained requests, a pending transaction or a hold block collection. A failed review cannot qualify a parser change.

## Execution and publication

All publisher collection runs on reviewed GitHub Actions. The hosted observer runs the original live test once without publication credentials. The command alone cannot authorize a rerun.


The source-specific production workflow runs daily at 19:53 UTC, on relevant main-branch changes, or by manual dispatch, under the same publisher-family serialization. It uses a scoped GitHub App token to publish only this source’s data and metadata atomically.

```sh
python -B adapters/general-motors/adapter.py --publish
```

Physical requests retain at least 12.2 seconds after response closure and no more than 5 starts per rolling 60 seconds, plus all stronger inherited limits. Inventory requests retain at least 30 seconds after the preceding inventory completion. Every run restores exact owned workflow/run/job/artifact state before access. Missing, expired, changed or unresolved latest state fails closed. Source-owned pacing artifacts use `GM_PACING_ARTIFACT_PATH` with a 90-day retention period. The original qualification used 14-day retention for its encrypted evidence. The issue #649 observer requested two days for its separate encrypted evidence.

A successful complete validated collection removes expired records before the next atomic publication, including a validated empty current set. Retrieval or validation failure preserves last-good records and publishes truthful failure metadata when a prior snapshot exists.

**Original native qualification.** [run 47581845609](https://github.com/YouthOpps/ai-workspace/actions/runs/47581845609) completed the original test with all nine physical responses HTTP200, all six featured details and an unchanged complete closing hub. Two explicit US vacancies were accepted by the pinned website consumer; four non-US details were excluded. Its retired observer’s 33-start state preserves the original 22-start journal, 24 conservative inherited observations and permanent corporate refusal event. That first-use handoff is retired and cannot replace a newer production state. Publication and indexing require separate downstream verification.

Explicit hidden/template subtrees are excluded from inventory, visible title and current application checks. `aria-hidden` is accessibility semantics; this adapter conservatively excludes that representation too. The actual detail uses an accessibility-hidden team duplicate, so the exact structured `industry` must match the current featured-card team; a visible team, when present, must agree. An unclosed featured section is incomplete inventory and fails validation.

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

Production clears stale records when the complete job inventory stays nonempty and stable across the opening and closing reads, and every candidate falls outside the US early-career scope. Missing, malformed or changing inventory preserves the last successful data. The original nonpublishing qualification test still requires an eligible opportunity.
