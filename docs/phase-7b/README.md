# Phase 7B decision report

**Decision.** Keep Keyword as the default and offer Semantic for broader discovery. Hybrid matched Semantic on membership in this exercise. Use the quick overview for preliminary estimates and staff review for a documented selection. Even a correct total can describe the wrong cases.

[Overview screenshot](overview.png) / [Reviewed report screenshot](review.png) / [Independent fictional cases and judgments](../../backend/api/test_factfinding_benchmark.py) / [Per-question results](results.json)

## Setup and acceptance

Apply the new api.0005_finding migration from the repository root, then use the normal project startup instructions. Local similarity search uses the existing [optional Phase 7A setup](../phase-7a/semantic-report.md). No new dependencies, provider, credentials or external service are required.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
~~~

1. With the fictional seed_cases fixtures and an administrator login, open Case Intelligence. Ask "How many lamp complaints have we received?" and select Interpret question. Check the extracted topic and editable filters. The two demo cases should appear with six counters and four breakdowns. Click a case number and return.
2. Try "recent lamp complaints". Clarify by setting explicit dates. A failed interpretation leaves the prior results labeled with their original question. Interpret starts a fresh search using the selected retrieval mode. Search cases applies manual edits.
3. Search for lamp at issue location Paper Lane footbridge. DEMO-001 qualifies. Switch to constituent residence and use 8 Paper Lane to see both cases for the same fictional resident. Residence does not change the issue-location breakdown.
4. Search for "cover" with filters cleared. Start review for yourself. Add DEMO-001 by case number, record a note, save and recalculate. Inspect both records and exclude DEMO-002. Save and recalculate before navigating away. Close and reopen through Saved reviews. Complete the review and download the aggregate JSON.
5. Change a source case using normal fictional case operations. Reopen the report. Verify the change warning and the original counts. Try assigning another draft to a colleague lacking access to one result. Assignment must fail. A colleague with full scope can receive it in Saved reviews.

## Interpretation and definitions

The deterministic parser supports short English topics, optional status, exact visible staff names after "assigned to", visible category names or "in category", and one exact issue location after "at". It recognizes overdue agency follow-ups and overdue or neglected reviews. Ask for counts, monthly trends or a breakdown by building, category or status. Each response includes all breakdowns. Free text outside this grammar can be ambiguous. The parser requests clarification for recognized conflicts, relative terms like "recent", unknown staff and unsupported restrictions. An unfamiliar short phrase can still be read as topic words. Inspect the applied parameters. Use structured fields for uncommon names, punctuation and compound requests.

Dates use America/New_York. Opened-from and through are inclusive. Use YYYY-MM-DD to YYYY-MM-DD after "from". Last month is the preceding calendar month. Last N months starts on the corresponding day N months ago, clipped to month end, through today. Trends group by opening month, omitting empty months. Status, recorded category and assignment reflect the evaluation time. Each case ID counts once, including near-duplicate reports. No household, person or incident deduplication is inferred.

Open or unresolved combines new and open with unresolved and partially resolved closures. It overlaps closed. Recorded resolved requires a resolved outcome on the latest closure of a currently closed case. Agency counts cases with any active agency follow-up strictly past due. Review counts nonclosed cases at or beyond the CARE meaningful review interval. No analytical action logs a case activity, creates a case task, changes CARE policy or resets clocks.

Issue filters compare complete normalized token sequences with common street suffix aliases. Different numbers and additional building words remain distinct. Residence uses token sequences in currently valid primary constituent addresses. Location groups retain exact recorded issue strings including an unrecorded bucket. Spelling differences can split one building. No geocoding or fuzzy building merges occur. Django aggregates the entire selected ID set before pagination, using existing CARE and outcome rules for flags.

## Review integrity and privacy

The server repeats the authorized search at creation and checks the submitted result fingerprint. The report stores the original question, applied parameters, actual retrieval method, timestamp, creator, assigned reviewer, candidates, manual additions, exclusions, notes and revision. Included IDs are the ordered candidates and additions minus exclusions. Only the assigned reviewer edits. Draft becomes In review on save. Reviewed freezes counts, breakdowns, definitions, selection and time. A changed fingerprint blocks finalization until the draft is refreshed and saved. Revision checks reject conflicting updates.

