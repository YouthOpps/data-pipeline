# Bosch student and graduate programmes

The [production workflow](../../.github/workflows/fetch-de-bosch.yml) runs
daily at 10:58 UTC, on relevant main pushes and by manual dispatch. The
existing Bosch concurrency group serializes runs. The job uses a standard
Ubuntu runner, Python 3.12 and no paid services.

## Scope

[Original integration evidence](https://github.com/YouthOpps/data-pipeline/issues/119#issuecomment-6101615956)
covers programme overviews. No worldwide vacancy inventory, complete public
programme API or feed was established. The source reads the official HTML
directories and programme descriptions.

| Bosch website | Programme information |
| --- | --- |
| [Global careers](https://www.bosch.com/careers/) and [career opportunities](https://www.bosch.com/careers/career-opportunities/) | Junior Managers Program and relevant linked programmes |
| [India](https://www.bosch.in/careers/students-and-graduates/) | Trainee and management programmes, apprenticeships, IIT recruitment and internships |
| [Singapore](https://www.bosch.com.sg/careers/students-and-graduates/) | Graduate management, research, internships, theses and students@bosch |
| [US graduates](https://www.bosch.us/careers/start-your-career/graduates/) and [US students](https://www.bosch.us/careers/start-your-career/students/) | Rotational development, student internships and co-ops |
| [Canada](https://www.bosch.ca/careers/students-and-graduates/) | Graduate Specialist Program |
| [Africa](https://www.bosch.africa/careers/students-and-graduates/) | Graduate Experience Program and South African learnerships |

The original [US graduate page change](https://github.com/YouthOpps/data-pipeline/issues/514)
and [Africa directory change](https://github.com/YouthOpps/data-pipeline/issues/659#issuecomment-8063637263)
failed full-page fingerprint comparisons. The current collector extracts
programme names, sections and links from the live pages. Changes to unrelated
navigation, legal text or presentation do not by themselves reject a run.

## Collection and publication

[main.py](main.py) runs four stages.

1. [HTTP access](../../common/http_access.py) starts each origin with its
   own robots.txt request. Every request identifies the crawler as
   `YouthOppsBot/1.0 (+https://youthopps.org/bot/)`.
2. [Robots](../../common/robots.py) checks each directory, detail and redirect
   on its own origin. A missing file (404 or 410) permits access. Explicit
   refusals, challenges and applicable prohibitions result in `blocked`.
   No other country site or vacancy portal is used to work around restrictions.
3. [get_data](get_data.py) reads the directories, known public detail routes,
   relevant linked student or graduate pages and same-origin pagination.
   The main content or document must reach its end. Each directory must have
   readable programme evidence, lead to such evidence within its own scope or
   explicitly list no programmes. A link alone cannot satisfy that requirement.
   Headings and section boundaries keep facts with their programmes. A missing
   advertised programme section stops publication. US internships and co-ops
   remain separate identities. New tracks use a native section ID or detail
   path where available, with a name fallback for shared pages.
   Linked named programmes can be added without an expected record count.
4. [publish.py](publish.py) keeps the first 24 hexadecimal characters of
   SHA-256 over `de-bosch|<programme key>` and preserves matching first-seen
   timestamps. It publishes only concise supported facts and official links.
   An overview does not establish a current job or applicant citizenship.
   Only explicit application availability establishes open status.
   A future deadline alone leaves status unknown. Explicitly closed calls and
   expired application deadlines are excluded. Date-only deadlines remain
   valid through the end of the calendar day in UTC−12 when no zone is given.

One [request timer](../../common/rate_limit.py) covers all six origins,
including retries and redirects. The collector completes one origin before
starting the next. Origins share request history and active cooldowns.
A faster quota on one host never accelerates another. Active quotas, Retry-After and
robots delays apply. Defaults are at most five starts per minute, 12.2
seconds after completion and 30 seconds between inventory requests. A 429
stops collection and retains the cooldown. Without a usable Retry-After,
the fallback starts at 30 minutes and doubles on repeated throttling.

Collection has 50 minutes within a 60-minute job. The App token is created
only after collection. The [writer](../../common/data_source.py) atomically
commits the source's data.json and metadata.json on a complete refresh.
Failures retain the last successful data and timestamp. Metadata distinguishes
`success`, `failed` and `blocked` with website-compatible `success` or `fail`
status. No past workflow receipts or page hashes are needed to start.
