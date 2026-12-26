# Opportunities for Youth

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-opportunities-for-youth.yml)
runs on scoped main pushes, manual dispatch and daily at 15:13 UTC when
enabled. It serializes publisher runs and has a 30-minute job limit. The
workflow remains administratively paused pending [issue #203](https://github.com/YouthOpps/data-pipeline/issues/203).
A coordinated run can report the hold and update metadata without contacting
the publisher.

## Access and pacing

The [successful job](https://github.com/YouthOpps/data-pipeline/actions/runs/38721259441/job/116376106760)
finished on 15 October 2026 at 10:59:23 UTC. It read 5,366 posts across 54
pages and retained 5,266 records. The [later executing job](https://github.com/YouthOpps/data-pipeline/actions/runs/38720084089/job/116419532646)
finished at 12:24:38 UTC with HTTP 403. The log lacks the request URL and
purpose. The refusal covers the entire publisher origin, including robots.
The source checks this hold before creating the HTTP client. Missing metadata
or elapsed time cannot lift it.

Recovery requires legitimate access evidence, a reviewed change and proof
that a complete crawl fits the job. The historical workload needed one robots
request, one category page, 54 post pages and one canonical article. At least
56 gaps of 30 seconds consume 28 minutes, plus 60 seconds of startup quiet,
before responses and publication. This exceeds the 25-minute collection
budget. There is no established complete alternative. The ten-item RSS feed cannot
cover older calls, edits and removals.

Once access is resolved, the common client will fetch HTTPS robots.txt once
and apply the applicable rules to every target, including queries and redirects.
The publisher interval is at least 30 seconds after each physical response,
including redirects and retries. Stronger delays and active cooldowns take
precedence. The first request also observes a 60-second startup interval.
HTTP 429 stops collection, doubles the interval and imposes at
least 30 minutes of cooldown, doubling on repeated throttling. The metadata
keeps the interval, strike count and next permitted time. The historical
request headers are unavailable. The collection budget reserves five minutes
for publication and rejects any incomplete crawl.

## Archive and opportunity evidence

The publisher advertised its [WordPress API](https://opportunitiesforyouth.org/wp-json/)
in October 2026. The collector reads all categories and all public posts,
100 per page, with posts ordered by ascending native ID. Both inventories
must have consistent WordPress totals, complete pages and unique IDs. Edits
that preserve counts can occur during a crawl.

The collector requires participation evidence in the rendered post. For an
empty API body it checks the matching canonical article and excludes sharing
widgets, menus and the appended newsletter. Missing article structure fails
the scan. A confirmed empty body, editorial guidance without an actual call,
material multi-call roundups and posts without participation evidence are
excluded. A separate application link is optional. Degree tags require funding
evidence for scholarship classification. Geographic tags do not establish
host or eligible countries.

## Publication

The publisher's GMT post date supplies the UTC publication timestamp. A
single clear deadline label supplies a calendar date or an explicit zoned
instant. The website's UTC−12 boundary keeps unzoned dates through the last
possible end of that day. Unclear deadlines stay unknown. Publication age
does not determine expiry. Only the publisher's label is used in the summary.
The source links to the original article and credits Opportunities for Youth.

A complete scan replaces the source pair atomically, including a verified
empty result. IDs use `opportunities-for-youth-<post ID>`. Prior colon IDs
are recognized only on snapshot reads. Matching records retain creation and
first-seen timestamps. A blocked or failed attempt writes only metadata for
an existing successful pair, preserving the previous success and check times.
The Action exits unsuccessfully and reports the reason. The held snapshot
has 5,266 records at blob `349342845a1443b6f4a0d1ab380a3229028f5617`.