Only creator and reviewer can open the report, subject to current visibility of every listed case including exclusions. Revocation, deletion or addition of an inaccessible case can make the entire report unavailable. List, open, change and download all enforce access. Assignment uses the existing internal messaging service for a generic notice when the sender has a staff profile. Cross-case reviews use a dedicated queue to avoid placing obligations on an arbitrary case. No report is sent or published.

Reopening compares the current candidate records, ownership, applicable residence data and due indicators against the saved fingerprint. Linked cases are live. The frozen snapshot covers aggregate results, not historic case text. New cases outside the saved set, unrelated notes and changes that leave tracked inputs identical are not detected. Draft counts are live on reopening. Save before leaving to preserve pending edits.

The JSON download includes aggregate statistics, review timestamps, change indicator, methodology and limitations. It omits names, case IDs, free-text locations, questions, notes and raw filters. Low counts can still be identifying. Keep exports internal. Search, report text and stored selections are sensitive. MiniLM runs locally with keyword fallback. No paid API calls or external case transfers occurred.

## Independent evaluation

The isolated test database used 40 new fictional cases including two inaccessible records. Descriptions include negation, duplicate reports, overlapping topics and missed synonyms. Shared residence differs from many issue locations. Similar sites include 12 and 112 Reed Road and Cedar Court versus Cedar Court East. Time is fixed at January 12, 2025, 16:00 UTC. No Phase 7A artifacts, thresholds or judgments changed.

All 12 supported questions produced the expected filters and five ambiguous or unsupported prompts requested clarification. Nine questions used topical retrieval and three used structured criteria alone. These author-designed examples are regression evidence, with no blinded validation.

| Mode | Mean precision | Mean recall | Exact counters | Mean absolute error | Median / max ms |
|---|---:|---:|---:|---:|---:|
| Keyword | 81.4% | 74.2% | 52/72 | .347 | 13.88 / 45.07 |
| Semantic | 91.9% | 96.0% | 63/72 | .167 | 18.32 / 276.77 |
| Hybrid | 91.9% | 96.0% | 63/72 | .167 | 20.07 / 60.11 |

Metrics average per-question precision and recall over all 12. Exact counters compare six case counts per question against independent labels. On the nine topical questions alone, Keyword reached 75.2% precision and 65.7% recall with 2/9 exact case sets. Both similarity modes achieved 89.2% precision and 94.7% recall with 4/9 exact sets. For trash, Semantic matched a negation and missed "Bags of refuse left", giving the right total with incorrect membership.

Latency covers interpretation and search through two in-process DRF test client requests, including database access, CARE evaluation, ranking and response serialization. One run per question in fixed mode order, with cold load in Semantic and reuse in Hybrid. Network and rendering are excluded. In a separate Edge smoke test the fictional lamp question took 102 ms from clicking Interpret question to the first visible match, including the Vite proxy and rendering. This is a single observation. These timings do not predict concurrent production performance. Large scopes require scanning authorized cases, and the review screen loads the full candidate list.

| Simulated review | Candidate inspections | Exclusions | Manual additions | Final exact counters |
|---|---:|---:|---:|---:|
| Keyword | 49 | 7 | 15 | 72/72 |
| Semantic | 61 | 7 | 3 | 72/72 |
| Hybrid | 61 | 7 | 3 | 72/72 |

The simulation applied known relevance judgments through the review APIs and checked every final ID set and count. It assumes perfect identification of omissions. Similarity required 12 more candidate inspections and 12 fewer additions. This measures record operations and the attainable correction under perfect knowledge. Actual staff time, independent discovery of omissions and human accuracy remain unmeasured.

## Verification and reproduction

The backend suite passed 183 tests with the optional study skipped. The study passed separately. Django system, migration and dependency checks, lint, build and Edge regression tests passed. Direct and proxied health returned ok and both denied anonymous report access. Tests include review across pages, access revocation, assignment, stale revisions, hidden additions, changed residence, snapshot integrity, JSON download and unchanged CARE review records.

Run the standard README checks plus these commands after local model installation. The study regenerates results.json and the browser flags regenerate the two fictional screenshots.

~~~powershell
$p = '.\backend\.venv\Scripts\python.exe'
$env:RUN_FINDING_STUDY = '1'
& $p backend\manage.py test api.test_factfinding_benchmark
Remove-Item Env:RUN_FINDING_STUDY
$env:INTELLIGENCE_SEMANTIC = '1'
$env:FINDING_SCREENSHOTS = '1'
& $p backend\manage.py test browser_check --settings=config.browser_settings
~~~
