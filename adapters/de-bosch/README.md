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
   refusals, challenges and prohibitions on required routes result in
   `blocked`. Optional disallowed links or their disallowed redirects are
   skipped without requesting the prohibited route. Named programme details,
   reviewed seed pages and advertised pagination are required. No other
   country site or vacancy portal is used to work around restrictions.
3. [get_data](get_data.py) reads the directories, known public detail routes,
   relevant linked student or graduate pages and same-origin pagination.
   A programme page returning 408 or a server error gets one paced retry. Local
   page failures leave other permitted URLs scannable. If robots rules
   cannot be read, collection skips that origin and records the gap.
   A repeated next page stops that pagination path. Other links, hubs and
   markets remain eligible for collection. Duplicate links to the same
   pending page require only one request. A 404 or 410 can
   remove an optional link from the scan. Publication requires independent
   evidence for each previously current programme from that link. Missing
   required pages and unresolved failures prevent publication. Refusals, challenges and
   throttling stop collection immediately.
   The main content or document must reach its end. Each directory must have
   readable programme evidence, lead to such evidence within its own scope or
   explicitly list no programmes. A link alone cannot satisfy that requirement.
   Actual anchors in page navigation to the exact reviewed directory and detail
   routes also count as discovery links, with fragments removed; arbitrary
   navigation destinations do not. If a reviewed directory remains unresolved,
   the production log identifies its reviewed links and descendant counts.
   Headings and section boundaries keep facts with their programmes. Every
   named programme link must provide evidence of that programme (or a clear
   empty result); another readable programme cannot substitute for it.
   Unreadable advertised sections stop publication. If a reviewed detail
   route lacks programme evidence, Actions logs the bounded public heading
   hierarchy, exact-name matches and scoped evidence flags for diagnosis,
   not the response body. An unreadable advertised South African learnership
   logs the exact heading or inline label and nearby section boundaries,
   text lengths and evidence indicators, not adjacent prose. On the global
   JMP detail page, the reviewed
   trainee-program feature group supplies international assignments, rotations
   and mentoring evidence beneath its exact programme heading. Its observed
   feature-group H2 is part of that record, not another programme. Subsequent
   trainee perspectives, alumni stories and FAQs are outside that group.
   A canonical programme detail H1 can also own an explicit introductory
   H2 and supporting application or eligibility sections across separate HTML
   sections, as observed on the India JMP page. Video, testimonial, alumni,
   related-programme and generic apply-now headings stop that context. A
   related-programme group is not an independent programme; its named cards
   and actual advertised links remain subject to normal evidence checks.
   A career progression story and a promotional sentence inviting successful
   interns to the student programme are narrative headings, not separate
   opportunities. The observed patterns are excluded from programme names and
   mark boundaries for scoped facts. Actual named programme links and reviewed
   detail routes remain subject to their own evidence checks.
   Whole-name aliases retain
   legacy identities, while a distinct named internship or trainee track is
   not folded into the generic programme. On the Africa directory, the
   evidenced `Learnerships in South Africa` section shares the legacy identity
   of its parent `Learnerships` label. US internships and co-ops remain
   separate identities; explicitly shared requirements apply to both. New
   tracks use their page and a unique native section ID or normalized name.
   A directory and detail with the same normalized name are deduplicated.
   Linked named programmes can be added without an expected record count.
4. [publish.py](publish.py) keeps the first 24 hexadecimal characters of
   SHA-256 over `de-bosch|<programme key>` and preserves matching first-seen
   timestamps. It publishes only concise supported facts and official links.
   An overview does not establish a current job or applicant citizenship.
   Prioritize the currently stated programme-specific age, enrolment and
   degree, grades, sponsorship, academic, experience and institute requirements over
   generic programme descriptions. Only explicit application availability
   establishes open status. A future deadline alone leaves status unknown.
   Closed calls and elapsed deadlines leave the current inventory. Previously
   published calls with a confirmed deadline remain marked `expired` through
   six calendar months after that deadline. An explicit closure without a
   new deadline uses the previous verified deadline. Renewals take precedence.
   Date-only deadlines remain valid through the publisher's calendar day in
   India, Singapore and South Africa. For country-wide US and Canadian
   descriptions without a specified zone, use the latest ordinary country
   day (Honolulu and Vancouver respectively); global and unspecified Africa
   deadlines retain UTC−12. Explicit offset timestamps retain their instant.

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
The Actions summary reports the stored count, including retained expiries.
Failures retain the last successful data and timestamp. Metadata distinguishes
`success`, `failed` and `blocked` with website-compatible `success` or `fail`
status. No past workflow receipts or page hashes are needed to start.
