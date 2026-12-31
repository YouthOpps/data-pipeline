# Ford US early-career vacancies

[Ford's student and graduate page](https://www.careers.ford.com/en/students-graduates)
links to its jobs search. The former `/en/students` link returned 404.
The student page advertises a campus talent network and featured jobs. Neither
provides a complete vacancy feed. The public search page advertises
`/en/search-jobs/results` for JSON pagination. No full jobs API, RSS or Atom
feed was advertised on the two pages inspected. The scope is Ford's
[intern keyword search](https://www.careers.ford.com/en/search-jobs?k=intern),
including student and early-career roles found there. It may miss roles outside
that search.

The collector reads every advertised page and checks each job, including
titles without “intern”. It compares the full set of IDs, titles and URLs
after reading details. After a local page failure, the collector checks the
remaining advertised pages and known jobs. A damaged card leaves its page
count and valid siblings available. Identical cards count once across pages.
Conflicting identities, missing pages, unresolved details and changed
inventory fail the refresh. A missing detail for a job still
listed in the search leaves its availability unresolved.
Each job's structured `JobPosting` supplies location, employer, dates and
description. Visible application links confirm the current vacancy and match
the ATS ID. The collector never opens those application links.

US location comes from the actual posting. Standing talent pools, closed
vacancies, non-US jobs and unrelated roles are excluded. The summary describes
supported enrollment, authorization and sponsorship facts. Work authorization
does not determine citizenship. The stable ID is `us-ford-<TalentBrew ID>`.
The first observation and creation times persist. Only changed facts advance
`updated_at`. Missing deadlines stay null. An offset-bearing deadline expires
at its stated instant. A date without a published zone uses the website's
conservative UTC−12 end of day. Ford's search exposes pagination and card identities. Deadlines come from
the job details. The search gives no guarantee of descending deadline order
or placement of missing dates, so every advertised page is needed.

The shared writer removes expired and explicitly closed vacancies on every
attempt. New vacancies due today or within three local calendar days are
excluded. Existing vacancies stay until actual expiry or confirmed closure.
An incomplete scan retains unseen valid records and withholds a shorter or
missing deadline that could overwrite an existing extension. A closure needs
the same posting identity and period. Missing application links alone leave
the vacancy unresolved.

[The ordinary workflow](../../.github/workflows/fetch-us-ford.yml) runs at
19:37 UTC, on scoped main pushes or by manual dispatch. The Ford publisher
queue serializes runs. Each run checks robots with YouthOppsBot before
collection. Requests wait at least 12.2 seconds after completion, with at
least 30 seconds between inventory pages. Longer publisher delays take
precedence. Active refusals stop collection. A truncated body fails its URL.
An unreadable HTTP 429 still stops collection and preserves the cooldown.
A clean transient response can
receive one paced retry. Timing is recovered from the last trusted workflow
backup and source metadata and uploaded before publication credentials are
created.

One collector shares the five-hour window across access, pagination, details
and reconciliation. Each verified detail is formatted immediately. A budget
stop or a gap after verified progress produces partial status. Refusals
remain blocked and other failures without progress remain failed. All three
report failure in Actions and preserve the last full success. The writer merges
the verified subset and cleans expiries even with zero progress. A first
incomplete attempt creates a pair only with eligible records. Failed timing
recovery stops access and leaves the trusted backup intact while allowing
cleanup from the prior snapshot.
