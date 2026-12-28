# IPDJ public opportunities

The [ordinary workflow](../../.github/workflows/fetch-pt-ipdj.yml) runs daily
at 22:01 UTC and serializes requests to the Portuguese Institute of Sport and
Youth. It backs up publisher timing before obtaining the publication token.

The [IPDJ portal](https://ipdj.gov.pt/) exposes youth and sport resources
through topic directories. The former programme directory redirects to
services. The applications page may explicitly report zero results. The
former online calendar returned HTTP 410. Its historical sessions need
current enrolment evidence to qualify.

The public listings advertised no complete API or feed during route
inspection. Topic pages embed resources beyond the visible first page.
The [news archive](https://ipdj.gov.pt/noticias) embeds titles, summaries,
tags and dates. The public listing uses the pagina parameter. Follow every
page to the advertised total and check for duplicate slugs. Read the
deduplicated candidate details for eligibility, grouped offers and deadlines.

Exclude reports, explicit closures, completed events and expired calls.
Date-only deadlines include the closing day in Europe/Lisbon. Keep unknown
deadlines when the publisher supplies no unambiguous closing date.
Reconcile IDs and first-seen timestamps against the previous source pair.

The inventory job produces one sorted, unique detail plan. Two serial
workers read successive halves and pass forward only parsed records,
remaining URLs, coverage counts and timing within the same run and attempt.
For recovery, select **Re-run all jobs**. Each attempt starts with a fresh
inventory and restores applicable publisher waits. Partial reruns cannot
reuse another attempt's collection results.
The final writer checks coverage and formats the complete result. Each
worker checks robots and restores the strongest applicable publisher waits.

The collector checks robots and uses one request budget. A partial scan
preserves the last successful data. Only a complete result can replace it.
