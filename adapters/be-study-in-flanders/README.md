# Study in Flanders scholarships

[VLUHR](https://www.studyinflanders.be/) publishes the English-language
[scholarship directory](https://www.studyinflanders.be/scholarships).
The source covers its own programme descriptions for study in Belgium.
Records link to these pages and credit Study in Flanders and the named
administrators. Summaries use original wording. The publisher retains copyright.

## Coverage

The 28 December 2026 host check found no advertised API, RSS or Atom
feed, sitemap in robots.txt or public structured award inventory.
The hub's JSON-LD describes a WebPage. The article links supply the
programme structure, eligibility and application routes. The hub and
US overview were single pages with no pagination or load controls.
The directory has no application deadline sort. The collector follows all
reachable scholarship links because host deadlines vary and some awards
have no common date.

The collector follows local scholarship links from the directory and
checks the linked articles, privacy and cookie policies and the mobility
notice. External funding referrals, including Erasmus Mundus, VLIR-UOS
and nine institution links, stay outside the source. Provider application
links identify separate tracks without fetching external sites. The host
list and application instructions support one Master Mind call. A new
unmapped local programme or incomplete article makes coverage partial.

The host pass received nine HTTP 200 responses including robots.txt.
The directory linked to two programme pages. Four records matched the
published IDs and first-seen dates. No current record expired or closed.

- [Master Mind](https://www.studyinflanders.be/scholarships/master-mind-scholarships)
  explicitly opened the 2027–2028 call. Participating hosts set their own
  deadlines and determine the annual grant of €5,375 or €10,750. The
  application and host pages give no common cutoff. The edition forms
  part of the ID. The mobility notice concerns a specific group of
  students and supplies no general nationality list.
- [US funding](https://www.studyinflanders.be/scholarships/us-citizens)
  lists BAEF fellowships for US citizens or permanent residents and
  separately linked Fulbright Student and Scholar programmes for American
  citizens. BAEF has no passport-only filter. The overview gives no
  current application period for these three programmes. Their status
  remains unknown.

All four deadlines were null. A calendar date lasts through the Belgian
day in Europe/Brussels. An explicit zoned timestamp expires at its stated
instant. Host dates and publication dates cannot establish common expiry.

The formatter matches explicit closures by programme ID and URL, even
without a deadline. The shared writer removes closed and expired records
on every run. It excludes new awards due today or within the next three
local calendar days. Existing awards remain through their deadline.
Verified renewals take precedence over older dates.

## Operation

[The source workflow](../../.github/workflows/fetch-be-study-in-flanders.yml)
runs daily at 10:21 UTC, on scoped main pushes and by manual dispatch.
The youthopps-studyinflanders-publisher-v1 queue serializes runs.
The workflow starts with the publisher robots response and checks each
target using YouthOppsBot/1.0 (+https://youthopps.org/bot/). The host
check found exclusions for /cpresources/, /vendor/ and /.env.
Requests wait at least 12.2 seconds after completion, with at least
30 seconds between inventory completion and the next inventory request.
Stronger publisher delays and active cooldowns take precedence.
An explicit refusal stops collection. The 29 December run lost both
robots connections before receiving a response. Transport failures,
truncated responses and HTTP 5xx allow up to three paced retries.
Each failure doubles the request and inventory gaps up to 600 and
900 seconds respectively, preserving any longer publisher delays.
An unresolved robots check prevents collection. Later page failures
leave independent queued pages eligible within the remaining budget.
Identical US sections count once. Conflicting award IDs are excluded
from partial updates, including repeated tracks within one section.

The workflow restores source timing from metadata and its main-branch
timing artifact. It uploads operational timing before requesting the
publication token. If timing recovery fails, the collector skips publisher
requests and leaves the prior artifact available. The failed update still
allows expiry cleanup. The collector prepares the update in runner temporary
storage. Only the publication step can write the source pair through
the shared atomic commit. The single collector uses the shared five-hour window for access,
robots and collection. It reserves the request timeout before each
attempt and carries the strongest outstanding wait into the next run.
Formatting and publication follow outside that window.

A partial refresh merges independently verified awards, retains unseen
unexpired records and preserves the last full success time. Even a
zero-progress failure cleans stored expiries. A first partial update
with eligible records has no full success time. An empty first failure
creates no source pair. The Action reports complete coverage as
`success`. A coverage gap or budget stop with verified records produces
`partial`. A gap or stop with zero progress, a timing recovery error or
another execution error produces `failed`. An explicit refusal produces
`blocked`. Errors and refusals retain their state even when earlier
verified records are published. All three incomplete outcomes use
`status=fail` and leave the Action unsuccessful.
