# University of Vienna Non-EU student exchange

The [International Office programme](https://international.univie.ac.at/en/study-abroad-with-erasmus-and-co/non-eu-student-exchange-program)
links to Mobility Online for outgoing students. The programme lists bachelor's,
master's and diploma students. Bachelor's and diploma applicants must reach
their third semester and complete STEOP. Remaining places cover the summer
semester. Funding depends on selection and budget.

The programme advertises language alternatives and breadcrumb JSON-LD.
The regional forms and result pages expose no complete API or feed for
allocations. The HTML tables include the partner, field, teaching language,
place counts and application indicators. DataTables paginates locally.
The collector follows the regional links, checks every advertised year
and reconciles the complete table against the form's count for that year.
If a year, row or detail fails, the collector finishes other known years
and readable Ottawa agreements before reporting incomplete coverage.
Repeated links to the same agreement count once. Refusals, challenges
and publisher delays beyond the run budget stop collection immediately.

The 28 December 2026 host check matched the following counts.

| Region | 2026/2027 | 2027/2028 | Excluded | Retained |
| --- | ---: | ---: | ---: | ---: |
| Africa and Asia | 31 | 31 | 62 | 0 |
| Australia, Canada and USA | 23 | 23 | 46 | 0 |
| Latin America | 6 | 6 | 6 | 6 |
| Remaining places | 32 | — | 32 | 0 |

The 146 excluded rows each reported applications unavailable and a past
period. The six retained Latin America allocations showed a future period
from 1 January to 2 February 2027. The portal gives no timezone for those
times. The records keep a null deadline and unknown status. A positive
availability indicator and free places give open status.

For a previously published allocation, an unavailable application with a
past period supplies the closing date. Explicit closure confirms a single
application period even before it ends. If the period disappears, the
collector uses the deadline already published for that ID. The portal
gives no timezone, so the closing day ends in UTC−12. The shared writer
retains expired records for six calendar months after that date.
Undated withdrawals and
previously unseen expiries are excluded.

The ID uses the source, programme, academic year, partner and field.
Ottawa agreements also use the study-cycle and duration signature from
the public detail page. The five agreements checked distinguished Bachelor
from Bachelor/Master semester places. Links use public partner filters.
The [imprint](https://international.univie.ac.at/en/imprint) permits
attributed noncommercial copying. Records credit University of Vienna.

The ordinary Action runs daily at 15:48 UTC, on scoped main pushes and
on manual dispatch. The two origins share a 12.2-second request floor and
a 30-second inventory floor after completion. The bot checks robots on
each origin and honors stronger delays and cooldowns. The workflow saves
timing before requesting a publication token. Failed or blocked scans
preserve the previous data and success time. A first failure leaves the
source absent. Complete refreshes retain original creation and first-seen
times and advance the update time only on a content change.
