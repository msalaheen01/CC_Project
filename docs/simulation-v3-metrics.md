# Simulation 3.0 · episodes-1 metric dictionary

These definitions apply only to v3. See [event order](simulation-v3.md). Days are measured from 2030-01-07 09:00 UTC. Worker indices and day indices start at zero. Durations use calendar days unless explicitly named minutes or milliseconds.

## Lifecycle, exposure and fairness

- cases counts distinct admissions. episodes = cases + reopened = closed + pending_closure + unresolved. resolved = closed + pending_closure. active_at_end counts episodes without closure. closure_days averages closure day minus resolution day over closed episodes.
- active_days counts active case-days. age divides integrated time since substantive contact by active_days. Inherited age counts, closed days do not. Reopening starts at zero. Initial age A contributes A + 0.5 over a day without a reset. For a reset at fraction f, the area is A × f + f²/2 + (1−f)²/2.
- attempts = confirmed + failed + non_substantive. bundles counts combined interactions. dual_credit requires both review evidence and confirmed contact. Review evidence can exist independently on a failed call.
- reviewed_pct counts distinct cases ever reviewed divided by admitted cases. never includes cases that never became due. eligible counts cases reaching their review target at a daily decision. eligible_pct is the percentage of those receiving a review while due. Early reviews alone do not count toward this numerator. Reopened cases count once per applicable population.
- Priority summaries use the same definitions. max_delay is maximum elapsed days beyond target including inherited age, pre-review delays and active terminal gaps. delay_p95 uses nearest rank on per-case maximum delays. terminal_gap is measured at the last active boundary. terminal_censored marks episodes open at cutoff.

## Obligations and censoring

The obligations trace retains each job's class, original date, release, estimate, actual finish or null, withdrawal time and rationale, observed lag and censor flag. Prefixes are hard_, promise_ and ordinary_. Ordinary targets are distinct from external deadlines.

- total = cancelled + future + due. Future means target at or beyond the exclusive cutoff, including early completions. Optional cancellations happen at release before work and are reported separately.
- due = on_time + late + unfinished. late counts actual completions after target. unfinished counts overdue jobs still open. missed_pct = 100 × (late + unfinished) / due.
- completed_late_days averages finish minus due over completed misses only. unfinished_days averages cutoff minus due for unfinished misses. The latter is a right-censored lower bound. The cutoff never becomes a completion. overdue_days sums both observed lag components.
- minutes sums generated estimates. remaining_minutes sums unfinished overdue estimates. age_1_7 counts positive unfinished ages through seven days including fractions. age_over_7 counts the remainder.
- recovery_n includes only misses whose target plus recovery_days is strictly before the cutoff. recovery_pct measures the percentage of these completed by the end of that window. No unobserved outcomes are imputed.
- pending = unfinished across classes + future_released + unreleased. These last two count released jobs pending with future targets and jobs not yet released respectively.

## Staff and exports

Each ledger entry contains the worker, day, action IDs and available = used + unused minutes. Action IDs are unique per seed and policy. bundle_minutes and coverage_minutes are subsets of used. coverage_requests = covered + denied + uncovered + expired. A pending task can generate a new request on another day.

For experimental variants expired_first and expired_residual classify past-date hard and commitment minutes using selection sequence and the first-pass one-fifth allowance. Other policies lack these passes and report zero. There is no hard daily ceiling on late service.

JSON contains the manifest, inputs, traces, ledgers, summaries and per-seed values. CSV has one row per policy and seed with manifest and priority metrics in JSON columns. Means and population SD give equal weight to applicable seeds. Missing denominators return null and appear as dashes. The fairness view also averages applicable seeds. These are not pooled percentages. dispatch_ms measures ranking and allocation. simulation_ms includes policy execution and summarization, excluding world generation, persistence and export. Machine timing is excluded from deterministic comparisons.

