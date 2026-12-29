# Google student and early-career programmes

The sole production workflow is [fetch-google](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-google.yml), scheduled daily at 16:09 UTC. It also runs on a scoped push to `main` and accepts manual dispatch. The workflow retains its existing publisher concurrency group.

## Collection

Google's [student site](https://www.google.com/about/careers/applications/buildyourfuture/) is the canonical destination of the original `buildyourfuture.withgoogle.com` redirect. The source starts at that known destination and reads the student, scholarship, programme, apprenticeship, internship and early-career hubs on `www.google.com`. It JSON-decodes the HTML string in the public page's native `ds:0` callback without executing scripts. Complete native HTML can also be read directly. Programme links expand the inventory, and the original detail URLs are retained in scope for continuity. The hubs are finite directories with client-side filters. The collector reads their HTML regardless of filter visibility, and the apprenticeship cards are represented by their single official overview.

Details provide the authority for programme facts and eligibility. Summaries are original, with current page evidence required for each factual statement. Programme records are not a worldwide vacancy catalogue. SkillBridge, the experienced career-break gCareer route, application forms, account routes, and external administrator sites are outside scope. A general eligibility claim stays unknown if the Google detail does not establish it. The original source address remains the catalogue's publisher link, and stable legacy detail URLs retain their exact record IDs and first-seen timestamps.

Dates are drawn from explicit application closings or windows. An undated recruitment season does not supply a deadline. An explicit time zone takes effect when provided. Date-only deadlines use the website's end-of-day cutoff in UTC−12. Mixed or unverified programme and cohort availability stays unknown. An incomplete required page or inventory never replaces the last good data.

## Access and policy

After a local page failure, collection continues through known permitted hubs and details. A direct HTTP 404 or 410 on a programme detail counts as a removal. Missing inventory pages and unresolved errors prevent publication of partial data. Publisher refusals, challenges and cooldowns stop collection.

Each attempt reads the literal current Google robots response before programme collection. Every request uses `YouthOppsBot/1.0 (+https://youthopps.org/bot/)` and respects actual restrictions and any stronger active publisher timing. The established defaults are at most five requests in a rolling minute, at least 12.2 seconds after a response, and at least 30 seconds from an inventory response to the next inventory request. Source metadata carries refusals and cooldowns. The collector logs the same minimal continuation fields before the publication token is minted, so a failed publication can preserve restrictions through the previous exact ordinary collector log. Old logs without these fields leave prior history unknown.

Google's terms require compliance with machine-readable restrictions. General policy language is reported separately from the collection result. Google delegates complete eligibility for its Ireland scholarship to IIE, which prohibits automated extraction. The record uses Google's programme facts and original source link. The collector makes no IIE request.

[Issue #701](https://github.com/YouthOpps/data-pipeline/issues/701) replaces the old fingerprint and request-journal checks under [#668](https://github.com/YouthOpps/data-pipeline/issues/668). The [last legacy producer](https://github.com/YouthOpps/data-pipeline/actions/runs/51849069064/job/160297385260) made no publisher requests. Its only review archive, `17873307365`, carries the original [December 25 request evidence](https://github.com/YouthOpps/data-pipeline/actions/runs/51773240844/job/160055416816), archive `17843383379`. The retained state contains no publisher refusal or active cooldown. Its 242 timing observations and unresolved editorial policy owner establish neither a specific denial nor the missing historical policy. The elapsed timing floor and unknown prior history were verified before this transition.

## Publication

On a complete refresh, the shared writer retains previously published calls with elapsed deadlines as expired for six calendar months after closing. A current renewal takes precedence. The Action reports the confirmed stored count, including expired records.

Collection runs before the workflow obtains its source publication token. On complete collection, the publisher atomically replaces `datas/google/data.json` and `datas/google/metadata.json`. On failure it retains the last successful data and timestamp, updates failure metadata where a good pair exists, and reports the failed stage in the Action. See [#111](https://github.com/YouthOpps/data-pipeline/issues/111), [#365](https://github.com/YouthOpps/data-pipeline/issues/365), [#513](https://github.com/YouthOpps/data-pipeline/issues/513) and [#658](https://github.com/YouthOpps/data-pipeline/issues/658) for earlier source history.
