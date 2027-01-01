# Phase 6D verification · January 1, 2027

Only fictional samples and isolated test databases were used for automated tests. Migrations api.0003 and api.0004 and the five fictional cases were also loaded into the local prototype.

| Check | Result |
| --- | --- |
| Django check, migrate --check, makemigrations --check | Passed, no pending migrations or model changes |
| Backend suites api, cases, care, evaluation, neglect and correspondence | 156 tests passed |
| Backend pip check | Passed |
| Frontend lint and TypeScript/Vite production build | Passed |
| Headless Edge integration through Vite | Passed, including earlier office workflows |
| Direct and proxied GET /api/letters/ without a session | Both denied access with HTTP 403 |

The [letter tests](../../backend/api/test_letters.py) cover case visibility, module inclusion and omission, rejection of legacy activity fields, manual edits, ordering, closure, confirmation, approval, changes, withdrawal, superseded approval, stale writes, correction history, New York winter and summer midnight boundaries, outstanding letters across months and repeat exports. CARE independence was checked through unchanged activity rows and case modification time alongside the existing CARE suite. The [browser check](../../frontend/browser-check.mjs) exercised creation, composition, manual editing, canceling and accepting the unsaved-letter prompt, draft export, log navigation, resume, review submission and withdrawal. An initial label lookup failed after composition. Explicit accessible labels fixed it and the repeat runs passed. Full supervisor and correction sequences were exercised at API level.

All three sample DOCX files were reopened with python-docx and inspected as native paragraphs. Aspose.Words rendered each to one US Letter page with a visible fictional header, appropriate status, address, greeting, body and closing. Evaluation markings are confined to the inspection renders. No renderer text or excluded scheduling note was found in the delivered document bodies. Microsoft Word itself was not available. Very long custom text and other Word installations may paginate differently.

Reproduce using the [root README checks](../../README.md) including browser_check. For focused coverage run the following from the project root.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\manage.py test api.test_letters
~~~

No AI generation, external delivery, held-out evaluation or real constituent data was used.
