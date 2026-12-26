# AMD US early-career vacancies

[Fetch AMD US early-career vacancies](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-amd.yml) runs daily at 06:53 UTC and supports manual dispatch on main. The source uses its existing serialized publisher group and publishes as `amd`.

## Source and coverage

The [AMD student careers page](https://careers.amd.com/students/) advertises the Student / Intern / Temp and New Graduate job filters. AMD's public careers client reads both from `GET /api/jobs`, using `categories=Student%20%2F%20Intern%20%2F%20Temp` or `tags1=Yes` with `internal=false`. The API returns descriptions and application facts alongside job identities, so collection can assess them directly from the inventory. Application and login links are inspected as fields.

Collection follows each numbered page until the API's native `totalCount` is satisfied and checks the `count`, `filter.displayLimit` and unique requisitions on every page. It reconciles overlapping records using AMD's `req_id`, slug and canonical URL. It retains distinct requisitions that share a title. The [December 17 production run](https://github.com/YouthOpps/data-pipeline/actions/runs/50068204403) covered all 11 student and 20 graduate candidates and found eight US roles under the earlier admission rules. The [original integration](https://github.com/YouthOpps/data-pipeline/issues/233) documents the public client and native schema.

The adapter uses the native public/available application flags and location fields. The student filter also includes temporary roles, which need a student, internship or co-op signal in the role itself. For graduate roles, documented qualifications can show a requisition is intended for experienced applicants despite the filter. The adapter excludes such roles when the stated experience requirements leave no early-career route. Standing talent pools and explicitly closed or expired vacancies are excluded. Explicit application closing dates and times come from native fields or the actual vacancy description. Date-only deadlines remain valid through the Pacific publisher day, and deadlines unmentioned by AMD stay unknown. US location establishes the job's location. International eligibility and visa sponsorship remain unspecified.

Records retain AMD's `amd-<requisition>` ID, original detail URL, publisher title, available location and employment facts, and existing first-seen dates. The collector uses full descriptions for qualification and publishes a brief original factual summary.

## Access and publishing

Every publisher request uses the YouthOppsBot identity and one paced budget. A fresh robots response is evaluated for both inventory filters and for each page and redirect. The source honors explicit access restrictions and timed cooldowns. Transport errors and exhausted retries stop collection and preserve the last good data. Actions reports current robots observations separately from inventory statistics.

The [December 25 legacy run](https://github.com/YouthOpps/data-pipeline/actions/runs/51798798471) ended after three robots timeouts. Its verified pacing archive recorded no block, pending request or throttle strike, and its final transport cooldown ended at `2026-12-25T14:31:56Z`. Its retained robots response belongs to the December 17 collection. The migrated workflow obtains its own current access result.

The source uses the shared HTTP, robots, pacing and data-source helpers. Collection runs in the normal Action before source publication credentials are issued. Publication replaces the AMD data and metadata together only after a complete inventory. An incomplete, malformed or blocked refresh retains the last successful data and updates the failure metadata. The metadata carries active restrictions and pacing deadlines to the next run. See [migration issue #698](https://github.com/YouthOpps/data-pipeline/issues/698).
