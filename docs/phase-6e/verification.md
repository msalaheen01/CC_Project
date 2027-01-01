# Phase 6E verification

| Check | Result |
| --- | --- |
| Django check, migrate --check, makemigrations --check | Passed. No schema changes. |
| Backend api, cases, care, evaluation, neglect and correspondence | 167 tests passed |
| pip check, frontend lint and production build | Passed |
| Isolated headless Edge regression suite | Passed using the local mock |
| Backend and Vite proxy | Both health checks returned ok. Anonymous suggestion requests returned 403. |

[Provider tests](../../backend/api/test_letter_writing.py) intercept the SDK HTTP client. They cover the request allowlist, enabled modules, writing preferences, missing outcome, management exclusion, paragraph scope, unsupported numbers and claims, malformed responses, incomplete output, refusal, timeout, connection errors, invalid configuration, authorization, stale serials, protected review states and credential handling. They check unchanged case timestamps, activities, saved content and log counts. An explicit save of an accepted revision supersedes approval and is reflected in Word. Existing intake adapter tests still pass after extracting the shared transport.

The [Edge workflow](../../frontend/browser-check.mjs) used an isolated test database and local mock. It covered failed and canceled requests, proposal rejection, editing one paragraph, restoring the composed body, accepting an edited proposal, saving, Word download, resuming and supervisor review submission and withdrawal. Edge displayed the unsaved-changes dialog for the close link and sidebar navigation and a native beforeunload prompt on refresh. Dismissing each kept the same draft URL and edited text. Accepting navigation discarded unsaved edits and reopening restored the saved body.

Reproduce with the [root project checks](../../README.md). Focused backend tests can be run separately.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\manage.py test api.test_letter_writing api.test_letters api.test_intake
~~~

No live inference, paid requests, intake evaluation or external delivery occurred. Mocked outputs exercise application behavior only. Model fidelity, adherence to instructions, actual latency, writing quality, cost and staff time remain unmeasured.

## Focused refinements

All 11 writing tests passed. Mocked responses exercised negative wording, historical statements, agency and constituent attribution, unsupported certainty and changes of subject. A simulated timeout consumed the only allowed request in a test minute. The next request returned 429 and Retry-After without reaching the transport. A different user, a new minute and mock mode remained available. The evaluation worksheet has 42 rows covering 14 scenarios across three workflows. None of these checks establishes real-world writing quality or guarantees accurate claims or de-identification.
