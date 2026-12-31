# Youth Opportunities

The [production workflow](../../.github/workflows/fetch-youth-opportunities.yml)
runs daily at 12:35 UTC, on relevant main pushes or by manual dispatch.
The publisher queue serializes runs. Python 3.12 runs with the repository
root on PYTHONPATH.

## Collection

1. [HTTP access](../../common/http_access.py) requests
   [robots.txt](https://www.youthop.com/robots.txt) first using
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`. The client checks
   each HTTPS destination on the publisher origin, including redirects.
2. [Robots](../../common/robots.py) checks every path and query. A missing
   file (404 or 410) permits access. Applicable disallows, 401/403/451 and
   human challenges stop collection. A 429 defers further requests.
3. [Collection](get_data.py) walks the [official posts archive](https://www.youthop.com/wp-json/wp/v2/posts)
   at 100 posts per page. Page counts, entry totals and response sizes
   must agree. Identical entries share one native ID. Conflicting entries
   and repeated pages prevent publication. These rules also apply to categories.
   An elapsed active Unix closing instant skips the article request.
   The archive timestamp updates the deadline for previously stored IDs.
   Missing or disabled flags leave residual epochs inactive. All other posts
   require public per-ID details, including canonical links, status, content,
   publication date, locations and category IDs. The category endpoint
   resolves all assigned labels. A direct HTTP 410 marks a removed post.
   After an isolated HTTP, transport or validation failure, collection
   continues with known pages and readable articles. Any unresolved gap or conflicting
   deadline prevents replacement of the last good snapshot.
4. [Formatting](publish.py) checks article evidence for closed applications,
   elapsed windows and invitations. Explicit application cycles, academic
   years and dated seasonal or monthly placements can identify completed
   rounds. A later round or direct renewal invitation can supersede an
   elapsed period. Rolling applications or a missing deadline cannot extend
   a named application year, completed event or dated internship.
   A later event end alone cannot extend a named application year.
   These periods never supply a deadline. Publication dates and bare title
   years alone cannot establish expiry. Date-only deadlines remain valid
   through the last possible publisher day when the timezone is unknown. A missing
   closing date remains unknown. Locations never imply eligible countries.
   The stable ID is `youth-opportunities-<post-id>`. Original creation and
   first-seen timestamps survive refreshes. Identical content preserves
   updated_at while last_seen_at and last_checked_at advance.

## Route evidence

The [December 27 investigation](https://github.com/YouthOpps/data-pipeline/issues/713)
found 7,002 unique posts across 71 archive pages. Of these, 6,562 had elapsed
active closing instants. The remaining 440 included all 405 earlier Browse
IDs and 35 additional posts. A compact response alone omits article URLs,
full text and event dates. The individual endpoint supplies the evidence
for each candidate. The earlier inventory is comparison evidence only.
The [earlier investigation](https://github.com/YouthOpps/data-pipeline/issues/155)
confirmed that a residual epoch can accompany an ongoing call. The archive
covers older invitations that a recent feed could miss. No equivalent
complete feed has been verified.

## Publisher timing and output

The [shared rate limiter](../../common/rate_limit.py) observes publisher
headers, robots timing and active cooldowns. Defaults are at most five
requests per rolling minute, at least 12.2 seconds after completion and
30 seconds between inventory pages. A transient failure before headers
allows one paced retry. A plain 429 or transient server error also permits
one retry after the response closes and the publisher wait expires.
A failed body read or challenge ends the request. The client
uses 90-second request timeouts. A 429 without Retry-After starts a
30-minute fallback that doubles with each strike. Stronger learned gaps
and active quota windows survive refreshes. Long waits that cannot fit
within the remaining Actions window carry forward.

[Timing recovery](../../common/timing.py) combines published metadata
with the latest trusted main workflow timing backup before access. The job
saves only operational timing before creating publication credentials.

The [writer](../../common/data_source.py) replaces only the source pair
under `datas/youth-opportunities/` in one commit. It retains previously
published calls as expired for six calendar months after their deadline.
After retention, the writer checks the [last publication before the archive
transition](https://github.com/YouthOpps/data-source/commit/1921514f379e85f97c997886d15a3359da952348)
for earlier creation and first-seen timestamps. Only surviving records with
matching source, ID, URL and title qualify. This evidence supplies timestamps
alone and cannot restore absent calls or change deadlines.
Explicit early closures use the current deadline or the previously verified
deadline if the article omits it. Closures without either date are excluded.
Date-only deadlines use UTC−12 when the publisher timezone is unknown.
Renewals replace expired entries. The Actions summary reports the confirmed
stored count including retained records. A complete inventory
may yield zero invitations. An incomplete refresh retains the last good
records, scope, source URL and success time. Failure metadata requires an
existing successful pair. The [publisher policies](https://www.youthop.com/policies)
and [bot information](https://youthopps.org/bot/) provide context.
