# Fulbright Belgium and Luxembourg

The daily Action runs at 08:50 UTC in the
`youthopps-be-fulbright-belgium-luxembourg-publisher-v1` queue. It also
supports manual dispatch and pushes to this adapter or its workflow on main.

## Official inventory

The [commission](https://www.fulbright.be/) advertises a WordPress API and
an RSS feed. On 28 December 2026 the feed contained no items. The
[public pages API](https://www.fulbright.be/wp-json/wp/v2/pages?per_page=100)
returned 30 pages on one API page. The outgoing directory matched its
rendered API content. The API also supplies the older programmes, application
labels, eligibility, partner amounts and Elementor identifiers. The collector
reads through the declared total and resolves each directory against the full
page index, including links outside the directory path. Linked call pages
supply additional evidence. External catalogues remain delegated.

The collector retries transient request failures with the same pacing. Once
the API declares the page range, it scans remaining pages after a local failure.
Missing inventory pages or unresolved linked details prevent publication.
Publisher refusals and challenges stop the scan.

The Belgian and Luxembourgish directory linked four awards, the US directory
five and the partner directory one. The API also included the closed student
SUSI and Florida Polytechnic calls. The closed 2027–28 cohort covered graduate,
doctoral, postdoctoral and both Harvard Boas tracks. Independent LL.M. partner
offers remain programme overviews. The commission delegates external catalogues
and university admission to their respective providers.

The scan retained 31 LL.M. offers, five US-facing programmes and one Belgian
secondary educator SUSI call. The educator call identifies 8 January 2027 as
the closing day and links to the 2027 form. Incoming annual windows and rolling
institutional grants have no year-specific deadline. The adapter excludes
explicit closures from the current inventory, uses exact closing times when
stated and keeps date-only calls open through the Brussels calendar day.

On a complete refresh, the shared writer retains previously published calls
with elapsed deadlines as expired for six calendar months after closing.
Renewals replace the expired entry. The published count includes retained
records.

## Operation

The shared client checks robots and each route with YouthOppsBot. The source
keeps at least 12.2 seconds between requests and 30 seconds between inventory
pages, including retries. The workflow combines current metadata with the last
trusted timing backup and uploads timing before requesting a publication token.
A challenge, login requirement or explicit prohibition is retained in both
timing sources and stops later requests while the restriction applies. An
unexplained HTTP 401, 403 or 451 stops the run and preserves any publisher
cooldown.

WordPress IDs, Elementor partner IDs and the two Boas suffixes preserve
identity. Refreshes retain first-seen and creation times and update modification
times only for changed content. The Action writes the source pair atomically.
Incomplete scans preserve the previous records and success time. First failures
leave the source absent. The host check uses the collector and formatter
directly in memory.
