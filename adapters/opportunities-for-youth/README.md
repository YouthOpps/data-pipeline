# Opportunities for Youth

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-opportunities-for-youth.yml)
runs on scoped main pushes, manual dispatch and daily at 15:13 UTC when
enabled. The publisher queue serializes runs.

## Access and pacing

The first request is a paced HTTPS GET of robots.txt. A missing file
(404 or 410) permits collection. The client checks the actual target and
query before each content request and redirect. The bot uses
YouthOppsBot/1.0 (+https://youthopps.org/bot/).

The December 27 host checks received HTTP 429 on posts page 25, then
on page 41 after the first cooldown. The second response sets two strikes,
a 120-second minimum gap and a cooldown through 16:11:33.954 UTC on
December 27, 2026. The same pass resumed on page 41 and completed all
63 pages. Its final post-response interval ended at 16:59:12.315 UTC.
A later run uses the stronger of these values and
the published metadata. The first request also observes a 60-second startup
interval. The gap applies after every response, including redirects and
retries. Stronger robots and quota timing takes precedence.

A normal HTTP 429 doubles the current gap and defers the same URL for at
least 30 minutes times two to the power of the prior strike count. A longer
publisher delay wins. The collector retains completed pages and retries
when the wait fits the GitHub job. Otherwise it preserves the snapshot
and stores the next allowed time, gap and strikes in metadata.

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
The collector reads all categories and all public posts,
100 per page, with posts ordered by ascending native ID. Both inventories
require complete pages and unique IDs. Appended posts can increase the total
when strictly increasing IDs reconcile with the terminal count. Missing pages
or articles invalidate the scan. Edits that preserve counts can occur during
a crawl.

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
