# FRSE public programmes and calls

[FRSE](https://www.frse.org.pl/) is the Polish national agency for Erasmus+
and the European Solidarity Corps. The [production Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-pl-frse.yml)
runs daily at 07:45 UTC with the shared FRSE queue.

## Collection

The public calendar returns JSON with HTML cards and pagination. Start at
page one with the website's unfiltered configuration and follow every
advertised page. Include static programme cards separately. Mixing the
implicit initial page with the filtered pages duplicated calls in
[#384](https://github.com/YouthOpps/data-pipeline/issues/384).

No complete API or RSS/Atom inventory has been established. The calendar
covers events only. Use the public funding and competition directories,
recruitment page, programme links and current announcements for other
opportunities. Read semantic HTML for conditions, application windows and
eligibility. Preserve attribution, supporting links and material digests.
PDF-only terms remain unverified.

Read every advertised page of the public news index using the website's
history parameters. News dates describe publication and the calendar groups
events by month. Neither route guarantees descending application deadlines
or a position for unknown deadlines. Scan all pages for renewals.
The public listing script returns the same
kind of HTML cards inside JSON. No complete API or feed was advertised.
Cards carry titles, dates and categories. Check every headline, including
duplicate cards, and fetch each selected URL once through the detail queue.
Inspect articles with missing headlines. Alternate FRSE routes require
an independently discovered detail or a verified news article layout.
Repeated pages, ambiguous links and missing targets leave coverage gaps.
Use the same current-round paragraphs and labelled fields for news
selection and deadline extraction. Check tentative wording in the closing
statement so an estimated grant amount elsewhere cannot mask a deadline.
Headlines without call
wording can escape discovery. Recheck previously published news links
and current recommendations alongside the index ([#537](https://github.com/YouthOpps/data-pipeline/issues/537)).

Exclude results-only stories, nomination-only awards and supporting pages.
Retry missing details (HTTP 404 or 410) once through the shared budget
while continuing discovery. After a missing inventory page or exhausted
retries for timeouts, interrupted reads and transient server errors,
continue known independent pages and details. Log affected paths and page
numbers. A missing first page prevents discovery of dependent pages.
Continue through invalid calendar responses, malformed cards and broken
links. Deduplicate identical contest titles and targets. Repeated pages
and unresolved coverage gaps fail the refresh after independent discovery.
After traversal, skip missing annual rules
only when every referring article links directly to the same edition.
Check the headline and elapsed application deadline together. Otherwise
verify a newer current or future edition and its regulations through a
catalogue card or the same-origin programme's main content. Exclude
navigation and footer links. Require one unambiguous successor. An earlier
edition needs an explicit application window extending into the current
year. Use the article's publication year
or explicit edition to identify that reference. A year alone never supplies
a closing date. Conflicting years and renewals require further verification.
Previously published targets and catalogue references require separate
verification. For missing award rules, require one same-origin overview on
the current contest card and verify the organiser's nomination or self-application
instructions. Reject ambiguous alternatives and independent references to
missing rules. Use current card links for supporting material. Keep the
historical award hash separately for identity continuity. Treat a catalogue
target with a discovered child notice or annual contest as a programme
directory. Read the child separately. Exclude child cards and standalone
action links from the directory's own application evidence and dates. Use
the full programme content when attaching supporting information. If every
application window on a directory has elapsed, use the latest closing for
expiry. An explicit renewal starts a new application window.
Other unresolved details leave the refresh incomplete.

Eligibility and dates available only in PDFs or external forms remain
unverified.
The Canada fair and the Warsaw forum advertise registration. Their event
dates describe attendance and neither notice states a closing date.

## Dates and publication

Canonical URLs, recruitment references and named offer fragments preserve
identities. For verified returning records absent from the current pair,
recover creation and first-seen timestamps from the approved pre-refresh
revision when source, ID and URL match. Keep the update
timestamp for unchanged records. Explicit closures exclude even undated
calls. Check the edition and application window before applying historical
closure wording. Date-only deadlines run through the Warsaw calendar day. When an
application closing statement gives a time, store the Warsaw instant with its UTC offset.
Prefer a timed statement over a date-only repeat for the same day.
Unknown deadlines stay unknown. Retain the original deadline for confirmed
early closures when the publisher removes it. Forward newly established or
corrected elapsed deadlines for previously published records with expired
status.
Shared publication removes elapsed deadlines and confirmed closures on
every attempt. New calls due today or within the next three Warsaw calendar
days are excluded. Existing calls stay until actual expiry.
Merge matching news and calendar notices
when the title, slug and registration links agree. Keep the earliest
published identity. For multi-session events use the last registration
date. Exclude completed events based on attendance evidence. Project
funding deadlines and cancellation dates do not extend registration.

Each origin requires a robots check. All requests share the YouthOppsBot
budget, including redirects and retries. The default gaps are 12.2 seconds
after a response and 30 seconds between inventory pages, with at most five
starts per minute. Respect stronger publisher delays and current refusals.
Restore timing from the main workflow backup and published metadata. Save
timing before publication. The single collection worker uses the shared
five-hour window from client creation through the last request. If timing
restoration fails, skip publisher access, preserve the backup and submit
an empty partial refresh for expiry cleanup. On interruption,
format downloaded details and submit verified records and closures. Incomplete
scans preserve unseen unexpired records and the last full success timestamp.
The Action reports the failure or refusal after publication. Complete scans
replace the source pair atomically.
