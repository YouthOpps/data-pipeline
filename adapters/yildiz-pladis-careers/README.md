# Yıldız Holding / pladis public careers

The [workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-yildiz-pladis-careers.yml)
is paused under [#540](https://github.com/YouthOpps/data-pipeline/issues/540).
Resume only after publisher-supported access and independent review of a complete
collection plan. The scheduled slot is 06:23 UTC. The workflow also supports
manual dispatch and scoped pushes to main. It serializes the publisher family
and uses the data-source App token only for publication.

## Access evidence

The [December 3, 2026 ordinary run](https://github.com/YouthOpps/data-pipeline/actions/runs/47061636343)
stopped at Workday robots with HTTP 429. A [separate response that day](https://github.com/YouthOpps/data-pipeline/issues/540#issuecomment-7389207877)
carried `cf-mitigated: challenge` and a visible Security Check. The timed
embargo elapsed. The verified human challenge still requires resolution.

The adapter checks the digest of the embedded reviewed state and adds the
verified refusal at its recorded completion time before restoring hosted history
or contacting Workday. The active job and its executable are authenticated
before writes. Restoration merges newer restrictions with the reviewed floor.
The held attempt exports that state even if the publication snapshot fails.
This preserves the four strikes, 195.2-second request
interval, 480-second inventory interval and original corporate denial.
The [reviewed evidence](https://github.com/YouthOpps/data-pipeline/pull/553)
binds the challenge body SHA-256
`d01ace1a9b64e30f73eecdb9aa982f3fb8506779357f0ab9224657cbac39dcc3`.
The hold survives expiry of the retired QA artifacts.

The [corporate refusal](https://github.com/YouthOpps/data-pipeline/issues/379#issuecomment-6942223770)
covers pladisglobal.com and its www alias. The [official alternatives review](https://github.com/YouthOpps/data-pipeline/issues/540#issuecomment-8200399793)
found programme descriptions, hiring guidance and selected roles. These lack a
complete worldwide inventory with JR identities, dates and application links.
The earlier [Workday review](https://github.com/YouthOpps/data-pipeline/issues/379)
established the sitemap and JobPosting route. No complete public API or feed
has been established.

## Source and factual scope

The official public Workday site is
https://pladis.wd3.myworkdayjobs.com/pladis_Careers. The earlier robots response
advertised its `siteMap.xml`. Every advertised detail must be read;
a second sitemap fetch must reconcile the complete inventory. No documented
change feed or update-order guarantee establishes safe incremental collection.

One source covers this shared tenant, preserving each actual hiring employer.
Observed employers include İzsal A.Ş.–Yıldız Tech, Koninklijke Verkade NV and FMC.
The separate Godiva site is excluded. No guessed API, authentication, application
submission, copied full description or publisher image is used. Minimal factual
summaries link back to each original vacancy. Public visibility is not a blanket
reuse licence or legal clearance.

Explicit internship/apprenticeship, graduate/trainee and junior/Jr titles establish
youth classification. Applicant-requirement sections also qualify when they
explicitly admit zero-to-one/two years of experience, require no previous
experience, or welcome recent/new graduates. Company history, staff training,
mentoring duties and negated eligibility do not establish candidate eligibility.
Senior, lead, manager, supervisor, head and director titles remain excluded.
A requirement for some prior experience alone (including one year or a one-to-three
year range) does not establish this explicit entry-level scope. The collector
discovers native IDs from the inventory. Other experienced vacancies and generic
talent pools remain excluded.
Native JobPosting IDs produce stable `yildiz-pladis-careers-JR…` identifiers.
Conflicting duplicate native IDs stop collection; URL suffixes do not silently
change actual native identity. Nationality, pay and eligibility are not inferred.
Missing deadlines remain unknown. A timezone-qualified deadline uses its exact
instant; an unqualified date is conservatively retained through the final
possible local end of that date (UTC−12). Complete successful refresh validates
the complete inventory before reconciling expiry and preserving existing first-seen
timestamps. Failure preserves last-good publication.

## Collection and publication

The production entry point is `python -B adapters/yildiz-pladis-careers/adapter.py --publish`.
After access clearance, the collector checks robots and each intended path.
Only 404 and 410 indicate missing rules. The journal tracks pending requests,
refusals and cooldowns. Hosted restoration checks the latest owned state and
fails closed on missing continuity. The physical budget allows five starts per
rolling minute with at least 12.2 seconds after completion and 30 seconds between
inventory requests. Longer retained restrictions and Retry-After take priority.
HTTP 429 doubles the gaps and applies exponential backoff starting at 30 minutes.
The collection budget is 50 minutes within a 55-minute hosted lifecycle.

The collector retries settled HTTP 408 and 5xx once and continues independent
details after recoverable gaps. A missing detail requires confirmation from the
closing sitemap. Unresolved gaps or changed inventories prevent replacement.
Under [#1002](https://github.com/YouthOpps/data-pipeline/issues/1002), confirmed
closures retain the original deadline or use verified validThrough when missing.
The shared retention helper keeps previously published dated expiries for six
calendar months. A complete empty scan applies the same retention rules.

The atomic writer checks the source pair on conflicts. Success records the
final count and updates the success time. On failure it updates only metadata
for an existing successful pair. Both failure outcomes use status fail and
preserve the prior success time and record count. State blocked identifies an
explicit refusal, robots prohibition or verified challenge. State failed covers
quota delays and other incomplete runs. A held attempt reports the original
challenge date and makes no new publisher request. The workflow remains paused.
