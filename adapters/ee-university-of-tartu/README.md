# University of Tartu mobility calls

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ee-university-of-tartu.yml)
runs daily at 12:02 UTC. Manual runs and source changes use the same publisher
queue. The collection step restores operating timing from the main workflow
and source metadata, checks robots and reads the public calendar. The timing
backup precedes token creation. Publication uses the existing source pair.

The [open calls](https://ut.ee/en/open-calls) page lists current and upcoming
rounds in two tables on one page. Its alternate links identify language
versions. Its JSON-LD describes the page and the Drupal JSON holds settings.
The advertised sitemap identifies pages. No complete public API or feed was
verified for both tables, including grouped applications and partner panels.
The table links identify the programmes and the current partner destinations.
The collector reads each distinct UT destination once and resolves the linked
[partner panels](https://ut.ee/en/competitions-ut-partner-universities).
ENLIGHT notices expand to individual course URLs when listed. External
destinations and SoleMOVE applications are outside collection scope.

Only listed rounds qualify. The evergreen scholarship directory and unlisted
historical panels are excluded. Partner identities use the university and year
with the panel URL as a spelling alias. Programme identities use the link set
and year. Course identities use the course URL. Upcoming applications retain
unknown status and month-only announcements have no exact deadline. Date-only
deadlines include the closing day in Europe/Tallinn. After a complete refresh,
previously published calls with elapsed deadlines remain marked as expired
through the day six calendar months after their deadline. Renewed calls use
the current listing. The published count includes retained calls.
Records retain University of Tartu attribution, audience, support, first
observation and creation dates.
Unchanged records advance only their check and observation times.

Every physical request uses YouthOppsBot and the same HTTPS publisher budget.
The minimum gaps are 12.2 seconds after responses and 30 seconds between
inventory pages. Stronger publisher delays, quotas and backoff take priority.
The first HTTP 429 ends the pass after checking for a refusal. The next
ordinary run observes the increased gaps and retained cooldown.
An explicit refusal stops collection and carries forward in operating timing
and source metadata. Missing required evidence preserves the previous
data and success time. A first failure leaves the source absent.
