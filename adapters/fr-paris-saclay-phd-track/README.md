# Université Paris-Saclay PhD Track

> **Current execution:** run [fetch-fr-paris-saclay-phd-track](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-paris-saclay-phd-track.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


The adapter indexes the single official [PhD Track programme announcement](https://www.universite-paris-saclay.fr/phd-track-programme-daccompagnement-vers-le-doctorat) as a factual scholarship and doctoral pathway. The publisher's 2026–27 cycle gives 5 January to 5 March 2027 for applications and lists 11:00 on the closing day. The page supplies no timezone. The record retains the stated hour in the summary and uses the confirmed civil date for conservative expiry. Before the announced opening or without a live application link, the record has `unknown` application status.

The current programme offers ten places to current Paris-Saclay M1 students and second-year engineering students who will pursue a Paris-Saclay M2 in their third year. Candidates should contact their Graduate School before applying. Mentoring and master’s funding are included. The doctoral contract depends on doctoral school approval. The source does not represent general M1/M2 entry or infer applicant nationality. It links to the official programme page and publishes only short factual summaries.

The adapter requests the exact [robots.txt](https://www.universite-paris-saclay.fr/robots.txt) and programme page on `www.universite-paris-saclay.fr`. Both robots groups admitted the exact programme path in [hosted research run 44186502806](https://github.com/YouthOpps/ai-workspace/actions/runs/44186502806). The retained programme page and applicable REP showed no express automation or factual-indexing restriction for this scope. Legal notice links, linked documents, scripts and enrolment portals are outside the two-request inventory. The adapter never follows redirects or submits an application. A scoped separate Eidos REP receipt remains in the family state and cannot authorize content on the `www` origin.

The annual call ID uses the official cycle's ending year. The collector verifies one complete current programme announcement through its canonical route, eligibility and funding language, and mutually consistent calendar and cutoff. Missing or ambiguous official facts fail collection and preserve the last accepted data. The publisher exposes no documented update sequence covering this inventory, so each daily run performs a full refresh. After successful collection, expiry filtering atomically replaces the one source's dataset and metadata, including an empty dataset after expiry.

The day-to-day schedule uses 18:54 UTC. All requests use the same historical family journal, wait at least 12.2 seconds after the prior physical completion and observe five starts over a rolling minute. The stricter 30-second inventory gap, current publisher restrictions and timed limits remain in the owned state. The exact hosted research preserved four earlier Eidos timing marks and added four acknowledged marks for the official origin. Hosted verification continues that journal. Production restores the exact state from the newest completed source job. The original first-run QA handoff has been retired.

The [original hosted nonpublishing test](https://github.com/YouthOpps/data-pipeline/actions/runs/44188888359) returned one complete record and passed the pinned website consumer. Replay of its retained responses confirmed two closed HTTP 200 responses and seven acknowledged journal writes, with a 14.563-second physical gap. The exact final QA state preserves 14 distinct reservation, pre-opener and opener marks for six physical requests across the original Eidos research, official-site research and hosted verification. The temporary verification workflow is retired.

The sole original nonpublishing command is `python -B adapters/fr-paris-saclay-phd-track/test_adapter.py` inside the approved one-run Actions verification job. Production invokes `python -B adapters/fr-paris-saclay-phd-track/adapter.py --publish` inside the source workflow after approval. Local live collection is closed.

## Request history from 25 December 2026

The [first production job](https://github.com/YouthOpps/data-pipeline/actions/runs/44189997897/job/134416528013)
completed its robots check and reserved the programme page. ZIP 14375524580
retains all 18 timing observations. The page outcome is still unknown.
The [issue #424 decision](https://github.com/YouthOpps/data-pipeline/issues/424#issuecomment-8063432062)
authorizes one new history after this exact owner. The first handoff checks
the full producer timeline, failed job, revision, archive, journal digest and
original reservation. The journal keeps that unresolved request under
`history_start`, including both original identifiers and its timestamp.
The 18 original observations, separate Eidos receipt, limits, rate history
and known restrictions remain in the journal.

The producer waits at least 60 seconds, verifies ownership again and reads
fresh robots rules before requesting the PhD Track page. Every later job
must supply its own authenticated archive with the original history marker.
Missing evidence, a new pending request or a denial stops collection.
If the publication snapshot cannot be read, the job retains the exact
authenticated state. Once collection starts, only its acknowledged terminal
journal can be exported. Failure diagnostics include the exception class,
response status and whether reading and closure completed.
