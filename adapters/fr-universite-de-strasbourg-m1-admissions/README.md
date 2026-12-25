# Université de Strasbourg first-year master’s admissions

> **Current execution:** run [fetch-fr-universite-de-strasbourg-m1-admissions](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-universite-de-strasbourg-m1-admissions.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes the Faculty of Mathematics and Computer Science’s official first-year master’s admissions for Mathematics and Applications, Actuarial Science and Computer Science. It uses the faculty’s public admissions page, which identifies the three official academic mentions and the Mon Master procedure. The reader follows the official faculty link to check which application route applies. [Official admissions and calendar](https://mathinfo.unistra.fr/en/admissions/admissions/)

The source is restricted to those three master’s mentions in the academic intake shown in the faculty’s calendar. Bachelor’s, second-year master’s, continuing-education and unconfirmed external listings are outside the scope. Record IDs include the native faculty-linked programme identifier and the intake start year. The site’s general application instructions include situation-specific procedures, so the records leave nationality eligibility unspecified.

The 2027–28 text supplies a committee date for Études en France and a separate Mon Master calendar link. It supplies no candidate deadline for these records. The adapter leaves the deadline unset and the opening status unknown. It does not infer expiry from a committee date or the age of a record. A candidate-facing date validated within a later source scope is retained through the end of the stated calendar date when the publication supplies no timezone.

The first hosted research run obtained complete HTTP 200 responses from the exact robots and admissions URLs. The assessed robots rules permitted the requested admissions path and the page declares `index,follow`. The separate legal-notice run continued from that publisher state and obtained a complete notice with fresh robots permission for the notice route. The notice prohibits unauthorized reproduction or public reuse of “la totalité ou d'une partie qualitativement ou quantitativement substantielle du contenu du site”. The catalogue uses only the three programme identities, the intake and original short summaries with a link to the official admissions page. It does not reproduce the site's descriptions, forms, tables or images. Collection opens only the exact robots and admissions URLs and does not follow application platforms, links, PDFs or redirects. [Hosted admissions evidence](https://github.com/YouthOpps/ai-workspace/actions/runs/44243944283) · [Hosted legal-notice evidence](https://github.com/YouthOpps/ai-workspace/actions/runs/44245615076) · [Publisher legal notice](https://mathinfo.unistra.fr/en/legal-notice/)

The collection reads the entire single admissions page at each refresh. The publisher provides no verified delta or change signal for the three records. The source starts with the reviewed publisher state and preserves its restrictive floors, durable attempts, denials and embargoes. Every request reserves its ownership durably before opening and closes before settlement. The physical gap is at least 12.2 seconds after completion and the rolling limit is five starts per minute. There are no inventory continuations. A durable 429 doubles the current physical and page intervals and retains the required embargo before reading the body. This bounded scope follows no redirects and stops on an unresolved transport failure. Native QA and production use one publisher owner at a time.

The production workflow has one daily run at 07:21 UTC. After validation it atomically replaces this source’s `data.json` and `metadata.json`. Validated expired records leave the source snapshot on success. A fetch or validation error preserves the last-good data and success time. The workflow starts publication after an authorized main merge. Run the sole nonpublishing collection test through the reviewed isolated GitHub Actions workflow with `python -B adapters/fr-universite-de-strasbourg-m1-admissions/test_adapter.py`. [Integration issue](https://github.com/YouthOpps/data-pipeline/issues/443)

Failed command logs include the innermost adapter function and line for the checked-out source revision. When an adapter error carries an HTTP status, the log also includes its numeric status. The diagnostic omits exception messages, response bodies, URLs and request headers.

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

[Previous failed attempt](https://github.com/YouthOpps/data-pipeline/actions/runs/50492719909)
has no verified terminal artifact. This maintenance does not infer a response
or release the prior unresolved publisher request. A new dataset, an older
successful archive or the passage of time cannot prove the missing outcome.

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51609439805).
The first handoff checks all 39 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/48421821001)
(16341873241) supplies 147 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The pending request 013edeb925a7433897a1b259887ccdf3
stays unassessed in the journal provenance. No response was inferred.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
