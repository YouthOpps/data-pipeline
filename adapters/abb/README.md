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
A malformed entry, unavailable partition, changed candidate or
unresolved advertised ID makes the scan incomplete. Publisher refusals and challenges stop
collection.
For prior IDs absent from both passes, the collector checks the stored
canonical URL under the same access and pacing rules. An unresolved ID
makes coverage incomplete. Confirmed closure takes precedence over
conflicting deadline mentions.

The sitemap provides no application deadline ordering or placement for
undated jobs. Both passes cover all permitted partitions and deadlines
are evaluated locally. A requisition's current canonical page supplies
its application terms. Conflicting explicit deadlines leave that ID
unresolved. A visible closure, confirmed withdrawal or noindex removes
the matching record. A changed set of aliases during collection leaves
that ID for rechecking.

One cooperative five-hour window covers access and both passes. ABB
keeps the strongest outstanding wait for the next run. Failed timing
recovery stops access and leaves the prior artifact available. Formatting
and publication follow collection. A complete scan replaces the source
pair. An interrupted scan publishes verified records with failure status
and preserves unseen valid records and the last full success. A refusal
reports blocked. Every attempt removes expired rows, including after zero
progress. The shared writer excludes new opportunities due through local
day three and retains existing ones until expiry. Undated openings remain
eligible. Original creation and first-seen dates survive updates.
