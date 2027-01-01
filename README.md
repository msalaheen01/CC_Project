# Constituent Services

Claude Corps 2027 portfolio project. Phase 4C provides a React staff workspace
backed by the session-authenticated Django REST API and local SQLite.
Use fictional data exclusively. Never connect this project to government systems.

## Local installation

Use Git, Python 3.13 and Node.js 26 LTS with npm. Open a fresh PowerShell
window in the repository root after installing tools. Run once on a new checkout.

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
npm.cmd --prefix frontend ci
```

Using the environment's Python and npm.cmd directly avoids activation scripts
and requires no PowerShell execution policy changes.

## Case database

After installation, run these from the repository root. SQLite lives in
`backend/db.sqlite3` and stays out of Git. Use fictional identities only.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py seed_cases
.\backend\.venv\Scripts\python.exe backend\manage.py seed_workflows
.\backend\.venv\Scripts\python.exe backend\manage.py createsuperuser
```

Create your local Admin account once. Skip the optional email or use an
example.org address. The demo staff accounts cannot sign in. Seeding skips
the entire batch if either DEMO-001 or DEMO-002 exists. On a fresh database
it creates a reopened case with history and a new unassigned case.

Run `migrate` on existing checkouts. The separate optional `seed_workflows`
batch creates FLOW-1 through FLOW-4 and two fictional liaisons with unusable
passwords. It includes full and partial shifts, overdue and deferred tasks,
deadlines, dependencies and CM monitoring. Dates are relative to the first
run. The command skips the batch if any of the four case numbers exists.

For optional [simulated Outlook mail](docs/correspondence.md), run
`.\backend\.venv\Scripts\python.exe backend\manage.py seed_correspondence`
after seed_workflows. This adds fictional messages to flow_linden only.
See the guide for local login setup and [verification](docs/phase-5a-verification.md).

For [Phase 5B follow-ups](docs/followups.md), apply migrations and optionally add
two fictional cases after seed_workflows.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py seed_followups
```

Open **Follow-ups** in the sidebar. Select **New agency inquiry** in Mail
and confirm the case link to start a five-business-day reminder.

For [Phase 5C internal messages and handoffs](docs/messages.md), apply migrations
and optionally add the fictional TEAM-1 exercise after seed_workflows.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py seed_messages
```

Open **Messages** with a linked staff profile. Supervisors can review coverage
and manage channels. No external accounts or services are used.

Start Django below, open http://127.0.0.1:8000/admin/ and search Cases for
DEMO-001. Search the same number in Case status events to inspect its closure.
To add a case, first create or select a constituent and a category.
See [schema and service examples](docs/schema.md) for transfers and status changes.

After editing the models, generate and review the migration before applying it.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations cases
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
```

## API access

Run `migrate` on existing checkouts too. It creates the liaison, supervisor
and administrator groups and records the creator of new API constituents.
Existing constituents have no creator. A Django superuser can inspect the
seeded cases. Link your superuser to a StaffProfile in Django Admin for
staff-attributed actions. Use Staff in the React workspace to create fictional
accounts with a profile and role, manage activation and edit work shifts.
Keep ordinary API users out of Django Admin.

Use [the API guide](docs/api.md) for sign-in, role boundaries, endpoints,
examples and a PowerShell walkthrough. See the [OpenAPI snapshot](docs/openapi.json).
The browser should use relative `/api/` requests through Vite at
`http://127.0.0.1:5173`. Django trusts this local origin for CSRF checks.

## Start development

In one terminal at the repository root, start Django.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py runserver
```

In a second terminal at the same root, start Vite.

```powershell
npm.cmd --prefix frontend run dev
```

Open http://127.0.0.1:5173/ and sign in with your local account.
Select Cases to find DEMO-001. The dashboard shows only current assignments
to your own staff profile. See the [workspace guide](docs/workspace.md).
Use Ctrl+C in each terminal to stop. If sign-in fails, check both endpoints
below and reload once both servers are running.

## Architecture

React and TypeScript in `frontend/src/App.tsx` bootstrap `/api/session/` on mount.
The shared client in `frontend/src/api.ts` sends the CSRF token on writes.
The development proxy in `frontend/vite.config.ts` forwards /api requests
to Django on port 8000. The browser uses one origin, avoiding extra CORS setup.
`backend/config/urls.py` routes the separate health check to the Django REST Framework view
in `backend/api/views.py`. It executes SELECT 1 against local SQLite
(`backend/db.sqlite3`) before returning `{"status":"ok"}`. This checks connectivity
only. Use migrate --check to verify schema migrations separately.

Settings are for local development with debug enabled. No secrets are required.
Django generates a random signing key per process, so signed values may expire
on restart. For a stable local key set DJANGO_SECRET_KEY in the backend
process environment. See .env.example for the variable name. Django does
not load .env files automatically. Never put secrets in frontend variables.
No AI service or external systems are connected.

## CARE daily recommendations

Run the migration command above on existing databases to install the initial
experimental policy. No new dependencies, keys, workers or services are
needed. Link a staff profile to your account for a personal queue. Add work
shifts in Staff and assign fictional cases. Without availability the dashboard
shows excess work separately. Supervisors can inspect Team workload and
administrators can publish a new scheduling policy from the dashboard.

Show scheduling insights is on by default. To hide technical details across
the app, run `$env:CARE_INSIGHTS = '0'` in the Django PowerShell window before
starting Django. Set it to `'1'` and restart to restore individual preferences.
Production uses [CARE 1.1](docs/audit/phase-4f-a-remediation.md).
The [original CARE 1.0 design](docs/care.md) describes the historical lab policy.
On existing databases, check for invalid shifts before and after installing the
SQLite guards. Correct reported shifts through Staff and rerun the check.
Conflicting shifts are excluded from capacity until corrected.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
```

