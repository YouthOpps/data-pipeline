# Federico II Foundation Program

> **Current execution:** run [fetch-it-unina-apple-academy-foundation](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-it-unina-apple-academy-foundation.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This source indexes the Foundation Program notices issued by the Università degli Studi di Napoli Federico II on its Apple Developer Academy notice page. Open the university page for the original call, eligibility and application instructions. The source is the university and does not represent Apple employment or claim separate evidence of Apple funding. [Official university notice page](https://www.unina.it/it/servizi-e-opportunita/opportunita-e-iniziative/apple-developer-academy)

The supported inventory is the current complete Foundation intake with cohorts I–IV. The collector verifies both current groups, original notice link identities, publication dates, cohort numbers and candidate cutoff dates from the visible HTML. It excludes unrelated Academy tracks, old undated editions, applicant results and commission documents. It does not open PDFs, attachments, application forms or Apple websites. Stable IDs pair the academic intake start year with the publisher's cohort marker. Each two-cohort call shares its own stated allocation. The 120 places for cohorts III and IV apply to the pair. Eligibility, venue and funding are unspecified in the indexed records.

The university states the real candidate cutoff date and 09:00 for each member of the current intake. The notice text supplies no timezone. The adapter stores the candidate date only and states the published clock and unspecified timezone in the original short summary. A date remains eligible through its latest end worldwide. A future printed date alone leaves current availability unknown. Successful publication filters dates which have passed, including previously published records. It atomically publishes an empty snapshot after a valid complete collection when all four dates have expired. A retrieval, parse or write failure preserves the last-good data and success time.

University robots permission was verified against the original Academy entry. The exact canonical cookie and privacy notices were subsequently reviewed through bounded GitHub Actions. The cookie page addresses technical cookies and the privacy page describes university handling of personal data. The reviewed texts contained no applicable automation or reuse clause. The output uses only programme facts, short original summaries and official links. The adapter fetches fresh robots and the literal Academy HTML only. It follows no redirects and retains a held or unresolved attempt. [Hosted cookie evidence](https://github.com/YouthOpps/ai-workspace/actions/runs/44250977236) · [Hosted privacy evidence](https://github.com/YouthOpps/ai-workspace/actions/runs/44252049150)

The publisher's verified timing, backoff and ownership state carries forward before each hosted collection. The physical completion gap is at least 12.2 seconds with at most five starts in any rolling minute. There is one inventory page and no continuation page. Each received 429 immediately and durably doubles the current physical and inventory gaps and preserves the strongest embargo before body reading. The exact active state and last acknowledged state govern recovery. No verified incremental boundary is available, so collection revalidates the entire supported Foundation inventory.

The permanent workflow runs once daily at 16:46 UTC and after authorized main merge. It writes only this source's atomic data/metadata pair. The sole original nonpublishing test runs through its bounded GitHub Actions QA workflow. [Integration issue](https://github.com/YouthOpps/data-pipeline/issues/418)

## Request history from 25 December 2026

[Issue #655](https://github.com/YouthOpps/data-pipeline/issues/655) authorizes
one dated start after [the last missing export](https://github.com/YouthOpps/data-pipeline/actions/runs/51670986824).
The first handoff checks all 37 previous runs by identity, attempt, revision
and result. Their terminal jobs were verified in [hosted QA](https://github.com/YouthOpps/data-pipeline/actions/runs/51765639730).
This checkpoint avoids downloading every historical job again. The producer
still checks each newer attempt and rejects reruns of archived jobs.
[The retained source archive](https://github.com/YouthOpps/data-pipeline/actions/runs/50923207427)
(17489414823) supplies 220 recorded starts, policy, embargoes,
rate strikes and the strongest known intervals. History before the cutoff stays
incomplete. The pending request 6a6e8382a8064745b5b306de7d1f9485
stays unassessed in the journal provenance. No response was inferred.

The producer waits at least 60 seconds before rechecking robots rules. A new
owner must supply its own authenticated archive with the original history
marker. A missing later export, new pending request or access refusal stops
collection. The full inventory, expiry checks and publication are unchanged.
