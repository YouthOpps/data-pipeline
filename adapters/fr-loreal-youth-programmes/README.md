# L’Oréal youth programme overviews

The [ordinary workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-loreal-youth-programmes.yml)
runs daily at 15:47 UTC, on scoped main pushes and by manual dispatch.
The L’Oréal careers queue serializes publisher access.

[Scope #534](https://github.com/YouthOpps/data-pipeline/issues/534) covers
English internship, apprenticeship and SeedZ graduate programme overviews.
Individual vacancies belong to [#468](https://github.com/YouthOpps/data-pipeline/issues/468).

## Coverage

The official careers sitemap advertised in robots.txt redirects to the English
URL set. Read the entire set on each run, including older pages. Select the
programme paths and exclude transcripts, search routes and individual jobs.
The sitemap provides addresses but lacks eligibility and duration details.
No complete public API, feed or embedded inventory was established. Read
the visible headings, comparison rows and programme descriptions directly.
The URL set has no pagination or application-deadline order.
Scan all candidates, including undated programmes. Read each distinct
overview URL once.
After a local read failure or a missing track, finish the other permitted
overview requests. Keep each completed page for independent formatting.
Missing tracks, failed reads or unresolved fields leave the refresh
incomplete. Publisher refusals, challenges and unresolved shared cooldowns
stop collection immediately.

The [internship and apprenticeship overview](https://careers.loreal.com/en/internship-apprenticeship)
covers paid internships and country-dependent apprenticeships. The
[SeedZ overview](https://careers.loreal.com/en/loreal-seedz-management-trainee-programme)
describes permanent graduate employment with rotations. Keep the existing
internships and jobs categories, respectively. France identifies the publisher.
Leave host and eligibility country lists empty. Application status stays
unknown and deadlines stay null without a programme-specific window. Local
job dates and the rolling application limit do not establish closing dates.

Use the canonical URL hash for new identities. A uniquely matched move keeps
the old ID. Preserve creation, first-seen and unchanged update timestamps.
Advance both check and sighting timestamps in UTC. Missing coverage,
ambiguous identity or an unresolved application window leaves the affected
identity unchanged.
Only an explicit withdrawal of a verified standing programme supplies a
closure marker. Conflicting periods require independent confirmation.

## Access and publication

Use YouthOppsBot and the current robots rules for every target and redirect.
Honor indexing restrictions, explicit refusals and challenges. Maintain at
least 12.2 seconds after each response and 30 seconds between inventory
requests, with the shared rolling limit and stronger publisher delays.
Restore timing from the trusted workflow backup and source metadata. Save
the timing backup before requesting the publication token.

A single five-hour collection window covers access, robots, waits, retries
and the entire sitemap scan. Reserve the existing 90-second request timeout.
Carry the strongest next permitted request time across runs. If backup
recovery fails, stop before publisher access and keep the previous artifact.
Publication can still clean expired rows after a collection or backup failure.

The shared writer applies the closing instant or the entire local closing
day, using UTC−12 when the zone is unknown. It removes elapsed deadlines
and confirmed withdrawals on every attempt. New records due through local
day three are excluded. Existing near-due and undated records remain until
expiry or confirmed withdrawal.

Complete coverage replaces the snapshot. Partial, blocked and failed runs
merge verified records by ID, preserve unseen valid records and retain the
last full-success time. The Action reports failure even when publication
succeeds. A first incomplete run with no eligible records creates no pair.
The final count comes from the committed metadata.
