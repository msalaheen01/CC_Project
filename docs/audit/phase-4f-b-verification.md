# Phase 4F-B · Verification record

Local validation used fictional data and the existing project environments. The tracked starting revision was c5ddbc3. No government or external systems were contacted. No study, holdout analysis or parameter tuning was run.

|Check|Observed result|
|---|---|
|Simulation 3.0 isolated suite|11 passed|
|Complete README backend suite|93 passed in 7.819 seconds including v3|
|Django system check|No issues|
|Migration application and generation checks|Both exit 0, no changes detected|
|Read-only shift check|No invalid shifts|
|Frontend lint|Clean after extracting a shared formatting helper|
|Production build|TypeScript and Vite passed, 33 modules|
|Headless Edge browser test|Passed in 14.230 seconds on the final run|
|Django and Vite local endpoints|Both health checks OK, session DELETE 204, anonymous lab 403 on both|
|Preservation|No diff against c5ddbc3 in production CARE, frozen CARE, v2 runner, scenarios, variants, baseline or study results|

## Evidence

The isolated tests in backend/evaluation/v3/tests.py use small fixtures including four starting cases, one daily arrival, 14 days, two workers and one seed. Timing is excluded from exact replay equality. Both daily and shift-completion modes replayed across all eight policies. Every charged action ID was reconciled with the worker ledger, every shift stayed within budget and the deadline, episode and delegation denominators reconciled.

The parity fixture compares the unmodified v2 generator and all seven historical policies against v3 with the parity profile. Inputs, per-case day/action/task sequences, age, charged minutes, pending count, review coverage, maximum delay, hard miss percentage and action count matched. This is a small compatibility test. It does not assert equality of new metric definitions. The existing archive regression suite also ran unchanged.

Controlled tests cover unresolved work and dependencies, closure lag, withdrawal, reopening, independent clocks, failed and non-substantive outcomes, dual evidence and a single ten-minute charge. Delegation tests check inactive substitutes, wrong scope and role, approval, expiry, unavailability, denied requests, sole performer and duplicate prevention. Censoring separates observed completed lag from unfinished ages. Input independence tests change task mix and contact settings while holding unrelated generated fields fixed.

Manifest checks reject changed source and input hashes. The CLI test exports to temporary storage, replays the manifest and rejects a changed seed. An API test reloads stored data, checks CSV and JSON and denies a supervisor. The browser exercised historical comparisons, profile switching, v3 tables, manifest, both data exports, saved reload and the original case-management workflows. Temporary test databases were destroyed by Django.

## Reproduce from the repository root

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py test evaluation.v3
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend\manage.py test browser_check --settings=config.browser_settings
git diff --exit-code c5ddbc3 -- backend/care backend/evaluation/legacy_v1 backend/evaluation/runner.py backend/evaluation/scenarios.py backend/evaluation/variants.py docs/baseline docs/study
```

The verification establishes behavior for exercised fixtures only. No large-scale performance, statistical power, comparative effectiveness or real-office calibration claims follow. The [proposed Phase 4G protocol](phase-4f-b-implementation.md) remains unexecuted.

