# Opportunities for Youth

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-opportunities-for-youth.yml)
runs on scoped main pushes, manual dispatch and daily at 15:13 UTC when
enabled. The publisher queue serializes runs.

## Access and pacing

The first request is a paced HTTPS GET of robots.txt. A missing file
(404 or 410) permits collection. The client checks the actual target and
query before each content request and redirect. The bot uses
YouthOppsBot/1.0 (+https://youthopps.org/bot/).

A single collection worker uses the shared five-hour window for robots,
inventory, articles, retries and waits. The writer runs separately after
collection. A timed stop preserves verified posts and the next permitted
request. The existing physical gap and strike count carry forward from
metadata, with a minimum of 840 seconds between responses and requests. Each run
starts with 60 seconds of quiet. HTTP 429 raises the gap by 120 seconds
and applies the longer of publisher timing and a fallback of 30 minutes
times two to the power of the prior strike count. The fallback alone is
capped at epoch 253402300798. A longer active quota or Retry-After wins.
The workflow restores its independent timing artifact before access and
combines it with publication metadata. A failed restore stops collection
and leaves the earlier artifact intact. A compact step output preserves
the pinned baseline, timing and refusal separately from the inventory.
If the inventory cannot be read, the writer still cleans expired entries
and records the failure or refusal with the preserved restrictions.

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
The collector requests all WordPress categories and public posts, 100 per
page, in descending native ID order. Higher IDs generally surface recent
posts first. Neither IDs, publication dates nor modification dates establish
application deadline order. The API does not expose a complete deadline
sort, so every page remains eligible, including older edited or undated calls.
Category partitions can overlap and omit uncategorized posts.

The first page and live pagination headers are checked each run. A rolling
cursor then advances through the remaining pages, revisiting older pages on
subsequent passes. Failed pages are queued for a paced recovery pass. A
failed article leaves its page pending while other verified posts remain
eligible for publication. For a page interrupted during canonical article
reads, the cursor keeps only the resolved fallback IDs and modification
timestamps for that page. Unchanged articles can be skipped during that
resumption. A complete pass clears the cursor. The cursor is a scheduling
hint, and changed offsets can cause rechecks or omissions until the next
pass. Only a single run covering every page with consistent totals, unique
ordered IDs and resolved categories and posts can report full success.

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

The shared writer applies the closing instant or the end of the UTC−12
calendar day at publication. It removes elapsed deadlines and confirmed
closures immediately, including old expired rows. An explicit closure
removes the prior entry even without a date. A renewed call uses the new
evidence. Unknown dates remain eligible. A new call due today or in the
next three calendar days is withheld. For multiple resolved deadlines, a
new call needs at least one closing bound beyond that window. Previously published calls remain
eligible through their actual deadline.

Partial attempts merge verified calls with unseen unexpired records. Missing
pages do not imply closure. Even a zero-progress attempt cleans confirmed
expiries. Incomplete outcomes retain the previous full-success and check
times and preserve the cursor and timing. A gap or time limit with verified
work reports partial. Zero progress and actual errors report failed.
A refusal reports blocked even after progress. All three use status fail
and the Action exits unsuccessfully after publication. Only complete
coverage reports success.

New IDs use `opportunities-for-youth-<post ID>`. A refreshed legacy colon
ID is normally retired under its exact stored key and the active record
uses the URL-safe ID.
For a near-due legacy call, the writer receives the verified update under
the stored ID so an earlier deadline cannot remove an extended call.
Confirmed canonical HTTP 410 removals use the stored ID even on partial
attempts. Matching records retain creation and
first-seen timestamps. Separately published posts can describe the same call
without a demonstrated canonical relationship. Each retains its native ID and
URL.
