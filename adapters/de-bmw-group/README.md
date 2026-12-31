# BMW Group public youth vacancies

The [global Jobfinder](https://www.bmwgroup.jobs/en.html) advertises a
public table route through its jobfinder configuration. The site uses
`filterSearch`, `rowIndex` and `blockCount` for continuation.
The [sitemap](https://www.bmwgroup.jobs/sitemap.xml) includes vacancy
links but lacks the career classifications and location facets required
for the youth selection. No complete public API or feed was established.
The table supplies the basic facts and original links without fetching
individual job descriptions. The December 28 host check found all
671 filtered IDs among 847 sitemap vacancy links. The other 176 links
were outside the filtered inventory.

The global filters cover Apprenticeship, Internship, Recent Graduate and
Talent Programs. General careers are outside the selection. Working
students and dual study roles follow BMW's classification. Each pass reads
all 50-row pages, including older postings. A truncated response gets the
existing paced retry. If a page fails or the total changes, the pass
continues through the largest advertised extent within the run budget.
Identical rows count once. Missing pages, conflicting facts or inconsistent
counts invalidate that pass. A fresh pass starts at offset zero. Publication
requires two consecutive complete passes with matching native IDs and facts
within four passes. An empty result requires an explicit zero total and no
rows on both matching passes.

The stable ID is `de-bmw-group-<native ID>`. The index attributes each
listing to BMW Group and links to the original vacancy. Only an unambiguous
country in the publisher's location facets qualifies for a destination.
For US rows with a state suffix, the city must match a unique US facet.
For example, BMW lists Spartanburg under US and uses Spartanburg, SC
in the table.
The publisher is German. Applicant citizenship, deadlines and application
status remain unknown where the listing supplies no evidence. Posting
dates are calendar dates with no inferred timezone or expiry.
The table gives no closing dates or closing timezone. On a complete
refresh, the shared writer uses UTC−12 for date-only deadlines and
retains previously published vacancies with elapsed deadlines as expired
for six calendar months after expiry. Missing vacancies without deadlines
drop out of the index.

For [#1258](https://github.com/YouthOpps/data-pipeline/issues/1258), the
first successful publication checks surviving records against the December
14 snapshot. This was the last publication before the returning vacancy
disappeared and excludes the earlier intake that ended on December 12.
The shared provenance check requires matching source, ID, URL and title.
Only earlier creation and first-seen timestamps carry forward. The metadata
field `provenance_revision` records completion across subsequent outcomes
so routine runs skip the historical read.

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-de-bmw-group.yml)
runs daily at 18:05 UTC under `youthopps-bmw-group-publisher-v1`.
It checks robots before collection and applies the same publisher budget
to redirects and retries. The minimum gaps after completion are 12.2
seconds for requests and 30 seconds between inventory requests. Longer
publisher waits prevail. The workflow retains timing before obtaining
publication credentials. A failed or blocked scan preserves last-good
records and success time. A first failure creates no source pair.
