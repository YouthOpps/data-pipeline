# Youth Opportunities

The [production workflow](../../.github/workflows/fetch-youth-opportunities.yml)
runs daily at 12:35 UTC, on relevant main pushes or by manual dispatch.
It serializes runs for this publisher and uses Python 3.12 with the repository
root on PYTHONPATH. No paid services, publisher login or browser are needed.

## Collection

1. [HTTP access](../../common/http_access.py) opens the publisher’s
   [robots file](https://www.youthop.com/robots.txt) as the first request with
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`. All requests use HTTPS
   on the same origin. Future adapters using another origin must perform its
   own access and robots checks. Publication credentials are created after collection.
2. [Robots](../../common/robots.py) checks the listing, API paths and redirects.
   A missing file (404 or 410) permits collection. An applicable disallow, HTTP 401/403/451
   or explicit challenge results in `blocked`. Network problems and server
   errors result in `failed`. A 429 defers further requests without a permanent
   block. Existing metadata carries the next allowed time and consecutive
   429 count. Without Retry-After, the wait starts at 30 minutes and doubles
   to a maximum of 32 hours. A successful refresh clears the counter.
3. [get_data](get_data.py) walks [Browse Opportunities](https://www.youthop.com/search/)
   through every linked `sf_paged` page. It reads stable post IDs, canonical
   links, categories and visible locations from cards. The public WordPress
   categories endpoint resolves labels. The compact posts endpoint accepts
   `include=<ids>&per_page=100` and supplies titles and closing instants.
   Batches are keyed by ID. The native page number, page coverage and ID
   overlap expose skipped or repeated pages. A first page showing at least
   the previously observed 15 cards without any pagination evidence is
   incomplete. This is not a cap on page size or the number of records.
   Discovery must cover the website since the posts
   endpoint alone has not been shown to expose the entire Browse inventory.
   The [request timer](../../common/rate_limit.py) observes publisher quota
   windows, Retry-After and robots delays. Defaults are 12.2 seconds after
   completion, at most five requests per minute and 30 seconds between API
   inventory requests. After [Browse slowed down and timed out on page 7](https://github.com/YouthOpps/data-pipeline/actions/runs/51781866903),
   this source now waits three times the duration of each Browse attempt
   when no publisher timing is available, with a minimum of 60 seconds and
   a maximum of 180 seconds. Active quota windows and valid Retry-After values
   take precedence on successful responses. A 90-second Browse timeout permits
   one retry after at least 180 seconds, or later if required by the publisher.
   HTTP denials and 429 stop collection.
   Full traversal includes older calls and reopened opportunities.
4. [Publication](publish.py) keeps `youth-opportunities-<post-id>` and the
   original first-seen timestamps. Only active deadline flags enable a Unix
   closing time. A time-zoned Browse closing instant can supply a missing or
   unreadable API date. Conflicting instants fail the refresh.
   Confirmed expired entries are removed. A missing deadline
   stays unknown, and location does not establish nationality or eligibility.
   Only titles, links, sourced facts and short original summaries are published.
   The [publisher policies](https://www.youthop.com/policies) and
   [YouthOpps bot information](https://youthopps.org/bot/) provide context.

## Output

[main.py](main.py) passes the outcome between the collection and publication
steps via a temporary file in the same runner. The [data-source writer](../../common/data_source.py)
updates only `datas/youth-opportunities/data.json` and `metadata.json` in one
non-forced commit. A successful complete inventory may contain zero current
calls. An incomplete collection leaves prior data and the last success time
unchanged. If no previous publication exists, failure is reported in the
Actions summary without creating an empty source directory.

Metadata retains the website's `status` values `success` and `fail`, with
`state` distinguishing `success`, `failed` and `blocked`. No historical workflow
receipts, fixed catalog counts or content fingerprints are required.
