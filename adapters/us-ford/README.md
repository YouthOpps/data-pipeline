# Ford US student opportunities

> **Current execution:** run [fetch-us-ford](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-us-ford.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This standalone adapter indexes US student and early-career vacancies from Ford's official **intern-keyword search**. It does not claim coverage of every Ford graduate programme or every vacancy. The publisher's country query was observed to leave international results in the inventory, so US location is verified from each actual JobPosting instead.

## Official access and scope

The public source is https://www.careers.ford.com/en/search-jobs?k=intern, linked from Ford's student careers service. The captured frontend defines the public `/en/search-jobs/results` GET endpoint and the `CurrentPage`, `RecordsPerPage`, `Keywords`, `SearchResultsModuleName` and `SearchFiltersModuleName` fields used here. The actual reviewed second page returned 43 results across three pages. This is a verified bounded endpoint request, not a claim of exact browser serialization.

Each run reads current robots policy, traverses every advertised keyword-result page and fetches **every** resulting detail, including titles that do not contain “intern”. After detail classification, it traverses the inventory again and rejects changed IDs, URLs, titles, totals or pagination. Incremental stopping cannot be established from the observed endpoint, so complete reconciliation is required. Inventory requests retain at least 30 seconds between completion and the next inventory request; all physical requests retain the shared source pacing and conservative rolling-window history.

Only exact HTTPS `www.careers.ford.com` inventory and canonical `/en/job/.../48560/<id>` detail URLs are fetched. Redirects and other hosts fail closed. Application links are validated as current advertised actions but are never requested. Observed robots content disallowed `/search-jobs/`, which differs from the admitted `/en/search-jobs/results` path; every run reassesses current policy. No express extraction prohibition was observed in the retained source captures. Unknown terms do not establish legal clearance.

## Records and exclusions

Records use stable `us-ford-<TalentBrew job ID>` identifiers, attributed minimal facts and original summaries, and link back to Ford. The actual application action must agree with the separate JobPosting ATS identifier. Structured country facts determine US location. The exact canonical vacancy's structured employer name is preserved, including subsidiary spelling; it is not rewritten to a guessed corporate entity. Student enrollment, early-career role, work authorization and sponsorship statements are read from the actual detail; US work authorization is never converted into a citizenship restriction. Eligibility countries remain unspecified.

Standing talent communities, non-current vacancies, unrelated roles and non-US opportunities are excluded with diagnostic counts. A current application action is required. Date-only posting dates are preserved. Offset-bearing deadlines support expiry; a date-only deadline is retained as `deadline_raw` without inventing a timezone. Successful validated collection removes expired records from the next atomic publication, including when that leaves zero current records. Retrieval or validation failure preserves last-good records and publishes truthful failure metadata.

## Execution and custody

Run the sole nonpublishing live test on reviewed GitHub Actions:


Production runs the source-specific workflow, once daily at 19:37 UTC, on relevant main-branch changes, or by manual dispatch:

```sh
python -B adapters/us-ford/adapter.py --publish
```

The native observer receives no publication token. Production publication requires a source-scoped `DATA_SOURCE_TOKEN`; owned pacing artifact export uses `FORD_PACING_ARTIFACT_PATH`. All state restores verify actual workflow/run/job identity and artifact bytes. Initial custody derives from the exact acknowledged 15-start journal of [research run 47575575245](https://github.com/YouthOpps/ai-workspace/actions/runs/47575575245), retaining its original bytes and conservatively adding actual physical request timestamps. No pending state, stronger delay, unknown-history flag or refusal is reset. A missing or ambiguous latest state stops access.

The first native run [47578186118](https://github.com/YouthOpps/ai-workspace/actions/runs/47578186118) completed all three inventory pages but exposed a Canadian-subsidiary employer check before location exclusion. The corrected parser verifies canonical identity and title, excludes explicit non-US locations, then applies US-specific employer and application checks. Its successor restores the exact settled 23-start native artifact; the original research projection is never used to restart a later attempt.

A subsequent native admission [47579303263](https://github.com/YouthOpps/ai-workspace/actions/runs/47579303263) failed on GitHub metadata HTTP 502 before journal initialization or publisher access. Its exact retired owner/evidence remains verified, while the latest source state is still the authentic 23-start native journal. GitHub GET control reads alone have at most three attempts for 502/503/504; mutations, publisher requests, Retry-After responses and closure failures are not included. Observed Retry-After and polling intervals are honored by MAX, with a ten-minute aggregate admission budget before first source access.

The independently reviewed complete native [47580526531](https://github.com/YouthOpps/ai-workspace/actions/runs/47580526531) fetched all 43 candidate details and reconciled both complete three-page inventories. It produced one current US early-career vacancy accepted by the pinned website consumer. Its exact settled 73-start artifact is the production handoff; prior research, failed native and zero-access owners must remain retired and unchanged. Production and live indexing still require their own successful downstream runs. Tracking and research evidence: [data-pipeline #253](https://github.com/YouthOpps/data-pipeline/issues/253).

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

Production clears stale records when the complete job inventory stays nonempty and stable across the opening and closing reads, and every candidate falls outside the US early-career scope. Missing, malformed or changing inventory preserves the last successful data. The original nonpublishing qualification test still requires an eligible opportunity.

Ford may omit the country on a role that independently fails the application
or youth criteria. Defer the missing-country error until those existing checks
have run. Every in-scope posting still requires assessed countries for all
locations. Country labels are trimmed and case-folded. A structured Country
identifier can supply the country when the name is absent.
