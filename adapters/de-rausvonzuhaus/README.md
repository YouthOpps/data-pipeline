# Eurodesk Deutschland Last Minute Markt

The [public listing](https://www.rausvonzuhaus.de/lastminute) supplies
vacancy cards for volunteering, exchanges, vocational training, student
internships and travel scholarships. The publisher's [imprint](https://www.rausvonzuhaus.de/impressum)
allows attributed partial reuse for youth information. Each record links
to the original vacancy and credits Eurodesk Deutschland / IJAB. Use factual
summaries without images or third-party descriptions.

No complete official API, RSS or Atom feed has been established. The
listing provides the necessary fields in one response, including older
calls. A sitemap of links would require additional detail requests.
Read every card and require a complete document and numeric detail IDs.
Count identical cards once. Report conflicting cards by vacancy ID and
finish scanning known permitted pages before failing the refresh.
A missing inventory fails the refresh. A complete inventory with
only expired calls can publish an empty list. The listing offers no
verified descending deadline order covering undated cards and renewals.
Scan all permitted pages, including pages with only expired calls.
After a local page failure, scan the remaining known listing pages.
Retry connection failures, HTTP 408 and transient server errors once
with normal pacing. A missing or unreadable listing page still fails
the refresh. Detail links identify cards and are never fetched.

Use the publisher's programme and country labels. Host country alone
does not establish applicant nationality. Preserve the reported project
dates and application deadline independently. A deadline after the
project start remains valid. Flag contradictory dates for confirmation,
leave reversed intervals unset and retain the original text as evidence.
A date-only deadline runs through the end of the publisher's day in
Europe/Berlin. Keep unknown deadlines. The shared writer excludes new
vacancies due today or within the next three calendar days. Existing
vacancies remain eligible through their deadline. Remove elapsed dates
and explicit closures immediately, including after a failed refresh.
A complete inventory removes withdrawals. An incomplete inventory keeps
unseen valid rows and merges independently verified cards. Conflicting
duplicates leave the previous record in place. Preserve IDs and original
timestamps on renewals. Legacy references supply timestamps only for
verified returning vacancies during the transition from #1252.

The daily workflow runs at 14:33 UTC and serializes publisher access.
The bot checks robots before the listing and applies at least 180 seconds
after each physical response. Respect stronger waits, rate headers and
current refusals. The workflow saves timing before requesting a publication
token. If timing restoration fails, keep the previous artifact and prepare
an expiry-only update. Only the formatted update is passed between steps
on the runner.
One five-hour collection window covers access, robots, requests, waits
and parsing. Stop cooperatively when the remaining budget cannot cover
the next request. Preserve the strongest wait for the next run.

Complete coverage reports `success`. A listing gap or budget stop reports
`partial` with verified cards and `failed` with zero progress. Request and
other operational errors report `failed`. Access refusals report `blocked`.
Every incomplete attempt sets status to `fail`, preserves the last full
success time and hands off verified cards for publication and expiry cleanup.

## December 28, 2026 host check

Robots and the listing returned HTTP 200. All 463 detail links matched
unique cards. The listing advertised a site map and no vacancy feed,
API or next page. All records passed the website record validator.
Of 464 prior records, 461 remained. Three disappeared on their stated
deadline (7151, 7210 and 4848). The publisher extended 8014 to January
14, 2027. The twelve existing deadlines after project start remain.
The Trento title still carries the publisher's Deutschland label.

The previous parser excluded two conflicts. Card 7418 has a reversed
project interval and a January 15, 2027 deadline. Card 7659 lists a
November 20, 2027 deadline after its September 1 project end. Both are
retained with unknown status and a warning. Eligibility requires
confirmation from the publisher.
