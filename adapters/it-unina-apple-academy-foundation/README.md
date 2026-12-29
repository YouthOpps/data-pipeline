# Federico II Foundation Program

The [University of Naples Federico II Academy page](https://www.unina.it/it/servizi-e-opportunita/opportunita-e-iniziative/apple-developer-academy)
lists the Foundation calls and their archive together. The December 27, 2026
check found no advertised API, RSS or Atom feed, structured notice records,
sitemap link or continuation. The visible accordion supplies the cohort dates
and approvals. The collector reads every group, including earlier intakes,
and excludes other Academy tracks.
An incomplete inventory or missing Foundation section fails the refresh.

IDs use the intake start year and cohort. The first sighting survives edits.
The published clock lacks a timezone, so the date remains eligible through
the end of the day in UTC−12. Availability stays unknown unless confirmed.
On a complete refresh, the writer retains previously published cohorts as
expired for six calendar months after their deadline. Confirmed closures
and approvals use the stated cutoff or the matching published cohort's
cutoff when omitted. Unseen expiries and withdrawals without a verified
deadline stay out. A later reopening takes precedence over earlier approvals.
The university is the source. Shared places apply to the entire call.

The Action runs daily at 16:46 UTC, on scoped main pushes and on dispatch.
The Unina queue serializes runs. Each starts with robots and respects current
access restrictions, rate headers, five requests per minute and minimum gaps
of 12.2 seconds after responses and 30 seconds between inventory requests.
Each 429 doubles both floors up to 64 times their initial values. Explicit
publisher waits take precedence when longer. Missing or invalid 429 delays
start at 30 minutes and double on every strike until the latest safe UTC
deadline. The Action saves only the next permitted time,
strike count and quota interval and expiry in a main-workflow timing artifact
before requesting the write token. The next run combines it with metadata
even after publication fails. Missing history permits a fresh start. Failed runs
retain the previous records and success timestamp. A complete scan can publish
zero current records. The published count includes retained expiries.
The production Action passes the outcome through a
temporary runner file and obtains its publication token only after collection.
