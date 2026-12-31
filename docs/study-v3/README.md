# Phase 4G · Constituent neglect prevention

**Decision — retain production CARE 1.1.** No policy has been promoted. All observations here are synthetic.

- [Plain-English report for the owner](owner-report.md)
- [Technical report, decision and ablations](technical-report.md)
- [Workflow assessment and definitions](neglect-prevention.md)
- [Frozen protocol](protocol.md)
- [Every policy by workload](scenarios.md)

## Evidence inventory

The standalone Python package [backend/neglect](../../backend/neglect) runs against upstream revision b82d63b. It does not modify the Evaluation Lab or create database records. Use the package in this checkout together with the unmodified upstream engine. Study source means model.py and study.py. Other files validate, test and tabulate outcomes.

|Files|Contents|
|---|---|
|[Development manifest](development.json), [held-out manifest](held.json)|Engine, schema, metrics, policy IDs, seeds, profiles, upstream and study code digests and protocol SHA-256|
|[Development rows](development.csv), [held-out rows](held.csv)|One row per policy, seed, scenario and mode. Includes all results, safety measures, secondary metrics and raw denominators|
|[Development traces](development.jsonl.gz), [held-out traces](held.jsonl.gz)|Gzip JSON Lines, one input digest and compact policy traces per paired group|
|[Paired results](paired.csv)|Change, population SD, interval and applicable seed count for main policies, controls, interactions and sensitivity settings|
|[Priority decomposition](priority.csv)|Supplementary post-study counts reconstructed from held-out traces. No further simulation or selection|

Each preset in the manifests is a template. config_for substitutes the cohort seed and designation for each group and applies any development sensitivity override. Weekly mode uses seven days for every case. Otherwise intervals are keyed on seed and case ID. The policy map defines the full study list, separate from v3's default policies in the underlying input templates. Sensitivities run only CARE11. Event streams are reproducible via inputs(config_for(scenario, seed, mode), mode). The recorded digest is checked against that stream.

Each policy trace lists [case ID, gaps, actions]. A gap is [day, mask], with masks R, A, U and C defined in [the measurement guide](neglect-prevention.md). Actions contain [day, action, task ID, contact outcome, performer]. Nulls indicate inapplicable fields. Calendar-day indices start at zero. Traces are compact and do not store every ranked candidate. Source and manifest reproduce the work. Never append fresh studies to these files.

In paired.csv a single policy name is compared with CARE11. Both-Wait and Both-Protect are conditional additions. A, B and C denote v2 variants in the short contrast names. PW-interaction is Both − Wait − Protect + CARE11. AB-interaction is C − B − A + Zero. A sensitivity name compares that profile against main CARE11. first_mean is the mean of the first term on applicable pairs, not the interaction itself. Empty conditional estimates indicate no observations. Percentages are on a 0–100 scale. Review, agency and update columns count overlapping days. Strict counts days with R, A or C. Timing varies by machine.

## Verification

The protocol was written and hashed before the development and held-out runs. SHA-256 of its UTF-8 text with LF line endings is 06ada3e53f0f8de83a29e73bf4b9950450a4ea44ddbdf6b09089dd91dd862378. This is a local preregistration, without an external timestamp registry. The held-out command requires matching development code and protocol fingerprints. Both cohort manifests record Python 3.13.17. The 126 development input groups and 140 held-out groups passed verification, covering 630 and 1,820 policy rows respectively. The checker regenerates inputs, checks unique row keys, reconciles raw gap masks, deadline denominators and staff-minute totals, and checks for duplicate completed tasks.

All 99 backend tests passed, including six study tests for thresholds, recurrence, business-day timing, repeated follow-up, agency responses, conflicting evidence, failed outreach, protection and replay. Django system and migration checks, check_shifts, frontend lint and production build passed. No production, frontend, archived baseline, Simulation 3.0 or Phase 4D result file was changed. No browser or live integration changes were made. No new package, migration or external service is required.

## Reproduce in PowerShell

From the repository root with the project environment installed, verify the existing artifacts without repeating the study.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py test api cases care evaluation neglect
.\backend\.venv\Scripts\python.exe backend\manage.py check
.\backend\.venv\Scripts\python.exe backend\manage.py migrate --check
.\backend\.venv\Scripts\python.exe backend\manage.py makemigrations --check
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
npm.cmd --prefix frontend run lint
npm.cmd --prefix frontend run build
Set-Location backend
.\.venv\Scripts\python.exe -m neglect.verify development
.\.venv\Scripts\python.exe -m neglect.verify held
```

To reproduce the preregistered runs from backend, use a fresh directory. Each output uses exclusive creation. Verify development before proceeding to held. Compare numerical outputs excluding wall times and compression metadata.

```powershell
.\.venv\Scripts\python.exe -m neglect.study development ..\phase4g-replay
.\.venv\Scripts\python.exe -m neglect.verify development ..\phase4g-replay
.\.venv\Scripts\python.exe -m neglect.study held ..\phase4g-replay
.\.venv\Scripts\python.exe -m neglect.verify held ..\phase4g-replay
.\.venv\Scripts\python.exe -m neglect.report ..\phase4g-replay
.\.venv\Scripts\python.exe -m neglect.breakdown ..\phase4g-replay
```

