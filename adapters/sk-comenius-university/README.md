# Comenius University – FMFI opportunities

The source covers student and doctoral opportunities at the Faculty of
Mathematics, Physics and Informatics (FMFI) on [zona.fmph.uniba.sk](https://zona.fmph.uniba.sk/). The
[faculty map](https://zona.fmph.uniba.sk/mapa-stranky/) links the student
and doctoral opportunity pages, notices, scholarships, mobility, fees,
regulations and student research conference. The scope is limited to FMFI.

[Issue #24](https://github.com/YouthOpps/data-pipeline/issues/24#issuecomment-8139407887)
excludes the employee grant archive and its aliases. The index responded
with HTTP 403 at 03:00:59 and 04:42:02 UTC on 28 December 2026. Each refusal
ended its run. Access and potential youth eligibility in that archive remain
unresolved in [issue #722](https://github.com/YouthOpps/data-pipeline/issues/722).
The collector filters employee navigation and known grant aliases before
requests, including redirects.

The advertised [RSS feed](https://zona.fmph.uniba.sk/rss/rss.xml) supplies
recent news. Its short window omits older calls and standing programmes.
No complete public API is established in the source history. Run
[52479811695](https://github.com/YouthOpps/data-pipeline/actions/runs/52479811695)
returned ten RSS items and two HTTP 503 responses on doctoral page 2.
The feed can supply a second faculty link for the same article slug.
It cannot establish the contents of a missing archive page.
The collector reads the official HTML lists, checks advertised page ranges
against card counts and follows next links. It reads relevant faculty notices
and the linked scholarship regulations with pypdf. An explicit empty list
is valid. The student archive’s separate `Neaktuálne oznamy` section is
explicitly inactive. Its entries are excluded unless an active list also
links to the notice. The study office has a separate notice above the pager.
On a missed page the collector follows other advertised pager links and
retries the gap under the same budget. It checks contiguous card ranges
along the next links and refreshes a changed archive once.
The collector follows the active pager even when a card lacks a link.
If the retry leaves a gap, it still checks readable notices from that page
and other advertised pages. The faculty pager orders news and gives no guarantee of descending
application deadlines or placement of undated calls. The collector follows
all permitted pages and applies deadlines locally.
[Run 52509611343](https://github.com/YouthOpps/data-pipeline/actions/runs/52509611343)
showed a smaller total on the first page than on every continuation.
The collector checks the terminal count and rejects overlapping cards across
pages. Distinct cards may share a destination. A persistent root discrepancy
requires the same ordered cards on both scans. An advertised first-page alias
must agree with the first cards, next link and terminal count.
A larger root count requires that alias to confirm the shorter inventory.
Failed details
can use another listed alias or a deferred retry. Unresolved required gaps
fail the refresh after unrelated collection. A refusal stops the origin.

Only public FMFI evidence supports records. Growni content, private
applications, generic directories, administrative notices and award results
are outside scope. A programme overview carries no assumed application
deadline. Date-only deadlines run through the closing day in Bratislava.
Record identities use the source slug and the existing mechanism or call
key. Unchanged records keep their update timestamp and original first sighting.
The shared writer removes expired records on every attempt, including
zero progress. Explicit times use Bratislava time. Unknown dates remain
eligible. New calls due today or within three more calendar days are
excluded. Existing calls stay through their deadline. A partial scan
protects stored extensions against shorter or missing dates. Closure
requires a matching identity and URL. If the notice omits its deadline,
the closure carries the stored date. A conflicting date requires review.

The ordinary Action runs at 01:13 UTC with the
`youthopps-uniba-publisher-v1` queue. The client checks robots first and
uses YouthOppsBot over verified HTTPS. It waits at least 24.4 seconds after
each physical request and 60 seconds between inventory requests. Stronger
publisher limits take precedence. Timing is saved before publication token
creation. One cooperative five-hour window covers access and collection.
If timing recovery fails, the collector stops before publisher access and
leaves the prior timing artifact available. Publication merges verified
records on incomplete scans and keeps unseen active records and the last
full-success time. A first incomplete attempt needs usable records to
create a pair. The Action reports partial, failed or blocked attempts
as failures after publication.

The faculty notice lists also carry general news, award results and office
updates. The collector identifies relevant notices using the title and
available excerpts and merges aliases by article slug. The 2027 student
research conference lists pre-registration and paper
submission separately. The earlier required registration date governs expiry.
The external conference system is an application link. The local faculty
pages supply the dates, eligibility and instructions.

The scholarship code supplies eight standing mechanisms with direct PDF page
links. Tuition relief uses the student page and the parallel doctoral rules.
SMT describes year-round applications and selection in the preceding summer
semester. The innovation elective is open to students of other university
faculties. Company visits are a standing offer from the university incubator
with individual dates advertised separately. The faculty's 2019 camps were
for employees' children. The guide for new students and the incubator survey
are informational. The historical 2016/17 study competition is identified
by its edition in the linked document name and the 2015 notice. Its file
returned HTTP 404. The exclusion rests on the edition, not the HTTP status.

The host check uses the collection and formatting functions in memory.
Only the Action publishes to `datas/sk-comenius-university/` in data-source.
