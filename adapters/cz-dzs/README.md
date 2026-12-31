# DZS European Solidarity Corps

The ordinary [Action](../../.github/workflows/fetch-cz-dzs.yml) runs daily at
20:59 UTC, on scoped main pushes and by manual dispatch. The
youthopps-dzs-publisher-v1 queue serializes DZS and Study in Czechia.

## Coverage

DZS advertises its [ESC programme](https://www.dzs.cz/program/evropsky-sbor-solidarity),
grant and participant subpages, linked calls and [NET activities](https://www.dzs.cz/networking-activities).
The 28 December 2026 assessment found no advertised API or RSS/Atom feed
covering these offers. Embedded Drupal settings supplied configuration.
The sitemap index linked to a nonpublic default host. The public programme
and NET pages expose the actual links, rounds and participation terms.
Follow advertised pagination and detail links, including public SALTO
training pages. Exclude filtered event indexes, unrelated programmes,
Quality Label accreditation, individual consultations and mandatory cohorts.

Use the current call timeline in preference to the corresponding annual
hub entry. Keep every round, with the final closing day as the deadline.
Retain unzoned hours in the summary. Czech calendar days end in Prague.
Separate registration dates from activity dates. SALTO 24h UTC closes at
the following midnight. Respect explicit closure. Keep missing deadlines
unknown. Use the event description and participation terms to classify
offers. Unresolved advertised offers fail collection. Preserve grant
scheme/year keys, DZS event aliases and SALTO numeric identities. Enrich
linked DZS courses with provider evidence. Keep institutional grants
distinct from individual applications. Preserve creation and first-seen
times and advance updated time only for content changes.

## Access and publication

Check robots per origin with YouthOppsBot. Share five starts per rolling
minute, at least 12.2 seconds after each response and 30 seconds between
inventory completions and the next inventory request. Respect stronger
publisher limits, active waits and explicit refusals. DZS reads both sources’
timing metadata and authenticated main timing backups. Study in Czechia
remains paused pending its own migration.
The inventory_at field is the last inventory completion in Unix seconds.
The retry_at field covers physical pacing, cooldowns and quotas. Save
timing before token creation. If recovery fails, stop before publisher access
and leave the previous timing backup in place.

The programme, call and NET pages link to separate timelines and details.
They offer no guaranteed descending application order across pages, including
undated offers. Follow every safe page and apply the deadline rules locally.

Retry transient fetch failures once under the same pacing rules. Continue
independent URLs after local failures. Refusals, challenges and exhausted
waits stop requests. One five-hour collection window covers all origins,
robots, redirects, retries and parsing. Format and publish after collection.

A complete scan replaces the inventory. On gaps, overlay verified offers
and preserve unseen records and the last full success. A linked course needs
both details. Keep later known deadlines and provider amendments if the
partial scan cannot confirm their replacement. Report partial, failed or
blocked attempts as failures in metadata and Actions.

The shared writer removes expired and confirmed closed offers on every
attempt, even with no progress. Date-only deadlines run through the Prague
day. Explicit instants keep their offsets. Exclude new offers due today or
within the next three calendar days and keep existing offers until expiry.
