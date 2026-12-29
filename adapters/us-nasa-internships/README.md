# NASA internship programmes

The daily [workflow](../../.github/workflows/fetch-us-nasa-internships.yml)
runs at 06:11 UTC. Its main-branch push and manual runs share the same
publisher queue. Run from the repository root with PYTHONPATH set there.

## Scope and evidence

The [programme overview](https://www.nasa.gov/learning-resources/internship-programs/)
and [Pathways page](https://www.nasa.gov/careers/pathways/) advertise
WordPress JSON topics 163152 and 261145. Each represents one complete
document. The general NASA RSS feed covers news. The public topic API
includes the original publication time, programme comparison, application
links and calendar in rendered content. The collector reads the comparison
table and programme sections inside that content. Neither topic paginates.

The standing overview covers OSTEM projects via NASA STEM Gateway and
Pathways internships via USA Jobs. Individual vacancies on those systems,
news, webinars and registration dates are outside this source's scope.
NASA's 28 December 2026 calendar listed Summer and Fall 2027 OSTEM deadlines.
Pathways expected to post summer dates and positions in spring 2027.

The summary reports upcoming application deadlines with NASA's stated
offsets. Date-only deadlines remain through the end of the day worldwide
when the publisher gives no timezone. The overview keeps a null deadline
and unknown status because the two programmes have separate windows.
The shared writer uses UTC−12 for date-only deadlines without a stated zone
and retains previously published records with elapsed deadlines for six
calendar months. Individual windows in the summary never expire the overview.
NASA is credited through the original links and US publisher attribution.

## Refresh

The collector checks robots before reading the topics. Requests use the
YouthOpps bot, at least 12.2 seconds after completion, a 30-second inventory
gap when applicable, and stronger publisher timing. The workflow saves
timing before requesting a publication token. Collection restores the
strongest available timing from the main workflow backup and source metadata.
Transient request and response read failures get one paced retry. A local
topic failure leaves the other permitted topic scannable. Both documents are
required for publication. Refusals and challenges stop collection, and
publisher cooldowns apply to every request.

The publisher preserves the canonical ID, creation and first-seen dates.
It advances the check and sighting timestamps and changes the update time
only when content changes. A failed or blocked refresh retains the last
successful records and updates failure metadata for an existing pair.
