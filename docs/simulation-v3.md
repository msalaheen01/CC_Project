# Simulation 3.0 · Operator guide

Open the administrator-only Evaluation Lab with research visibility enabled. In Experiment setup select **3.0 · Experimental**, a scenario, an operational profile and at least two policies. Start with a few cases and one seed. Switch between individual seeds and means. Download the manifest, full JSON or CSV. Reload saved experiments without rerunning them.

Historical 2.0 remains the default. Old data retains its original renderer and definitions. V3 parity still uses [episodes-1 metrics](simulation-v3-metrics.md). Do not pool historical and new results. All people, grants and events are synthetic.

## Profiles and assumptions

Selecting a profile resets the operational fields. Overrides are recorded in the effective configuration. Stress uses 25% hard dates and 30% commitments with v3 mechanisms. No-deadlines sets hard frequency to zero. Parity uses the exact v2 generator, daily execution, universal confirmation, fixed assignment, no withdrawals, no closure and no bundling. Select historical policy IDs for direct parity.

The provisional profile reflects qualitative observations. None of these quantities is an observed office rate.

|Field|Default|Meaning|
|---|---:|---|
|hard_pct|5|External deadline share of initial jobs|
|promise_pct|15|Staff commitment share, exclusive of hard dates|
|success_pct|95|Attempts that substantively inform the constituent|
|superficial_pct|2|Reached without an update. The remaining 3% fail|
|closure_lag|1|Calendar days after legitimate resolution|
|reopen_pct|10|Chance of one reopening three days after closure|
|withdraw_pct|0|Optional withdrawal at release before execution|
|bundle_minutes|10|Combined action cost, configurable 1–15 minutes|
|recovery_days|7|Follow-up interval for observed misses|
|coverage, lifecycle, bundle|Enabled|Separate operational switches|
|timed|Disabled|Shift completion times instead of daily credit|

The contact failure split, reopening, withdrawal and recovery rules are additional modeling choices. Each pair of contact and task shares must total at most 100%. Use 100% substantive and 0% superficial for universal confirmation.

## Event order

1. Admit calendar-day arrivals. Starting cases inherit 1–14 days of age. The seven scenario patterns retain their intake, priority, assignment and workload differences. Full and partial weekdays supply 240 and 120 minutes respectively. Part-time workers also have Wednesdays off. Weekends have no capacity. Policies see current absence and seven future planned days only.
2. Process reopening, withdrawals, responses and resolution. Initial readiness is sampled independently 1–5 days after admission. Resolution additionally requires completed or explicitly withdrawn work and all agency responses. Inquiry probability is 45% on the first job, or 85% for slow response. Reply lag is uniform from one through twice the configured mean minus one day after execution.
3. Close with an outcome and rationale after the lag. Closed days accrue no service or exposure. A reopening retains history, resets clocks and adds one ordinary job at the configured mean duration due in two days. Resolution readiness for that episode also begins in two days. Only one reopening is modeled.
4. Route urgent tasks and freeze every worker plan before executing any. First tasks release on admission and others zero to two days later. Targets follow release by 1–5 days and hard dates add 0–2 days. Sizes are rounded half, equal or 1.5 times the configured mean.
5. Daily mode credits service at decision time, inclusive of the due date. Optional timed mode puts manual targets four hours into the eight-hour shift. Completion time is shift start plus eight hours times cumulative charged minutes divided by budget. Ties are on time. Dispatch is still daily with no mid-shift arrivals or replanning.
6. Finish exposure and recheck resolution. Zero lag closes after the last required action that day or before dispatch when already resolved. The cutoff does not supply extra service days.

## Delegation and evidence

A fictional supervisor rule may authorize a named substitute when the owner has zero minutes and a released hard job or promise is due today or overdue. Active fictional liaisons are considered by descending shift minutes then worker ID. Grants cover one case, job, worker, action and day. Check role, scope, availability and authorization at routing and execution. Only the performer pays. No ownership transfer or authority over other obligations follows. Unused grants expire without a second redistribution pass.

A review and update on the same case can share one interaction if both are due, one is selected and the incremental cost fits without displacing selected work. Saved minutes stay unused. Record one charge and action ID, an independent assessment and next action, and the contact outcome. Failed or superficial contact leaves information age intact and can be retried. Outreach and bundles never complete manual obligations.

## Small checked replay

Run in the repository root using installed project environments. Use fresh folders. Both commands save a synthetic experiment. A downloaded manifest can replace the generated one.

```powershell
'{"engine":"3.0","policies":["CARE11","CARE","EDF"],"scenario":"normal","seed":8123,"initial":4,"incoming":1,"days":14,"runs":1}' | Set-Content -Encoding utf8 simulation-small.json
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --config simulation-small.json --output simulation-small
$manifest = Get-ChildItem simulation-small -Filter '*.manifest.json' | Select-Object -First 1
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --config $manifest.FullName --output simulation-replay
```

Use a plain configuration for a new experiment. The CLI checks a manifest or full v3 JSON against the source fingerprint, Python version, configuration, policies and input digests before saving. Do not override seeds on a checked replay. Keep the repository revision and environment with the manifest. Designation labels do not enforce holdout separation.

[Implementation](audit/phase-4f-b-implementation.md) · [Verification](audit/phase-4f-b-verification.md)

