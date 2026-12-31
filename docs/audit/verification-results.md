# Phase 4E verification results

Audited HEAD `e0a986d` on 2026-12-31. The tree was clean before this review. Only the new audit module and audit documents were added. No algorithm, scenario, dependency, migration, configuration, existing test or archived result was edited. All fixtures are fictional. Django used its isolated test database for writes. No office system was contacted.

## Reproduction

From the repository root with the project environment installed, run each PowerShell command independently. Use the audited commit together with the new test file. The original commit alone does not contain that module.

```powershell
git rev-parse --short HEAD
.\backend\.venv\Scripts\python.exe backend\manage.py test evaluation.test_phase4e
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
git diff --exit-code e0a986d -- backend/care backend/cases backend/api backend/evaluation docs/baseline docs/study frontend
git status --short -uall
```

|Check|Observed result|
|---|---|
|Audit module|12 passed in 0.268 s|
|Django check|No issues|
|Migration application check|Exit 0|
|Migration generation check|No changes detected|
|README backend suite|70 passed in 3.140 s including all 58 preexisting tests and the 12 audit tests|
|Frontend lint|Exit 0|
|TypeScript and Vite production build|Exit 0, 32 modules transformed|

No check failed. Characterization assertions deliberately capture the audited behavior, including defects. A successful run confirms reproduction. Future approved fixes should replace defect observations with regression expectations in a separate change.

## Evidence index

Append the class and method to the audit test label to isolate a check, for example `evaluation.test_phase4e.LabAudit.test_overlapping_windows`. Line numbers refer to [test_phase4e.py](../../backend/evaluation/test_phase4e.py).

|Lines|Finding|Observed control or result|
|---|---|---|
|34–41|A01|No outstanding manual tasks on the first day, service after day 14|
|42–56|A02, A09|Three confirmed updates, separate 10 + 5 minutes for paired service|
|57–70|A03|100 expired minutes alone, 20 with ordinary competition|
|71–78|A07|45,480 tasks across 140 workloads, mutually exclusive hard dates and commitments|
|79–90|A05|Different hard job selected even with zero service demand|
|91–105|A04|First protected choice differs from unprotected first choice|
|106–117|A06, A08|Idle coworker, unfinished ages 8 and 26, completed lag 7|
|118–132|B01|65 required in 50 minutes, neither job flagged|
|153–168|B02|One due update, no row until release, due-only deferral still visible|
|169–180|B03–B05|Creator access revoked, assignment blocked via API, duplicate active ownership rejected by database|
|181–186|B03|Missing profile leaves blocked work and empty personal queue|
|187–195|B05|Service rejects overlap, direct test write doubles capacity|

For A03 the five expired jobs consume 100 minutes when alone and 20 minutes alongside an 80-minute ordinary job. For A04 the first protected choice concerns selection order. With enough residual time both cases may ultimately receive service.

## Boundaries

The mix check regenerated inputs only. It counted each scenario and seed once regardless of policy. The other probes used small controlled queues and unmodified functions. No historical experiment was resaved or reranked in bulk. Published numbers are context, not new effectiveness estimates. No browser workflow, live endpoint, production database inspection, concurrent writer stress test or independent measurement of office rates was performed. The additional checks apply to the tested roles, fixtures and database backend only.

