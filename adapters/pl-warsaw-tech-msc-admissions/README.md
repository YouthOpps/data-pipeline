# Warsaw University of Technology international MSc admissions

> **Current execution:** run [fetch-pl-warsaw-tech-msc-admissions](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pl-warsaw-tech-msc-admissions.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This source indexes the [official February intake calendar](https://www.students.pw.edu.pl/index.php/How-to-Apply/Admission-to-M.Sc) from the International Students Office. It emits one opportunity for the intake instead of duplicating the timeline across degree programmes. A related bachelor's degree is required. Programme-specific procedures apply. The adapter never follows the recruitment-system link or submits application material.

It reads the opening, new-application cutoff, qualified-candidate paperwork cutoff and class start as distinct dates. The initial application cutoff determines expiry. A date stays current through that calendar day in Poland. The opportunity ID uses the February cohort year and is stable within that cohort. The source leaves the eligible-country list and funding fields unspecified where no exhaustive factual evidence exists. It uses a brief independent summary and points to the original official source.

The observed first-contact robots request returned HTTP 404. Both assessed policy tokens therefore received the unavailable-rules classification. The scoped public calendar returned HTTP 200 with the reviewed intake material and an ordinary institutional copyright footer. No source-specific automated access restriction or explicit re-use policy was identified on this page. Calendar links to outside parties, the application service and programme pages are outside the request scope. Each further collection rechecks the exact robots resource before requesting the calendar.

The adapter makes one complete two-request pass under a shared original publisher journal. There is no inventory pagination. It still retains known inventory restrictions, the 12.2-second physical completion minimum, five starts per rolling minute, and stronger publisher delays, hold and backoff. It starts one staggered daily Action at 19:39 UTC and keeps runs serialized under the publisher family. A held or unassessed newest owned state fails closed. The first hosted publication requires a separate issue #426 decision and the exact carry-forward floor from native verification run 44181593259, attempt 1. The workflow checks the retired native verification workflow, exact successful job and owned archive before using the first floor. Later hosted runs restore the newest exact owned artifact for this source.

The nonpublishing test ran through the one-use GitHub Actions verification workflow. The exact original `test_adapter.py` ran without a publication token, returned one current record and passed the whole site consumer. The observer retained two completed publisher requests and six acknowledged journal writes. The first production floor preserves all eight known timing observations, including reservations, prior research pre-opener observations and exact native opener observations. This count is not a count of physical requests. The temporary verification workflow is now disabled. The production command is `python -B adapters/pl-warsaw-tech-msc-admissions/adapter.py --publish` for the owning hosted workflow. Successful collection replaces only this source's data and metadata atomically. It removes locally expired records after complete validation and retains the last successful data on failure. A valid complete intake whose deadline has passed can yield an empty published array.

## Diagnosing a failed run

The command reports fixed phase, guard and reason labels on stderr. For example,
`phase=before-first-request guard=workflow-history reason=github-unavailable`
identifies an HTTP 503 during the GitHub ownership recheck after startup quiet.
Check the exact attempt, job chronology and retained state before retrying.
An unclassified failure leaves the cause unknown. The labels omit exception
text, credentials, response bodies and URLs.

The [December 6 failure](https://github.com/YouthOpps/data-pipeline/issues/579)
predates these diagnostics. Its precise cause remains unknown. The labels do
not grant publisher access or replace the owned state. Requests retain the
`YouthOppsBot/1.0 (+https://youthopps.org/bot/)` identity and both product
checks. The calendar has no reviewed change feed, so each authorized refresh
still checks the complete intake.
