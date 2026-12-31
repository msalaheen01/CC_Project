# Phase 5A verification

Local fictional fixtures only. No official systems or external email. The optional demo seed ran on the local database after applying correspondence.0001_initial. Tests used isolated databases.

| Check | Observed |
|---|---|
| Django check, migrate --check, makemigrations --check, check_shifts | Passed, no pending changes or invalid shifts |
| Backend test api cases care evaluation neglect correspondence | 107 passed including eight correspondence tests |
| npm.cmd --prefix frontend run lint and run build | Both passed |
| Headless Edge with Vite and Django | One full browser test passed |
| Local Django 8000 and Vite 5173 | Both health checks OK, session DELETE 204, anonymous GET /api/mail/ 403 on both |
| git diff against 69122dd | No changes under backend/care, backend/evaluation, backend/neglect, docs/baseline, docs/study or docs/study-v3 |

## Reproduce

From the root after README setup, run the following in PowerShell.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation neglect correspondence
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
$env:UI_PREVIEW='1'
.\backend\.venv\Scripts\python.exe backend\manage.py test browser_check --settings=config.browser_settings
Remove-Item Env:UI_PREVIEW
```

The browser test requires installed Edge and the frontend development dependencies. Preview captures are written to frontend/node_modules.

Backend coverage includes unmatched and ambiguous names, confirmed sender and 311 evidence, latest-only import, original preservation, outbound and inbound logging, retry deduplication, clock due dates, conflict holds, review with inclusion or exclusion, correction and stale revisions, seed replay, read state, address validation, cross-mailbox denial and transfer access loss.

Edge created a fictional case, sent local mail, chose a suggested case, confirmed, simulated an agency response, marked it read, replied and navigated both ways. It then introduced a conflicting reference, kept it mailbox-only and checked the case. Existing case, workflow, queue, staff, evaluation lab, session and authorization checks also passed. Invalid login, invalid contact, inaccessible case and expired session responses were expected.

[Case selection with evidence](screenshots/mail-match.png) · [Confirmed conversation and logging](screenshots/mail.png)

Correction to another case and ambiguous matches were tested through the API. Browser verification did not cover every filter, correction to a different case, mobile mail layout or simultaneous submissions. No performance or external delivery tests were run.