## Phase 4G research

The [neglect-prevention study](docs/study-v3/README.md) includes the
[owner summary](docs/study-v3/owner-report.md), paired results and verification
commands. The separate 3.1 research engine does not change the live queue or
the Simulation 3.0 lab.

## CARE Evaluation Lab

Run `migrate` on existing checkouts, start both servers and sign in as an
administrator. Select Evaluation Lab to run a synthetic experiment or reload
a saved result. The Lab has no dependency on seeded office records.
See the [research guide and baseline results](docs/care-evaluation.md),
[v1 audit](docs/care-v1-diagnostics.md), [experimental design](docs/care-v2-design.md)
and [paired study](docs/care-v2-evaluation.md). The lab's CARE v1 comparator stays frozen at 1.0.

Select CARE v2A, v2B or v2C in Experiment setup. Review and update shares
apply only to experiments. Use Result scope and timeline controls to inspect
a seed and day, then select an allocation worker. The study designation is
a label. Keep held-out seeds separate yourself. Saved v1 experiments retain
their original data and lack allocation traces. New differences use policy
minus CARE v1. SVG metadata contains the configuration and numerical summaries.

To replay the original archives and reproduce the full synthetic study
without writing to the database, use a fresh output folder from the repo root.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py shell -c "from evaluation.audit import audit; audit()"
.\backend\.venv\Scripts\python.exe backend\manage.py shell -c "from pathlib import Path; from evaluation.study import study, report; folder=Path('study-replay'); study(folder); report(folder)"
```

For the separate [Simulation 3.0 environment](docs/simulation-v3.md),
select Simulation version in Experiment setup. Historical 2.0 remains the
default. See [episode metrics](docs/simulation-v3-metrics.md) and the
[verification record](docs/audit/phase-4f-b-verification.md).
No new dependencies or migrations are needed.

The Lab is enabled by default, independent of scheduling insights. To disable
it persistently on this checkout, run the following and restart Django.

```powershell
New-Item -ItemType File backend\.lab-disabled
```

To re-enable it, remove only that marker and restart Django.

```powershell
Remove-Item -LiteralPath backend\.lab-disabled
```

An environment override of `CARE_LAB=0` also disables the web feature.
Saved results remain in SQLite. The local research command is separate.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --scenario all --seed 4100 --runs 3
```

## Verify

See the [Phase 5D audit](docs/phase-5d/README.md) and
[isolated owner walkthrough](docs/phase-5d/walkthrough.md). After the
standard checks below, run the synthetic integration and Edge audit from
the root. It uses a disposable database and regenerates five fictional
screenshots. Use the second command separately for an interactive session.

```powershell
.\backend\.venv\Scripts\python.exe backend\phase5d.py
.\backend\.venv\Scripts\python.exe backend\phase5d.py manual
```

SQLite uses IMMEDIATE transactions so concurrent deliveries reserve the
writer before checking message IDs. Restart existing Django processes to
pick up settings changes. No new packages or migration are needed for 5D.

With both servers running, each request should return status ok.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/
Invoke-RestMethod http://127.0.0.1:5173/api/health/
```

Run these checks from the root independently of the servers.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation neglect correspondence
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```

For the optional browser suite, install dependencies with the existing
`npm.cmd --prefix frontend ci` command and use an installed Microsoft Edge.
The suite uses playwright-core and starts its own Vite on port 5193 and Django
on a temporary port. It creates a temporary SQLite test database.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py test browser_check --settings=config.browser_settings
```

## Phase 6B

See the [fictional intake benchmark](docs/phase-6b/README.md) and [cloud API decision](docs/phase-6b/decision.md). External processing defaults off. The local application requires no API key.

## Phase 6D

Open **Thank-You Letters** inside a case or **TKL Log** in the sidebar. Follow the [setup and acceptance walkthrough](docs/phase-6d/README.md) to install the Word dependency, migrate and load five fictional examples. See the [verification report](docs/phase-6d/verification.md).

## Phase 6E

[Optional writing assistance](docs/phase-6e/README.md) is off by default. Use the local mock for the [acceptance walkthrough](docs/phase-6e/README.md#manual-walkthrough). No key is needed for the existing letter workflow. [Evaluation materials](docs/phase-6e/evaluation.md) and [verification report](docs/phase-6e/verification.md) are available.

## Phase 6E.1

Use the [simplified TKL walkthrough and screenshots](docs/phase-6e1/README.md) for the current editor. Fresh drafts start with no assistance sections selected. External generation remains off by default.

## Phase 7A

[Case Intelligence](docs/phase-7a/README.md) provides structured filters, keyword search and optional offline semantic and hybrid retrieval. Keyword search remains the default. Follow the [local installation guide and held-out report](docs/phase-7a/semantic-report.md) for MiniLM. No model is downloaded when running the app.

## Phase 7B

Run the normal Django migration step to create the fact-finding report table. Open Case Intelligence for editable question filters, preliminary breakdowns and staff reviews. The [decision report, screenshots, acceptance walkthrough and benchmark](docs/phase-7b/README.md) cover setup, privacy, definitions and limitations.

## Phase 7C

Run the normal Django migration step before opening Community Issues. Choose a reporting month and select Analyze Community Issues to generate the internal Monthly Community Brief using existing local MiniLM assets when installed. Analysis runs only on request. See the [decision report, optional fictional demo command, thresholds and walkthrough](docs/phase-7c/README.md).
