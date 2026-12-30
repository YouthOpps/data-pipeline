# Eurodesk Deutschland Last Minute Markt

The [public listing](https://www.rausvonzuhaus.de/lastminute) supplies
vacancy cards for volunteering, exchanges, vocational training, student
internships and travel scholarships. The publisher's [imprint](https://www.rausvonzuhaus.de/impressum)
allows attributed partial reuse for youth information. Each record links
to the original vacancy and credits Eurodesk Deutschland / IJAB. Use factual
summaries without images or third-party descriptions.

No complete official API, RSS or Atom feed has been established. The
listing provides the necessary fields in one response, including older
calls. A sitemap of links would require additional detail requests.
Read every card and require a complete document and numeric detail IDs.
Count identical cards once. Report conflicting cards by vacancy ID and
finish scanning known permitted pages before failing the refresh.
A missing inventory fails the refresh. A complete inventory with
only expired calls can publish an empty list once retention ends.
After a local page failure, scan the remaining known listing pages.
Retry connection failures, HTTP 408 and transient server errors once
with normal pacing. A missing or unreadable listing page still fails
the refresh. Detail links identify cards and are never fetched.

Use the publisher's programme and country labels. Host country alone
does not establish applicant nationality. Preserve the reported project
dates and application deadline independently. A deadline after the
project start remains valid. Flag contradictory dates for confirmation,
leave reversed intervals unset and retain the original text as evidence.
Unknown closing times use the website's conservative end of day in
UTC−12. A deadline on that day has unknown status. Preserve existing
ID hashes and first-seen dates. Only changed content advances updated_at.
After a complete refresh, the shared writer keeps previously published
vacancies as expired through six calendar months after their deadline,
even if the card disappears. A revised deadline takes precedence.
The published count includes retained records.

When a card disappears on its closing day, keep its previous revision
and ID in `pending_expiry` outside the listing. A failed scan preserves
those references. On a successful refresh, a returning card takes
precedence. Otherwise the shared retention function uses the original
record and stamps once the deadline elapses. Withdrawals before the
closing day and undated withdrawals are excluded.

For [#1246](https://github.com/YouthOpps/data-pipeline/issues/1246),
the first successful refresh also compares the immutable publications
immediately before and after the documented loss. Only missing cards
with a deadline on that refresh's closing day qualify. Subsequent
refreshes use the recorded pending references. The shared writer reads
only the referenced identities from this source's published revisions,
prefers the immediate baseline and applies the same closing-day zone
and retention window to the complete update.

The daily workflow runs at 14:33 UTC and serializes publisher access.
The bot checks robots before the listing and applies at least 180 seconds
after each physical response. Respect stronger waits, rate headers and
current refusals. The workflow saves timing before requesting a publication
token. Only the formatted update is passed between steps on the runner.
A failed collection preserves prior records and success time and reports
failure metadata when a prior successful pair exists.

## December 28, 2026 host check

Robots and the listing returned HTTP 200. All 463 detail links matched
unique cards. The listing advertised a site map and no vacancy feed,
API or next page. All records passed the website record validator.
Of 464 prior records, 461 remained. Three disappeared on their stated
deadline (7151, 7210 and 4848). The publisher extended 8014 to January
14, 2027. The twelve existing deadlines after project start remain.
The Trento title still carries the publisher's Deutschland label.

The previous parser excluded two conflicts. Card 7418 has a reversed
project interval and a January 15, 2027 deadline. Card 7659 lists a
November 20, 2027 deadline after its September 1 project end. Both are
retained with unknown status and a warning. Eligibility requires
confirmation from the publisher.
