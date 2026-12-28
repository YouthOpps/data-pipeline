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
after reading details. Missing pages or changed inventory fail the refresh.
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
conservative UTC−12 end of day.

[The ordinary workflow](../../.github/workflows/fetch-us-ford.yml) runs at
19:37 UTC, on scoped main pushes or by manual dispatch. The Ford publisher
queue serializes runs. Each run checks robots with YouthOppsBot before
collection. Requests wait at least 12.2 seconds after completion, with at
least 30 seconds between inventory pages. Longer publisher delays take
precedence. Active refusals stop collection. A clean transient response can
receive one paced retry. Timing is recovered from the last trusted workflow
backup and source metadata and uploaded before publication credentials are
created.

Only a complete scan can replace the source pair. A failed or blocked scan
retains the last good records and success time and updates failure metadata
when a previous successful pair exists. The first failed scan creates no pair.
