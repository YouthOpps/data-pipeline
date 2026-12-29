# CERN Summer Studentship

[CERN Careers](https://careers.cern/programmes/summer-studentship/) lists
the general and computing-focused openlab programmes. The programme page
supplies the official references, titles and detail links. The details
supply the application window, eligibility, start date and allowance.

The December 28, 2026 host check found no vacancy items in the advertised
[RSS feed](https://careers.cern/feed/). The advertised oEmbed endpoints
describe the page. No complete vacancy API, embedded job dataset or
incremental change feed was evident. The programme page supplied all
discipline cards in one response without vacancy pagination. Each refresh
reads the whole list and checks each distinct detail, including older calls.

The check found 12 general cards and four openlab cards. Both references
matched the application pages. The [general call](https://careers.cern/jobs/cern-summer-student-programme-2026-member-and-non-member-state/)
used a 2026 slug for the 2027 cycle. The [openlab call](https://careers.cern/jobs/cern-openlab-summer-student-programme-2027/)
used its current link. Both gave January 21, 2027 at 23:59 Geneva time.
The adapter interprets the closing instant in Europe/Zurich. A missing
deadline stays unknown. On successful refreshes, the shared writer keeps
previously published calls with elapsed deadlines as expired for six
calendar months after the deadline, even if CERN removes the listing.
An explicit early closure with a confirmed deadline also marks a prior
call as expired. Current renewals take precedence. The published count
includes retained records.

The reference determines the ID. Identical cards collapse to one call.
For broken links or conflicting cards, the adapter checks the remaining
distinct permitted details and reports unresolved gaps before publication.
The adapter preserves creation and first-seen dates and advances the
update time only for changed content. CERN Careers is the attribution.
Discipline filters cannot establish country eligibility. External forms,
unrelated jobs and other programmes fall outside the source.

The [ordinary workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-cern-summer-studentships.yml)
runs daily at 08:41 UTC in the CERN Careers queue. It checks robots for
the actual bot and targets, including redirects. Requests wait at least
12.2 seconds after completion, with 30 seconds between inventory requests.
Publisher delays and active quotas take precedence. The workflow saves
timing before acquiring a publication token.

The workflow publishes the source pair atomically on success. A partial
scan or access refusal preserves the last good records and success time.
If an earlier successful pair exists, failure updates only its metadata.
An empty inventory requires explicit closure evidence. The filter's
generic no-results message also appears alongside active calls.
