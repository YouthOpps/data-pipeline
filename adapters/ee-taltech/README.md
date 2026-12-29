# TalTech Development Fund scholarships

The [Fund](https://taltech.ee/arengufond) publishes Estonian seasonal
competitions. The collector reads the [official sitemap index](https://taltech.ee/sitemap-index.xml),
its page sitemap and the Fund overview to locate all listed seasonal pages.
It reads every season, including older special competitions. The bare
`/arengufond/stipendiumid` path redirects to a search-again page.

The [robots policy](https://taltech.ee/robots.txt) permits these pages and
disallows `/api/*`. The sitemap supplies links. The server-rendered
accordions provide award descriptions, applicant tracks, dates and statutes.
No complete public feed was identified. The collector excludes FAQs,
application examples, news, ceremonies and unrelated university aid.
It retains the original award statute and additional PDF links as evidence.
It does not download PDFs or submit applications.

The season heading and normalized primary statute URL determine the existing
ID. Shared cards retain the section labels and all publisher anchors.
Explicit citizenship requirements determine eligibility. The source retains
its TalTech Development Fund display name and university attribution.

Individual deadlines take precedence over section and regular competition
dates. Calendar dates run through the end of the day in Europe/Tallinn.
Special awards without a stated deadline remain unknown. Dates in the
special competition's accounting rules do not set a closing date.
For explicit closures, the collector keeps the published award and uses
the current deadline or the prior deadline if the date disappeared.
Unseen closures and undated withdrawals are excluded. The shared writer
retains expired awards for six calendar months after their deadline.
A renewed award takes precedence. The autumn 2026
Golubjatnikov section gives 10 December at 23:59, later than the overview's
2 December. The spring 2027 calendar alone does not establish an award.

The ordinary Action runs at **18:28 UTC** with manual dispatch and scoped
main pushes. It uses YouthOppsBot, checks robots before content and observes
publisher limits, including at least 12.2 seconds after each response and
30 seconds between inventory requests. A local failure leaves the other
discovery route and known seasons available for scanning. An empty sitemap
location or malformed overview URL leaves coverage uncertain. The collector
scans the remaining links before reporting the gap. Identical awards for
the same season and statute share one record with combined evidence.
Conflicting awards and missing required pages, including HTTP 404 or 410,
leave the inventory incomplete. Refusals,
challenges and cooldowns beyond the run window stop collection.
The timing backup precedes token
creation. A complete refresh atomically replaces the source pair. Incomplete
scans preserve the previous records and success timestamp. Unchanged awards
retain their creation, first-seen and update timestamps. The publication log
reports the confirmed record count, including retained expiries.

For an authorized host check, use `Client`, `check_access`, `check_robots`,
`get_data` and `format_records` from the repository root with the current
publisher timing and previous records. Coordinate with the Action queue.
Publication runs only in the ordinary Action.
