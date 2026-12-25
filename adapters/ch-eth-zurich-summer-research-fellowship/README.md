# ETH Zürich Student Summer Research Fellowship

> **Current execution:** run [fetch-ch-eth-zurich-summer-research-fellowship](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-ch-eth-zurich-summer-research-fellowship.yml) in GitHub Actions. Source test scripts and separate QA workflows are retired. Any earlier test commands, acceptance conditions or run evidence below describe historical revisions only. See the [current collection rules](https://github.com/YouthOpps/ai-workspace/tree/main/skills/adapter).


This adapter indexes the annual fellowship cohort published by the ETH Zürich Department of Computer Science. It checks the two application windows for agreement, reads the official research dates, verifies the posted closing timezone and confirms the stipend and travel and visa coverage. Each cohort has one stable identifier based on the fellowship year. The official application page is the public record URL. The adapter does not query, sign in to, or submit an application through SiROP.

The application page gives the academic and English-language requirements. The department FAQ separately describes nationality eligibility and the exclusion of current ETH students. The adapter does not infer either condition from the application page or map citizenship restrictions into country codes. Applicants can check the full conditions on the official programme and FAQ pages.

Both application labels remain mandatory. A repeated label is accepted only
when its complete date, time and time zone captures exactly match the previous
occurrence. A malformed or conflicting repetition fails collection.
[Run 50401459565](https://github.com/YouthOpps/data-pipeline/actions/runs/50401459565)
received HTTP 200 for the application page but reported only a format error.
The Action now identifies the failed parser check without logging page text.

## Closed application season

[Run 50500256371](https://github.com/YouthOpps/data-pipeline/actions/runs/50500256371)
found a closure indicator with no range, clock, time zone or year in the
application window. Production can retire an expired cohort only after a
fresh, explicit closed-window statement on the verified official page.
An unresolved period, competing application information, newer cohort year,
missing prior publication or future deadline fails the refresh. The atomic
publication replaces expired data with an empty list and keeps only the
verified cohort ID and cutoff as closure evidence in metadata. Later closed
refreshes still require the official statement. A new complete cohort resumes
the ordinary validation path. The nonpublishing live test requires one record.

[Run 50500891837](https://github.com/YouthOpps/data-pipeline/actions/runs/50500891837)
detected competing application evidence. A dated application period can
coexist with an explicit closure only when its validated Zürich cutoff
matches the expired published deadline exactly. Additional unlabelled
windows, different periods and new application signals still fail. The
Action reports only conflict flags and counts.
[Run 50501402476](https://github.com/YouthOpps/data-pipeline/actions/runs/50501402476)
found a single dated range and no opening or deadline signal. A labelled
period may contain brief surrounding prose if the sole range matches the
expired cutoff. Other numbers, dates, extensions and conflicting statements
in that prose require review.
The closing zone accepts CET or CEST and their full English names.
[Hosted check 50499044111](https://github.com/YouthOpps/data-pipeline/actions/runs/50499044111)
exposed the previous rejection of CET. The offset must still match Zürich
on the closing date.
The closing clock may follow a comma or “at”. Zone parentheses must be
balanced and the final full stop is optional. [Run 50499218024](https://github.com/YouthOpps/data-pipeline/actions/runs/50499218024)
could not parse the application window. For unmatched windows, the Action
reports only the number of explicit years and whether a range, clock, zone
or closure indicator is present. A closure indicator cannot supply a deadline.

- [Application page](https://inf.ethz.ch/studies/summer-research-fellowship/how-to-apply.html)
- [Programme](https://inf.ethz.ch/studies/summer-research-fellowship.html)
- [FAQ](https://inf.ethz.ch/studies/summer-research-fellowship/faqs.html)

The adapter requests the publisher robots route and the single canonical application page. The [first hosted capture](https://github.com/YouthOpps/ai-workspace/actions/runs/44492347248) returned an unavailable robots file and the public application page. The adapter honors explicit rules, applicable indexing directives and publisher restrictions and preserves the acknowledged request history. The university's [copyright statement](https://ethz.ch/en/footer/disclaimer-copyright.html) restricts storing copies of pages or their parts on other servers and permits linking and attributed citation. The [departmental notice](https://inf.ethz.ch/footer/disclaimer-copyright.html) linked by the application page was checked through a [bounded hosted run](https://github.com/YouthOpps/ai-workspace/actions/runs/44506872846). The notice receipt identifies copy, storage and consent provisions. Live verification processes the original responses and consumer checks in memory, retaining source attribution, derived integrity evidence and request state. The adapter does not export publisher HTML, images or contact details.

A daily full refresh at 18:41 UTC reconciles the single annual record. There is no published incremental inventory. Publication removes expired records at the exact official time following complete successful collection and keeps the previous dataset on failure. GitHub Actions owns source request history and exclusive collection. The sole nonpublishing hosted test runs `python -B adapters/ch-eth-zurich-summer-research-fellowship/test_adapter.py` under the reviewed native Action. Production uses `python -B adapters/ch-eth-zurich-summer-research-fellowship/adapter.py --publish` and the separately authorized first-run handoff. See [issue #456](https://github.com/YouthOpps/data-pipeline/issues/456).

The [original hosted collection](https://github.com/YouthOpps/data-pipeline/actions/runs/44508215864) verified the complete 2027 cohort. The current website consumer accepted the complete result and the valid empty result at the exact cutoff. The first production workflow checks the settled state and sole retired native workflow owner against the [reviewed transition](https://github.com/YouthOpps/data-pipeline/issues/456#issuecomment-7006967774). Later runs restore the newest authenticated producer attempt. A missing owned artifact or unresolved publisher state stops collection.
