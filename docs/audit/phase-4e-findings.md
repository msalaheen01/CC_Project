# Phase 4E independent findings

Inspected commit `e0a986d`. Source paths below are relative to backend unless prefixed with docs. Line references are for this revision. Test names refer to [the isolated audit module](../../backend/evaluation/test_phase4e.py). [Verification](verification-results.md) gives commands and scope. Severity reflects the consequence if relied on, not measured prevalence. High means missed obligations or materially misleading decisions. Medium means an important modeling or control boundary. Low means clarification or monitoring.

## Operational evidence

The project owner's firsthand observations indicate prompt closure after resolution, rare unsuccessful calls, rare genuine external deadlines, generally available coworker help on urgent cases and occasional calls satisfying both review and update. These observations motivate alternative models. They supply no numerical rates, universal service guarantees, authorization grants or estimate of commitment frequency.

## A01 · Active cases persist — confirmed design limitation, high

`evaluation/runner.py:11–51` only adds cases. `evaluation/state.py:40–82` resolves dependencies and finishes work without closing cases. In test_active_after_last_task, the sole job finishes on day zero. One case remains at day 28 and gets an update after day 14. Persistence holds through the finite horizon. Production excludes closed cases (`care/engine.py:9–14`) and checks active tasks before closure (`cases/services.py:29–41`).

Repeated obligations can inflate exposure relative to prompt closure. Task completion alone does not establish resolution. **Propose** separate resolution, closure and reopening events. **Accept when** a resolved fixture closes after its specified lag, contributes no closed-day service demand or exposure, and reopens with history and fresh clocks.

## A02 · Successful contact — confirmed design limitation, medium

`evaluation/state.py:19–21,47–75` supplies an active contact and records each executed update as reached and confirmed. test_independent_clocks_and_success observes three successes. This concerns executed updates, not every case or agency response. Production excludes failed attempts from update evidence (`care/clocks.py:18–25`).

Rare failures may still cost time and increase age in a long tail. **Propose** deterministic attempt outcomes with a configurable rare-failure scenario. **Accept when** a failed attempt consumes effort, leaves age unchanged and remains eligible for retry, and the next confirmed contact resets age exactly once.

## A03 · Expired debt beyond 20% — intentional trade-off, low

`evaluation/variants.py:35–61` limits the first late-work pass, then scans ordinary work before late backfill. `docs/care-v2-design.md:7` explicitly specifies this sequence. In test_backfill, all three variants spend 100 of 100 minutes on five expired jobs when alone, but only 20 with an eligible 80-minute ordinary job. The hypothesis of a violated daily ceiling is rejected. Indivisible jobs can still leave unusable fragments.

**Propose** label the allowance as first-pass priority and expose backfill separately. **Accept when** first-pass use stays within floor(total/5), residual late work skips no fitting ordinary job at backfill, and totals reconcile with actual shift minutes.

## A04 · Normalized aging — confirmed priority trade-off, high

`care/models.py:14–16`, `care/clocks.py:5–17`, `evaluation/variants.py:26–32,59–61` and `care/recommendations.py:130–142`. In test_relative_age a high-priority case aged 5 days scores 5/3, ahead of a low-priority case aged 21 days scoring 21/14 for the protected slot. The low case is seven days late versus two. Without room in the reserve the ordinary pass picks the low case first. This is a systematic relative-age preference in one pass, not universal exclusion.

Held-out overload low coverage was 4.07% for C versus 3.55% for v1 and 19.00% for A (docs/study/paired.md, first overload table). Intake timing and target lengths affect eligibility. **Propose** compare an absolute-delay safeguard independently. **Accept when** a predeclared excessive-wait fixture receives precedence within comparable obligations, and reports include eligible and all-case coverage, tail delay and missed deadlines by priority.

## A05 · Confounded attribution — confirmed design limitation, high

`evaluation/adapters.py:37–50,53–80`, `care/capacity.py:45–77`, `evaluation/variants.py:5–64`. In test_order_without_service_demand only two 10-minute hard jobs compete for 10 minutes. CARE v1 picks expired task 10. A, B and C pick due-today task 11 without any reviews or updates. The packages differ even when no reserve can serve anything.

The observed 26.82% to 6.88% miss-rate change (docs/study/paired.md:9–15) cannot be credited to C's reserves alone. **Propose** independent ordering, recovery and reserve controls. **Accept when** each primary contrast changes exactly one declared factor on paired inputs and interactions are separately estimated.

## A06 · Unfinished lateness — intentional boundary convention, medium

`evaluation/metrics.py:11–15,45–58` includes due dates strictly before the exclusive end. Completion on the due day is on time. test_absence_and_censoring shows an unfinished day-2 job aged 8 days at boundary 10 and 26 at boundary 28. Completion on day 9 fixes its lag at 7.

Missing an elapsed deadline is known. Eventual time to completion is right-censored. Mean lateness mixes completed failures with outstanding lower bounds and returns zero for no misses. Longer horizons or selective recovery can change interpretation. **Propose** separate cohorts and disclose censoring. **Accept when** counts reconcile, the unfinished cohort has ages and censor flags, completed lag excludes unfinished work and an empty conditional mean is marked unavailable.

## A07 · Deadline prevalence — confirmed design limitation, high

`evaluation/scenarios.py:107–117` uses mutually exclusive intervals of a single draw. test_mix regenerates each workload once across seven presets and seeds 5100–5119. Of 45,480 tasks, 11,293 have hard dates (24.83%) and 13,901 promises (30.57%). These include future dates, unlike the miss denominator. Ordinary due dates are distinct.

