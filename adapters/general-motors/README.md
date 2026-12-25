# General Motors featured US early-career vacancies

This standalone source covers the complete **Latest jobs for students and recent graduates** section of the official [GM Early Careers hub](https://search-careers.gm.com/en/early-careers/). It does not claim coverage of every GM vacancy or every US programme. Every featured vacancy is retrieved and checked against its native ID, canonical detail URL, publisher youth team, structured postal country and current application action. All featured links are reconciled again after collection, without a count or title cutoff.

Only verified US vacancies in the publisher's `Students & Recent Graduates` team become records. Other locations and teams are excluded explicitly. Stable IDs use `general-motors-jr-<requisition number>`. Records contain minimal attributed facts and original summaries and direct visitors to the official vacancy. No application endpoint, applicant data, complete description or image is collected for publication. Country eligibility remains unknown unless the publisher explicitly establishes it. Offset-bearing deadlines support expiry; a closing date without an evidenced timezone is described as a date rather than converted to an invented instant.

## Posting identity diagnostics

When the structured posting fails its identity check, the adapter writes a single diagnostic to stderr. Boolean fields mark differences in the identifier, URL and `mainEntityOfPage`. The title label is `match`, `invalid-type` (including a missing title), `whitespace` (equal only after whitespace normalization) or `different`. It never prints field values. Even a whitespace-only difference still rejects the entire refresh and preserves the previous data.

## Distinct careers service and retained refusal

Research [47575804260](https://github.com/YouthOpps/ai-workspace/actions/runs/47575804260) received an explicit HTTP403 Access Denied response for `https://www.gm.com/user-guidelines.html`. The entire `www.gm.com` origin and apex `gm.com`, including HTTP/HTTPS aliases and legal pages, remain permanently denied. No alternate legal copy, mirror, proxy, identity switch or application route is used.

The independently reviewed `gm-distinct-careers-scope-v1` transition is limited to the separate `https://search-careers.gm.com` catalogue and its literal English vacancy details, after fresh REP assessment. Previously captured canonical hub, native JobPosting and careers-specific Global Candidate Privacy Statement/navigation establish this recruitment service as distinct from the refused corporate legal resource. The unreadable external terms remain unknown; the scope assessment does not invent either legal clearance or a publisher-wide automation ban. Exact scope and provenance are recorded in [issue #254](https://github.com/YouthOpps/data-pipeline/issues/254#issuecomment-7446678238).

The original held journal (`2dd7b5ce6d4e47572a9649533f1c7cede25c1840a029ff21dc7d27bd009daf95`), full closed403 receipt and permanent denied-origin event survive unchanged. Only that exact fully received transaction may be explicitly assessed using its real completion time and transaction IDs. All 20 inherited conservative starts, original publisher family, MAX pacing/embargo constraints and unknown-history flags remain shared. Unknown/additional holds, missing provenance, new content refusals and interrupted persistence remain blocking. No fresh allowance is created for the careers origin.

## Execution and publication

All publisher collection runs on reviewed GitHub Actions. The sole original live test is:

```sh
python -B adapters/general-motors/test_adapter.py
```

The source-specific production workflow runs daily at 19:53 UTC, on relevant main-branch changes, or by manual dispatch, under the same publisher-family serialization. It publishes only the source's atomic data/metadata pair through a scoped GitHub App token:

```sh
python -B adapters/general-motors/adapter.py --publish
```

Physical requests retain at least 12.2 seconds after response closure and no more than 5 starts per rolling 60 seconds, plus all stronger inherited limits. Inventory requests retain at least 30 seconds after the preceding inventory completion. Every run restores exact owned workflow/run/job/artifact state before access. Missing, expired, changed or unresolved latest state fails closed. Source-owned pacing artifacts use `GM_PACING_ARTIFACT_PATH` and 90-day retention; raw native evidence is separately encrypted and retained 14 days.

A successful complete validated collection removes expired records before the next atomic publication, including a validated empty current set. Retrieval or validation failure preserves last-good records and publishes truthful failure metadata when a prior snapshot exists.

**Native qualification:** [run 47581845609](https://github.com/YouthOpps/ai-workspace/actions/runs/47581845609) completed the original test with all nine physical responses HTTP200, all six featured details and an unchanged complete closing hub. Two explicit US vacancies were accepted by the pinned website consumer; four non-US details were excluded. Its retired observer's exact owned33-start state preserves the original22-start journal, 24 conservative inherited observations and permanent corporate refusal event. Production restores only that exact successful handoff until a newer owned production state exists. Production publication and live indexing still require downstream confirmation; they are not claimed by native qualification.

Explicit hidden/template subtrees are excluded from inventory, visible title and current application checks. `aria-hidden` is accessibility semantics; this adapter conservatively excludes that representation too. The actual detail uses an accessibility-hidden team duplicate, so the exact structured `industry` must match the current featured-card team; a visible team, when present, must agree. An unclosed featured section is incomplete inventory and fails validation.

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

Production clears stale records when the complete job inventory stays nonempty and stable across the opening and closing reads, and every candidate falls outside the US early-career scope. Missing, malformed or changing inventory preserves the last successful data. The original nonpublishing qualification test still requires an eligible opportunity.
