# Experimental design frozen before holdout

Keep CARE 1.0 in production. Test synthetic queue choices only. No office actions, reassignment or extra shifts. Address the residual reserve collapse and expired hard debt documented in care-v1-diagnostics.md.

A protects overdue reviews at 20% of total shift, B due constituent updates at 10%, C both. Floor each budget in minutes, fit whole actions by descending normalized service age then older due date and stable key. Return slack immediately. Only an actual simulated review or confirmed update advances its own clock. Agency outreach and ordinary tasks provide neither. The generator assumes successful updates.

Prioritize still-recoverable hard work by date. If no hard job due today has been served and the first such actionable job fits the whole shift but needs protected minutes, release the least preferred protected actions in reverse selection order until it fits. Record the displaced cases and cause. Only one such exception per shift. Serve live commitments before late debt. Give expired hard and promise debt up to one fifth of total minutes before ordinary work, then allow residual backfill. Keep warnings and pending jobs. No guarantee against starvation.

## Predeclared analysis

Replay 4100–4102, development 4300–4309, one held-out evaluation 5100–5119 across all seven Phase 4C presets. Fixed defaults, no optimization. Sensitivity on development seeds 4300–4302 at 10/5 and 30/15 across presets. Compare each policy minus v1 on identical seeds. Report population SD of paired changes. Equal-weight scenario means after seed averaging. For aggregate variability pair across scenarios within each seed first.

Targets require overload reviewed share gain at least 20 percentage points, ratio of aggregate time-weighted age means at most 0.90 and miss rate increase at most 5 points overall and in each scenario. Report mean per-run maximum review delay, low-priority coverage and dispatch milliseconds alongside. Inspect backlog and fairness even if targets pass. No test of statistical significance or proof of operational readiness.

