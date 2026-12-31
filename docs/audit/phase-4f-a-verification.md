# Phase 4F-A · Verification record

Verified in the local Windows workspace on 2026-12-31 against source baseline e0a986d and the Phase 4E audit files. Only fictional fixtures and local services were used. The SQLite migration was applied locally. The read-only shift check found no invalid records before or after it.

## Executed checks

|Check|Result|
|---|---|
|Django system check|No issues|
|migrate --check|Exit 0|
|makemigrations --check|No changes detected|
|check_shifts|No invalid shifts|
|README backend suite|82 passed in 6.723 seconds|
|Frontend lint|Exit 0|
|TypeScript and Vite production build|Passed, 32 modules transformed|
|Isolated Edge browser suite|1 passed, including daily CARE, team workload, lab comparisons and downloads, staff shifts and absence|
|Direct Django and Vite proxy|Both health requests returned ok, session DELETE returned 204 and anonymous access to /api/care/daily/ returned 403 on each origin|
|Historical data diff against e0a986d|No differences in docs/baseline or docs/study|

## Regression evidence

- backend/evaluation/test_phase4e.py compares the historical +5/+5 assessment with CARE 1.1's −15/−15 workload margin, the exact shared window, individual +5 margins and reversed input order. It checks the future update and due-only deferral, creator access, ownership uniqueness and shift validation.
- backend/care/test_integrity.py covers staggered hard and commitment releases, margins +1, 0 and −1, partial shifts, absence, expiry, disjoint windows, dual dates, nested conflicts and excess capacity. It verifies deferred reviews, blocked future deadlines, dependency-specific agency follow-ups, oversized jobs, changed assignees and separate substantive evidence.
- SQLite tests reject direct conflicting inserts and updates, allow adjacent shifts and reject excessive capacity. A test temporarily removes the insert trigger inside a rollback-only test database transaction to emulate preexisting conflicts. The checker identifies the problem and both affected shifts contribute zero. No guard was removed from the working database.
- No concurrent writer stress test or non-SQLite deployment test was performed. The browser used ordinary fictional records. The invalid-record warning path was verified at the backend level. The demand test does not prove exact nonpreemptive schedulability.

## Historical replay

Git object hashes for the frozen capacity, recommendations and clocks modules matched their counterparts in e0a986d. The Phase 4C archive audit replayed all 84 scenario and 36 workload-scaling policy runs. Common non-timing results and generated inputs matched. The audit independently rechecked hard-date denominators, misses and time-weighted information age.

backend/evaluation/test_legacy.py tested one seven-policy group per archived Phase 4D CSV. The sample was normal workload for diagnostic, development and both sensitivity files, plus overload for held-out. All 35 policy versions and non-timing metrics matched, including low-priority coverage. Production generation and feasibility were patched to raise if called during that replay. Production imports no experimental allocator. No full 1,911-row rerun or new study was conducted.

**Changed experimental outputs:** none observed in the replayed non-timing fields. Runtime measurements vary and were excluded from equality assertions. No result files were regenerated. The production changes are documented in [remediation](phase-4f-a-remediation.md). No real-world performance inference follows from replay.

## Reproduce

Use the project environments from the repository root after the migration steps in the remediation guide.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation
.\backend\.venv\Scripts\python.exe backend\manage.py shell -c "from evaluation.audit import audit; audit()"
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend\manage.py test browser_check --settings=config.browser_settings
git diff --exit-code e0a986d -- docs/baseline docs/study
```

