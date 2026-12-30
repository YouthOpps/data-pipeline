# Riga Technical University funding

The [ordinary workflow](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-lv-riga-technical-university.yml)
is paused. Keep [issue #16](https://github.com/YouthOpps/data-pipeline/issues/16)
open. The October [production content refusal](https://github.com/YouthOpps/data-pipeline/actions/runs/38737282568/job/116429694181)
and the December [robots challenge](https://github.com/YouthOpps/data-pipeline/issues/16#issuecomment-8136890692)
are independent evidence. The source hold in main.py applies before publisher
access, including after the old pacing archive expires. A maintainer must
review evidence resolving both restrictions and any outstanding publisher
timing before changing the hold. Archive expiry and elapsed spacing grant
no access. Keep the workflow disabled during review and merge.

## Discovery

The [doctoral funding index](https://www.rtu.lv/en/studies/doctoral-studies/scholarships-and-grants)
is the stable entry point. The earlier assessment found no complete permitted
API or feed. The [national scholarship programme](https://github.com/YouthOpps/data-pipeline/issues/16#issuecomment-8200384589)
covers only part of the scope. The HTML collector follows English funding
links and next-page links. It reads doctoral panels, linked ERDF notices,
postdoctoral applications, state scholarships and outgoing Erasmus mobility
routes. It skips FAQs and policy links. Programme overviews with no announced
round have unknown status. It uses project and selection identities for calls
and programme identities for ongoing awards. A missing notice can fall back
to the listing only for a verified elapsed closing day. Conflicting notices,
unreadable funding pages and missing families prevent publication.

The current HTML navigation and completeness are unverified. Before accepting
the first permitted refresh, compare the discovered links, application terms
and deadlines with the full official inventory. Historical summaries lack the
original page markup. Recheck all doctoral, postdoctoral, state and mobility
routes, including older open calls and any continuation links.

## Collection and publication

The workflow retains its daily 12:59 UTC schedule, scoped push and manual
triggers, upstream main guard and publisher queue. main.py checks HTTP and
robots before get_data.py collects. The shared YouthOppsBot identity applies
to all requests. The publisher budget includes redirects and retries, five
starts per rolling minute, at least 12.2 seconds after completion and 30
seconds between inventory pages. Longer robots delays, active quotas and
Retry-After take precedence. A 429 doubles spacing and applies at least
30 minutes of backoff, increasing with repeated throttling. Publisher access is confined to the ordinary Action so a separate host
cannot introduce an unshared restriction. Before lifting the source hold,
independently reconcile the latest host and Action budgets, including any
outstanding embargo and doubled spacing. The October timing values remain
unverified. Actions checks the latest observed collection by completion time,
including earlier attempts of the current run and reruns of older IDs.
An observed collection requires a matching handoff. With no observed
collection, the current attempt starts tracking from available timing and
known restrictions. The source hold survives expiry of the 90-day backup.

Only publish.py receives publication credentials. On a complete scan it
uses the shared atomic source pair and retention rules. Previously published
expired calls remain for six calendar months. An unspecified closing zone
uses the conservative end of the date in UTC-12. Riga times use Europe/Riga. Explicit EET closing times
retain their offset. Access-request milestones and undated recurring windows
do not become application deadlines. Failed or blocked scans preserve the
previous data and success time. A first failure creates no source folder.
