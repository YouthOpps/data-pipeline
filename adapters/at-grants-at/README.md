# grants.at / OeAD

[grants.at](https://grants.at/en/) lists funding programmes. The source indexes
programme facts and links with credit to grants.at / OeAD (© OeAD). The
[OeAD imprint](https://oead.at/en/imprint-en) distinguishes attributed
excerpts from direct database access through external sites. Each link opens
the publisher's own query page. The separate OeAD news source covers news.

## Coverage

The catalogue uses the [public STIMA client](https://ajs.scholarships.at/JS_1.0/STIMAQuery.min.js).
Its JSON service supplies native identifiers and the current funding taxonomy.
No complete feed, sitemap or embedded listing is established. The English
search uses template 44, language 0 and entry type 4. GetMetadata supplies
the categories. STIMAEntrySearchForTextParameters returns unpaginated arrays.
Every refresh compares the combined search with the union of all individual
category searches. Identical programme facts count once per category.
The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/runs/52928052940)
verified this route against the published catalogue. The arrays have no
documented application-deadline order or placement for undated programmes.
The adapter checks every category and filters locally. A complete scan
requires matching aggregate and category inventories with consistent facts.
Only a complete scan can remove withdrawals by absence.

The stable ID is `at-grants-at-<StipFoeID>-<HZGID>`. Categories sharing that
pair become tags on one record. The original title, available institution and
native link accompany an English summary. Publication dates, destinations,
eligibility and deadlines stay unknown when the index supplies no evidence.
A year in a title does not establish an application window.

The [Ernst Mach FH FAQ](https://oead.at/en/study-research-teaching/overview-grants-and-scholarships/ernst-mach-grant/faq-ernst-mach-grant-fachhochschule)
provides the exchange call's eligibility and closing instant. The adapter
converts the stated CET or CEST time to UTC. The closing instant governs
expiry. Admission uses Vienna calendar days for both dates and instants.
The adapter identifies the FH programme by its title or recorded FAQ
evidence. It requires a consistent academic year, closing instant and
eligibility. A shorter deadline cannot displace a known extension. An
explicit closure must match the prior programme and any known closing
period. Standing programme information leaves application status unknown.

## Refresh

[Fetch grants.at public funding programmes](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-at-grants-at.yml)
runs daily at 01:23 UTC, on scoped main pushes and by manual dispatch.
The publisher queue is `youthopps-grants-at-publisher-v1`. Each origin has its
own robots check. All requests share one budget, with at least 12.2 seconds
after each response and 30 seconds between inventory requests. Stronger
publisher limits and active waits take precedence. The workflow restores
timing from metadata and the previous main workflow's timing backup, then
saves the new timing before requesting publication credentials.

One five-hour collection window covers access checks, requests and waits.
The collector keeps formatted programmes as it reads each array. It continues
independent searches after isolated errors and excludes conflicting IDs.
A refusal stops requests immediately. If timing recovery fails, the adapter
skips publisher access and leaves the previous timing backup intact.

The shared writer atomically merges verified progress on incomplete runs.
It keeps unseen valid programmes, original creation and first-seen dates
and the last full success. A complete scan replaces the inventory. Every
attempt removes confirmed closures and elapsed deadlines, even with no new
records. A date-only deadline includes the full Vienna day. An existing
programme stays until expiry, while a new programme due today or within the
next three local days is excluded. Unknown deadlines remain eligible.

Incomplete runs report status `fail` with state `partial` for verified
progress, `failed` for zero progress or `blocked` for an access refusal.
Publication runs before the Action reports the collection failure.
