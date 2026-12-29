# FEBA Alumni

[fetch-bg-feba-alumni](../../.github/workflows/fetch-bg-feba-alumni.yml)
runs daily at 14:12 UTC, on scoped main pushes and by manual dispatch.
The publisher queue serializes runs. Only the ordinary Action writes
the source pair under `datas/bg-feba-alumni/`.

The [WordPress posts API](https://febalumni.org/wp-json/wp/v2/posts)
provides the [news archive](https://febalumni.org/news/) with post IDs,
canonical links, UTC dates, titles and full notice bodies. The December
2026 host check found 250 unique posts across three pages and 10 items
in the [RSS feed](https://febalumni.org/feed/). The API covers older
calls and edits without separate article requests. Each run checks
WordPress totals, page sizes and unique IDs throughout the archive.
Once the API establishes the page count, a local page failure leaves
later known pages eligible for scanning. Every page is required, so an
unresolved gap fails the refresh. Identical posts count once toward
the WordPress total. Conflicting copies fail the refresh. Transport
failures before a response, HTTP 408 and server errors get one paced
retry. A failed response read ends that page without replay.

The collector checks robots before content and redirects. A missing
robots file permits access. The bot waits at least 12.2 seconds between
requests and 30 seconds between inventory pages. It honors publisher
limits and stops on refusal or challenge. The Action restores timing
from its main workflow and source metadata, then saves a timing-only
backup before requesting a publication token.

The formatter selects scholarship, training, internship and volunteering
calls. It excludes interviews, results, past events and unrelated news.
Explicit closing dates remain eligible through the local day in Sofia.
An unreadable clause leaves confirmed dates intact. An explicit extension
can replace the original deadline. An undated extension keeps the call
eligible with an unknown closing date.
After a complete scan, the shared writer retains previously published
calls as expired through the Sofia closing day six calendar months
after their deadline, even if the notice disappears. A renewal takes
precedence. For multiple confirmed deadlines, the last date determines
expiry. The published count includes retained history.
An explicit early closure uses the current confirmed deadline or the
previously published deadline when the notice gives no date.

The ID is the first 24 SHA-256 hex digits of the source slug, a vertical
bar and the notice URL. Records link to FEBA Alumni and preserve the
original creation and first-seen dates. An unchanged refresh advances
only the seen and checked timestamps.

A complete scan can publish an empty list. A failed or blocked scan
retains the last good data and success time and reports the failure in
metadata when an existing successful pair is available.
