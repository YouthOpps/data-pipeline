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
   independently in the Actions summary. An access refusal specific to an
   optional policy page is recorded as such. Applicable publisher prohibitions
   and access challenges on the collection routes block collection.
3. Read the exchange, tuition and scholarships, and Croatian language
   programme articles. Follow the news archive's native numbered and next-page
   links until all advertised pages have been covered. Identify programme
   entries from the publisher’s labels, lists and links. Read each distinct
   news article and related native news links. Reconcile each indexed article
   with its card and resolved route. Publish one record for equivalent redirects
   and retain the prior ID when its alias identifies the same article. Exclude
   unrelated editorial articles and exclude closed calls from the current
   inventory. The card date is only the publication date. A date-only deadline
   remains open through the end of the Europe/Zagreb day. When separate
   deadlines apply, retain the call through any open window without inventing
   a single closing date. Ambiguous dates stay unknown.
4. Format and atomically publish `datas/hr-study-in-croatia/data.json` and
   `metadata.json` in the data-source repository. Existing native identities
   retain the legacy ID derivation and first-seen timestamps. After a complete
   scan, the shared writer keeps previously published calls with elapsed
   deadlines as expired for six calendar months after expiry. For early
   closures, use the verified current deadline or the prior deadline when
   the notice supplies none. A renewed call takes precedence. Record failures
   on an existing successful snapshot without
   replacing its data or success time. The Actions summary reports the scan,
   exclusions, confirmed stored count, and resulting data-source revision.

The exchange inventory treats CEEPUS and the programme's full name as one
entry. The diaspora scholarship overview keeps its identity across annual
calls. A linked annual call needs confirmation in the native scholarship
article before it becomes a separate record. The archive's education fair
listings and student testimonials are editorial. Linked native notices are
still collected and classified on their own evidence.

Pacing applies to the robots request, policy pages, inventories, details,
redirects, and retries. A direct 410 removes that news article from
the current inventory. After a local request failure, collection continues
with known permitted URLs. The collector keeps validated numbered and next
links by page number. If a page fails, it still reads the other advertised
pages and their articles. It never constructs a URL for a missing page.
Identical cards for the same native article URL share one detail request,
even across pages. Malformed cards and conflicting evidence leave a coverage
gap. The collector finishes known permitted pages and details before reporting
the incomplete scan.
An indexed or linked article returning 404,
missing inventory pages, unresolved redirects to
missing pages and exhausted retries prevent publication of partial data.
Publisher refusals, challenges and time limits still stop collection.

The last legacy [run](https://github.com/YouthOpps/data-pipeline/actions/runs/51851566251)
stopped at a same-origin disclaimer redirect. Its owned pacing archive contained
zero throttling failures and no explicit block or active cooldown at migration.
The current production workflow carries applicable retry timing in source metadata.
