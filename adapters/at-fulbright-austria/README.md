# Fulbright Austria

The daily `fetch-at-fulbright-austria` workflow runs at 08:17 UTC.
Scoped pushes and manual dispatch share the publisher queue.

The [publisher sitemap](https://www.fulbright.at/sitemap) links award pages
and the Austrian, US and EU programme directories. Follow their grant detail
links and reread the full inventory each run, including older calls. The
prior production run confirmed the sitemap and directory route. The pages
advertised no API or RSS/Atom feed. Embedded JSON-LD provided breadcrumbs.
Only the award details supply application dates. There is no guaranteed
deadline order or placement of undated awards. Follow all explicit next links
and filter locally. Missing directories, repeated pages and broken detail
links leave gaps. Continue independent permitted work after local errors.
Refusals, challenges and exhausted cooldowns stop collection immediately.

The award pages supply the application period, funding and eligibility.
Explicitly unavailable cycles are excluded. A separately documented eligible
cycle or standing programme can remain. Retain unknown deadlines, preserve
explicit closing instants and keep unzoned dates through the last civil
timezone when the publisher gives no closing zone. Citizenship comes from
requirements in eligibility answers. Institutional applicants have separate
classification. Preserve slug identities, Expert and prize aliases, the shared
Schuman identity and the independent Arts Specialist track.
Repeated identities must agree on published facts apart from collection
timestamps and the two Schuman directory URLs. Conflicts exclude the
affected identity from the partial update.

The shared writer removes expired and confirmed closed records on every
attempt. Unzoned dates use UTC−12. New awards due within three local calendar
days are excluded. Existing awards remain until closure or expiry. Complete
scans replace the inventory. Partial scans overlay verified awards and keep
unseen valid records. A partial scan protects a later known deadline against
an older round or an unconfirmed closure. Explicit rolling admission can
reopen an award without a fixed deadline. Use the earliest active closing
time, then the next available round. Retain the stated offset for local
calendar-day filtering.

Use attributed excerpts and official programme links under the
[imprint](https://www.fulbright.at/about/imprint). External application
portals, attachment contents and recipient biographies are outside scope.

The collector checks robots before content and paces every attempt, including
redirects and retries. The default gaps are 12.2 seconds after completion and
30 seconds between inventory pages, with at most five requests per minute.
The workflow saves timing before token creation. Publication combines the
retained timing with prior metadata and atomically updates the source pair.
One five-hour collection window covers access, pacing, retries and parsing.
Publication runs separately. Interrupted scans preserve completed awards,
active waits and the last full-success time. A timing recovery failure stops
requests and leaves the previous artifact available while expiry cleanup runs.
