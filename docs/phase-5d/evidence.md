# Execution evidence

## Reproduce

From a configured repository root use the README virtual environment, installed
frontend packages and Microsoft Edge. No new dependencies. Close any earlier
test instances on 5193 or 5195. The integrated suite is included in the
full backend suite. The extra data mode runs without a browser.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation neglect correspondence
.\backend\.venv\Scripts\python.exe backend\manage.py test api.test_phase5d
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend\manage.py test browser_check --settings=config.browser_settings
.\backend\.venv\Scripts\python.exe backend\phase5d.py data
.\backend\.venv\Scripts\python.exe backend\phase5d.py
```

All checks above ran. The last command includes the current data and
concurrency checks and regenerates the five screenshots. The data-only
run first exposed a SQLite lock error. The repeated send passed after
the fix and the final full runner also exercised simultaneous approvals.
Django reported no issues, unapplied migrations or model changes. No new
migration was required. Final backend suite passed 139 tests in 10.599 s,
including 14 new integrated tests. The focused rerun passed all 14. Lint,
TypeScript and production build passed. The separate browser_check suite
passed in 20.587 s. The Phase 5D runner exited successfully.

With the development servers running, direct and proxied health returned
ok and the frontend root returned 200. These checks accessed health and
the shell only. All workflow tests used isolated databases.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/
Invoke-RestMethod http://127.0.0.1:5173/api/health/
git diff --exit-code 992778c -- backend/care backend/evaluation backend/neglect docs/baseline docs/study-v3
git diff --check
```

The Git comparisons passed. No untracked additions appeared in the protected
directories. No policy optimization or simulation regeneration ran. The
existing browser test uses its own temporary database for Lab checks.

## Browser evidence

Two local headless Edge runs used real React, relative API routes, Django
sessions and Vite proxies. The [existing suite](../../frontend/browser-check.mjs)
used port 5193 and a temporary Django live server. The [audit suite](../../frontend/phase5d.mjs)
used port 5195 and an isolated loopback WSGI server. Expected permission
denials and validation errors were exercised. No credentials appear in
the screenshots. Browser-only steps not listed here were covered by API
or process tests as specified in the scenario matrix.

| ID and prerequisite | Browser operation and expected outcome | Actual observation and result |
|---|---|---|
| D01, Aster with an active agency | Register Juniper Sample, create Garden access, self-assign, link inquiry, review reply and close with evidence. | Explicit acceptance preceded closure. [Closed record](d01-closure.png). Pass. |
| D02, open inspection | Approve a plan and send a second inquiry. Expect previous window in history. | Follow-up sent appeared in history. Pass. Calendar jumps were tested separately. |
| D03, Tuesday off-shift assignments | Open Aster's Wednesday dashboard and review receipts. Expect a start-of-shift group. | 60 outside-hours assignments surfaced. Receipt acknowledgment succeeded. [Summary](d03-shift.png). Pass. |
| D04, AUD-001 document suggestion | Edit and approve one document task. | Approved action visible with task link. [Approval](d04-approved.png). Pass. |
| D06, Robin's inquiry with repeated outreach | Review prefilled obligation and correspondence, transfer coverage to Quinn, acknowledge and return. | Coverage changed access, Quinn acknowledged, handback restored Robin's access. Pass. |
| D07, linked discussion | Mention Sage, record referral, inspect from workspace. | Referral and requested action visible on the case. Pass. API checks cover deadline and CARE ordering. |
| D08, retained inquiry | Try incomplete closure then select outcome, explicitly retain obligations and reopen. | Required outcome, closure and reopening verified. Pass. |
| D09, two cases already linked to Fable Repairs | Intentionally link Garden access mail to AUD-002, then correct with reason before replying. | [Both association events](d09-corrected.png), new case link and original inquiry visible. Pass. |
| D11, transfer to Beech | Revisit previous deep link and mailbox. Expect access denied and redacted mail. | Case unavailable. Restricted placeholder opened without gate subject or text. Anonymous proxied Messages request returned 403. Pass. |
| D12, Cedar and 100 cases | Search AUD-001, load all follow-ups, filter by suggestion, agency and case. | Found oldest case, 100 cards, ten suggestions, then [one result](d12-filters.png). Pass. |
| D15, liaison peers | Use Assign to me, then transfer ownership. | Self-assignment accepted. Former owner left the case and lost access. Pass. |

The first dedicated browser run reached closure but timed out on an exact
text selector that omitted the link's status label. The corrected check
opens the link and verifies the absence of both original subject and body.
The final run passed. The first simulated absence test also moved the
clock backward at handback. The database rejected the invalid chronology.
The fixture now advances four hours before return.

## Fixture, restart and measurements

The parent runner creates a fresh temporary directory. In process one
Django migrates an empty SQLite file, creates AUD-001 through AUD-100,
collects a manifest and exits. Process two starts Django from scratch
on the same file, advances the projection date, compares the manifest and
exits. A third process serves the browser. A final process tests concurrent
writes using separate Django connections and a two-party barrier.
The restart test is an application process restart, not a power loss,
OS reboot or forced crash during a commit.

Aster owns 60 cases, works three-hour Monday, Wednesday and Thursday
shifts and is absent Dec 16. Beech owns 40 cases with seven-hour weekday
shifts. Cedar supervises. Every fifth case starting at 001 is high priority.
Others are low. The 100 active records are in New status with old opening
dates, one marked inquiry and one unread linked post each. Ten have pending
document suggestions and 25 have active tasks with upcoming deadlines.
Aster's Tuesday Dec 8, 2026 assignments have no on-duty shift. Wednesday
Dec 9 is the browser notice projection. API snapshots use Dec 8 and Dec 18
at 15:00 UTC, including explicit CARE evaluation times. The manual and
browser notice panels alone use the Wednesday projection. Other interactive
operations use the local server clock. Initial outreach dates, case numbers,
schedule and counts are reproducible. Generated IDs of newly entered
cases and real interaction timestamps can vary.

The table reports individual local observations from the final successful
runner. Django APIClient timings include rendering and SQL instrumentation,
exclude browser and network delays, and do not describe throughput.
Query counters were cleared before each read after a preliminary run
exceeded the debug query log limit.

| Read | First ms | Restart ms | SQL per read |
|---|---:|---:|---:|
| 100 follow-ups | 364.6 | 316.3 | 512 |
| Messages and assignment notices | 23.8 | 19.7 | 11 |
| Search AUD-001 | 3.7 | 3.3 | 7 |
| Cases, four pages, individual range | 4.0–6.0 | 3.7–5.4 | 7 |
| Active tasks | 6.0 | 4.9 | 6 |
| CARE team workload | 32.4 | 29.0 | 19 |
| Aster daily CARE | 24.0 | 21.1 | 17 |
| Aster notification counts | 3.2 | 2.9 | 4 |

Edge took 818 ms from selecting Follow-ups until the hundredth card was
attached. This is one DOM measurement. Follow-ups repeatedly loads owners,
shifts, conversation history and reviews. Batching is the clearest next
performance improvement. There was no production load test, sustained
multiuser traffic or holiday-calendar validation.

