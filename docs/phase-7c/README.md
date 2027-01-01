# Phase 7C decision report

**Decision.** Use local MiniLM with recorded context for a staff-reviewed pilot. Both approaches located all five expected fictional patterns. MiniLM excluded five unrelated cases that the structured baseline admitted. This small exercise cannot establish real-world accuracy, neglect reduction or organizational impact.

[On-demand monthly analysis](analysis.png) / [Monthly leadership overview](brief.png) / [Heating group with sources](pattern.png) / [Expected groups defined before scoring](expected.json) / [Measurements](results.json)

## Acceptance walkthrough

Run migrations and start the normal application. Use the existing [local model setup](../phase-7a/semantic-report.md) for similarity. The following optional command adds 32 fictional records to a **demo database**. It creates ordinary cases that also affect other office views, so the automated walkthrough uses an isolated test database.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\manage.py seed_community
~~~

1. As a fictional supervisor or administrator, open Community Issues. Reporting month defaults to the previous completed New York calendar month. Select Current month or enter a historical month. Opening the page, switching tabs and changing the month do not trigger analysis.
2. Select **Analyze Community Issues**. Verify the Monthly Community Brief, selected period, comparison month and New York analysis timestamp. A partial month is compared with a full preceding month. Select the button again to rerun against updated records. No worker, scheduled job, notification or report delivery is involved.
3. Select Larkspur Gardens in the leadership overview. Inspect the heating cases across 11 and 22 Larkspur Way. The administrator can see five eligible cases. The evaluation liaison sees four because COMM-27 belongs to someone else. The screenshots also include unrelated browser regression fixtures.
4. Follow a case link. Review the recorded context beside the original issue. Edit context only when there is evidence for the location, development, manager or reported concern. These optional fields are also available at intake. No residence, ownership or hazard is inferred.
5. Choose Investigating, exclude an irrelevant match and restore it. Counts and reasons recalculate. Dismiss a group and use Show dismissed or below threshold to restore its assessment. These are personal decisions. They do not create activities, change priority, assign work, contact an agency or reset CARE.
6. Compare the Kite Court sanitation increase with the Wren Lighting inquiries. Inspect the recorded outreach before drawing conclusions. Groups may appear under several brief headings. A coordinated response is a suggestion for human consideration.

## Method and assumptions

The [detector](../../backend/api/community.py) uses every recorded category. It examines authorized cases opened by the selected cutoff that remain new, open, partially resolved or explicitly unresolved at cutoff. Resolved and other completed closures are excluded. Consequently related and unresolved counts currently coincide. Frequencies describe this unresolved subset. They can differ from all incoming complaints, particularly when older cases have been resolved. Cases opened before the comparison month contribute to carryover and are shown separately. Only openings within the selected and immediately preceding months enter the increase calculation. Earlier cases may sustain a persistent group even with zero new openings in both months.

Months use America/New_York and UTC storage. Historical views replay recorded status events, active agency links and dependencies, reviews, outreach and responses at cutoff. The applicable CARE scheduling policy is used, falling back to model defaults before the first saved policy. Text, priority, location, category, development, management and safety fields reflect current records. The brief is recalculated, not an immutable historical snapshot.

Grouping uses exact trimmed, case-insensitive issue location, development, management or agency names. Active agency dependencies also supply agency context. A shared category without another anchor requires a qualifying increase in the selected month or an earlier month among still-unresolved records. Structured fallback partitions by recorded category inside each context. It is broader and displays a warning. Local similarity uses the existing encoder on title and description, comparing the first 254 content tokens. Each incoming record must meet the cosine threshold against **every** member of the first compatible group in opening-date and ID order. This prevents chains. Larger coherent groups with explicit anchors are preferred. A case contributes to at most one finding, which can hide a second issue. A heading quotes the earliest retained case title. Similarity cannot establish a common cause.

Prototype settings live in [Django settings](../../backend/config/settings.py). They are starting assumptions for review.

| Setting or rule | Default and rationale |
|---|---|
| COMMUNITY_SIMILARITY | 0.50 minimum cosine for each pair. A tighter cutoff than exploratory search limits loose matches. |
| COMMUNITY_CONCENTRATION | Three distinct reports sharing a recorded anchor. A single pair is ordinarily too little evidence. |
| COMMUNITY_SURGE_MIN and COMMUNITY_SURGE_DELTA | At least four current reports and three more than the prior period. Absolute differences avoid unstable percentage claims. |
| Agency or safety | Two separate reports with agency pressure or two with explicit concern indicators can qualify under an explicit anchor. A single urgent case remains the responsibility of ordinary case workflows. |
| New and persistent | New indicates crossing the concentration threshold from fewer than two prior reports. Two or more earlier unresolved reports in a qualifying group indicate carryover. These describe period comparisons, not first-ever discovery. |
| Coordination | Highlight increases, repeated safety or agency signals and concentrations across a development or manager. |

