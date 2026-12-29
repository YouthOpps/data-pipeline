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
The current pages have no pagination. Read each distinct overview URL once.
After a local read failure or a missing track, finish the other permitted
overview requests. Check missing sitemap tracks separately from failed reads
before formatting. Either gap fails the refresh. Publisher refusals, challenges
and unresolved shared cooldowns stop collection immediately.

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
Advance both check and sighting timestamps in UTC. An explicit programme
withdrawal permits exclusion. Missing coverage, ambiguous identity or an
unresolved application window fails the refresh and preserves prior data.

## Access and publication

Use YouthOppsBot and the current robots rules for every target and redirect.
Honor indexing restrictions, explicit refusals and challenges. Maintain at
least 12.2 seconds after each response and 30 seconds between inventory
requests, with the shared rolling limit and stronger publisher delays.
Restore timing from the trusted workflow backup and source metadata. Save
the timing backup before requesting the publication token.

On success the shared writer retains previously published records with
elapsed deadlines as expired until six calendar months after expiry. It
uses UTC−12 for date-only deadlines because the overviews specify no
closing zone. Undated overviews stay undated. The final count comes from
the committed metadata.

The workflow publishes the source pair atomically on success. A failed or
blocked refresh updates only last-good metadata. A first failure leaves the
source absent. For an authorized host check use the same Careers client,
access and robots checks, get_data and format_records in memory.
