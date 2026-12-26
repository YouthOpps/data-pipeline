# Study in Croatia

The [Agency for Mobility and EU Programmes portal](https://www.studyincroatia.hr/)
publishes information on scholarships, international exchanges, Croatian language
courses, and dated study and funding calls.

The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-hr-study-in-croatia.yml)
runs daily at 16:45 UTC. Pushes to the source directory or workflow on `main`
also trigger it, and maintainers can dispatch it manually. Runs for this
publisher share a concurrency group.

## Collection

1. Request `/robots.txt` and check HTTP access with the YouthOpps Bot user agent.
2. Apply robots to each actual public URL, including same-origin HTTPS redirect
   targets. Review the portal's public cookie, disclaimer and privacy pages and
   any additional relevant same-origin footer policy. Report policy observations
   independently in the Actions summary. Applicable access prohibitions and
   access challenges block collection.
3. Read the exchange, tuition and scholarships, and Croatian language
   programme articles. Follow the news archive's native numbered and next-page
   links to its terminal page. Read the article body for each distinct news
   card and any news leaf linked from a programme page. Classify programme
   overviews and actual calls from those bodies. The card date is the publication
   date. Exclude unrelated editorial articles, explicitly closed notices, and
   expired deadlines. Interpret a date-only closing through the end of the
   Europe/Zagreb day, and use an explicit clock or a strictly exclusive
   deadline when the article supplies one. Leave ambiguous deadlines unknown.
4. Format and atomically publish `datas/hr-study-in-croatia/data.json` and
   `metadata.json` in the data-source repository. Existing native identities
   retain the legacy ID derivation and first-seen timestamps. Record failures
   on an existing successful snapshot without replacing its data or success
   time. The Actions summary reports the scan, exclusions, publication counts,
   and resulting data-source revision.

Pacing applies to the robots request, policy pages, inventories, details,
redirects, and retries. The last legacy [run](https://github.com/YouthOpps/data-pipeline/actions/runs/51851566251)
stopped at a same-origin disclaimer redirect. Its owned pacing archive contained
zero throttling failures and no explicit block or active cooldown at migration.
The current production workflow carries applicable retry timing in source metadata.
