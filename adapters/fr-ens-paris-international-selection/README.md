# ENS Paris International Selection

> **Current execution:** run [fetch-fr-ens-paris-international-selection](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-ens-paris-international-selection.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


Collects the official application windows of the 2027 Arts and Humanities and Sciences admission tracks. The [official French selection page](https://www.ens.psl.eu/une-formation-d-exception/admission-concours/international/concours-selection-internationale) is authoritative for this scope. Both summaries must agree with both detailed application calendars. A foreign-language date conflict cannot override that evidence. Track IDs are separate, deadlines carry their exact Paris time, and geography means hosting rather than eligibility. Funding amounts and candidate requirements remain outside this date-only evidence.

The [hosted research receipt](https://github.com/YouthOpps/ai-workspace/actions/runs/44511911771) retained derived dates and durable access state. It did not retain any page body. The [publisher legal notice](https://www.ens.psl.eu/mentions-legales) requires permission to copy material. This draft uses original summary text and factual dates, honors indexing directives and retains no raw publisher material.

The exact native GitHub Actions branch runs `test_adapter.py` without a publication token, after the settled research workflow is retired. It processes the French page and checks the actual website consumer in memory. The separate `adapter.py --publish` production owner requires independently accepted latest native state and a separately bound maintainer decision before its first run.

The [original hosted collection](https://github.com/YouthOpps/data-pipeline/actions/runs/44514781493) verified both complete 2027 admission tracks without retaining publisher bodies. The current website consumer accepted the complete result and the valid empty result at the exact cutoff. The first production workflow checks the settled state and sole retired native workflow owner against the [reviewed transition](https://github.com/YouthOpps/data-pipeline/issues/458#issuecomment-7007871247). Later runs restore the newest authenticated producer attempt. A missing owned artifact or unresolved publisher state stops collection.

Failed requests log the observed connection and response phases. For wrapped network errors, the log may include a recognized exception class. These diagnostics do not settle the request or authorize another attempt.

## Exact closed no-response recovery

Issue #528 reviews production 45739453421, job 139640603555, using its
original adapter revision and owned artifact 15080258456. Physical request
`b80a7384cdaa4cedb9e605777aff5325` ended with `URLError`, no observed status,
no response file, successful connection closure and no read, close or clock
error. The original CPython 3.12.16 `AbstractHTTPHandler.do_open` wraps an
`OSError` from `h.request` before calling `h.getresponse`. Its authoritative
source is `python/cpython`, tag `v3.12.16`, `Lib/urllib/request.py`, Git blob
`6320598c3ceda64addd0a0871b195ea6da21a7cf`. The original response witness also
records CONNECT status lines.

This finite historical assessment settles only that exact archived transaction
as `no_http_response_assessed`. The original DNS, TLS or send failure subtype
remains unknown. It does not prove zero bytes on the wire or alter future
transport error handling, TLS validation or retries. All 26 original starts,
policy and rate uncertainty flags, stronger limits and refusal flags remain.
Completion and quiet bounds advance by MAX from the actual closed receipt.
A changed original state, artifact, head or attempt fails closed.

Three later exact jobs stopped in production preflight before publisher access.
Their full job-inventory digests and empty artifact inventories are checked
before selecting the original owned state. Unknown later failures retain the
normal newest-owner requirement. Successful new production becomes the next
ordinary owner. This migration does not claim a new native collection test.

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51685238901).
The first handoff checks all 38 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/50402772447)
(17272992516) supplies 68 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The retained state was settled. Intervening attempts have no assumed outcome.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
