# Dell US early-career vacancies

[Careers](https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers)
uses Oracle HCM's public `recruitingCEJobRequisitions` finder for site
`CX_1001`. The unfiltered inventory covers titles beyond the earlier
`intern` and `graduate` searches. It supplies requisition IDs, dates and
primary locations directly. No complete feed was established. The public
job link uses the same requisition ID as the careers site.

The collector checks the site, filters, count, offset and page length for
each 24-row page. On any total change it discards earlier pages, finishes
the current range and fills gaps from the start. This includes a return to
the original count, as in [run 52355588633](https://github.com/YouthOpps/data-pipeline/actions/runs/52355588633)
where 649 fell to 648 at offset 168 and rose to 649 at 552. Missing pages
and unreadable compressed pages are retried with normal pacing. Identical
rows count once. Conflicting rows or a short distinct count trigger a fresh
scan because the order may have changed. After three passes, unresolved gaps
fail publication. Logs report offsets and reasons without query strings.
When the catalog has no eligible jobs, both keyword searches must finish
and confirm zero. An exhausted search leaves a gap while the other proceeds
subject to the same access and timing rules.
The API supplies the required fields directly. A change that preserves both
the count and ID uniqueness can still escape detection between requests.

The December 28, 2026 host check reconciled 644 distinct IDs in 27 pages.
All 205 unique keyword results were present (194 intern, 15 graduate,
four shared). Both US co-ops appeared in the intern results. The broader
search found no additional qualifying US titles. These observations describe
one collection and do not constrain later counts.

## Scope and dates

Include US primary locations with explicit internship or co-op titles, or
graduate, new-grad, recent-grad or entry-level roles. Exclude senior
graduate roles, program owners, pools and explicit closures. A general
early-career label or sales academy name alone does not establish a graduate
opening. A US location does not establish work authorization.

Keep `dell-<requisition ID>`, original creation and first-seen times, and
the last material update time. Refresh the last-seen and last-checked times.
An older publication date does not imply expiry. A missing closing date
remains unknown. Use explicit closing instants in UTC. Dell has not supplied
a verified timezone for date-only closures, so those require review before
replacing the previous records.

For an explicit closure, match the prior requisition, role title and category.
Use Dell's closing instant or the prior deadline if Dell removed it. Keep
the published facts and last-seen time, and refresh the check time. Exclude
undated withdrawals. A reopened vacancy takes priority over expired history.

Exclude elapsed deadlines from active results. When a published requisition
gains a new or corrected elapsed deadline, send its previous record as
expired with that instant and preserve its last-seen time. Shared publication
handles retention for six calendar months from the deadline and removal
afterward. Never add previously unpublished expired vacancies.

## Daily workflow

The ordinary Action runs at 07:47 UTC in the
`youthopps-dell-careers-publisher-v1` queue. It checks robots first and
applies the rules to each URL. Keep at least 12.2 seconds after each response
and 30 seconds between inventory requests, plus stronger publisher limits.
The workflow restores timing from its main-branch backup and source metadata.
It saves timing before requesting the publication token.

Only a complete run replaces the data and metadata together. A failed or
blocked run preserves the last good data and updates existing metadata when
publication is available. The first failure leaves an absent pair absent.
