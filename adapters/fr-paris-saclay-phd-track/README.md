# Université Paris-Saclay PhD Track

The [programme announcement](https://www.universite-paris-saclay.fr/phd-track-programme-daccompagnement-vers-le-doctorat)
is the inventory for this annual doctoral pathway. The official page and
response advertise no API, RSS or Atom feed for the call. The embedded JSON
configures Drupal. Article dates, the site map and linked documents do not
provide a complete application calendar. The English alternate represents the
same programme. The French page has one calendar and no pagination.

The collector reads the visible application row and checks the submission
heading against it. It verifies the applicant tracks, Graduate School contact,
mentoring, master's funding and conditional doctoral contract. The cycle's
ending year identifies the call. For an explicit closure, the collector
matches that year to a published ID and marks the record expired. It uses
the stated deadline or the matching record's verified date when the page
omits it. Unidentified withdrawals and unseen expiries are excluded.
Conflicting calendars or missing essential facts fail the refresh.
An unchanged record keeps its creation, first-seen and update times.

The 2026–27 call offers ten places across all disciplines. Four are for
sustainable development and six have no designated theme. Applicants must
be current Paris-Saclay M1 students or second-year engineering students
planning a Paris-Saclay M2 in year three. They must contact the relevant
Graduate School before applying. The programme prohibits gap years and
combining its funding with other excellence scholarships.

Applications run from 5 January to 5 March 2027 at 11:00. The announcement
gives no timezone. The summary retains the hour and the public deadline
remains date-only. Collection expires the call at 23:00 UTC on 5 March,
the latest possible 11:00 at UTC−12. The website uses the end of the date
for its own display. The submission label announces 5 January without a link.
Status stays unknown until a usable application link and the opening
window coincide.

[The source workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-fr-paris-saclay-phd-track.yml)
runs daily at 18:54 UTC in the `youthopps-saclay-publisher-v1` queue.
`main.py` combines the latest trusted timing backup with source metadata.
`get_data.py` checks robots and the actual target before requesting content.
Requests use YouthOppsBot and observe at least 12.2 seconds after completion,
five starts per rolling minute and 30 seconds between inventory requests.
Longer publisher waits take priority. A refusal stops collection. Transient
connection or server failures and throttling allow one paced retry.

The Action saves timing before creating a publication token. `publish.py`
commits the source pair atomically on success. The shared writer retains
previously published calls as expired through the end of the day six calendar
months after their deadline in UTC−12. A renewed call takes precedence.
The published count includes retained records. A failed or blocked refresh
updates only existing metadata and preserves the last successful records.
The collection and formatting functions also run in memory without publication
credentials for an authorized development check.
