# ETH Zürich Student Summer Research Fellowship

The [application page](https://inf.ethz.ch/studies/summer-research-fellowship/how-to-apply.html)
covers the annual cohort for ETH Zürich's Department of Computer Science.
The December 2026 host check found one page with no pagination, archive,
overlapping calls or advertised fellowship API or feed. The page advertises
navigation JSON, site statistics and a sitemap. The application details are
in the visible HTML. The [programme](https://inf.ethz.ch/studies/summer-research-fellowship.html)
and [FAQ](https://inf.ethz.ch/studies/summer-research-fellowship/faqs.html)
provide applicant context. SiROP handles submissions.

The collector checks robots and indexing directives, then reconciles the
application labels, term, funding and eligibility. It uses the programme
year for the ID and converts CET or CEST to UTC using Europe/Zurich.
The 2027 intake closed on 16 December 2026 at 13:00 CET. A closure without
a dated period needs a matching expired cohort. Each dated window belongs
to the first programme term after its cutoff. An older closure can remain
on the page alongside a new complete intake. If only the undated closure
remains, the earlier cohort must have expired before the new window opens.
Metadata retains that cutoff for later refreshes. Separate application notices
must agree with the current dates. Ambiguous dates or competing calls fail
the refresh. ETH provides the attribution and original application link.
On successful refreshes the shared writer keeps previously published cohorts
as expired for six calendar months after their closing instant. A renewed
call takes precedence. The reported count includes retained cohorts.
The summary uses derived facts. Nationality and enrolment restrictions in
the FAQ remain outside the country mapping.

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ch-eth-zurich-summer-research-fellowship.yml)
runs daily at 18:41 UTC. The publisher queue serializes requests. The
collector restores timing from the workflow and source metadata, with
minimum gaps of 12.2 seconds per request and 30 seconds between inventory
requests. The Action saves timing before creating the publication token.
It publishes the source pair atomically on success. A failure retains the
previous data and success time and reports the failure in metadata when
a successful pair exists. Only the derived result and timing are handed
between steps. The backup contains timing alone.

For an authorized local check, use `get_data(Publisher())` after applying
any active timing. Pass the response to `extract_facts` and the facts to
`format_records` with the previous pair and current UTC time. Keep page
content in memory and coordinate the publisher queue before collection.
