# Study in Czechia

The [DZS scholarship catalogue](https://studyin.gov.cz/scholarships/) covers
incoming, outgoing and compatriot opportunities. The public listing advertises
AJAX navigation with HTML fragments in JSON. No complete public API, RSS or Atom
feed, bulk file or embedded programme inventory was advertised on the inspected
catalogue page. The listing gives countries and programme types. Eligibility,
funding and dates require the linked details.

The collector follows the three scope controls and each advertised next page.
It reconciles the distinct programme IDs against the live totals and checks
terminal navigation. Each programme gets one English detail request. When
description, audience or calendar information is missing, it follows the
advertised Czech counterpart with the same programme ID. Only the two official
portals are used. External documents and provider sites remain outside the
collection. The source credits DZS and links to the original programme and
calendar. Eligibility and funding excerpts are necessarily incomplete.

The collector counts matching duplicate cards once. Invalid cards and
conflicting facts leave the scan incomplete while later cards, advertised
pages, independent scopes and known permitted details continue. Only HTTP
410 at the primary detail URL marks a removal. A 410 at a different redirect
target leaves the detail unresolved.
Missing required pages, including HTTP 404 and unavailable Czech counterparts,
prevent publication of a partial catalogue.

All annual calls are considered. The collector reads labelled Czech placement
terms in paragraphs and lists, plus explicit application dates in both languages.
Where a placement deadline is earlier than the portal closing, the earlier
cutoff applies. Multiple rounds retain their evidence. Rolling applications and
month-only windows keep their source wording without an invented closing day.
A programme overview can describe a fee-paying course without a verified
scholarship. The summary distinguishes the stated tuition from funding.

A current call takes precedence over future
and historical rounds. Missing dates remain unknown. Date-only closings include
the publisher's full Prague calendar day. Explicit placement periods and
application dates have separate meanings. A completed placement with no later
or flexible term is excluded even if the general submission window continues.
Explicit citizenship restrictions are distinguished from host locations.
Programmes without substantive terms are omitted. Each nomination channel is
assessed before equivalent channels are combined. Programme IDs retain the
existing SHA-256 prefix of the source and programme number. Refreshes preserve
first-seen and creation times and update the change timestamp only for changed
content. For previously published programmes missing from the December
snapshot, the first publication in data-source revision `8fdc9162` supplies
missing identity dates. Current timestamps take precedence. This fallback
does not determine which programmes are collected or published.

The ordinary Action runs at 02:17 UTC and shares the DZS publisher queue.
Both portals use the same pace, including robots, retries and redirects.
Each origin's robots policy is checked before use. A missing file (404 or 410)
permits access. Refusals and challenges stop the affected run. The budget
allows five starts per rolling minute, at least 12.2 seconds after completion
and at least 30 seconds between inventory pages. Stronger timing and active
cooldowns apply. The Action reads both sources' timing metadata at one immutable
head and restores their main workflow timing backups. It saves only its own
operating timing before authenticating publication.

Collection and formatting run before the publication token exists. A complete
inventory updates the source pair atomically. Previously published programmes
with elapsed deadlines remain marked as expired through the end of the Prague
calendar day six months after the deadline, even if they leave the catalogue.
For early closures, the last published deadline applies if the portal removes it.
Renewed calls take precedence. The published count includes retained records.
A failed or blocked collection retains the last successful data and
success timestamp. A first failure leaves the source absent. The Action reports
the failure after recording available metadata.
