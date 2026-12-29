# Study in Slovakia

The ordinary workflow runs at 09:52 UTC. It shares the
`youthopps-saia-publisher-v1` queue and timing with the National Scholarship
Programme. It restores current waits from both sources at one data-source
revision and both main workflow timing backups. It saves timing before
requesting publication credentials.

Until NSP migrates, the catalogue also reads any available authenticated
legacy timing from recent NSP main runs and exports the current attempt's
legacy pacing envelope. Missing history adds no startup requirement.
The older format cannot express a separate active quota or inventory wait,
so its global hold covers both. These backups contain operational timing,
not programme data. Remove this bridge when both workflows use the shared
timing format. NSP remains paused pending its own access and migration
review.

## Collection

The English incoming and Slovak outgoing SAIA catalogues have separate
public inventories. No complete public API, feed or structured export was
identified. The English All submission retained a pager in the host check.
Both catalogues use the publisher's ordinary ASP.NET page controls and
current navigation fields. Each distinct programme detail is read once.
The scope covers the two catalogues only. The supplementary destination
rate table returned a robots refusal. The collector does not visit that
origin or the refused SAIA and NSP origins. It reports variable support
from the outgoing programme details without unverified destination amounts.
The separate NSP source remains blocked. Its records do not supply facts
for this catalogue.

The host pass found 96 English entries on ten pages and 267 Slovak entries
on 27 pages. These are observations. The collector follows the next native
postback even when a programme repeats. Identical cards share one detail
request. Conflicting cards and IDs shared across catalogues leave the
numeric reconciliation ambiguous. The collector reads both catalogues'
permitted details before reporting that gap. It preserves the hash of the
source slug and original detail URL for identity. Host countries come from destination
evidence. The home-country filter alone does not establish citizenship.

A recoverable inventory failure leaves the other catalogue and known
detail links available for scanning within the shared timing limits.
Interrupted response reads get one paced retry. A direct HTTP 410 on
a programme detail confirms removal. Previously published entries with
a known deadline are then marked expired even before that deadline.
Unresolved inventory or detail gaps prevent publication of a replacement
dataset. A refusal or challenge stops requests to that origin for the
current run. The other origin can continue within the shared budget.

On 29 December 2026 the scheduled scan received HTTP 403 on the Slovak
postback after 16 pages. The response gave no challenge or retry header.
The Slovak inventory now waits at least 45 seconds after the preceding
inventory response, up from 30 seconds. The source saves this minimum
with its timing backups and honors longer shared waits. The quota remains
unknown.

The last reviewed SAIA noncommercial reuse terms, clause 5, require
attribution to **SAIA, n. o. – www.saia.sk** and the UTC time copied. Public
programme facts carry both. A current policy recheck was unavailable. The
collector uses YouthOppsBot and checks robots on each catalogue. It refuses
cross-origin redirects. Each new run starts with fresh robots checks.

## Publication

Only the ordinary Action writes the source pair. A partial scan preserves
previous records and success time. Before first success, a failed run
leaves the pair absent. The publisher timing backup contains only timing.
Explicit closings use the stated instant. Date-only deadlines run through
the end of the day in UTC−12 because the catalogues cover multiple
destinations without a verified common closing zone. A yearless date
cannot establish expiry. A standing programme is not evidence that
applications are open.

After a complete scan, the shared writer retains previously published
programmes as expired for six calendar months after their deadline,
including missing entries with a known elapsed deadline. A current
renewal takes precedence. The published count includes retained records.


## Catalogue reconciliation

The 28 December 2026 host scan read 363 detail pages. The two catalogue
robots requests returned 404. The English and Slovak inventories yielded
96 and 267 unique programmes respectively. Programme 725 disappeared
relative to the historic inventory. Titles 211 and 212 changed.

The formatter reconciles 12 pairs using programme names and applicant
evidence. The three Visegrad menus refer to 15 specific schemes. Entry
835 is a directory of university offers. The current pass excluded 12
entries with elapsed application dates. It retained 335 records, including 45
dated 2027 applications. No programme was marked open solely from a
future date. Differences between translations leave uncertain dates unset.

The six NSP catalogue entries are separate programmes. Incoming entries
296, 298 and 299 cover students, doctoral candidates and academic staff.
Outgoing entries 295, 300 and 682 cover graduate study, doctoral study
and postdoctoral research. Their descriptions require permanent residence
in Slovakia, while the eligibility lists admit Slovak citizens regardless
of residence. The summaries preserve this conflict. The catalogue
describes variable living costs and separate travel support. It provides
recurring April and October dates without a call year.


The expired entries were 168 (25 February), 631 (12 May), 336, 337, 339,
340 and 771 (22 June), 778 (31 July at 23:59 CEST), 167 (15 September)
and 48, 414 and 469 (27 November), all in 2026. Entry 167 also states that
the programme will be suspended after its final deadline. The formatter
uses the elapsed closing date. The 2025 closing in 686 conflicts with the
yearless 663 description, so the shared programme remains undated.
