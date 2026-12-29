# Study in Denmark

The [daily Action](../../.github/workflows/fetch-dk-study-in-denmark.yml)
runs at 08:47 UTC, on relevant main pushes and by manual dispatch.
It uses one serialized Python 3.12 job with no paid dependencies.

1. [HTTP access](../../common/http_access.py) opens
   [robots.txt](https://studyindenmark.dk/robots.txt) first as
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
2. [Robots](../../common/robots.py) checks the required public routes on each
   run. A missing file allows collection. An applicable refusal blocks it.
   Technical errors fail the run. [Pacing](../../common/rate_limit.py) honors
   server instructions and active cooldowns. Default limits are five starts
   in 60 seconds, 12.2 seconds after completion and 30 seconds between inventory
   requests. Ordinary articles do not incur the additional inventory delay.
3. [get_data](get_data.py) follows the [published sitemap](https://studyindenmark.dk/sitemap.xml.gz)
   and all advertised child maps to find relevant ministry study-option articles.
   The [scholarships directory](https://studyindenmark.dk/study-options/scholarships)
   and [PhD and research page](https://studyindenmark.dk/study-options/what-can-i-study/phd-and-research)
   remain primary sources. Read public article text in the page state or its
   rendered article sections. Do not fetch internal application endpoints.
   Named programmes can share a page. Map established names to stable tracks
   and discover other named funding sections from their headings and context.
   There is no fixed record count. Course directories, general tuition policies,
   editorial news and events do not define the funding inventory.
   Ignore unrelated article paths before checking URL syntax. Record a gap
   for malformed funding links, locations of uncertain scope, invalid child
   maps or off-origin child maps. Continue with known sibling maps and both primary
   articles. A missing map can hide additional routes. Retry each article
   returning HTTP 404, 410 or 5xx once after the other articles. When the
   client exhausts its transport attempts or an article cannot be parsed,
   continue with the remaining URLs.
   Any unresolved map or article gap fails the refresh. Access blocks,
   quota stops and exhausted request budgets stop collection immediately.
4. [Publication](publish.py) keeps the existing track-based IDs and first-seen
   times. Ministry framework overviews are not dated individual awards.
   Undated programmes without a closure notice keep an unknown status.
   An explicit closure expires a previously published programme using its
   current deadline or, if absent, its stored deadline. Exclude unseen
   closures and closures without either date. Date-only deadlines run
   through the stated day in Europe/Copenhagen.
   The writer retains previously published records as expired for six calendar
   months after an elapsed deadline, even if the listing disappears. A current
   renewal takes precedence. The Actions summary reports the stored count,
   including retained records.
   Admission deadlines, annual allocations, example salaries and academic
   periods are not award deadlines. Institutional Industrial PhD grants stay
   distinct from direct student applications. A known host never implies
   citizenship eligibility.

[main.py](main.py) runs collection and publication in separate steps so the
publication token is created only after collection. The [data-source writer](../../common/data_source.py)
updates just this source's data and metadata in a non-forced commit. A failed
or blocked refresh preserves the last successful data. Before first success,
failures are reported in Actions without publishing a source folder.

Published records retain attribution and original links with short summaries.
See the ministry's [public privacy information](https://studyindenmark.dk/privacy)
and [our crawler identity](https://youthopps.org/bot/).
