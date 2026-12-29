# INSAIT and EXPLORER

The [ordinary Action](../../.github/workflows/fetch-bg-insait.yml) runs at
04:33 UTC daily, on source changes to main and on manual dispatch. Both
origins share the `youthopps-insait-publisher-v1` queue and bot identity
`YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.

## Collection

[Join INSAIT](https://insait.ai/join-insait/) and the
[EXPLORER homepage](https://explorer.insait.ai/) advertise WordPress JSON.
Both [INSAIT](https://insait.ai/wp-json/) and
[EXPLORER](https://explorer.insait.ai/wp-json/) expose public pages and
posts. The landing pages advertised no RSS or Atom collection. The API
supplies the archive, programme links, titles and rendered content including
older calls. Sitemaps supply URLs alone. Semantic parsing is limited to the
rendered fields in the API responses.

Each collection follows all four archives through their reported last page,
checks totals and duplicate IDs, and resolves Join links against the pages.
Identical repeated rows count once. Conflicting records and malformed rows
leave coverage incomplete. The collector continues through subsequent rows.
Missing Join or EXPLORER homepages make the inventory incomplete.
After a local page failure, collection continues through known remaining
pages and independent archives. A missing archive page, including HTTP 404
or 410, leaves coverage incomplete and preserves the prior dataset.
Programme details come from archive rows. Refusals, challenges and
publisher deferrals stop collection.
Programme pages and application notices are selected by links, routes, titles
and application language. News about recipients, directories and publicity
are outside scope. A linked invitation needs matching edition or closing
evidence before it is merged with the programme. A selected SURF cohort
supersedes the corresponding invitation. A yearless SURF call can remain
separate from an expired programme page.
Each record cites its own publisher URL. The existing programme and edition
keys preserve identity and first-seen dates.

On 28 December 2026 the host read 259 INSAIT pages and 237 posts, and 37
EXPLORER pages and 21 posts. The [2025 fellows](https://insait.ai/surfers-2025/)
confirm that the historical invitation is superseded. The
[SURF programme](https://insait.ai/surf/) gave a 2026 closing instant of
March 8 at 21:59 UTC. The [EXPLORER application page](https://explorer.insait.ai/kandidatstvane/)
confirmed the forthcoming 2027/28 intake. STARS specified attendance in
summer 2024 without a renewed cohort. The collector excludes elapsed
summer cohorts on attendance evidence. The faculty, PhD, postdoctoral
and linked DeepMind routes have ongoing application evidence. MIT CSAIL
eligibility is conditional on an INSAIT offer.

The [EXPLORER 2026 notice](https://insait.ai/with-over-1000000-bgn-in-donations-insait-launches-explorer-2026-a-unique-ai-and-deep-tech-bachelor-program/)
gives December 3, 2025 through February 2, 2026. Three Bulgarian reminders
gave February 2 without a year. They match that intake by programme,
month, day and timing within its published window. Distinct calls retain
their own dates. An upcoming notice cannot erase an explicit deadline.

Closing dates can appear in headings, tables or paragraphs. Opening dates
alone never establish expiry. Offset times use their actual instant.
Unzoned dates remain valid through the last civil day in UTC−12. Ambiguous
dates stay unknown. A completed scan can yield zero.

On a complete refresh, the shared writer retains previously published IDs
with elapsed deadlines as expired for six calendar months after closing.
It uses newly detected deadlines and restores renewed calls to the current
inventory. If an explicit closure omits the deadline, the adapter uses the
same ID's previous deadline. Unseen expired calls and closures with no
current or previous deadline are excluded.

## Timing and publication

Both robots policies are checked first. Missing policies (404 or 410)
permit access. If a transport failure or persistent server error prevents
checking one policy, the collector skips that origin, scans the permitted
archives on the other origin and reports incomplete coverage before
formatting. Refusals,
challenges and applicable prohibitions stop the
affected collection. The publisher budget covers redirects, retries and
both origins. The base gaps are 12.2 seconds after responses and 30 seconds
between inventory pages. Stronger waits and throttling are carried forward
using source metadata and an operational timing backup before token creation.

The Action formats the complete inventory before authenticating publication.
Only the source pair is updated atomically. Failures retain the last good
data and success time and report the failed stage in metadata when a prior
pair exists. Unchanged content retains its update time.
