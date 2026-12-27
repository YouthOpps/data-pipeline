# Opportunities for Youth

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-opportunities-for-youth.yml)
runs on scoped main pushes, manual dispatch and daily at 15:13 UTC when
enabled. The publisher queue serializes runs.

## Access and pacing

The first request is a paced HTTPS GET of robots.txt. A missing file
(404 or 410) permits collection. The client checks the actual target and
query before each content request and redirect. The bot uses
YouthOppsBot/1.0 (+https://youthopps.org/bot/).

The December 27 host scan completed after two throttles. The subsequent
[production run](https://github.com/YouthOpps/data-pipeline/actions/runs/52146356173)
received another HTTP 429 on page 7 and resumed that page. Its observed
floor is three strikes and a 240-second gap. Each run uses the strongest
applicable timing from the source and published metadata. The first request
of each job observes a 60-second startup interval. The gap applies after
every response, including redirects and retries.

A normal HTTP 429 increases the current gap by 120 seconds and defers the
same URL. The fallback is 30 minutes times two to the power of the prior
strike count. Longer publisher timing takes precedence. A wait beyond the
remaining job time can transfer a completed page boundary to the next job.
A cooldown that cannot fit a fresh job is recorded as a failure.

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
require complete pages and unique IDs. Appended posts can increase the total
when strictly increasing IDs reconcile with the terminal count. Missing pages
or articles invalidate the scan. Edits that preserve counts can occur during
a crawl.

Up to four serial jobs share one scan. A multi-page inventory transfers
after its midpoint. Each new job rechecks robots and resumes at the next
page. If a hosted job must defer an article request, the next job replays
only the unfinished page. A transient failure after the first page leaves
a gap for a single paced recovery pass after the remaining pages. An
unresolved gap prevents publication. A one-day production artifact carries the source
baseline, taxonomy, verified IDs, exclusions, compact opportunity facts,
cursor and pacing. The run, attempt, revision and part must match. Article
text and credentials stay out of the handoff. Before upload, each worker
reports its timing, refusal state and baseline as a compact job output.
The writer uses that output for metadata alone if a transfer fails.
A failed transfer or incomplete
page cannot authorize publication. A complete empty response requires zero
posts and zero pages on the initial request. A separate writer evaluates expiry at
the final check and publishes only a complete inventory. If all jobs are
exhausted, the writer preserves the previous records and updates failure
metadata. A later run starts a new inventory using the retained timing.

Protected posts are excluded without requesting their articles. The
collector requires participation evidence in the rendered post. For an
empty API body it checks the matching canonical article and excludes sharing
widgets, menus and the appended newsletter. Missing article structure fails
the scan. A confirmed empty body, editorial guidance without an actual call,
material multi-call roundups and posts without participation evidence are
excluded. A separate application link is optional. Degree tags require funding
evidence for scholarship classification. Geographic tags do not establish
host or eligible countries.

## Publication

The publisher's GMT post date supplies the UTC publication timestamp. A
clear closing date in the title or body supplies a calendar date or an
explicit zoned instant. Repeated dates agree on one deadline. Conflicting
tracks stay unknown unless an explicit correction supersedes the earlier date.
When all evidenced windows have expired and no unresolved window remains,
the post is excluded without selecting a single deadline. Local times without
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
The source links to the original article and credits Opportunities for Youth.

A complete scan replaces the source pair atomically, including a verified
empty result. IDs use `opportunities-for-youth-<post ID>`. Prior colon IDs
are recognized only on snapshot reads. Matching records retain creation and
first-seen timestamps. Separately published posts can describe the same call
without a demonstrated canonical relationship. Each retains its native ID and
URL. A blocked or failed attempt writes only metadata for
an existing successful pair, preserving the previous success and check times.
The Action exits unsuccessfully and reports the reason.
