# ABB US Discovery

The [Discovery overview](https://careers.abb/us/en/abb-discovery) describes
the programme. The public search page embeds a paginated global result set.
Its first page returned ten of 2,054 results during the host check. No
complete public API or feed was established. The
[US sitemap index](https://careers.abb/us/en/sitemap_index.xml) supplies
the full advertised URL inventory, including older postings.

The collector reads every partition twice. It groups numeric and JR IDs,
checks previously published IDs still present under any slug, and examines
Discovery and related early-career listings. It uses JobPosting JSON-LD,
ABB's embedded requisition state and the canonical link. The visible page
state distinguishes an expired listing from the hidden expiry template.
A new role with neither a programme nor a related career cue in its URL
could escape selection. The US locale also includes foreign workplaces.

The 28 December 2026 host check covered 2,106 unique URLs and 2,039 job
IDs on each pass. Of 21 details, 12 belonged to other programmes, three
invited future interest and four were foreign Discovery roles. Three UK
postings named Discovery only in their descriptions. Two US openings
retained their IDs and first-seen dates. ABB required US work authorization
without sponsorship, including CPT or OPT. Neither posting stated an
application deadline. A posting date or validity field alone does not set
an application deadline. Explicit zoned closing times retain their offset.
Dates without a timezone use the website's conservative UTC−12 day end.

The [ordinary workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-abb.yml)
runs daily at 16:53 UTC, on scoped main pushes and by manual dispatch.
It checks robots before collection and keeps the ABB publisher queue,
12.2-second completion gap, five starts per minute and 30-second inventory
gap. The workflow saves timing before obtaining the publication token.
Each pass reads identical partition links once. Both sitemap passes and the
detail scan continue with other permitted URLs after a malformed entry,
unreadable partition or local request failure when time allows. The client
retries transient connection errors and server failures with the same pacing.
The collector tries other advertised URLs for a broken job link. HTTP 410
on every alias of the same requisition confirms withdrawal. The closing
sitemap pass may drop a confirmed closure or a noindex entry. The collector
retries unresolved details still listed under the same URLs after that pass.
HTTP 404 alone leaves a detail unresolved. On either error, a header or
HTML noindex directive takes precedence over withdrawal. The final job
URL must identify the requested requisition before any page state applies.
A malformed entry, unavailable
partition, other candidate change or unresolved advertised ID fails the
scan before publication. Publisher refusals and
challenges stop collection.
A complete scan replaces the source pair atomically. The shared writer
retains previously published calls as expired for six calendar months
after their application deadline. A renewed opening takes precedence.
An explicit early closure uses the current application deadline or the
previously verified deadline if ABB no longer displays one.
An explicit noindex directive removes the posting from publication and history.
A failed or blocked scan preserves the latest successful data and reports
failure in metadata when a previous success exists. Only a content change
advances updated_at.
