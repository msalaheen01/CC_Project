# Phase 7A · Case Intelligence

[Local semantic search, setup and final evaluation](semantic-report.md) | [Semantic screenshot](semantic.png) | [Results screenshot](results.png) · [Structured filters](filters.png) · [Model approval proposal](model-proposal.md) · [Raw benchmark results](results.json)

## Acceptance walkthrough

Use the normal project setup and an authorized fictional login. Keyword mode needs no optional dependencies. Semantic and Hybrid use the linked local installation guide. There are no schema changes. For the screenshots the browser suite loaded seed_cases in an isolated database and signed in as an administrator.

1. Open Case Intelligence in the sidebar. A blank search lists visible cases, newest first. The original Cases and Constituents screens remain separate.
2. Enter lamp and click Search cases. DEMO-002 matches its title. DEMO-001 matches lamps in its description. Open a case by title or number and use Back. The last submitted search and page return with freshly retrieved results. The application holds these parameters in memory only. Reloading or logging out clears them.
3. Expand Filters. Try 8 Paper Lane, then combine it with status New or an exact case number. Search again. Test an unmatched phrase, clear the search and try an inverted date range.
4. Compare supervisor and liaison views. A change in assignment should take effect on the next request. Confirm that all counts and options reflect only accessible records. The page is a snapshot, so submit again after another user changes records.

## Retrieval and boundaries

[Endpoint](../../backend/api/intelligence.py) · [UI](../../frontend/src/Intelligence.tsx) · [Regression tests](../../backend/api/test_intelligence.py)

The authenticated POST /api/intelligence/ uses existing session, CSRF and visible_cases rules. Filters intersect. Staff means current assignment, including an explicit Unassigned option. Case number matches exactly ignoring case. Names use contiguous whole words in first or preferred name followed by surname. Building searches cover the issue location or a currently valid constituent address. A residence match does not establish incident location. Common address abbreviations are normalized and house numbers are separate tokens. Opened dates are inclusive in America/New_York.

Only title and description contribute to lexical rank. Matching ignores accents, capitalization and punctuation. It uses any meaningful query term, simple plural forms, a small terminology map, adjacent compounds and spelling similarity for words of at least five letters. The best match per distinct term gets 10 points plus 1 for exact, 0.9 for a variation or 0.65 for approximate spelling, with the latter quality component weighted 1.4 in titles. Spaced query terms found as a compound receive 0.9 per part. Ties favor newer openings and then higher IDs. Evidence labels show normalized text, not generated interpretations.

The keyword service scans the authorized scope at request time in a single database transaction. Semantic modes use a separate, temporary memory cache with a second access check as documented in the [final report](semantic-report.md). Edits, permission changes and supported deletions are reflected by fresh database reads. A restart needs no synchronization. This trades additional read latency and memory for simple consistency. Benchmark larger loads before deployment. There is no automatic spelling correction, negation understanding or domain inference. A preview can truncate the matched passage.

## What the six counters mean

Each distinct case counts once per applicable counter across all result pages. There are 15 rows per page. Counters overlap and describe retrieved records only.

* Total counts distinct matching cases, including separate cases with identical text.
* Open or unresolved counts New and Open plus Closed with latest outcome unresolved or partially resolved. Referred and withdrawn remain separate from explicit unresolved outcomes.
* Closed counts current closed status regardless of outcome.
* Recorded resolved requires Closed and the latest recorded closure outcome resolved. This is the strongest structured classification available. It cannot prove independent constituent confirmation. A reopened case no longer counts as resolved.
* Agency follow-up overdue means at least one outstanding agency dependency with its CARE outreach due time strictly before the evaluation time. Includes retained obligations on closed cases. This is independent of the response clock.
* CARE review due uses the CARE 1.1 priority-specific review ratio at or above 1 for nonclosed cases. This is a review threshold, not an assessment of staff performance or proof of neglect.

CARE clocks use one explicit timestamp and the current scheduling policy. Only timing and classification fields from reviews, status events and activity evidence are loaded for those calculations. Activity notes, correspondence, messages, intake documents, TKL and staff notes do not participate in retrieval. No search writes a review or contact event.

## Historical keyword development comparison

The [24 fictional records](cases.json), [eight development judgments](development.json) and [six held-out queries](held-out.json) were defined before scoring. One record is inaccessible. Each judgment is a binary list of relevant authorized IDs. The ambiguous lobby report lacks sufficient evidence. Negative descriptions are irrelevant for the negated issue. Multi-issue reports can qualify for several searches. Distinct duplicate IDs are intentionally retained. Building 10 and 110 are distinct. These were the initial development results. The later frozen comparison used the six reserved queries.

The current command runs all three modes with the optional model installed. The original literal and ranked keyword results remain archived in results.json. Both runs use only fictional files.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\manage.py benchmark_search
~~~

| Development method | Precision | Recall | nDCG@10 | Mean query median | Mean query p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Literal, case-insensitive full phrase | 56.25% | 22.92% | 0.290 | 0.005 ms | 0.005 ms |
| Ranked keyword | 77.08% | 54.58% | 0.646 | 0.827 ms | 1.113 ms |
| Local semantic and hybrid | Pending approval | — | — | — | — |

[Benchmark command](../../backend/api/management/commands/benchmark_search.py) measures 50 warm in-memory rankings per query on 23 visible rows, excluding file loading, ORM, network, CARE and rendering. Each query gets equal weight. Precision uses all retrieved IDs and is zero for no hits. Recall uses all expected IDs. Binary nDCG discounts each relevant rank by log2(rank + 1), normalized to ideal top ten. Higher fixture IDs break ties. Development tuning included matching spaced terms to compound words. Results are exploratory and do not establish performance on other data.

Signed errors in results.json are retrieved minus expected counts for all six counters, using fixture labels for review and agency due. For kitchen problems the keyword engine included a negated description and missed two relevant cases, understating total by one. Food benefits missed EBT and included transit benefits. The total was correct but recorded resolutions were too high by one and both overdue follow-up and review counts were too low by one. See the [held-out report](semantic-report.md) for measured model performance and index costs.

## Initial keyword verification

172 backend tests passed including four focused search tests. Django checks, migration checks, dependency check, lint and production build passed. Headless Edge verified title and description hits, filtering, case navigation, return state and zero results alongside existing workflows. Direct and proxied health checks returned ok. Both routes denied anonymous search. Tests cover visibility, changes of assignment and roles, isolated notes and letters, edits, spelling, exact addresses, dates, complete counters over two pages and CARE review boundaries.

The owner approved the [model proposal](model-proposal.md). See the [final Phase 7A report](semantic-report.md) for the expanded test suite.
