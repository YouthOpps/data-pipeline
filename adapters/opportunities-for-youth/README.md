# Opportunities for Youth

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-opportunities-for-youth.yml)
runs on scoped main pushes, manual dispatch and daily at 15:13 UTC when
enabled. The publisher queue serializes runs.

## Access and pacing

The first request is a paced HTTPS GET of robots.txt. A missing file
(404 or 410) permits collection. The client checks the actual target and
query before each content request and redirect. The bot uses
YouthOppsBot/1.0 (+https://youthopps.org/bot/).

The December 27 host scan completed after two throttles. In the
[December 28 production run](https://github.com/YouthOpps/data-pipeline/actions/runs/52166554515)
the first worker transferred 13 pages and the second reached page 24.
HTTP 429 on page 25 raised the floor to five strikes and 600 seconds
between requests. The eight-hour cooldown ended at 12:45:20.222 UTC.
The writer retained 5,266 records. The failed run cannot supply a
checkpoint for a later run.

Each run uses the strongest applicable timing from the source and published
metadata. Each worker observes 60 seconds of startup quiet before access.
A normal HTTP 429 increases the current gap by 120 seconds. The fallback is
30 minutes times two to the power of the prior strike count. Only the
new fallback deadline is capped at epoch 253402300798. Longer
publisher timing takes precedence. The gap applies after every response,
including redirects and retries.

A current refusal stops the run. A login requirement, challenge or explicit
publisher restriction remains binding while active. A later authorized run
checks robots again after cooldown following an isolated status or a
path-specific robots rule. The October 15
[HTTP 403](https://github.com/YouthOpps/data-pipeline/actions/runs/38720084089)
had no recorded request path. The December 26
[blocked run](https://github.com/YouthOpps/data-pipeline/actions/runs/51952927363)
made zero publisher requests.

## Archive and opportunity evidence

The publisher advertised its [WordPress API](https://opportunitiesforyouth.org/wp-json/)
in October 2026. The ten-item RSS feed cannot cover older calls, edits and
removals.
The collector reads all categories once and all public posts,
100 per page, with posts ordered by ascending native ID. Category partitions
can overlap and omit uncategorized posts. Both inventories
require complete pages and unique IDs. A surplus identical copy on one page
counts once. Conflicting copies or too few distinct posts leave a coverage
gap. Appended posts can increase the total
when strictly increasing IDs reconcile with the terminal count. If a
recovery response extends a partial final page, the collector rechecks
that page. A complete page advertising fewer posts can signal a removal
and shifted offsets. The collector keeps that page, reads the remaining
pages and rechecks earlier offsets against the new inventory. Overlapping
IDs leave a gap. Missing pages
or articles invalidate the scan. Edits that preserve counts can occur during
a crawl.

Up to seven serial jobs share one scan. Each job reserves five minutes
of the hosted six-hour allowance for handoff. The first step records the
start before checkout, setup and restore. If a persisted cooldown reaches
or exceeds the first job's remaining collection time, a fresh scan ends
with a metadata-only failure before requesting robots.txt. This avoids
booking idle jobs for a 32-hour hold when there are no pages to transfer.
The next scheduled run reassesses the same deadline, strikes, gap and
refusal state. During an ongoing scan a long cooldown can span jobs.
A worker that cannot reach the deadline waits within its allowance
and transfers the same absolute retry time and verified boundary without
contacting the publisher. If the remaining jobs cannot cover the delay,
the run fails promptly and retains the timing. The next eligible worker
checks robots before resuming the affected page. If a hosted job must defer
an article request, the next job replays
only the unfinished page. A missing posts page or transient request failure
leaves a gap once WordPress has supplied the inventory size. This includes
article failures on page one. A malformed post or invalid article link
leaves the page pending. The collector checks the link before any article
request and finishes other permitted articles
and known pages before one paced recovery pass. A failed recovery leaves
the gap visible while later gaps are checked. Any unresolved gap prevents
publication. A one-day production artifact carries
the source
baseline, taxonomy, verified IDs, exclusions, compact opportunity facts,
cursor and pacing. The run, attempt, revision and part must match. Article
text and credentials stay out of the handoff. Before upload, each worker
reports its timing, refusal state and baseline as a compact job output.
The writer uses that output for metadata alone if a transfer fails.
A failed transfer or incomplete page cannot authorize publication. A
complete empty response requires zero
posts and zero pages on the initial request. A separate writer evaluates
expiry at
the final check and publishes only a complete inventory. If all jobs are
exhausted, the writer preserves the previous records and updates failure
metadata. A later run starts a new inventory using the retained timing.

For the observed 63-page archive, a new throttle on page 25 would add
a 16-hour fallback and raise the gap to 720 seconds. The first 24 pages
at 600 seconds and the remaining 39 at 720 seconds require about 28 hours
including the wait, before extra robots checks, article requests and
response times. Seven jobs provide up to 41 hours and 25 minutes of
collection time. Further throttles can exceed that capacity.

Protected posts are excluded without requesting their articles. The
collector requires participation evidence in the rendered post. For an
empty API body it checks the matching canonical article and excludes sharing
widgets, menus and the appended newsletter. HTTP 410 at the canonical
article path confirms removal. HTTP 404 leaves the article unresolved
until recovery. Missing article structure fails
the scan. A confirmed empty body, editorial guidance without an actual call,
standalone privacy and terms documents, material multi-call roundups and
posts without participation evidence are excluded. A separate application
link is optional. Degree tags require funding
evidence for scholarship classification. Geographic tags do not establish
host or eligible countries.

## Publication

The publisher's GMT post date supplies the UTC publication timestamp. A
clear closing date in the title or body supplies a calendar date or an
explicit zoned instant. Repeated dates agree on one deadline. Conflicting
tracks stay unknown unless an explicit correction supersedes the earlier date.
When several conflicting windows have expired and no unresolved window remains,
the post leaves the active inventory without selecting a single deadline. Local times without
a resolved time zone retain the calendar day. Conflicting clocks keep all
supported bounds for expiry and leave the displayed deadline unknown.
A plain repeated date can corroborate an explicit instant. A priority date
alone cannot close a call. A yearless date requires a matching complete closing date in
the same article.
The website's UTC−12 boundary keeps unzoned dates through the last
possible end of that day. Unclear deadlines stay unknown. Publication age
does not determine expiry. Open status requires an explicit current opening
and a valid deadline without conflicting application status. Summaries use
publisher opportunity categories and the resolved deadline when available.
Otherwise they give the publisher and UTC publication date, with degree or
conference tags when present. A policy topic or a link to terms alone does
not exclude a call.
The source links to the original article and credits Opportunities for Youth.

A complete scan passes the inventory to the shared writer for atomic publication.
A previously published call with one confirmed elapsed deadline enters the
history step as expired, even if its earlier record had no deadline. The writer
also receives explicitly closed calls with their confirmed deadline, even
when that deadline is still ahead. If the article supplies no closing bound,
the prior verified deadline applies. An unresolved revision on a previously
published closure preserves the prior pair until the deadline can be resolved.
A renewed call uses its current evidence.
The writer retains expired records for six calendar months from the closing instant
or the end of the UTC−12 closing day. Cleanup requires a successful scan.
An extension uses the new deadline. Previously unseen expired calls stay out
of the snapshot. The publication count includes retained history.

IDs use `opportunities-for-youth-<post ID>`. Prior colon IDs
are recognized only on snapshot reads. Matching records retain creation and
first-seen timestamps. Separately published posts can describe the same call
without a demonstrated canonical relationship. Each retains its native ID and
URL. A blocked or failed attempt writes only metadata for
an existing successful pair, preserving the previous success and check times.
The Action exits unsuccessfully and reports the reason.
