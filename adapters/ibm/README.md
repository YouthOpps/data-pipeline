# IBM early-career programmes

The [ordinary Action](../../.github/workflows/fetch-ibm.yml) runs daily at
13:39 UTC and on scoped pushes or manual dispatch on main. The publisher
queue is youthopps-ibm-careers-publisher-v1.

## Coverage

Start at [IBM Careers](https://www.ibm.com/careers). Follow the entry-level
hub, its programme cards, next pages and linked programme articles. Retain
the card descriptions, application guidance and official links. Search
links point applicants to IBM and are outside the collection frontier.
The internship article supplements the internship hub. The co-op comparison
describes summer internships specifically. Sales Accelerator retains its
two tracks in one record. Assignment countries describe destinations.
Nationality remains unspecified. Individual vacancies, job alerts, advice
and employee stories fall outside the inventory.

The December 28, 2026 host check found four cards on
[one listing](https://www.ibm.com/careers/career-opportunities), a linked
Sales Accelerator article and five programme records. The vacancy API
serves a different scope. The pages advertised no programme feed. JSON-LD
described WebPage entries and embedded JSON supplied image settings.
Neither provided the complete card and article inventory. The adapter uses
the public HTML for those facts. The observed count is evidence of this
pass only.

IDs use the first 24 hexadecimal SHA-256 characters of the source slug,
a vertical bar and the programme URL, prefixed with ibm-. Title edits
preserve identity. Original creation and first-seen times survive refreshes.
Only material changes advance the update time. Availability stays unknown
without explicit evidence. Closed programmes leave the current inventory.
Ambiguous application closings retain their text. Explicit ISO instants
use their offsets. Date-only closings without a known zone use the site's
UTC-12 end-of-day convention for the global inventory.

On a complete refresh, the shared writer retains previously published
programmes as expired for six calendar months after their deadline.
For an explicit early closure, the current verified deadline takes
precedence over the previous one. Renewals replace expired records.
The final count includes retained records.

## Access and publication

The bot checks [robots](https://www.ibm.com/robots.txt) first and applies
the [terms](https://www.ibm.com/legal/terms) and per-path rules. The same
budget covers redirects and retries. Minimum gaps are 12.2 seconds after
each request and 30 seconds between inventory requests. Stronger waits
take precedence. The main workflow restores timing from the latest trusted
backup and source metadata and uploads timing.json before token creation.

The collector retries transient request failures once under the same
budget. After an isolated failure it continues with known permitted URLs.
Missing listings or details, including HTTP 404 and 410, can hide linked
programmes. These gaps, failed redirects and incomplete pagination prevent
publication. Refusals, challenges and publisher deferrals stop collection.

The collection step formats records in memory and passes the result to
publication in the runner's temporary directory. The publication step
writes the source pair atomically on success. A partial scan, repeated
pagination target or refusal preserves prior records and the last success
time. Failure metadata requires an existing successful pair.
