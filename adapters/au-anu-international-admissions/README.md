# Australian National University international admissions

> **Current execution:** run [fetch-au-anu-international-admissions](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-au-anu-international-admissions.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


The adapter indexes the two reviewed 2027 direct international coursework intakes from ANU's [official international applications page](https://study.anu.edu.au/apply/international-applications). The publisher's original public robots response admitted this route for the YouthOpps bot and retained legacy product token. The reviewed page publishes factual application information without an observed applicable automation or indexing restriction.

IDs contain the source slug, intake year and semester. Each record uses the published date-only application closing date and links to the ANU application guidance. The source provides no closing time or opening dates for these intakes. Programs with additional selection criteria can set different dates, and offer acceptance has a separate deadline.

The direct route excludes Australian and New Zealand citizens and holders of Australian permanent residency or a permanent humanitarian visa. ANU routes international applicants taking Australian Year 12, the International Baccalaureate Diploma or New Zealand NCEA through UAC. The adapter covers the two reviewed direct intake panels. Degree-level listings, UAC, submission portals and future intake years fall outside this reviewed inventory.

Each run reads robots rules before collecting the single calendar page. The page provides no reviewed change feed or incremental boundary, so the adapter verifies both intake panels on each successful refresh. It stops when publisher access changes, pacing ownership fails, or the page stops identifying both reviewed dates. A failed refresh preserves prior records and their success timestamp. A successful refresh applies date-only expiry before publishing its source data and metadata atomically.

GitHub Actions runs `python -B adapters/au-anu-international-admissions/adapter.py --publish` for default-branch production. The isolated nonpublishing QA workflow runs the sole live test in `test_adapter.py` with the same collection path. The owned pacing artifact carries forward the previous authorized attempt's state.

## December 19, 2026 preflight recovery

[Run 50472159814, attempt 1, job 155735482287](https://github.com/YouthOpps/data-pipeline/actions/runs/50472159814/job/155735482287) lost a connection during startup on revision `4fd2f17b0a35a73cf87bb1013b5a636e1cf00857`. The job ran for about 22 seconds. The collector ran from 09:43:09 to 09:43:26 UTC. No publisher request could start before the 60-second quiet period following history restoration. The job had no artifacts. The complete decoded UTF-8 job log including its BOM has SHA-256 `822fee8c05ccc582f76f72b2baf1d1592e9610e46158db3e93d8af7a9749faed`.

Only this failed attempt, while newest and immediately preceded by successful run 50273064540 attempt 1, may restore artifact 17215158284. The adapter verifies the historical workflow, adapter, jobs, chronology and archive identity. It keeps all previous restrictions and starts a fresh 60-second wait. Other missing states still stop collection. A connection reset on a GitHub workflow metadata GET allows one retry after two seconds. Publisher requests and publication writes retain their original behavior.
