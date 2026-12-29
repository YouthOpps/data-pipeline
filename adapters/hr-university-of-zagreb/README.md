# University of Zagreb

The regular Action runs daily at 09:18 UTC, serializes requests in
`youthopps-unizg-publisher-v1` and supports manual dispatch and scoped main
pushes. GitHub Actions reads the prior pair, collects and formats the
inventory, saves operational timing, then obtains the publication token.
Only the source's data and metadata are committed together. Failure preserves
the last successful records and time. A first failure creates no pair.

## Collection

The university's public scholarship hub, Rectorate vacancies, open research
calls, lifelong-learning catalogue and five exchange archives supply the
inventory. The scholarship hub currently presents one call with a shared
deadline. The faculty directory links to individual programme tables.
Student and staff exchange calls, both additional scholarship archives and
international summer schools use linked pagination. The site exposes titles
and publication dates on the cards. Details supply application conditions,
amendments, applicant tracks and closing dates. No complete public API or
feed covering these inventories has been established.
The existing production evidence covers the linked HTML archives and PDFs.
It gives no API or feed coverage for older calls, corrections or individual
tracks. The archive remains the source of inventory and the notices supply
the application terms.

All linked pages are traversed. A publication date never closes a call.
Results-only announcements are excluded. Explicit closure and verified
application deadlines are applied after collection. A date-only deadline
includes the whole local day in Europe/Zagreb. Explicit closing times use
the stated zone or the university's local time. A fixed attendance or
mobility period can establish that an offer has ended. The Rectorate's
application window uses its cited Gazette date and stated number of days.
Announcements of future calls and information sessions are excluded.
Croatian and English application clauses supply dates. A combined notice
with two alternative closings and a shared year uses the later closing.
Named editions, academic cycles and delivery periods can end an offer
without supplying an application deadline. Undated catalogue programmes
remain eligible. The shared writer uses Europe/Zagreb and retains previously
published expired records for six calendar months from their real deadline.
Corrected elapsed deadlines are sent with the prior ID and expired status.

IDs follow the existing source hash namespace. Programme names, vacancy
anchors, scholarship categories and applicant tracks distinguish offers at
shared URLs. Unique URL and title matches preserve established IDs when a
key changes. Creation and first-seen timestamps survive refreshes. Only
changed content advances the update time. Each complete refresh advances
last-seen and last-checked timestamps.

## Access

The first request reads robots.txt. The advertised YouthOppsBot identity,
current rules, publisher timing and any active wait apply to every physical
request, including redirects and retries. The default is five starts per
rolling minute, at least 12.2 seconds after completion and 30 seconds from
an inventory response to the next inventory request. A refusal stops the
run. Transient errors receive one paced retry. Timing persists independently
of publication through the source's operational timing backup and metadata.

## Document review and handoff

The inventory job collects public listings and notices. A second serialized
job reads the necessary linked university PDFs, checks the terms and formats
the result. The inventory handoff contains only derived records and document
references for the same run and attempt. Rerun all jobs together. The final
writer uses a separate publication payload. Operational timing backups use
distinct names per stage and are restored alongside metadata before access.

PDF extraction uses pypdf. Only verified terms are applied to the affected
offer. An ended call or a notice with complete application terms may need
no PDF. Documents with amendments are checked separately. A missing or
unreadable required document fails collection and preserves the prior pair.
Linked amendments are checked even when the parent period has ended.
Unavailable resources are logged while independent requests continue.
Changing pagination receives one full rescan of the affected archive.
Unresolved inventory gaps fail the refresh and preserve the prior pair.
