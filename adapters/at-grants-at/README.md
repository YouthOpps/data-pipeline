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
The adapter finishes independent searches and reads the FH FAQ when any
result identifies the programme. Missing searches or conflicting facts
fail the scan. The full search includes older entries and detects edits
and removals without a date cutoff. Explicit closures retain previously
published calls as expired using the current FH deadline or the prior
verified deadline for other programmes.

The stable ID is `at-grants-at-<StipFoeID>-<HZGID>`. Categories sharing that
pair become tags on one record. The original title, available institution and
native link accompany an English summary. Publication dates, destinations,
eligibility and deadlines stay unknown when the index supplies no evidence.
A year in a title does not establish an application window.

The [Ernst Mach FH FAQ](https://oead.at/en/study-research-teaching/overview-grants-and-scholarships/ernst-mach-grant/faq-ernst-mach-grant-fachhochschule)
provides the exchange call's eligibility and closing instant. The adapter
converts the stated CET or CEST time to UTC. The closing instant governs
expiry. Vienna time applies to date-only deadlines.
Previously published calls stay marked as expired for six calendar months
after their deadline. A renewed call replaces the expired entry. Calls
first encountered after their deadline are excluded.
Standing programme information leaves application status unknown.

## Refresh

[Fetch grants.at public funding programmes](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-at-grants-at.yml)
runs daily at 01:23 UTC, on scoped main pushes and by manual dispatch.
The publisher queue is `youthopps-grants-at-publisher-v1`. Each origin has its
own robots check. All requests share one budget, with at least 12.2 seconds
after each response and 30 seconds between inventory requests. Stronger
publisher limits and active waits take precedence. The workflow restores
timing from metadata and the previous main workflow's timing backup, then
saves the new timing before requesting publication credentials.

A complete scan atomically updates the source pair. Existing records keep
their creation and first-seen dates. Only changed content advances updated_at.
Failures preserve the data and last success time. With a previous successful
pair, metadata records the failed or blocked state and the reason.
