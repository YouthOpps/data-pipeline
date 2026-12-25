# Opportunity Desk

The [production Action](../../.github/workflows/fetch-opportunitydesk.yml)
runs daily at 01:48 UTC, on relevant main pushes and by manual dispatch.
The existing publisher concurrency group serializes refreshes. The collector
uses the standard Python library on a standard Ubuntu runner.

## Source and coverage

The [official RSS feed](https://opportunitydesk.org/feed/) has previously
listed only ten recent items with short descriptions. It supplies current links
and labels but cannot establish full archive coverage.

1. [HTTP access](../../common/http_access.py) first requests
   [robots.txt](https://opportunitydesk.org/robots.txt) using
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
2. [Robots](../../common/robots.py) checks each actual same-origin HTTPS
   request and redirect. Missing robots (404 or 410) permits access. An
   applicable prohibition, explicit challenge or HTTP 401/403/451 blocks the
   refresh. Server and transport failures leave the previous data intact.
3. [Collection](get_data.py) reads the feed, then looks for a WordPress REST
   index advertised through an HTTP Link header or an HTML link with
   `rel="https://api.w.org/"`. The website and one feed article can supply
   this discovery link. The collector uses only public GET collections
   advertised in that index. Their availability and size must be established
   by the Action on each run.
4. [Publication](publish.py) prepares the records, rechecks expiry and uses
   the [atomic writer](../../common/data_source.py) for the source pair.

When available, the categories collection supplies publisher labels. The
preferred posts collection supplies rendered announcements and native page totals.
Ascending native IDs reduce shifting when posts are added. Each request asks
for 100 entries and only the fields used for extraction. Both
`X-WP-TotalPages` and `X-WP-Total` must reconcile with the distinct entries
read. The collector checks every RSS link against the archive. It reads a
public article's `post-content` when its rendered API body or title is missing.
Password-protected content stays private. No publication-age cutoff applies.

When no usable public posts collection is advertised, the collector can
follow sitemap links published in robots.txt or in the HTML head. It follows
listed WordPress post maps, or a single sitemap containing dated article URLs.
It never generates numbered sitemap filenames. Each article would require
one public page read, so this fallback stops before fetching details if even
the minimum time for the known URLs exceeds the remaining budget. HTTP access
refusals, throttling and failures midway through an API scan stop collection.

[Rate limits](../../common/rate_limit.py) honor active server quotas, robots
delays and Retry-After. Defaults allow five starts per minute with 12.2
seconds after completion and 30 seconds between inventory requests. A 429
stops the run and retains the cooldown. Without a usable Retry-After the
fallback starts at 30 minutes and doubles on repeated throttling.

The 350-minute job reserves 20 minutes beyond the collection budget for
publishing and reporting. At default pacing, every 10,000 posts need at
least 100 requests and roughly 50 minutes before response time. The scan
fails early if even the remaining default intervals cannot fit. A missing
archive, incomplete page or exhausted budget cannot replace the catalog
with a feed window or a partial archive.

## Records

The source indexes individual announcements and excludes editorial articles
and numbered roundups. Publisher categories and application content identify
calls. Unfamiliar types may use `other`. An explicit closure or elapsed
deadline removes a call. A labelled calendar deadline stays a date through
the end of its day in UTC−12 when no publisher zone is known. Recognized
UTC, GMT and US Eastern closing times produce UTC timestamps. An explicit
extension supersedes an earlier date. If several deadlines apply, keep the
call until all have elapsed, without assigning one date to all applicants.
An editorial tag alone does not exclude a genuine announcement. A missing
date stays unknown for current feed calls and explicitly rolling or ongoing
applications. Archive entries with no such availability evidence are counted
separately. No publication date or title year determines expiry.

IDs remain the first 24 hexadecimal characters of SHA-256 over
`opportunitydesk|<original article URL>`. Matching first-seen timestamps
survive. Country fields require explicit supporting statements. The catalog
attributes [Opportunity Desk](https://opportunitydesk.org/) with links,
titles, taxonomy and concise deadline facts. Article bodies are parsed one
page at a time and discarded. Only compact facts pass to the publication
step in runner-local storage.

[main.py](main.py) requests no publisher credentials. The workflow creates
the data-source App token after collection. A complete refresh atomically
writes `datas/opportunitydesk/data.json` and `metadata.json` and may have
zero current calls. Failure updates only existing metadata and preserves the
last successful data and timestamp. The website reads `status` as `success`
or `fail` and the detailed `state` is `success`, `failed` or `blocked`.
