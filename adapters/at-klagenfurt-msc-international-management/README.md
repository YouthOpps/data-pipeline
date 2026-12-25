# University of Klagenfurt MSc International Management

> **Current execution:** run [fetch-at-klagenfurt-msc-international-management](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-at-klagenfurt-msc-international-management.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes the public special-admission registration dates for the English-language MSc International Management. It extracts the university’s general window and its separately published earlier window for non-EU/EEA applicants, verifies that the two visible calendar presentations agree, and links directly to the official programme page. The summaries point applicants to the university for eligibility, application requirements and local closing times. These records cover registration for the special admission procedure. The university provides enrollment separately. The early group has a date-only cutoff in Europe/Vienna. The general listing reproduces the university’s published clock label. When that label differs from the offset in effect in Vienna, the date-only record remains until both plausible ends of the published date have passed.

The adapter checks the publisher’s current robots policy before collecting the single canonical programme URL. It honors applicable indexing directives, robots rules and pacing adjustments, and stops on unexpected response status, incomplete framing, publisher challenge, unexpected redirects or unverified journal state. The GitHub Actions workflow owns its durable state per source and preserves the previous publication on failed refreshes. Publisher HTML is used for verification and is excluded from the index.

The hosted nonpublishing test invokes `python -B adapters/at-klagenfurt-msc-international-management/test_adapter.py` under exact branch and run authority. The production workflow additionally requires its separately reviewed first-run state and the scoped data-source credential. Integration tracking is in [issue #442](https://github.com/YouthOpps/data-pipeline/issues/442).

### Startup refusal and retained state

If the immediately preceding verified production archive contains a hold or a pending request, startup fails before opening a publisher or data repository connection. The refusing job preserves the authenticated budget, including the original request identities and unresolved outcome, in its own state envelope. It rechecks the production owner and complete source history before signaling the artifact upload. A missing, changed or unauthenticated archive still stops collection. An earlier archive cannot bridge a missing owner. See [the production timeout](https://github.com/YouthOpps/data-pipeline/actions/runs/44653828595) and [the custody issue](https://github.com/YouthOpps/data-pipeline/issues/486).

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

[Previous failed attempt](https://github.com/YouthOpps/data-pipeline/actions/runs/50497818226)
has no verified terminal artifact. This maintenance does not infer a response
or release the prior unresolved publisher request. A new dataset, an older
successful archive or the passage of time cannot prove the missing outcome.

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51689015613).
The first handoff checks all 39 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/44653828595)
(14591768127) supplies 14 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The pending request e5ab6537b5b3436596862983a9bcf407
stays unassessed in the journal provenance. No response was inferred.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
