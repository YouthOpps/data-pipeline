# Dell US internships and graduate vacancies

This standalone adapter reads Dell's public Oracle HCM search API using the exact client-generated `intern` and `graduate` keyword streams for site `CX_1001`. It consumes every page of both streams at the publisher's observed page size 24, classifies every result, and repeats both complete searches before publication. This is coverage of those two official search streams, not every Dell vacancy or an assumption about search stemming. The actual first-page research reported 206 intern matches and 30 graduate matches; many are unrelated or senior roles.

Only records whose actual `PrimaryLocationCountry` is `US` and whose title explicitly identifies an internship/co-op or a graduate/new-grad/recent-grad/entry-level vacancy are admitted. Graduate-title matches with senior/principal/staff/director/head/manager markers, programme-management/recruiter/coordinator roles and talent-pool registrations are excluded conservatively. Search membership, job location and title do not establish citizenship, visa sponsorship, student admission or nationality eligibility. Records link to the public job route derived from Dell's actual client router and retain the publisher's opaque identifier; identifiers may contain a letter prefix or be numeric.

The catalogue contains attributed minimal facts and a short original summary. It uses actual posting dates and posting-end dates; a date-only posting end is retained as a factual date in the summary, while the exact deadline remains unknown because no publisher timezone is established. Missing dates remain unknown. Application, login, referral and tracking endpoints are never contacted. Full descriptions remain on the publisher's site. Expired records are removed from the current published pair.

Every page must echo the expected site, keyword, offset and page size and reconcile to its complete reported total without repeated IDs or an arbitrary page cap. Material US records must agree across the complete opening and closing passes. Foreign/out-of-scope changes are reported diagnostically rather than causing unrelated US records to disappear. A structurally complete, explicitly zero-result pair of both searches may publish a healthy empty production catalogue; the original nonpublishing native qualification must still produce a genuine nonempty complete dataset.

## Publisher access and state

All live research, native qualification and production run in GitHub Actions. Fresh robots policy is required for the exact public origin and applies to full request paths and queries. The source preserves all existing pacing floors and server constraints, enforces at least 12.2 seconds after response closure, at least 30 seconds between inventory responses/starts, and no more than 5 starts per rolling 60 seconds. Refusals, unresolved requests and rate limits retain their state. The source never clears historical unknowns or restarts its allowance on a new runner.

Nine retired research owners and their actual artifacts establish the handoff. The last genuine research run was [47588673093](https://github.com/YouthOpps/ai-workspace/actions/runs/47588673093); its settled 29-observation state is preserved together with all 16 actually captured physical starts, yielding 32 conservative pacing observations. These observations are not a claim of 32 physical requests. The current public API responses and prior canonical-origin redirects were assessed from retained evidence; no access restriction on a different Oracle origin was cleared.

Production uses only this source's workflow and an authorized source-only data publication token. It atomically publishes `datas/dell/data.json` and `metadata.json` through the GitHub API, with conflict protection. Source-owned state is retained in a run/attempt-bound artifact. Failed collection preserves prior records and publishes a truthful failure outcome; a missing or ambiguous state artifact prevents collection.

## Verification

The original nonpublishing entry point is `python -B adapters/dell/test_adapter.py`; production is `python -B adapters/dell/adapter.py --publish`. The adapter uses only the Python standard library. The normal workflow is `.github/workflows/fetch-dell.yml`.

Issue [#560](https://github.com/YouthOpps/data-pipeline/issues/560) retains research evidence and review grants. The implementation is awaiting independent source review, the genuine complete native test and production/live-index verification. Successful first-page research is not complete native or production acceptance.
