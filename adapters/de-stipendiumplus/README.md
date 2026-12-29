# StipendiumPlus

The Arbeitsgemeinschaft der Begabtenförderungswerke der Bundesrepublik
Deutschland publishes shared funding and training information. The ordinary
Action runs at 23:45 UTC with the existing publisher queue.

The homepage advertises WordPress REST and no RSS or Atom feed. The public
pages endpoint supplies the article bodies, parent links and canonical URLs.
The December 28 host check returned 100 and 15 pages, matching the reported
total. The collector checks pagination and unique identities before formatting.
The first page sets the pagination bounds. The collector continues through
those pages after a local transport error, missing page, malformed batch or
inconsistent pagination. An unresolved gap fails the refresh and preserves
the previous records. Repeated IDs with identical URLs and bodies count once.
Conflicting pages fail reconciliation. Article bodies come from the inventory.
This covers the shared programmes without crawling external providers.
Portraits, individual foundation profiles, advice and representation are
outside scope. The student and apprentice pages describe one distinct
Aufstiegsstipendium. Foundation-specific deadlines vary.

Academy editions are discovered below the parent page. The Berlin calendar
determines whether an event has ended. The August 2025 retrospective is
excluded. The September 2027 event has a month-level registration announcement
and no exact application deadline. Event dates are separate from deadlines.
Programme tracks preserve the original IDs and first-seen timestamps.

Application deadlines include the full closing day in Europe/Berlin.
After a complete refresh, the shared writer retains previously published
records with elapsed deadlines as expired through the date six calendar
months after closing. Current renewals take precedence. The published count
includes retained records.
An explicit early closure uses the current application deadline or, if
omitted, the previously published deadline for the same programme.

The Action restores timing before collection, saves the timing backup before
token creation and publishes the pair atomically. Failed collection retains
previous data. For host verification use get_data and format_records in memory
with the prior snapshot and no publication credentials.

The initial 12.2-second request and 30-second inventory gaps come from the
digest-verified timing artifact 18018771754 of scheduled run 52216470427.
Its wait ended on 2026-12-28 at 03:25:14.210 UTC with no active refusal.
The later host pass found no stronger limit or outstanding hold. Before merge,
check for newer runs and carry forward any stronger timing or active wait.
Subsequent runs combine the current metadata and workflow timing backup.
