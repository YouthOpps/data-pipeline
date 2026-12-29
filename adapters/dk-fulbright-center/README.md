# Fulbright Denmark

The daily Action runs at 11:31 UTC. It checks access and robots rules, collects
programme pages, formats tracks and publishes the source pair atomically.
A failed or blocked collection preserves the previous records. The Action
backs up publisher timing before requesting a publication token. Failed
timing restoration stops collection before any replacement backup.

## Coverage

The public WordPress pages API supplies the inventory. Follow each page
until the advertised total and unique page IDs agree. Repeated IDs with
the same normalized URL count once. Invalid rows and conflicting links
fail the scan after collection of the remaining known programme URLs.
The December 28 host check returned 67 pages in one response, including
all 22 programme URLs
from the 64-entry page sitemap. The 50-item RSS feed covered only 17.
WordPress returned unexpanded page-builder shortcodes in rendered content.
The Davis entry lacked its academic year and separate deadline headings
as semantic sections. Read the public articles for those award details.
Follow relevant internal programme links, including older calls. Shared
student deadlines carry the linked source URL.

After a local failure, continue through the advertised inventory pages
and known programme URLs. Missing inventory pages or required articles
prevent replacement. Skip stale links outside the inventory on HTTP 404
or 410. A missing article needed for a shared deadline still fails the run.

Scope covers Fulbright Denmark's own public programme pages. External
catalogues, forms and attachment-only terms fall outside this scope.
Arctic IV requires external IIE material under restrictions on automated
collection. Arctic III has its own historical programme page.

## Tracks and dates

Existing programme and applicant keys preserve IDs and first-seen dates.
The formatter retains the previous update time for identical content.
The Danish Davis application clause explicitly records a passed deadline.
The US student and scholar referrals leave both deadlines unknown. Historical
award amounts identify their academic year and flag unverified renewal.

Explicit noon CET closes at 11:00 UTC. Calendar dates include the full
Copenhagen day. Ambiguous dates remain unknown. The host check found 33
tracks and retained 27 after excluding two Danish Davis tracks, three
expired Schuman tracks and the closed Arctic III competition.

On a complete refresh, previously published tracks with elapsed deadlines
remain marked expired for six calendar months after closing, even if the
page disappears. A renewal replaces the expired entry. Unseen expired
calls are excluded. The published count includes retained tracks.

## Access

The shared client checks each target and redirect. Missing robots files
(404 or 410) permit access. Refusals and challenges stop the origin.
An exhausted quota with a future reset preserves the wait. Requests use
at least 12.2 seconds after completion, five starts per rolling minute
under default pacing and 30 seconds between inventory pages. Stronger
publisher limits take precedence. Incomplete scans fail before replacement.
