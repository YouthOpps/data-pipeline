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
calls and edits without separate article requests. WordPress orders
posts by publication date. Application deadlines appear in the text,
so the API offers no deadline ordering or safe early cutoff. Each run checks
WordPress totals, page sizes and unique IDs throughout the archive.
Once the API establishes the page count, a local page failure leaves
later known pages eligible for scanning. Every page is required, so an
unresolved gap prevents full success. Identical posts count once toward
the WordPress total. Conflicting copies fail the refresh. Transport
failures before a response, HTTP 408 and server errors get one paced
retry. A failed response read ends that page without replay.

The collector checks robots before content and redirects. A missing
robots file permits access. The bot waits at least 12.2 seconds between
requests and 30 seconds between inventory pages. It honors publisher
limits and stops on refusal or challenge. The Action restores timing
from its main workflow and source metadata, then saves a timing-only
backup before requesting a publication token. Access and collection
share one five-hour window. Each request reserves its timeout and
publisher wait. A failed timing restore stops contact and leaves the
prior backup available. Formatting and publication follow collection.

The formatter selects scholarship, training, internship and volunteering
calls. It excludes interviews, results, past events and unrelated news.
Explicit closing dates remain eligible through the local day in Sofia.
An unreadable clause leaves confirmed dates intact. An explicit extension
can replace the original deadline. An undated extension keeps the call
eligible with an unknown closing date.
For multiple confirmed deadlines, the latest closing time determines
expiry. An explicit time uses Sofia unless the notice gives an offset.
An earlier deadline or a closure without a matching dated period can
conflict with a stored extension. The formatter isolates that notice
and preserves the prior record on partial publication.

The ID is the first 24 SHA-256 hex digits of the source slug, a vertical
bar and the notice URL. Records link to FEBA Alumni and preserve the
original creation and first-seen dates. An unchanged refresh advances
only the seen and checked timestamps.

A complete scan can publish an empty list and remove withdrawals.
Incomplete scans merge verified notices with still-valid unseen records
and preserve the last full success time. The shared writer removes
expired and confirmed closed calls on every attempt, including failures
with no progress. New calls due through the third following Sofia day
are excluded. Existing calls stay eligible until their actual deadline.
The Action reports partial, failed or blocked attempts as failures.
