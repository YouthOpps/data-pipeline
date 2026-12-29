# Luxembourg Development Cooperation

The [Getting involved hub](https://cooperation.gouvernement.lu/en/s-engager.html)
and its [application index](https://cooperation.gouvernement.lu/en/s-engager/appels-a-candidature.html)
cover the English programme and recruitment inventory. No complete public
API, feed or structured archive was identified for both standing eligibility
and individual calls. The publisher supplies the programme details in HTML
accordions and lists calls in native subsections. Read the local navigation
across the full document, including outside the main content. Follow links and
pagination through older notices. External application portals, NGO directories,
general vacancy referrals, brochures and cooperation leave are outside scope.
Collect each URL once. Skip disabled pager controls. A broken link or a next
link back to the same page leaves a coverage gap while other permitted pages
continue. An unresolved
gap fails collection before publication. Identical records count once.
Conflicting records with the same ID fail formatting.

The Directorate for Development Cooperation and Humanitarian Affairs is the
attribution. Programme IDs use the programme mechanism and call IDs use the
publisher URL. The standing UNV routes are independent of grouped recruitment
notices. Funding within a programme, including ENDA Santé travel support,
belongs to that programme. Unknown availability stays unknown. Calls expire
at the end of the closing day in Europe/Luxembourg or at the stated instant.
Complete refreshes retain previously published calls as expired for six
calendar months after expiry, even if they disappear from the index.
Renewals take precedence. Exclude unseen expired calls. For a previously
published early closure, retain the current or last verified deadline.
Preserve creation and first-seen dates and change the modification time only
when record content changes.

The ordinary Action runs daily at 23:30 UTC and serializes publisher access
in the existing queue. The anonymous client checks robots and each actual path
and query, including redirects. The minimum request and inventory gaps are
12.2 and 30 seconds. Stronger waits, quotas and throttling carry forward via
the main workflow timing backup and source metadata. A refusal stops contact.

The collector prepares the result in runner temporary storage. The workflow
backs up timing before requesting publication credentials. Complete scans
update the JSON pair together. A failed or blocked scan updates only existing
success metadata and retains the last good data. Before a first success,
failure leaves the source absent.

For an authorized local check, import the source modules with the project root
and this directory on the Python path. Call Publisher.check_access, pass its
response to check_robots, then call get_data and format_records with the
previous snapshot and UTC check time. Keep the result in memory.
