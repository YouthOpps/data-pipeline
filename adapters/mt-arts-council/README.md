# Arts Council Malta

**Paused.** The [funding and robots refusals](https://github.com/YouthOpps/data-pipeline/issues/25#issuecomment-8137026616) cover the origin used by both inventories. The adapter stops before publisher access. Resume only after documented clearance for both refusals, review of retained timing and refusal state, and separate authorization for the ordinary workflow.

This adapter indexes the official [Funding Programmes](https://artscouncilmalta.gov.mt/en/apply-now/) and [Opportunities](https://artscouncilmalta.gov.mt/en/opportunities/) listings. It publishes only `datas/mt-arts-council/{data,metadata}.json`. The source is an independent factual index: original titles, publisher links, explicit listing states, supported basic classifications and short original summaries. It does not copy descriptions, images, application documents or personal contacts.

## Complete inventory, reduced field depth

No independently permitted official API or feed covering both archives has been established. The [government service directory](https://github.com/YouthOpps/data-pipeline/issues/25#issuecomment-8200394882) describes application steps. The collector uses the publisher's listings for individual calls.

Funding follows the native next link through the declared final page. The opportunity archive follows explicit next links or checks the linked theme scripts for the preloaded Isotope grid. An unexplained loader, conflicting pagination, incomplete card or unresolved request failure prevents replacement. A recoverable funding gap still allows the opportunity check. Explicit refusals and timing stops end collection immediately.

IDs use the canonical individual URL digest. Repeated cards with the same URL and matching facts count once. Distinct URLs retain their own identities and first sightings, including dated calls alongside standing programmes. Opportunity cards require evidence of an individual offer. Directory, policy, fiscal and attendance notices use semantic exclusions. Current coverage and classification require confirmation after clearance.

## Dates, closure and unknown fields

Only a funding card's explicitly labeled application `Deadline:` and complete day-month-year value becomes a deadline. Unlabeled card dates, opportunity `data-date` publication dates, event dates, programme duration and inferred execution years are not application cutoffs. A date-only deadline runs through the end of that day in Europe/Malta.

The publisher’s closed class or trailing “closed” title sets the status to `expired`. If a closed card loses its deadline, the adapter carries forward the verified deadline for the same ID. The shared helper keeps that closure visible through six calendar months after the deadline, including when closure came early. Fresh deadlines and reopened cards take precedence. Undated withdrawals and previously unseen expired calls are excluded.

No eligibility, benefits, destination, citizenship requirement or qualification is inferred from the publisher's Maltese location or the title. Host/eligible-country arrays remain empty and location stays null. Title language remains unknown; summaries are English. The source publisher country is MT. Classification uses the funding-list context or clear title words for jobs, training and traineeships; other classifications remain unknown. Original links carry the provider's full terms and current application details.

## Access and recovery

A missing robots file (404 or 410) permits collection. HTTP 401, 403 or 451, a genuine challenge or an applicable prohibition produces a blocked result. The current hold is explicit in the adapter. An expired artifact cannot release it.

The last published metadata carries the publisher budget, including outstanding embargoes and refusals. A newer unpublished attempt requires its verified pacing artifact. Missing operational state requires review before access. For the first authorized refresh, reconcile the known refusals and any remaining timing restrictions and provide a verified starting budget if the previous state is unavailable.

Actual content HTTP 401/403/451, clear visible human-verification/refusal and genuine robots Disallow retain a hard hold requiring reviewed recovery. Primary/body visible text is checked even outside expected cards and in long documents; footer, navigation, aside, noscript, script and semantic template decorations are excluded. Ordinary captcha JavaScript is not a content refusal. Redirects stop before an unreviewed destination; normal TLS verification is never disabled. A timed 429 ends the current attempt, retains at least 30 minutes of backoff (exponentially increasing on subsequent failures), and doubles the current physical and page intervals, including already stricter restored intervals. Longer valid Retry-After wins. Later attempts fast-fail during the embargo; once it expires, a normal bounded retry still uses the slower retained limits. On 429, malformed Retry-After is unusable timing evidence: the durable exponential minimum still applies without inventing a permanent content refusal. Unsupported retry instructions on other responses fail closed. A 429 alone is not a permanent content refusal.

## Pacing, schedule and publication

All source research and collection requests use exactly:

```http
User-Agent: YouthOppsBot/1.0 (+https://youthopps.org/bot/)
```

The existing source family `youthopps-artscouncilmalta-publisher-v1`, private local journal and lock are preserved. New and restored budgets require at least 12.2 seconds after each response completes, including body reads and errors. Older intervals rise to this minimum. Longer limits, starts, embargoes and refusals carry forward. At most five requests may start in any rolling 60 seconds. Every successive inventory page, including the first preloaded opportunity hub after funding pagination, waits at least 30 seconds after the previous inventory completes. Robots and the loader asset share the physical budget without being promoted into inventory pagination. Durable 429 adaptation applies to both intervals. Local collection and production for this publisher must not overlap across machines; local locking alone cannot serialize separate runners.

The existing daily **04:00 UTC** schedule (`0 4 * * *`), merge-path/manual triggers, repository/main guard, source credentials, serialized queue, 50-minute job and one-hour token lifetime are unchanged. The complete smaller listing scan fits the existing 2,100-second prepublication/collection and 2,490-second whole-run caps without extending them. Publication/failure phases remain bounded at 180 seconds and trusted export at 30 seconds. Production checks the source workflow for newer attempts, including reruns, and keeps its lifecycle lock through export. Finalized state is exported atomically, including on failures; a fresh output signal alone enables artifact upload. Artifacts contain infrastructure state, not records or credentials.

After complete inventory validation and ID reconciliation, `common.data_source.retain_expired` keeps previously indexed expired records through six calendar months after actual expiry, including dated history absent from the new inventory. New deadlines take precedence. Retained history keeps its first and last sightings. The final sorted records determine the count and are validated before atomic publication. Failed or incomplete scans preserve the previous records and success time. Before first success, failure creates no source folder.

## Production verification

The existing [workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-mt-arts-council.yml) runs Python 3.12 on Linux. After authorized recovery, check both archives, continuation coverage, crossposts, application deadlines, retained records, the published pair and the deployed website. The historical [production attempt](https://github.com/YouthOpps/data-pipeline/actions/runs/38752546989) stopped on the funding refusal.

## Source display name

Published metadata uses `display_name` = **Arts Council Malta** for the visible
institution label. Existing source identifiers, legacy names and attribution
notices remain unchanged. Both success and failure metadata emit this label;
older snapshots without it remain valid.


### Completion persistence and artifact failure

A failed publisher-completion state write makes this process unhealthy. It
refuses further source requests and collection reentry, and cannot export an
apparently valid pacing artifact containing older state. Export invalidates
a safely owned prior artifact through its pinned descriptor before unlinking;
unsafe files, symlinks and hardlinks are preserved and rejected. The new output
descriptor remains open through serialization and any workflow readiness
signal, so a later failure truncates it before attempting removal. No state
history, actual access hold, collection scope or pacing limit is reset.

This conditional safety repair is checked with offline actual-function failure
controls. It does not claim a new publisher collection, fresh complete current
consumer replay, or certification of other legacy pacing/rate-limit behavior.
Historical native proof is reused only for unchanged normal collection, facts,
normalization, validation, expiry and publication functions; retained record
and dependency limits are documented in the linked maintenance issue.



## Journal ownership maintenance (#295)


Journal reads and commits retain the genuine current read/write file descriptor
under the original flock authority. Parent, current pathname, acquired
identities and observed generations are checked before use, publisher opening
and owned export. Writes serialize in memory, then truncate/fsync and fully
write/read back that original inode. A changed object is preserved and access
stops; no stale pathname is reopened for destructive cleanup.

IO failures latch independently of existing transport flags. Diagnostic state
copies are best effort after the latch. Journal, lock, collection, artifact
writer/readback, output and parent descriptors retain acquisition identity
through cleanup. Both independent lifetime releases are attempted; a primary
error is preserved and a healthy close failure cannot return a healthy owned
export. Genuine verified incoming-state restoration is the only new-journal
initialization authority. Missing mature state is not an empty-state reset.

In-place interruption can sacrifice availability: empty or partial mature state
stops. Advisory locks and observed identity/generation checks are not filesystem
CAS or arbitrary same-user authentication. Existing schemas have no new durable
pending barrier; total persistence plus invalidation failure across restart
remains separate #273 work.

Original facts, IDs, graph, parser, dates, expiry, metadata, publication,
retry/redirect/REP/status interpretation, actual holds, schema, seeds, approval
markers, timing floors, caps, tests and workflow remain unchanged. This is
conditional IO maintenance, not pacing modernization, access approval or hold
recovery.

The source workflow remains disabled. The journal safeguards apply throughout collection and recovery.

### Interrupted journal writes

Each in-place truncate and partial write is acknowledged only after its exact
bounded bytes and full inode generation are checked. The next mutation and
failure cleanup require that same acknowledgement. A stronger same-inode update
observed during a write is preserved; the process latches publisher access
closed instead of continuing or truncating that update. These checks retain the
existing 16 KiB journal bound, state schema, MAX restrictions and publication
behavior. They detect observed generation changes; they are not filesystem
compare-and-swap operations.
