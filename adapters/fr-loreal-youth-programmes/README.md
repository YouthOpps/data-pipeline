# L’Oréal youth programme overviews

This source indexes exactly two official programme descriptions: [internships and apprenticeships](https://careers.loreal.com/en/internship-apprenticeship) and [SeedZ graduate management training](https://careers.loreal.com/en/loreal-seedz-management-trainee-programme). It does not claim a complete vacancy inventory or currently open applications. Issue #534 tracks this scope; the separate vacancy discovery work remains in #468.

The official careers sitemap advertised both URLs. The complete GitHub Actions research capture [46412749286](https://github.com/YouthOpps/ai-workspace/actions/runs/46412749286) returned both pages and current robots policy successfully. The source retains only titles, canonical URLs and short original factual summaries. Internships are paid, generally 3–12 months, and apprenticeships generally 12–36 months, with local conditions. SeedZ is a permanent graduate programme with at least three rotations, mainly in one market, offered in more than 40 countries. These statements do not establish universal foreign-student eligibility, international relocation, available vacancies or a current application window.

Every collection obtains robots.txt, then the two complete programme pages. All requests identify as `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`. Disallowed search, location, category and employment routes are never requested. Current and retained robots policies, indexing directives, genuine refusals and pacing state remain authoritative. A changed canonical URL, incomplete body, missing required programme facts, denial or unexpected content fails the whole refresh and preserves last-good data. Featured jobs and search links are excluded.

Stable IDs are the source slug plus the first 24 hexadecimal SHA-256 characters of the canonical programme URL. Records have unknown application status and no inferred deadline, host countries or eligible nationalities. `publisher_country: FR` describes the publisher, not programme location. Both are programme overviews: internships/apprenticeships use the internships category, while SeedZ uses jobs because it describes permanent graduate employment.

Complete refreshes use three requests because the publisher supplies no trustworthy incremental coverage for these two pages. Each physical request respects the retained 12.2-second minimum and rolling limit of five per minute; the programme pages also preserve the 30-second inventory guard. A 429 persists doubled current gaps and the MAX embargo before body consumption. All historical unknown flags, timing marks and holds survive runner changes. The permanent source workflow owns the original L’Oréal publisher family exclusively; it cannot initialize without independently reviewed native evidence and retired research owners. Every later attempt restores its exact preceding durable state artifact. Missing or unresolved state fails closed.

Run the sole nonpublishing test only in the reviewed GitHub Actions environment:

```sh
python -B adapters/fr-loreal-youth-programmes/test_adapter.py
```

The test emits the complete JSON result and refuses publication credentials. The daily production workflow runs at 15:47 UTC, on scoped main-branch changes, or an authorized manual dispatch. Publication atomically replaces only this source's data/metadata. Successful refreshes remove expired prior records; ambiguous/absent deadlines do not imply expiry. Creation and first-seen timestamps survive matching IDs, unchanged facts preserve updated timestamps, and each successful complete refresh advances last-seen/checked timestamps. Failure preserves last-good data and records failure metadata. No data-source development or manual data push is involved.

The [native GitHub Actions test](https://github.com/YouthOpps/data-pipeline/actions/runs/46416389396) captured both complete programme pages and verified their complete normalized records against the current website consumer. [Source review and production history](https://github.com/YouthOpps/data-pipeline/issues/534).
