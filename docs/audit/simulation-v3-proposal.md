# Simulation v3 proposal for review

**Status — proposed only.** Keep production CARE v1 and the existing simulator unchanged. No settings in this document have been adopted. See [audit evidence](phase-4e-findings.md) for the reasons behind each proposed change.

## Version and reproducibility

Give the new event model its own engine version, input schema, metric dictionary and output namespace. Separate policy identifier and revision from world assumptions. Keep historical readers, original seed streams, commands and artifacts available on the pinned revision. Refuse writes to occupied artifact paths. Never silently reinterpret earlier runs as v3.

Each run manifest should carry the source revision, policy components, scenario, clock convention, seed cohort, parameters, input digest, event schema and metric version. Keep synthetic inputs and event traces with each result. Use independent deterministic streams keyed by seed, case, event kind and attempt index. For example, changing deadline prevalence should leave arrivals, durations and absences unchanged. Pair exogenous events across policies. Record divergence from different actions rather than forcing identical downstream histories.

Before new comparisons, verify old replay against archived non-timing results and add a v3 parity fixture with new mechanisms disabled and legacy inputs supplied. Explain any discrepancy before proceeding. A change to feasibility or suppression must have a separate revision and comparison.

## Proposed synthetic world

1. **Case episodes.** Admit an active episode with required work and external response conditions. Mark resolution separately from last task completion. Allow explicit closure after configurable lag only when unresolved work is addressed, with an outcome and rationale. Stop service accrual at closure. Preserve misses, unresolved exceptions and cancellation reasons. Reopening starts a new episode with fresh clocks and linked history. Report closed, reopened and pending-closure counts. Include prompt and delayed closure scenarios.
2. **Task mix.** Draw hard external dates and explicit promises using independently configured rates with a declared overlap rule. Preserve an exclusive legacy profile. Validate probability bounds and incompatible combinations. Keep ordinary follow-up dates distinct. Include zero and rare hard-date scenarios and a high-pressure stress profile. Report realized counts, due dates within horizon and minutes by class. Do not infer a promise rate from the owner's description of rare hard dates.
3. **Communication.** Separate attempted, reached and substantively informed outcomes. Charge time even on failure. A failed attempt records evidence and retry eligibility without resetting communication age. Compare an all-success control with occasional failure. Keep agency response and constituent communication independent.
4. **Coverage.** Record primary owner separately from time-limited grants specifying approving role, substitute, case, permitted actions and effective interval. Validate active role, access, availability and remaining minutes at selection and execution. Resolve duplicate claims deterministically and charge only the performer. Log expired, denied and uncovered requests. No implicit grants, ownership changes or extra shifts. Contrast fixed ownership with authorized urgent coverage.
5. **Bundled service.** Offer one interaction only when obligations share a case and compatible eligibility. Record one duration, unique action ID and separate review assessment, next action and communication evidence. Apply each satisfied obligation once. A failed call may accompany a substantive assessment only if independently evidenced. No automatic hard-task completion. Compare identical workloads with and without bundling.
6. **Time.** Declare release, execution, completion and deadline ordering including ties. Keep the legacy inclusive daily decision as a control. In a distinct finer-time profile account for shift intersections, finite duration, absence and overlapping release windows. Verify the 65-in-50 counterexample and feasible neighbors. Never reveal future unplanned absences to a scheduler.

These profiles reflect qualitative hypotheses from the owner. Numerical ranges require review before preregistration. Retain adverse scenarios even if they appear unusual.

## Outcomes and denominators

- Report arrivals, active case-days, resolution-to-closure delay, reopenings and unresolved episodes. Include both population and due-eligible review coverage by priority. Show never-reviewed count, maximum delay and censored terminal gaps.
- For each due hard obligation distinguish on-time completion, late completion and still overdue. Report cancellations separately with reason, timing and original obligation retained. Split future and unreleased demand from overdue backlog. Publish counts, minutes, miss fraction and denominator. Mark zero denominators unavailable.
- Report completed late duration separately from unfinished lower bounds at the cutoff. Include overdue days accumulated in observation, age bands, remaining minutes and a fixed follow-up window for recovery with explicit censoring. Never treat the boundary as completion. Track first-pass and residual expired minutes independently.
- Integrate constituent age over active time, disclose inherited age, and distinguish attempts from successful updates. Reconcile capacity per staff interval, including bundles, coverage and unused minutes. Report ranking time separately from end-to-end runtime.

## Attribution plan

Freeze each workload manifest before policy comparison. First vary world assumptions one at a time against the legacy control with a fixed policy. Then compare policies within each frozen world. Keep original FIFO, Static, EDF and CARE versions as references.

|Paired contrast|Only change allowed|
|---|---|
|Ordering|Legacy versus recoverable-first hard ordering|
|Recovery|Expired first-pass limit disabled versus enabled, same residual rule|
|Backfill|Allow versus forbid residual expired work with the first-pass limit fixed|
|Review|No review reserve versus residual reserve, then residual versus total with matched eligibility and share|
|Communication|Off versus protected updates, fixed review rule|
|Fairness|Normalized ordering versus an absolute wait safeguard, fixed capacity|
|Emergency|Override disabled versus enabled, same criticality definition|

Include a shared v2 ordering control with both reserves disabled. Cross review and update protection in a two-by-two comparison, then cross that design with ordering. Estimate interaction as the difference between paired effects. Log component values and reject contrasts with undeclared differences. Treat historical package comparisons separately.

Use fresh development and held-out seed lists independent of prior work. Predeclare scenario weights, minimum due-event information, uncertainty reporting, subgroup and recovery guardrails, timing environment and stopping rules before accessing new held-out outcomes. Where rare events leave little information, publish counts and uncertainty and mark comparisons inconclusive. Retain unfavorable runs. No automatic promotion.

## Approval gates

Review operational assumptions, authorization rules, evidence for dual credit and proposed metrics first. Approve production defect remediation separately from simulation work. Require deterministic replay, conservation of minutes, no duplicate obligations, access-expiry tests, unresolved-cohort reconciliation and single-factor contrast checks before a new study. Any deployment decision requires a separate human review.