Agency pressure means an active follow-up past due or recorded outbound outreach without a later substantive reply when the CARE response deadline has passed. Follow-up counts count dependencies. Review counts count nonclosed cases at or beyond their meaningful review interval. Recorded concerns do not verify hazards or establish misconduct. Counts represent case records, which can repeat people, households or incidents.

Same-day copies with equivalent normalized title, description and site count once toward thresholds but remain inspectable. More complex near-duplicates, negation and multi-topic descriptions can fool this heuristic. Similar names can collide. Different spellings can split groups. Staff should verify each source.

## Authorization and privacy

Current case visibility is applied before encoding. The API rechecks role and the authorized document set after inference and reads context inside the transaction. A signed analysis reference binds membership to the user, month, evaluation time and authorized data. Inspection and personal decisions recheck visibility and the source fingerprint without invoking the encoder or rebuilding the groups. Changes to source data may require a fresh analysis. A stale or unknown group key fails closed. The existing case endpoint separately authorizes direct navigation. Results are private and uncached. Hiding the tab clears results. Use the analysis button to load them again on return. The app stores a personal fingerprint, assessment and excluded IDs, with no stored group text or aggregate inventory. Decisions apply to identical groups and can reset when membership, evidence or deadline indicators change. The same group can share a decision across months. In-memory embeddings remain sensitive and follow the existing local index lifecycle. No external inference, new provider, paid API call or background distribution is involved.

## Focused fictional evaluation

The [fixture](../../backend/api/management/commands/seed_community.py) contains 32 cases. The [comparison](../../backend/api/test_community.py) evaluates January 2026 with a fictional liaison, one inaccessible record, one resolved closure and predefined [judgments](expected.json). Matching requires at least half of both sets to overlap, assigned one-to-one by largest intersection. A group hit can include incorrect cases. Membership and reasons are therefore scored independently.

| Measure | Structured | Local MiniLM plus context |
|---|---:|---:|
| Expected groups found | 5/5 | 5/5 |
| Missed / false / duplicate groups | 0 / 0 / 0 | 0 / 0 / 0 |
| Relevant / irrelevant members | 18 / 5 | 18 / 0 |
| Missed relevant members | 0 | 0 |
| Correct / extra / missed signals | 13 / 2 / 0 | 13 / 0 / 0 |
| Hidden record influenced response | No | No |
| First request, ms | 13.51 | 359.93 |
| Median of three warm requests, ms | 13.20 | 12.46 |

The baseline admitted a negated heating report, two other repairs, a mixed-topic record and an unrelated agency request. These produced two extra increase signals. Both methods rejected the unrelated sites, small pair and repeated fountain copies as separate findings. The semantic result is fixture-specific. No cutoff was tuned against these results.

Timings include in-process Django REST requests, database reads, grouping and serialization. The first semantic request loads the encoder. The three warm semantic requests took 12.41 to 12.53 ms. Network, rendering and staff review are excluded. Pair comparisons can grow quadratically, particularly for large categories. This is a small local pilot.

## Checks and reproduction

Run the standard README checks. To repeat this evaluation and the enhanced browser walkthrough, use the following commands with the local model installed. They replace only Phase 7C measurements and screenshots.

~~~powershell
$p = '.\backend\.venv\Scripts\python.exe'
$env:RUN_COMMUNITY_STUDY = '1'
& $p backend\manage.py test api.test_community
Remove-Item Env:RUN_COMMUNITY_STUDY
$env:COMMUNITY_DEMO = '1'
$env:INTELLIGENCE_SEMANTIC = '1'
& $p backend\manage.py test browser_check --settings=config.browser_settings
~~~

Nine focused tests passed including the study. The standard backend suite passed 191 tests and skipped the two opt-in studies. Django system checks, migration checks, pip check, frontend lint and production build passed. Edge verified no analysis on entry or month change, explicit reruns, the brief, inspection, personal decisions, context editing and existing workflows. Direct Django and proxied health checks succeeded. Both routes rejected anonymous community requests. Tests cover mid-inference transfers, role loss, private assessments, inaccessible records, copy suppression, non-chaining, calendar boundaries and historical agency obligations.
