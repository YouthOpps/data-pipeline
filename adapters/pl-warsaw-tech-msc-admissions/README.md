# Warsaw University of Technology international MSc admissions

The International Students Office publishes the [MSc calendar](https://www.students.pw.edu.pl/index.php/How-to-Apply/Admission-to-M.Sc).
The collector follows its programme admission links and reads each registration
window. It links to the publisher and leaves the IRK application service alone.

On 28 December 2026 the advertised RSS feed returned 404. The pages exposed
no complete API, embedded schedule or pagination. The visible HTML covered
one February 2027 intake and two October 2027 rounds each for Architecture
and Urban Planning. The February application period ran from 2 November to
7 December 2026. The 20 January 2027 deadline applies to qualified applicants'
documents. The October programmes list provisional May and August registration.
Both second rounds exclude applicants who need a student visa for Poland.
Earlier interview and document dates in the procedure text describe 2026.

The general intake ID uses the cohort month and year. Programme rounds add
the programme and round number. A date-only application deadline includes
the whole day in Europe/Warsaw. Announced rounds with provisional months
have unknown status and a null deadline. Successful publication retains
previously published rounds as expired for six calendar months after their
application deadline, even if they disappear from the calendar. A renewed
round takes precedence. Unseen past rounds are excluded. The stored count
includes retained rounds. Successful refreshes preserve creation and
first-seen times and advance the update time only when content changes.

The [daily Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pl-warsaw-tech-msc-admissions.yml)
runs at 19:39 UTC in the Warsaw publisher queue. It checks robots first and
paces requests at least 12.2 seconds apart after completion, with 30 seconds
between inventory pages. It honors stronger restrictions and backs up timing
before creating the publication token. A complete scan replaces the source
pair atomically. An incomplete scan retains the last good records and reports
the failed stage in metadata when a prior successful pair exists.
