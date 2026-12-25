# Aristotle University of Thessaloniki MSEn admissions

> **Current execution:** run [fetch-gr-auth-msen-admissions](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-gr-auth-msen-admissions.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone adapter indexes the International Integrated Master's Programme
in Materials Science and Engineering from its official [admissions page](https://msen.auth.gr/admissions).
It reads only that public page and [robots.txt](https://msen.auth.gr/robots.txt).
The first scoped research in issue #429 received two complete HTTP 200
responses. Both crawler groups admitted the exact public page. The received
admissions page did not contain an applicable collection restriction. Terms
for other Aristotle University domains do not govern this reviewed scope.
The adapter does not visit or submit forms, follow redirects, collect
candidate data or reproduce publisher descriptions.

The source inventories the single complete public September intake. Its ID
contains the programme and year, and the reported status comes from an explicit
current intake label. The current researched intake announces 40 places and
rolling admission for September 2027. It gives no applicable fixed applicant
deadline. The adapter does not substitute a deposit date, a programme start
date, an inferred expiry or a country eligibility claim. Missing or ambiguous
intake facts stop collection. An explicit, current-cohort closed label suppresses that validated intake.
Future confirmed cohorts replace the complete
previous publication. Date-only expiry checks use the last possible civil day
for an undated time zone.

The daily UTC schedule starts at 19:08 and always checks the complete
inventory. No verified change sequence permits a partial refresh. Both
requests share the publisher's original timing and access journal. The
adapter retains at least 12.2 seconds after physical completion and five
starts per rolling minute, with the separate 30 second inventory gap. It
retains stronger restrictions, cooldown, strikes and pending outcomes. Ordinary
workflow runs restore the newest exact owned pacing artifact. The first production run
authenticates the separately reviewed hosted QA owner, its immutable source
and exact state archive through the signed artifact transfer. The reviewed
carry-forward state keeps the original QA journal and every distinct measured
start observation. The eight distinct retained reserve, pre-opener and
opener timestamps cover four physical attempts in total. A failed or incomplete
collection keeps the last successful dataset and records failure metadata if
an existing valid source pair is available.

The sole original nonpublishing test succeeded on GitHub Actions in
[run 44182000063](https://github.com/YouthOpps/data-pipeline/actions/runs/44182000063).
Independent replay of its complete owned encrypted evidence confirmed two
closed HTTP 200 responses, seven exact write acknowledgements, a 12.279-second
physical gap and one current intake record accepted by the live site's
consumer. The temporary verification workflow is retired. The separate
production activation requires verified state continuity and does not rerun
the original QA workflow.

The source stages only its data and metadata under
`datas/gr-auth-msen-admissions/` in a single non-forced commit. The original
nonpublishing command is `python -B adapters/gr-auth-msen-admissions/test_adapter.py`
inside the exact separately approved one-run GitHub Actions native QA job. A
local live collection is refused. The workflow uses
`python -B adapters/gr-auth-msen-admissions/adapter.py --publish`.

## Publisher state custody after interruption (#365)

Authenticate the source workflow and restore the newest verified state before
reading the published records. If opening the snapshot fails or the source is
already held, upload the exact restored restrictions as this attempt's state.
An absent or invalid predecessor produces a structured preflight diagnostic
only. A log is never a pacing archive or authorization to contact a publisher.

Collection consumes that fallback before entering its journal. The original
live ownership check still runs immediately before the first physical request.
After collection, only the terminal journal with its original acknowledgements,
claim and identity checks can be exported. Finalization checks the immutable
producer identity and adapter digest pinned at authenticated startup without
depending on an additional GitHub API call. A quota failure at that stage can
no longer discard an otherwise valid journal.

[Previous failed attempt](https://github.com/YouthOpps/data-pipeline/actions/runs/50403747057)
has no verified terminal artifact. This maintenance does not infer a response
or release the prior unresolved publisher request. A new dataset, an older
successful archive or the passage of time cannot prove the missing outcome.

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51685929479).
The first handoff checks all 38 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/46206500596)
(15287399764) supplies 32 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The pending request 134d4848df0247fa912a99d2c63c0295
stays unassessed in the journal provenance. No response was inferred.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
