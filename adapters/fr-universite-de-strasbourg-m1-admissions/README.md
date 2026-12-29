# Université de Strasbourg first-year master's admissions

[Source](https://mathinfo.unistra.fr/en/admissions/admissions/) · [Normal production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-universite-de-strasbourg-m1-admissions.yml) · [Integration #443](https://github.com/YouthOpps/data-pipeline/issues/443) · [Migration #691](https://github.com/YouthOpps/data-pipeline/issues/691)

The Faculty of Mathematics and Computer Science publishes its first-year master's
mentions and application routes on one public admissions page. The known
mentions are Mathematics and Applications, Actuarial Science and Computer
Science. The complete visible first-year inventory is scanned on each run;
the native faculty-linked university catalogue programme code and academic intake
start year identify each record. Bachelor, second-year master's and continuing
education are outside the scope. Catalogue and Mon Master links identify scope
but are not fetched. An unreadable advertised catalogue identity or a conflicting
known programme label fails the scan. Separate first-year regions must reconcile
to a complete inventory without relying on broad wrappers containing M2.
Eligibility depends on the applicant situation and is therefore not inferred.

The academic intake must be read from the faculty's calendar or explicitly
labelled intake, accepting consecutive academic-year ranges rather than an
immutable heading. Application and calendar intake evidence must agree when both
are present. The normal [production run 51876606583](https://github.com/YouthOpps/data-pipeline/actions/runs/51876606583)
confirmed the live English heading "5. 2027-2028 Pedagogical Committee Schedule"
and unrelated 2026–27 fees and CVEC text. The intake is now read from the
native calendar heading and relevant application blocks, not from fee years or
an immutable external calendar link. The 2027–28 committee dates established by #443 are not
candidate deadlines. Only a clear first-year-wide application deadline or
closure is used for expiry; a route-specific date does not establish a deadline
for every applicant. A date-only deadline lasts through the end of the Paris
publisher day. Missing deadlines stay unknown. Records use original brief
summaries, native identities and attribution with a link to the source, not a
copy of the site's text, tables, forms or images, consistent with the previously
reviewed [publisher notice](https://mathinfo.unistra.fr/en/legal-notice/).

After a complete scan, the shared writer keeps previously published records
with elapsed deadlines as expired for six calendar months after the deadline.
Date-only deadlines use Europe/Paris. For an explicit early closure, the
current cutoff takes precedence. If omitted, the adapter uses the published
deadline for the same programme and intake. Undated withdrawals and unseen
expiries are excluded. Open admissions use the current deadline even when
it is missing. The Action reports the stored
count from the confirmed publication metadata.

The four stages run daily at 07:21 UTC in the existing serialized workflow.
Access starts with robots.txt on the official origin and honours applicable
current and legacy crawler rules. Shared pacing uses the publisher's valid
timing signals or the default five requests per rolling minute, at least
12.2 seconds after completion and 30 seconds between inventory requests.
Only one inventory page is needed; no unrelated origins are fetched. Known
active cooldowns and publisher refusals survive in the source metadata. A
failed or blocked refresh preserves the last good records and success time;
the Action fails and reports the failed stage.

The latest legacy [run 51802982405](https://github.com/YouthOpps/data-pipeline/actions/runs/51802982405)
recorded two complete, settled HTTP 200 responses, then failed in the exact
historical calendar wording check. Its verified pacing archive 17854722943
reported no refusal, pending request or quota strike, allowed current and legacy
robots rules, and a not-before time of 2026-12-25 14:56:54 UTC which has elapsed.
Under the approved current contract the new workflow starts current operational
state without retaining the obsolete request ledger or separate test artifacts.
Production verification uses only the source's ordinary Action.
