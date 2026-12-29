# University of Copenhagen

The [ordinary Action](https://github.com/YouthOpps/data-pipeline/actions/workflows/fetch-dk-university-of-copenhagen.yml)
runs daily at 06:37 UTC, on manual dispatch and on scoped main-branch pushes.
It publishes university-attributed study funding and funded doctoral vacancies.

## Official routes

The [scholarship page](https://www.ku.dk/studies/admission/scholarships-for-full-degree-students)
has language alternates and WebPage JSON-LD. The programme descriptions,
eligibility and anchors are in its sections and accordions. External provider
sites and application systems are outside scope.

The [full employment table](https://employment.ku.dk/all-vacancies/) supplies
canonical links, faculty, location and application dates. The former PhD
category lost its table. The advertised [RSS feed](https://employment.ku.dk/all-vacancies/?get_rss=1)
matched both table IDs on 28 December 2026, including a September notice.
Its item and channel links used malformed CMS hostnames. The server table
supplies usable links. Compare the advertised feed's numeric IDs with the
complete table and fail on missing, extra or conflicting identifiers. RSS item
links are never fetched.
DataTables paginates locally. Follow any publisher next links to exhaustion
and inspect linked doctoral notices for funding, applicant tracks and clocks.

The university's [privacy policy](https://about.ku.dk/cookies-and-privacy-policy/)
covers cookies and personal data. Use public facts, original summaries,
short supporting conditions and direct university links.

## Funding profiles

The Danish government scholarship covers master's admission with automatic
consideration, full tuition and 22 months of basic living support. The
Fulbright entry covers full-degree and guest study for US students.
The other profiles describe named awards administered externally. The
university's guidance supplies eligibility and destination evidence.
Unknown application dates and status remain unknown.

| University programme/cohort | Actual anchor |
|---|---|
| Danish Government MA/MSc admission scholarship | danish-government-scholarships |
| Fulbright full-degree/guest study route | fulbright-scholarship |

Distinct awards sharing a country accordion retain separate identities.
The original linked programme URL identifies each award. Known URLs preserve
legacy IDs across title changes. Public URLs point to university anchors.

All anchors below are on the canonical scholarship page above. Conditions are
checked against the actual corresponding paragraph, not inferred from the
accordion's country label.

| Programme | Actual anchor | Decisive own-page facts |
|---|---|---|
| John Monash | accordion-heading-3813 | Australian citizens; taught master's or doctorate overseas |
| Mackenzie King Open | accordion-heading-3814 | Canadian students; graduate study in Canada or abroad |
| CONICYT Becas Chile | accordion-heading-3815 | Chilean citizens; overseas postgraduate study |
| COLFUTURO | accordion-heading-3816 | Colombian citizens; loan up to USD 50,000; conditional 50% scholarship; return 3–5 years |
| Citadel Capital | accordion-heading-3817 | Egyptian citizen/resident, age under 35; overseas master's; return-work 2 years |
| DAAD Annual Scholarships | accordion-heading-3821 | Named graduate award, all disciplines, international study; nationality not stated |
| Friedrich Ebert Foundation | accordion-heading-3821 | German citizens; postgraduate Germany/Europe; academic and social/political selection |
| Inlaks Shivdasani | accordion-heading-3831 | Indian citizen with undergraduate degree; tuition, living costs and one-way travel |
| J. N. Tata Endowment | accordion-heading-3831 | Indian national; one-time repayable postgraduate/PhD/postdoctoral loan scholarship |
| Lady Meherbai D. Tata | accordion-heading-3831 | Female Indian graduates; recognised home/overseas institution; may await admission |
| CONACYT Mexican Scholarship | accordion-heading-3834 | Mexican citizens; monthly overseas graduate award, amount unspecified |
| FUNED | accordion-heading-3834 | Mexican citizens; overseas master's in listed fields; funding terms unspecified |
| Tamim bin Hamad | accordion-heading-3835 | Qatari citizens; overseas study; UCPH approved university |
| Global Education Programme | accordion-heading-3836 | Named full-time postgraduate funding and listed benefits; return-work Russia 3 years |
| Singapore Food Agency | accordion-heading-3837 | Named full/mid-term master's/PhD award, specified scientific subjects |
| FirstRand Laurie Dippenaar | accordion-heading-3838 | South African citizens; postgraduate study outside South Africa |
| Jean Monnet | accordion-heading-3839 | Graduate study on Turkey's EU harmonisation/EU acquis; citizenship not stated |
| Aga Khan Foundation | accordion-heading-3841 | Outstanding postgraduate applicants, selected developing countries, financial need; 50% grant/50% loan |
| Rotary Global Grants | accordion-heading-3844 | Local club nomination; generally rolling with possible local club deadlines |

Host countries reflect explicit study destinations. Citizenship and
return-work requirements do not establish host country.

Exclusions are complete for the inspected funding sections:

| Own-page item | Actual anchor | Reason |
|---|---|---|
| International Scholarships Program | accordion-heading-3814 | Database of multiple programmes |
| Fulbright Commission country entry | accordion-heading-3840 | Duplicate of the richer UCPH Fulbright study FAQ |
| American-Scandinavian Foundation | accordion-heading-3840 | Directory of a range of fellowships/grants/scholarships, no one named award |
| Title IV loans | accordion-heading-3840 | UCPH explicitly no longer participates |
| Private lenders | accordion-heading-3840 | Generic lending/certification advice |
| Veteran Aid | accordion-heading-3840 | UCPH explicitly no longer services the programme |
| Gen Foundation | accordion-heading-3845 | Trust/funder profile without an identifiable named award or substantive selection/application conditions; not claimed inactive |
| Scholarship databases section | section heading | Search/directory advice, not an award |
| Funding-your-studies section | section heading | Budget/tuition guidance, not an award |

## Vacancies and publication

Include doctoral title variants and research assistant roles with a stated
PhD pathway. Exclude standalone professor, lecturer and postdoctoral appointments.
Keep mixed calls that explicitly recruit doctoral candidates.
One numeric show ID identifies one notice across edits and applicant routes.
Hash the legacy /phd/ identity and link the actual all-vacancies notice.
Keep explicit closing instants and interpret date-only deadlines through
the Copenhagen calendar day. Conflicting dates stay unknown. After a complete
scan, the shared writer retains previously published notices with elapsed
deadlines as expired for six calendar months after expiry. Renewals take
precedence. The final count includes retained history and comes from the
confirmed publication metadata.

Both origins share a YouthOppsBot budget. Check robots per origin and
redirect, with 404 and 410 treated as missing policies. Apply at least
12.2 seconds between physical requests and 30 seconds between inventory
pages, respecting stronger delays and quotas. Refusals and challenges
stop access. Retry transient connection and server failures or throttling
once within the Actions window. Preserve future waits in source metadata
and the workflow timing backup before creating the publication token.

Identical vacancy rows and RSS items count once. After a local failure,
continue independent permitted inventories, queued pages and known doctoral
details. Conflicting evidence or an unresolved coverage gap fails collection
before formatting. A refusal, challenge or exhausted publisher wait stops
collection immediately.

The Action writes the source pair atomically on success. A partial scan
preserves the previous data and success time and reports failed or blocked
metadata when an earlier successful pair exists. The first failed run
leaves the source absent. Unchanged records retain their update time.