This gives substantial weight to ordering dated work and creates many chances to prevent misses. Rare hard dates could reduce absolute gains and make percentage comparisons noisy. Effect size and ranking under that mix are unknown. **Propose** vary hard and promise frequencies separately with stable unrelated inputs. **Accept when** zero, rare and legacy profiles are reproducible, counts and denominators are shown, and no-due runs have undefined miss rates.

## A08 · Fixed ownership — confirmed design limitation, high

`evaluation/scenarios.py:89–94,104–106`, `evaluation/runner.py:12–26`, `evaluation/state.py:12–15,28–37`. In test_absence_and_censoring the owner is absent throughout, the second worker has capacity and performs zero actions. An otherwise recoverable hard job stays outstanding.

Fixed groups can exaggerate absence effects. Coworker availability does not imply authorization. **Propose** time-limited delegated coverage distinct from permanent ownership. **Accept when** a named authorized substitute can act once within scope and available minutes, no unapproved worker can act, and expiration restores the original routing without changing ownership.

## A09 · Separate interactions — confirmed design limitation, medium

`evaluation/state.py:47–75`, `care/models.py:20–22` and `care/recommendations.py:86–94`. test_independent_clocks_and_success shows an update leaves the review untouched and the two actions cost 15 minutes together. Same-day execution is possible. A single shared-duration interaction is absent.

Workload may be overstated where one call is substantive for both purposes. **Propose** independently evidenced outcomes on one action. **Accept when** one duration is charged once, only supported clocks reset, and any unsatisfied obligation remains pending.

## B01 · Overlapping release windows — confirmed defect, high

`care/capacity.py:22–42` checks only now and the current task's release for each due date. `care/recommendations.py:34–55` uses this risk flag for protection. test_overlapping_windows uses a fully available 120-minute shift. Job A needs 35 minutes in [60,100], B needs 30 in [75,110]. Both report +5 slack and no risk. The enclosing [60,110] window has 50 minutes for 65 minutes of work. No ordering can fit both, even if split.

This can delay escalation. It does not establish the frequency of false negatives in past runs. **Propose** test cumulative demand for every relevant release/deadline pair and separately describe limits for indivisible work and gaps. **Accept when** the shared deficit of 15 is surfaced for affected jobs, a feasible control has no spurious deficit and input permutation leaves results unchanged.

## B02 · Suppressed update — confirmed defect, high

`care/recommendations.py:34–43,73–102` marks matching tasks as existing before checking release. test_future_update_and_deferral shows one due update and one recommendation initially. Adding a matching, nonmandatory task actionable tomorrow leaves one due and zero update rows. Releasing it now and deferring its due date produces a visible task. `cases/workflow.py:114–122` changes due date only. The broad hypothesis that deferral itself hides tasks is rejected. A due review has a separate blocked-row path.

**Propose** deduplicate against visible service obligations, retaining an explicit blocked warning where appropriate. **Accept when** future, deferred, differently assigned and released matches each leave one actionable or explicitly blocked representation of overdue service without bypassing release or access restrictions.

## B03 · Ownership fallback — intentional trade-off, medium

`care/engine.py:17–37,40–58`, `api/access.py:24–32`, `api/workflow.py:145–153` and `care/views.py:108–120`. test_creator_scope_and_transfer routes an unassigned case to its creator and stops doing so after assignment. test_missing_creator_profile puts work in the blocked, unnamed group and leaves the personal queue empty. Creator fallback is consistent with case visibility. It does not ensure an active worker is available.

**Propose** explicitly identify fallback and missing-profile queues for manager review. **Accept when** active ownership always wins, absent profiles never acquire synthetic access and every unroutable due obligation is visible to an authorized supervisor.

## B04 · Access boundary — bypass hypothesis rejected for tested paths, high impact if broken

`api/access.py:9–39`, `api/resources.py:131–138`, `care/views.py:89–132` and `evaluation/views.py:17–31`. test_creator_scope_and_transfer observes 200 before transfer, 404 after, and 403 for liaison workload and assignment requests. Existing tests in api/test_resources.py:96–138, api/test_workflow.py:125–139, care/tests.py:183–215 and evaluation/tests.py:117 onward cover related visibility, task, acknowledgement and lab boundaries. Internal services rely on authorized callers. A fixture service invocation is not an API permission grant.

**Propose** preserve server-side scope checks and extend them to delegation. **Accept when** revocation and expiry prevent subsequent read, acknowledgement and mutation, including stale queued work. No exhaustive concurrency or security assessment was performed.

## B05 · Database integrity — confirmed enforcement limitation, medium

`cases/models.py:208–221,415–432,494–514`, `cases/services.py:8–11,45–53`, `cases/workflow.py:49–58` and `care/capacity.py:6–13`. test_creator_scope_and_transfer confirms a second active ownership raises IntegrityError. test_shift_validation_boundary shows the service rejects duplicate shifts but direct ORM creation in the test database accepts them. CARE then counts 120 minutes in one 60-minute window. Positive duration is database-enforced. Overlap and capacity bounds rely on model validation.

This demonstrates a bypass of application validation by direct writes, without evidence of an API bypass or existing corruption. **Propose** inventory write paths, add portable constraints where possible, and evaluate transaction-safe overlap enforcement for the target database. **Accept when** invalid capacity and concurrent overlapping submissions cannot inflate usable minutes, adjacent shifts remain valid, and a read-only integrity check identifies preexisting conflicts before migration.

