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
   refresh. Server and transport failures permit partial publication.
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
The December 28 and 29 runs saw ten RSS links and 280 REST pages before
the totals changed. The collector follows increasing IDs in batches of 100
and checks each page against its own `X-WP-TotalPages` and `X-WP-Total`.
WordPress orders posts by ID. Application deadlines appear in article text,
including extensions and multiple dates. The advertised collection offers
no guaranteed descending deadline order for dated and undated calls.
The collector reads all pages to find older calls and renewals.
It retries missing pages and revisits gaps after reading later pages.
For each observed increase, the collector checks the preceding page's ordered
IDs before accepting growth. Each scan can extend by up to two pages.
A changed boundary, decrease, overlap or unresolved gap triggers one ID-only
pass. The collector removes departed IDs and reads the pages
containing missing IDs. Each repair must match the final total and every
ordered ID on that page. A mismatch or unresolved inventory fails the
refresh. At default pacing a 280-page ID pass adds at least 140 minutes.
Changes that leave all observed counts and page boundaries intact may escape
detection until the next refresh.

The collector checks RSS links against the archive and rechecks the feed
when a previously observed post disappears. A recoverable feed failure
leaves homepage discovery and archive collection available. Invalid links
are recorded separately so readable siblings can continue. Identical
duplicates count once. Unresolved feed, archive or sitemap gaps and
conflicting records make the refresh incomplete. The collector reads a
public article's `post-content` when its rendered API body or title is
missing. A missing article gets a paced retry. Other articles continue before unresolved
required details fail the refresh. Password-protected content stays private.

When no usable public posts collection is advertised, the collector can
follow sitemap links published in robots.txt or in the HTML head. It follows
listed WordPress post maps, or a single sitemap containing dated article URLs.
Missing maps and malformed XML get one paced retry. A failed map leaves
other advertised maps and their articles eligible for collection. The
collector attempts remaining repair pages after a failed repair and
continues the posts scan after a category gap. Unresolved gaps make the
refresh incomplete. Refusals, challenges, persistent TLS failures and
exhausted waits stop collection immediately. A missing article still listed
in the archive remains a gap unless reconciliation confirms its removal.
It never generates numbered sitemap filenames. Each article would require
one public page read. The collector processes these articles within the
shared collection budget.

[Publisher access](access.py) uses the shared limiter and honors current
quotas, robots delays and Retry-After. Defaults allow five starts per minute
with 12.2 seconds after completion and 30 seconds between inventory requests.
A transient TLS failure permits one paced retry with certificate verification
enabled. Certificate verification failures stop collection. HTTP 408, 429
and transient server errors permit one paced retry after challenge checks.
Without a usable Retry-After, the 429 fallback starts at 30 minutes and
doubles on repeated throttling. The workflow saves
timing before token creation and restores the strongest applicable waits from
the source metadata and trusted main workflow timing. Missing timing history
permits a fresh robots check after any known cooldown. A timing restore error
stops publisher access and skips the timing upload. The previous timing
artifact and known metadata waits survive while publication cleans expiries.

One five-hour collection window covers client creation, robots, inventory
and details. The limiter reserves the request timeout and the full publisher
wait before starting a request. The collector checks the remaining time
between articles and hands off verified work and the strongest wait on
interruption. Publication runs outside the collection window.

At default pacing, every 10,000 posts need at least 100 requests and roughly
50 minutes before response time. A partial archive or feed gap triggers a
merge with the previous snapshot.

## Records

The source indexes individual announcements and excludes editorial articles
and roundups. A collection title, including a count after a colon, prompts
inspection of the rendered article. Separate application destinations,
distinct linked listings or separate item deadlines support exclusion.
For counted collections, the collector also checks
numbered entries, including entries flattened into one paragraph. The count
only bounds the entries checked. Distinct entries require separate application
instructions, separate linked headings or distinct named providers. A role
title with its employer can identify a listing without the word "job".
Explicit multi-employer or digest wording, a complete numbered list and
distinct substantive role or programme headings together can identify a
roundup even without application links. Digest wording includes opportunities
currently or still open, worldwide job openings, scholarship lists by study
destination or degree level, internships and jobs for a shared audience,
and global or international opportunities for a group. Recruitment wording
before the list can identify a common call. The same wording inside a numbered entry only
describes that entry. Shared terms and a single employer protect one call.
One link can belong to one entry.
Repeated links to the same application do not establish separate applications.
Single-employer recruitment and numbered application steps are insufficient.
The collector checks list items, headings and numbered entries in memory.
An application or deadline shared across all items protects a single scheme.
Differences in track eligibility, repeated identical deadlines and guidance
links are insufficient. Counts,
funding amounts and edition years alone cannot establish a roundup. The
Action reports aggregate exclusions by evidence type and the number of
retained calls with collection-like titles by reason. Up to 120 previously
published candidates receive a short public ID and structural counts or a
placement decision. Rolling intake diagnostics count invitation statements
and those explicitly confined to the advertised term. Explicit job IDs distinguish
application links on a shared path. Tracking parameters are ignored.
Publisher categories and application content identify calls. Unfamiliar
types may use `other`. The shared writer removes expired records immediately,
including on failed runs. The adapter sends closure evidence by stable ID
even without a date.
New calls due today or within the next three calendar days are excluded.
Previously published calls remain eligible until actual closure. Reopened
calls use only deadlines from the new period. A reopening without a new
deadline retains unknown availability.
Multiple deadlines without a single applicable date require separate review.
A labelled calendar deadline stays a date through
the end of its day in UTC−12 when no publisher zone is known. Recognized
UTC, GMT and US Eastern closing times retain their stated offset so the
three-day admission rule uses the local calendar. Expiry uses the exact
instant. An explicit extension supersedes an earlier date. If several
deadlines apply, keep the call until all have elapsed, without assigning
one date to all applicants.
Dates covered by the website's existing Opportunity Desk review rule retain
the reported value and receive unknown status until verified. The website
keeps these references out of active applications. No year is inferred.
Undated calls need concrete invitation evidence, rolling intake or an
explicit no-fixed-deadline statement. Editorial and uncategorized posts
need an invitation or rolling intake even when previously published or
when the article mentions a deadline. Confirmed closures remove the record.
Generic application advice alone is insufficient. A missing
date stays unknown for current feed calls and explicitly rolling or ongoing
applications. Previously published calls still present in the archive retain
unknown availability when they leave RSS and lack a closing date. The current
article must still qualify as an individual call. New archive entries without
availability evidence are counted separately. A dated schedule for the
advertised event can establish that an undated call has concluded.
The collector requires consistent dates and retains incomplete schedules.
For undated internships, fellowships and placements, the collector checks
whether the article explicitly ties the advertised placement or applications
to the same past season as the title. Another term, later year or evidence
of rolling or recurring intake keeps the call eligible. Rolling review
explicitly confined to the named past placement ends with that placement.
A missing fixed
deadline alone gives no evidence of recurring intake. The schedule must
identify the same placement type and season in an explicit schedule or
application statement, including within a longer paragraph.
Winter and current-year terms remain unresolved. The Action counts
concluded placements separately.
An ended placement supplies no application deadline.
No publication date or title year determines expiry. A list of independently
dated conferences is a roundup even without numbered headings.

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
zero current calls. An incomplete refresh merges verified records and
removes confirmed closures and elapsed deadlines, even when collection
produces no new calls. Unseen valid records and the last full success time
survive. A formatting failure affects only the invalid record and marks
the run incomplete. The website reads `status` as `success`
or `fail`. Incomplete runs report `partial` with verified progress, `failed`
without progress or `blocked` on an explicit refusal. All three use `fail`.
