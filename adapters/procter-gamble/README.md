# Procter & Gamble US internships and early-career opportunities

> **Current execution:** run [fetch-procter-gamble](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-procter-gamble.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


The official P&G careers robots document advertises a US sitemap. The observed sitemap held 331 distinct pages, including 206 individual job listings. Each job has a stable P&G requisition ID. The source selects explicit internship, co-op, graduate, apprenticeship, entry-level and student-programme candidates. Editorial pages about internships or intern housing do not represent individual openings. The list is recalculated from the complete current sitemap. [US inventory evidence](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7447427445)

The reviewed research workflow preserved the original November robots observation, fetched current policy and retained the complete response history. Its December careers-root response was a geographic redirect. The US sitemap was identified separately from the publisher’s actual robots document. Site readers are directed to the original P&G job page. Application, authentication, user tracking and job-cart routes are outside the collection scope.

The careers sitemap mixes editorial and job pages. The collector validates every entry and selects US job paths carrying a stable `R` requisition identifier. The observed 43 candidates included internships, co-op placements, dated graduate roles, apprenticeships, high-school work-based learning and a PhD conference. A US locale by itself does not establish a US workplace. The collector verifies the publisher’s canonical link, JobPosting identifier, employer, title and structured workplace. It reads the complete sitemap again before publication. A changed candidate frontier, malformed requisition or unverified workplace prevents replacement of the previous data.

The observed Data & AI Engineering Internship confirms Cincinnati, Ohio, and says immigration sponsorship is unavailable for that particular role. No general nationality requirement or previously unreported deadline is inferred. The source retains only concise factual records and links to the original page. [Detail evidence](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7447583010)

The source-specific production workflow uses an atomic data/metadata update and a separately retained pacing artifact. Its GitHub-hosted nonpublishing native test uses the same complete collector. Research and native testing preserve all prior access constraints and do not write to the data repository.

The reviewed US native collection returned 43 opportunities from the complete 331-URL sitemap, including the 2027 FIRST doctoral recruitment conference. Its website consumer accepted all 43 raw and filtered records. Production restores the retired native run's 105 pacing timestamps, including the entire preceding 59-start history. [Native evidence](https://github.com/YouthOpps/data-pipeline/issues/565#issuecomment-7448229248)

Production clears the previous P&G records when both complete sitemap reads identify real requisitions, agree on the relevant partitions, and confirm an empty youth candidate set. It also clears the source when every verified candidate falls outside the scope. A missing or malformed job inventory, a changed candidate set, or a changing partition during confirmation of an empty candidate set preserves the last successful data. The original nonpublishing qualification test still requires at least one eligible record.

An explicit `Cf-Mitigated: challenge` response header places this source on hold before the adapter reads the body, including on a robots response. A simultaneous HTTP 429 also retains the source’s cooldown. An ordinary robots 403 still follows the existing unavailable-robots policy.

A fully assessed HTTP 410 on a specific US requisition is a withdrawn vacancy.
The collector counts it separately and continues checking the remaining details
and closing sitemap. A 410 on the inventory, a refusal, an incomplete response
or a complete set of withdrawn detail URLs cannot erase the previous dataset.
