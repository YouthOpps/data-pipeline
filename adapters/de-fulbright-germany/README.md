# Fulbright Germany

[Issue #56](https://github.com/YouthOpps/data-pipeline/issues/56) covers the
[university and HAW study scholarship](https://www.fulbright.de/stipendien/programm/studienstipendium-uni-und-haw).
The [German grants overview](https://www.fulbright.de/stipendien/stipendien-fuer-deutsche-im-ueberblick)
lists separate awards and a scholarship options card. Network universities
and Free Mover are choices within one application. Summer programmes, travel
grants, other awards and news fall outside this source.

Neither page advertised an API or feed for the scholarship. The overview
omits the original detail record. The detail page embeds the complete
programme in Nuxt JSON, including the German teaser, application flag,
window and application sections. There is no pagination. The adapter reads
the detail component and checks its canonical path, ignoring related cards.
The German application text distinguishes a passed deadline from a missing
date. An announcement season alone gives no deadline.

For 2027/28, Fulbright Germany describes full-time master's-level study
in the US for four or nine months, with German citizenship required.
The application window ran from 12 May to 31 August 2026. The publisher
confirms closure and expects to announce the next round in spring 2027.
The two open summer programmes on the overview have their own deadlines.

Date-only deadlines run through the local day in Europe/Berlin. An explicit
application clock uses the local offset. The shared writer keeps a previously
published call marked expired until six calendar months after its deadline.
An explicit closure can mark it expired earlier. If the end disappears,
the adapter keeps the published facts and deadline only when the exact
application start matches the start saved in the source metadata. A missing
or different start cannot establish that the closure belongs to that round.
A renewal replaces the expired record under the same URL-based ID.
Metadata preserves the original
observation dates across reopening. Unchanged content keeps its update time.

The ordinary Action runs at 19:25 UTC daily. It checks robots for
YouthOppsBot and applicable legacy rules, then collects anonymously.
The publisher budget allows at least 12.2 seconds after each response
and 30 seconds between inventory requests. The workflow restores timing
from its own main runs and source metadata, saves timing before token
creation, then publishes through the shared data-source writer. A failed
or blocked refresh preserves the last successful data and success time.
