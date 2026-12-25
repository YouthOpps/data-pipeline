# TU Graz master's admissions with a selection procedure

> **Current execution:** run [fetch-at-tu-graz-msc-selection](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-at-tu-graz-msc-selection.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes the [official TU Graz master's selection calendar](https://www.tugraz.at/en/studying-and-teaching/studying-at-tu-graz/prospective-students/admission/masters-programme-with-admission-procedure) for applicants who must complete the separate selection procedure. The university lists which programmes require selection, identifies exemptions and gives programme and document requirements. The catalogue links visitors to that page for eligibility and applications. Generic master's enrolment, routes for exempt applicants, account services, application forms, documents and funding are outside this adapter's inventory.

A complete retrieval produces one record per published academic-year calendar. Its stable ID derives from the academic year, for example `at-tu-graz-msc-selection-2027-28`. The registration and document-upload window for 2027/28 opens 15 October 2026 and closes 15 December 2026. The selection commission's ranking deadline is separate. The date stays open through its final local day in `Europe/Vienna` because the source gives a calendar date without a time. The source supports Austrian host attribution and English catalogue text. Eligibility depends on the university's requirements and exemptions, so the record carries no exhaustive country list.

The [original GitHub Actions research](https://github.com/YouthOpps/ai-workspace/actions/runs/44181500355) retained two closed HTTP 200 responses, the publisher's `robots.txt` and the official admissions page. The REP rules admitted the exact route for the current and legacy crawler identities. The received page did not contain an express automation or reuse prohibition matching the approved noncommercial factual scope or an indexing denial. A linked legal notice was outside the reviewed request scope. The [subsequent GitHub Actions settlement](https://github.com/YouthOpps/ai-workspace/actions/runs/44184678694) made zero publisher requests and transferred the exact pending state after independent review of the completed original response and parser error. Runtime checks confirm current robots rules and content responses, preserve a new indexing directive or applicable policy hold, and stop on access errors without following redirects or trying alternate routes. [Source scope and decisions](https://github.com/YouthOpps/data-pipeline/issues/422)

The source workflow runs at 19:49 UTC daily, on matching main-branch pushes, and through authorized manual dispatch. It serializes requests and retains the most recent source-owned pacing state. Collection rereads the sole unpaginated document because the publisher's incremental change semantics are unverified. There is a 30-second inventory-page guard across the retained source allowance and separate physical request spacing from completed responses. The crawler never accesses the portal or submits applications.

The sole collection test runs on the reviewed isolated GitHub Actions workflow with `python -B adapters/at-tu-graz-msc-selection/test_adapter.py`. It requires the approved hosted scope and validates a full nonempty result as JSON, with no publication credential. The main-branch production workflow runs `python -B adapters/at-tu-graz-msc-selection/adapter.py --publish`. It atomically replaces only this source's data and metadata after a successful full validation, removing expired records. A complete successful retrieval can publish a filtered-empty list if the whole cohort has expired. A failed retrieval or validation keeps the previous data and success timestamp. An initial failure creates no published folder.

## Reviewed robots disconnect

[Production attempt 44188894402](https://github.com/YouthOpps/data-pipeline/actions/runs/44188894402/job/134412688788)
reserved the robots request and then reported RemoteDisconnected. The original
Python 3.12 transport reached EOF while reading a status line. It received no
final status. The failed request still counts against all limits. The exact
archive, adapter, journal, job and completion time must match before this one
reservation can use the job end as a conservative completion bound. The original
archive stays unchanged. All nine timing observations, restrictions, historical
policy and unknown-history flags remain. Startup still waits at least 60 seconds
and obtains new robots rules before requesting the application page.
That one-time recovery was consumed before December's history start.

[Issue #657](https://github.com/YouthOpps/data-pipeline/issues/657) covers the
[25 December robots disconnect](https://github.com/YouthOpps/data-pipeline/actions/runs/51767498256/job/160036817286).
The authenticated job ended at 10:05:40 UTC. Its Python 3.12 opener reported
`RemoteDisconnected` without a final status. Only that exact owner, failed
step, code revision, ZIP 17841945183 and reserved journal can use the job end
as a conservative bound. All 14 starts, the December marker and earlier
policy remain. The old policy alone cannot authorize an admissions request.

For subsequent robots requests the standard HTTPS client records whether EOF
occurred on the very first origin status line and both the response file and
connection closed. A verified disconnect stays a failed refresh. The journal
counts the request and records `disconnected_before_status`. The next producer
must wait and read robots rules again. An interim status, timeout, incomplete
close, admissions-page disconnect or uncertain outcome leaves the reservation
pending. No same-run retry is made. Blocked owners remain blocked.

The calendar parser accepts a real third-level heading or its styled equivalent,
a short or full second academic year, and conventional range separators. The
registration window must still belong to one explicit academic year. It cannot
come from ranking dates. Diagnostics expose only the validation rule, field
counts, closure indicator and bounded registration dates.

[December calendar review](https://github.com/YouthOpps/data-pipeline/actions/runs/50501300180)
found two year headings and one registration period. Only the heading directly
governing the one dated registration item supplies the intake year. Older headings
without registration instructions can coexist. An incomplete newer cycle,
competing registrations, malformed years and unrelated sections stop publication.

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

[Previous failed attempt](https://github.com/YouthOpps/data-pipeline/actions/runs/50501602208)
has no verified terminal artifact. This maintenance does not infer a response
or release the prior unresolved publisher request. A new dataset, an older
successful archive or the passage of time cannot prove the missing outcome.

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51689016706).
The first handoff checks all 11 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/50501300180)
(17314697895) supplies 13 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The retained state was settled. Intervening attempts have no assumed outcome.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
