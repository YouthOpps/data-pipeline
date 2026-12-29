# Charles University funding

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-cz-charles-university.yml)
runs daily at 00:42 UTC. It collects official English-language Charles
University funding programmes, including student mobility and the linked
faculty awards. Records retain the publisher's name and programme link.

## Coverage

The [scholarship hub](https://cuni.cz/UKEN-1617.html) and
[Mobility Fund](https://cuni.cz/UKEN-927.html) lead to separate programme
pages. The reviewed pages advertised no complete funding API, feed or
paginated archive. The FSV language alternate repeats its programme. Use
the official HTML programme cards, tables and detail links, plus the
German monthly notice in DOCX. The lists fit on individual pages. The
collector follows the current MFF award links once per destination and
keeps separate Bachelor’s and Master’s tracks.

The inventory includes the international programmes and foundations,
Japanese awards, Erasmus grants and destination tables, Carolina bursaries,
Václav Havel, German partner mobility and MFF and FSV funding. Repeated
Japanese, Havel and Visegrad references share one programme identity.
University pages supply the facts for external awards. Directories,
external information cards, generic fee advice, application forms, services
and reporting instructions are outside this scope. The STARS programme uses
the central university description because its linked site required bot
verification. POINT ended and the Mobility Fund replaced it.

The UJOP robots HTTP 400 was documented by 8 October 2026. The earlier
workflow omitted that origin. On 28 December 2026 both robots and the
[Ambassador Scholarship](https://ujop.cuni.cz/UJOPEN-459.html) returned
HTTP 200. The scholarship covers half of foundation tuition for students
from selected countries. The linked country PDF returned HTTP 200 and
listed 91 entries across two pages on 28 December 2026. The collector
includes the current link in the record evidence and leaves country codes
empty because the workflow has no PDF reader.
The 2027/28 application deadline is 31 December 2026.

The [German page](https://cuni.cz/UKEN-2396.html) describes an open
monthly call, but the linked notice gives 8 December 2025 for both
applicant groups. The five expired routes were absent from the snapshot.
The semester
publication milestone and Saarland stay dates leave five undated routes.
The Mobility Fund's autumn deadline passed on 30 October 2026. The
planned spring opening in April 2027 has no confirmed application deadline.
The five MFF awards and FSV UK SCHOLARS close on 30 April 2027.

## Refresh

Each publisher origin gets a robots check. All origins, redirects and
retries share a minimum 12.2-second gap after completion and 30 seconds
between inventory requests. Longer publisher delays take precedence.
The Action restores timing from the source metadata and trusted main
workflow timing artifact. It saves timing before creating the publication
token. The artifact contains only operational timing.

Calendar deadlines remain eligible through the closing day in Europe/Prague.
Mobility Fund clocks use the stated zone, or Prague time when unspecified.
On a complete refresh, previously published calls with elapsed deadlines
remain visible as expired for six calendar months after closing. A current
renewal takes precedence. The published count includes retained calls.
Erasmus summaries direct readers to the current grant and travel tables.
Missing dates stay unknown unless the publisher specifies rolling access.
Stable programme keys retain first-seen and creation times. Annual awards
include the cycle in their identity. Identical records retain their update
time while observation timestamps advance.

The Action writes the source pair atomically on success. A partial scan
or refusal keeps the prior data and success time and reports failure in
metadata when a prior pair exists. The first failure leaves the source absent.
