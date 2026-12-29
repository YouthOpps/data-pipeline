# Aristotle University of Thessaloniki MSEn admissions

The [admissions page](https://msen.auth.gr/admissions) covers the Integrated
Master in Materials Science and Engineering. On 28 December 2026 the page
advertised no API, feed, sitemap or pagination. Its JSON-LD described the
programme and capacity but omitted the admission status and application
window. The visible admissions label, timeline, entry requirements and FAQ
cover the annual September intake on one page. The FAQ identifies one cohort
per year. The collector reads the whole page on every refresh.

The university advertised 40 places for September 2027, open to eligible
international applicants from EU and non-EU countries. Applications receive
rolling review until the places fill. The June deadline was inside an HTML
comment. July dates concern confirmation, tuition or final results. The
record therefore has no deadline. The collector excludes explicitly closed
or full cohorts from current admissions and keeps a visible application
deadline through the end of the Athens calendar day. Ambiguous or incomplete
evidence fails the refresh. The ID ends in the intake year and month, so a
new cohort can replace a closed one. The first-seen and creation times
persist across refreshes. Only a content change advances the update time.

The [daily Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-gr-auth-msen-admissions.yml)
runs at 19:08 UTC with the shared AUTH publisher queue. It checks robots
before content with YouthOppsBot. Physical requests wait at least 12.2
seconds from completion, with 30 seconds between inventory pages. Stronger
publisher limits apply. The Action restores timing from metadata and its
main-branch timing artifact, then backs it up before creating a publication
token. The backup contains only operational pacing data.

The Action publishes the complete data and metadata pair atomically.
Previously published cohorts remain expired through the Athens calendar day
six months after their application deadline. This includes elapsed deadlines
and confirmed early closures. For a closed or full intake, the collector
uses the visible deadline or the matching published deadline if it vanished.
Undated withdrawals and previously unseen expiries are excluded. The writer
also retains elapsed deadlines for cohorts that disappear from the page.
A reopened intake uses the current page, including undated rolling review.
A blocked or failed scan updates only existing metadata and preserves the
last successful records. A first failure leaves the source absent. For an
authorized host check, call `get_data(AdmissionsClient(...))` and
`format_records(page, previous, checked)` with the applicable timing and
prior records in memory. The Action alone runs the publication step.
