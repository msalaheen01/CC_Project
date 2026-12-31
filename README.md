# Constituent Services

Claude Corps 2027 portfolio project. The current release checks connectivity only.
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

## Start development

In one terminal at the repository root, start Django.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py runserver
```

In a second terminal at the same root, start Vite.

```powershell
npm.cmd --prefix frontend run dev
```

Open http://127.0.0.1:5173/ and look for “Connected to Django and SQLite”.
Use Ctrl+C in each terminal to stop. If the page reports failure, check
both endpoints below and reload once both servers are running.

## Architecture

React and TypeScript in `frontend/src/App.tsx` fetch `/api/health/` on mount.
The development proxy in `frontend/vite.config.ts` forwards /api requests
to Django on port 8000. The browser uses one origin, avoiding extra CORS setup.
`backend/config/urls.py` routes the request to the Django REST Framework view
in `backend/api/views.py`. It executes SELECT 1 against local SQLite
(`backend/db.sqlite3`) before returning `{"status":"ok"}`. This checks connectivity
only. Use migrate --check to verify schema migrations separately.

Settings are for local development with debug enabled. No secrets are required.
Django generates a random signing key per process, so signed values may expire
on restart. For a stable local key set DJANGO_SECRET_KEY in the backend
process environment. See .env.example for the variable name. Django does
not load .env files automatically. Never put secrets in frontend variables.
No AI service or external systems are connected.

## Verify

With both servers running, each request should return status ok.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health/
Invoke-RestMethod http://127.0.0.1:5173/api/health/
```

Run these checks from the root independently of the servers.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py test api
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
```
