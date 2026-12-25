# AMD US early-career opportunities

> **Current execution:** run [fetch-amd](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-amd.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Indexes factual US vacancies from AMD's officially advertised Student / Intern / Temp category and New Graduates filter. The original recruitment client advertises `/api/jobs`, page-number pagination and the exact category/`tags1=Yes` coordinates. Full descriptions are inspected for validation but are not republished; records contain titles, basic facts, brief original summaries and canonical AMD links.

## Evidence and scope

Research issue: https://github.com/YouthOpps/data-pipeline/issues/233

The reviewed native predecessor is the genuine successful research run 47576635599 at `2df030af0eebd40720d48f26864fc9ace95dfd7c`. Artifact 15956531211 SHA-256 `ccec86fba087c31509713e5d9470e235ae066113c465baf8d841fc62b97554a5` contains the exact acknowledged 15-start state `89b66b164b91589d2273d46ad4114aa3cf53db2d050e513aad723d2f6cdb5d43`. All 11 research owners, including earlier failures and state-only settlement, remain bound; the source does not obtain a new allowance. The pacing projection unions all 15 retained journal starts with the 13 physical wall-start observations preserved in those archives (26 unique timestamps); unknown earlier provenance remains explicit.

Actual retained responses on 5 December 2026 showed 10 student/intern records globally and 23 new-graduate records globally. The first graduate page contained actual US vacancies and its publisher facet reported 9 US records. These first pages establish the schema, not complete native coverage. Native collection must retrieve every page and repeat the complete inventory to reject changes to admitted US records or their eligibility before publication. Non-US changes and volatile source metadata are reported diagnostically, not treated as missing US opportunities. No title-only broad job-search query, guessed private API or applicant endpoint is contacted.

The adapter includes only records with matching `United States`/`US` location facts, a public searchable application, and publisher-assigned student or graduate classification. Graduate employment positions use `jobs`; student placements use `internships`. Generic undated talent pools are excluded. `eligible_countries` remains empty: US job location does not establish international eligibility or sponsorship. Missing deadlines remain null. Application actions are validated as advertised links only; no application or authentication request is made.

## Access and continuity

Every source request uses `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`. Each collection starts with a fresh request for the literal robots file. Both the current crawler token and retained legacy restrictions apply. The authentic AMD robots response permits the reviewed public inventory; the old CDN-only robots403 did not create an AMD content-access clearance. Explicit content refusals, challenges and applicable restrictions remain stops. This is factual noncommercial indexing evidence, not a legal-clearance claim.

Requests share the retained AMD family budget: at most five physical starts per rolling minute, at least 12.2 seconds after physical completion, plus 30 seconds after inventory completion. Every API page—including first pages and closing reconciliation—is an inventory request. A 429 doubles the current gaps, durably records the strike and maximum embargo before body processing, and stops collection. Unknown legacy history and all actual starts/MAX/holds/pending information are preserved across the exact research-to-native-to-production handoff and owned artifacts.

Daily schedule: 06:53 UTC, one serialized source workflow. Startup and restoration run before publisher access. A missing or mismatched latest owned state fails closed. Normal collection uses full reconciliation because the publisher has not supplied a proven change cursor or older-update coverage. Run/collection ceilings are 50/42.5 minutes, inside a 60-minute job and the publication token lifetime; completeness is never relaxed to fit a ceiling.

## Native test and publication

`python -B adapters/amd/test_adapter.py` performs one genuine complete nonpublishing collection, validates nonempty records and emits the full JSON to stdout. Only an exact reviewed GitHub Actions native scope may bootstrap from the retained research owner. The native observer must validate the current website consumer before access. The successful nonpublishing native run [47579650415](https://github.com/YouthOpps/ai-workspace/actions/runs/47579650415) collected nine HTTP200 responses: fresh robots and both complete inventory passes. It reconciled all 33 global candidates(10 student, 23 graduate), admitted 9 US records, and passed the actual current website consumer for all 9. The retired native owner exports pacing artifact 15957383425; its 35 pacing observations preserve the original 26-observation projection plus 9 actual native starts, without pending access or hold. The exact final state digest is `2a3e04f8af3d4c8733707f14afe7c54b3eac9e44ae61d5d38e66e3d756c6400a`. Production and live indexing still require their own successful runs.

Production command: `python -B adapters/amd/adapter.py --publish`.

After a successful validated refresh, publication replaces only `datas/amd/data.json` and its metadata atomically. Previous expired records disappear with the complete replacement; supported deadlines are filtered, while missing deadlines are not inferred expired from age or absence. An empty retrieval is a failure; a valid nonempty raw set filtered to empty can publish success. Failed retrieval/validation preserves last-good data and success time, and reports failure metadata when an earlier snapshot exists. Before first success, failure creates no published source folder.

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

Production clears stale records when the complete job inventory stays nonempty and stable across the opening and closing reads, and every candidate falls outside the US early-career scope. Missing, malformed or changing inventory preserves the last successful data. The original nonpublishing qualification test still requires an eligible opportunity.

On an ordinary connection failure with no response, AMD persists an increasing
30, 60 and 120 second minimum hold, preserving any stronger existing limits.
The collector still makes at most three attempts and never uses an alternate
host. The bounded timeout exception below requires a verified policy. A failed refresh records the
endpoint role and transport category, without exception text or credentials.

The final robots attempt allows up to 60 seconds of socket inactivity within
the remaining budget. The first two attempts and inventory requests keep
their 30-second limit. No additional requests or alternate routes are added.

## Robots outage continuity

[Archive review](https://github.com/YouthOpps/data-pipeline/actions/runs/50509907316)
confirmed that the [successful inventory](https://github.com/YouthOpps/data-pipeline/actions/runs/50068204403)
and [latest timeout](https://github.com/YouthOpps/data-pipeline/actions/runs/50504046656)
retained the same single HTTP 200 policy for `careers.amd.com`. It allows
the reviewed public routes with a five-second crawl delay. The stricter
12.2-second and 30-second pacing floors continue to apply.

Under [RFC 9309 §2.4](https://www.rfc-editor.org/rfc/rfc9309#section-2.4),
only a final pre-response robots timeout after all three ordinary attempts can
use this exact policy. The age limit is seven days from the original robots
request. The legacy receipt is bound to the exact latest producer, attempt,
revision, archive and content digest. Its clock comes from the first request
of the verified 17 December collection. A retry or a successful job using
cached rules cannot renew the clock. Only a confirmed identical HTTP 200
without cache-related headers can refresh it. The cached policy is checked
again for each exact inventory URL after the final transport cooldown.
A different policy, challenge, content refusal, 429, redirect, TLS error,
pending transaction, untrusted archive or stale receipt cannot activate this
fallback. No additional origin, alternate endpoint or restored job data is used.
