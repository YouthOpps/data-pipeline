# Swedish trainee and apprenticeship vacancies

The [JobSearch API](https://jobsearch.api.jobtechdev.se/swagger.json)
provides full advertisements under CC0. The [agency service](https://data.arbetsformedlingen.se/dataservice/jobsearch/)
and [source research](https://github.com/YouthOpps/data-pipeline/issues/381)
describe this route. No complete feed or HTML alternative has demonstrated
equivalent coverage of older openings, edits and removals.

The adapter searches `trainee=true` and `larling=true` separately for Sweden
(`i46j_HmG_v64`). It requests `resdet=full` and `sort=id` in pages of 100.
It checks each total, deduplicates by agency ID and repeats the complete
scan to reconcile changes. Both searches must confirm zero hits for an
empty inventory. Missing pages, inconsistent facts and results beyond
offset 2,000 fail the refresh. Identical ads apart from search relevance
share one record and retain all supplying pages. Each search must still
account for its total in unique IDs. After a page failure, malformed ad
or conflict the adapter checks remaining known offsets and the other
search within publisher limits. Refusals and challenges stop the scan. A missing search
page, including HTTP 404 or 410, leaves coverage incomplete. Full ads come
from the search response without separate detail requests.

The filters identify candidates. Inclusion requires a Swedish workplace and
a current trainee or apprentice applicant route in the title or description.
Staff roles, historical references and negative recruitment do not qualify.
The index links to each agency advertisement and the supplying search pages.
It includes employer, location and experience information where supplied.

The stable ID is `se-arbetsformedlingen-jobsearch-<agency-id>`. Creation and
first-seen times survive refreshes. Only changed facts advance the update
time. Explicit removal closes a previously published ad even without a
deadline. A renewed ad
takes precedence over stored closure or expiry. The shared writer removes
closed and expired ads on every attempt, including older stored expiries.
New ads due today or in the next three calendar days are excluded. Existing
ads stay until their actual cutoff. The documented ID order provides no
deadline bound for later pages, undated ads or extensions. Both searches
therefore cover all available pages.

Explicit offsets preserve the closing instant, including midnight. Date-only deadlines and unzoned midnight
placeholders stay open through the end of the Europe/Stockholm day. Other
unzoned closing times use Swedish local time. Calendar labels stay date-only
in the index. The website applies its own UTC−12 bound to those labels.
Missing deadlines remain null.

The [workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-se-arbetsformedlingen-jobsearch.yml)
runs daily at 20:41 UTC. It checks robots for YouthOppsBot before searching.
The learned gaps are 48.8 seconds per request and 120 seconds between inventory
pages. The workflow restores timing from metadata and its main-branch timing
backup. It saves new timing before requesting publication credentials.
If timing recovery fails, the workflow skips requests and artifact upload
and retains the metadata timing while cleaning expired ads. If the initial
metadata read fails, publication retries the same pinned snapshot. A second
read failure stops publication to protect the saved cooldown.

One five-hour collection window covers access, robots, both searches,
reconciliation, waits and retries. The limiter reserves the request timeout
before starting each request. Formatting and publication follow collection.

A complete refresh replaces the source pair atomically. An incomplete scan
submits independently verified ads and explicit closures, excluding IDs
with conflicting facts. The shared writer keeps unseen active ads and the last
full-success time. A coverage gap or budget stop with verified records
reports `partial`. With zero progress, or when collection or formatting
fails, the run reports `failed`. A refusal reports `blocked` even with
verified records. All three incomplete states use metadata status `fail`
and fail the Action. An empty first failure creates no pair.
