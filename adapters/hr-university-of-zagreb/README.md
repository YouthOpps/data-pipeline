# University of Zagreb

The regular Action runs daily at 09:18 UTC, serializes requests in
`youthopps-unizg-publisher-v1` and supports manual dispatch and scoped main
pushes. GitHub Actions reads the prior pair, collects and formats the
inventory, saves operational timing, then obtains the publication token.
Only the source's data and metadata are committed together. Incomplete runs
publish verified offers, preserve unseen live rows and keep the last full
success time. A first failure with no verified offers creates no pair.

## Collection

The university's public scholarship hub, Rectorate vacancies, open research
calls, lifelong-learning catalogue and five exchange archives supply the
inventory. The scholarship hub currently presents one call with a shared
deadline. The faculty directory links to individual programme tables.
Student and staff exchange calls, both additional scholarship archives and
international summer schools use linked pagination. The site exposes titles
and publication dates on the cards. Details supply application conditions,
amendments, applicant tracks and closing dates. No complete public API or
feed covering these inventories has been established.
The existing production evidence covers the linked HTML archives and PDFs.
It gives no API or feed coverage for older calls, corrections or individual
tracks. The archive remains the source of inventory and the notices supply
the application terms.

All linked pages are traversed. A publication date never closes a call.
Results-only announcements are excluded. Explicit closure and verified
application deadlines are applied after collection. A date-only deadline
includes the whole local day in Europe/Zagreb. Explicit closing times use
the stated zone or the university's local time. A fixed attendance or
mobility period can establish that an offer has ended. The Rectorate's
application window uses its cited Gazette date and stated number of days.
Announcements of future calls and information sessions are excluded.
Croatian and English application clauses supply dates. A combined notice
with two alternative closings and a shared year uses the later closing.
Receipt by midnight on a named date includes that local day. A competition's
stated closing date applies to participation. Faculty ranking submissions
and early registration discounts are separate from applicant deadlines.
Programme attendance ranges and the stated delivery year of a school can
establish completion without adding an application deadline. The inventory
log counts elapsed deadlines first, then other closures and active records
including the undated subset. The final count includes retained history.
Named editions, academic cycles and delivery periods can end an offer
without supplying an application deadline. Undated catalogue programmes
remain eligible. The shared writer uses Europe/Zagreb for date-only deadlines.
It removes closed and elapsed offers even after zero progress. New offers due
today or within the next three calendar days are excluded. Existing offers
remain eligible until their actual deadline. The archives expose publication
dates rather than guaranteed descending application deadlines, so collection
continues through all linked pages and applies the deadline policy locally.

IDs follow the existing source hash namespace. Programme names, vacancy
anchors, scholarship categories and applicant tracks distinguish offers at
shared URLs. Unique URL and title matches preserve established IDs when a
key changes. Creation and first-seen timestamps survive refreshes. Only
changed content advances the update time. Each complete refresh advances
last-seen and last-checked timestamps.

## Access

The first request reads robots.txt. The advertised YouthOppsBot identity,
current rules, publisher timing and any active wait apply to every physical
request, including redirects and retries. The default is five starts per
rolling minute, at least 12.2 seconds after completion and 30 seconds from
an inventory response to the next inventory request. A refusal stops the
run. Transient errors receive one paced retry. Timing persists independently
of publication through the source's operational timing backup and metadata.

## Collection budget and document review

One job uses the shared five-hour collection window from before client
creation through inventory, notice and document requests. The collector
reserves time for queued PDFs and stops before a request or wait would
exceed the budget. A partial attempt saves its last processed notice as a
resume position. Each run discovers the live inventory again, starts after
that position and wraps to the beginning. A full scan clears the position.
Both earlier timing backups and the latest metadata are restored before
access. If restoration fails, the collector makes no publisher requests
and skips the timing upload. The failure payload retains the previous
metadata timing and still triggers expiry cleanup.

Complete coverage reports `success`. Verified progress with coverage gaps
or budget exhaustion reports `partial`. Zero progress with gaps or exhausted
time and unexpected errors report `failed`. A refusal reports `blocked`
even after verified progress. All incomplete states use `status: fail`,
retain the last full success time and leave the Action visibly failed.

PDF extraction uses pypdf. Only verified terms are applied to the affected
offer. An ended call or a notice with complete application terms may need
no PDF. Documents with amendments are checked separately. A missing or
unreadable required document excludes its affected offers from the update.
Linked amendments are checked even when the parent period has ended.
Research documents follow their own section anchors when headings repeat.
After the regular document queue, missing or unreadable PDFs receive one
more paced read at the original URL. Recovered documents enter the same
terms review as the other PDFs. An unresolved required document still
prevents full success. A persistent HTTP 404 or 410 can be historical only
when each affected offer has an explicit closure or a verified elapsed
mobility period and no contradictory current deadline. An old heading or
an elapsed application date alone cannot establish closure. The log gives
the document role, offer ID, parent path and timing evidence for each miss.
Matched mobility amendments supersede the parent period before expiry and
missing-document checks. Conflicting periods need a unique latest decision.
An extension through today keeps the period current without creating an
application deadline. Bilateral decisions must name the affected offer or
explicitly cover all partner institutions in the operative clause. A link
that names an offer must agree. Conflicts, ambiguous timing changes and
missing attachments are reported together after document retrieval.
An unavailable page leaves known sibling pages and notices in the queue.
Faculty links and archive cards are checked individually. Identical links
are collected once. Invalid faculty routes, conflicting card links and
malformed PDF links leave a gap while other permitted targets continue.
Changing pagination receives one full rescan if the first scan had no
resource failures. Publisher refusals, challenges and failed access checks
stop requests. The collector formats already verified offers and reports the
failure before the publication step. Incomplete offers stay out of the update.
After the ordinary paced retry, interrupted archive pages get one more
read behind known sibling pages. Repeated HTTP 503 responses use the same
delayed recovery as transport interruptions. Consecutive 503s increase
the wait from 30 seconds up to 15 minutes, subject to longer publisher
waits and the job budget. Interrupted notices get one more read after
the regular notices. Only the original URL
can resolve its gap. Recovered notices contribute their own document links.
Delayed reads are reported separately. The document log counts references
and distinct PDFs. Incomplete coverage keeps the Action visibly failed.
