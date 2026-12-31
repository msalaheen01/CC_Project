# CARE Evaluation Lab · Baseline 1.0

**Synthetic research demonstration.** We compared four scheduling policies
under identical external conditions. In these seven scenarios CARE had the
lowest mean hard-deadline miss percentage. EDF had the lowest mean constituent
information age and the lowest mean maximum review delay. Under sustained
overload CARE reviewed the smallest share of cases. These observations do
not establish effectiveness in an actual office.

![Synthetic deadline and information-age comparison](baseline/comparison.svg)

## Reproduce or inspect a run

1. Follow the [README](../README.md) and migrate the database. An administrator
   can open Evaluation Lab in the sidebar. The feature is independent of
   scheduling insights. Disabling the Lab hides its entry and denies web
   access without deleting artifacts.
2. Select a preset, edit inputs, select CARE and at least one comparator,
   then run. The Lab saves completed experiments automatically. Load results
   opens the recorded data. Repeat experiment runs the recorded configuration
   again with the installed code. Keep the same code version for exact replay.
3. Select a comparison or seed. Step, scrub or play the stored timeline.
   The inspector has its own seed and case selectors. It shows the actual
   sequence executed for that case, outstanding task IDs and unresolved waits.
4. CSV and JSON include every selected algorithm and seed. SVG charts and text
   summaries reflect the current comparison and result scope. The inspector
   always shows one trajectory.

The [baseline directory](baseline/) contains seven configuration files,
seven CSV tables and the complete gzip JSON artifacts. The [scale subfolder](baseline/scale/)
contains three additional controlled-size runs. The numeric suffix is the
original local experiment ID. On a new checkout, use the command below to
populate the Lab from the same inputs. IDs can differ. To inspect the original
recordings without execution, decompress a .json.gz file. The smaller .json
files contain just the inputs.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --scenario all --seed 4100 --runs 3
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --config docs\baseline\normal-1.json
.\backend\.venv\Scripts\python.exe backend\manage.py evaluate_care --config docs\baseline\scale\normal-10.json --output .\build\lab-replay
```

The command also accepts an uncompressed JSON export via --config. For a
larger experiment, adjust a configuration copy or override --runs and --seed.
Use a fresh output directory. The command refuses to overwrite existing
baseline files. Interactive experiments are synchronous. The server allows
one active simulation per process, caps input ranges and estimates effort
before starting. The CLI accepts larger limits. Both use the same runner.

## Research question and foundations

How do deadline reliability, review fairness, communication freshness and
task throughput change when work competes for limited staff minutes?
The comparison draws on deadline-based scheduling in [Liu and Layland
(1973)](https://doi.org/10.1145/321738.321743) and information freshness in
[Yates et al. (2021)](https://arxiv.org/abs/2007.08564).
Aging raises the urgency of delayed reviews. FIFO and fixed priorities
provide simple reference policies. The [CARE design](care.md) describes its
four tiers. Human work, limited shifts and indivisible actions invalidate
any direct transfer of processor scheduling optimality guarantees.

Production CARE was unchanged from repository revision e3c0208 throughout
the baseline. The [adapters](../backend/evaluation/adapters.py) call production
clock calculation, feasibility, recommendation generation and eligibility
for **all four** policies. CARE then calls the production rank and allocation
functions, including the aging reserve. The Lab substitutes in-memory
records for ORM retrieval. It instantiates no office case or account, and
uses CARE's default policy field values rather than live settings. Every
artifact records those values and algorithm versions.

The experiment therefore tests **ranking and allocation given a shared
opportunity generator**. It does not isolate the effect of introducing
reminders in an office with none.

| Policy | Order |
| --- | --- |
| FIFO | Earliest actionable day. For derived work use the first eligible day, bounded by simulation entry. |
| Static Priority | High, medium, low, then FIFO. |
| EDF | Earliest external deadline or explicit commitment. For derived service actions use the service target. Ordinary manual follow-ups without either deadline go last. Ties use FIFO. |
| CARE | Production 1.0 deadline protection, mandatory service, freshness and remaining work, with production tie-breakers and allocation. |

FIFO ties use case ID and stable action key. Each worker gets the same
capacity and release constraints under each policy. Each action must fit in
full. Skip oversized jobs and try the next one. No overtime, reassignment
or work splitting. No case closes during observation. All policies can
receive agency replies only after their own inquiry has been executed.

## External events and daily processing

The [generator](../backend/evaluation/scenarios.py) uses a private Python
Random instance per seed. Seeds 4100, 4101 and 4102 each supply one paired
replication per scenario. Monday 2030-01-07 at 09:00 UTC is internal day 0,
display day 1. Initial cases have synthetic opening dates uniformly 1–14
days earlier. Earlier history is unknown. Review and update clocks begin at
opening. New cases arrive every calendar day including day 1 and weekends.
The daily rate is an integer count. The model keeps assignments fixed.

Default inputs are 30 starting cases, three workers, 33% part-time,
28 calendar days, three arrivals per day and two tasks per case. Priorities
are independently sampled at 25% high, 50% medium and 25% low. CM monitoring
is independently sampled at 12%. Assignment is uniform unless specified.
Part-time headcount is rounded to the nearest integer.

Full-time capacity is 240 casework minutes each weekday and part-time
capacity is 120 on Monday, Tuesday, Thursday and Friday. Weekends have zero
capacity. These are casework budgets within eight-hour calendar windows.
Each worker-day has a 5% independent chance of absence. All policies see
today's actual capacity and the next seven days of planned shifts. Future
absence draws, case arrivals and response lags are unavailable to the
scheduling functions. The eight-day inclusive window covers the longest
generated task deadline relative to creation. Longer custom horizons retain
that same rolling window.

Tasks are created on entry. The first is immediately actionable. Other
release offsets are uniform integers 0–2. Follow-up targets are 1–5 days
after release. A single draw assigns a hard deadline to 25% of jobs, a staff
commitment to the next 30%, and ordinary follow-up to the rest. External
deadlines add 0–2 days to the target. Durations are equally likely to be
half, exactly or 1.5 times the configured 30-minute mean, rounded to minutes.

The first job is an agency inquiry on 45% of cases. Sending it creates a
dependency. The preregistered lag is uniform from 1 to twice the configured
mean minus one, normally 1–17 days. The reply occurs on the send day plus
this lag and resolves the dependency. Outreach refreshes the contact clock
without changing that reply date. Other generated tasks represent independent
case actions. Every case has a usable synthetic contact channel. An executed
constituent update counts as delivered. Explicit reviews alone reset review
age. A review becomes eligible at 80% of its interval. Default action costs
are 10 minutes for review, 5 for communication and 10 for agency outreach.

Daily order is arrivals and responses, opportunity generation, worker-level
selection, execution at the day boundary and end-of-day observation. The
[runner](../backend/evaluation/runner.py) stores daily values, per-worker
totals, per-case histories and the complete generated input stream. The
external stream is shared without mutation. State and actions are separate
for every policy.

### Presets

| Scenario | Change from defaults |
| --- | --- |
| Normal | Defaults above |
| Intake surge | Quadruple intake between floor(2D/5) inclusive and floor(3D/5) exclusive, using zero-based days |
| Continuous high priority | Six arrivals per day, all high. Starting backlog keeps configured shares. |
| Mixed schedules | Four workers, half part-time. Redirect 40% of random assignments to worker 1. |
| Unexpected absence | First worker loses five planned weekdays from the midpoint, subject to the horizon. |
| Slow agency responses | Inquiry probability 85%, mean response lag 25 days |
| Sustained overload | 48 starting cases, two workers, six arrivals per day, three tasks per case, 45-minute mean duration |

## Metric definitions

- **Hard deadlines.** Denominator is recorded hard deadlines falling inside
  the horizon. Finishing on the deadline day counts as timely. A pending job
  after that day's decision is a miss. Lateness is completion day minus
  deadline day, censored at horizon end for unfinished work. Mean and maximum
  use missed jobs, with zero when there are none. Early risk counts distinct
  hard jobs flagged by the shared feasibility check strictly before expiry,
  even if ultimately completed in time. It measures exposure to detectable
  risk, not independent predictor accuracy.
- **Reviews.** Include opening-to-first-review, consecutive gaps and each
  terminal open gap, including the entire span for never-reviewed cases.
  Mean, median and nearest-rank P95 pool these gaps per run. Maximum delay
  measures the largest positive excess over the priority target, including
  initial backlog age. Exceeded counts distinct cases ever strictly beyond
  target. Coverage counts cases reviewed at least once during observation.
  Both percentages use all admitted cases or the relevant priority subset.
  A partial terminal gap is a censored observation, not a forecast.
- **Freshness.** After decisions, age a increases linearly to a+1 by the
  next day. Sum a+0.5 per active case-day and divide by exposure for the
  time-weighted mean. Peak includes pre-action ages. The timeline shows
  end-of-day snapshots. Overdue updates count case-days starting at or
  over the target after decisions, with frequency per 100 case-days.
  Agency intervals include inquiry-to-follow-up and consecutive follow-ups.
  A case with no follow-up contributes no completed interval. The artifact
  reports pending agency waits and retains their inquiry dates.
- **Workload.** Completed and outstanding tasks partition all generated
  manual jobs, including unreleased work. Overdue means pending beyond the
  follow-up day. Actions also count reviews, updates and follow-ups.
  Utilization is total used minutes divided by available minutes. A worker's
  unused capacity cannot cancel another worker's shortage. Shortage sums
  positive daily eligible demand minus budget per worker, so persistent
  backlog can recur. Unserved urgent counts unselected tier 1 or 2
  opportunities at the final decision under the common CARE definition.
- **Timing.** Sum perf_counter_ns durations of ordering and selection per
  worker-day. Shared clocks, generation, risk calculations, persistence and
  rendering are excluded. CARE's allocation includes its additional coverage
  annotations. These measurements describe this machine and workload.
- **Aggregation.** Equal weight per seed. Tables show mean and population
  standard deviation across applicable seeds. Undefined rates are omitted
  and marked unavailable when no denominator exists. Percentage differences
  use 100 × (CARE − baseline) / baseline, suppressed for zero baselines.
  Absolute differences in rates are percentage points. Lower age, delay,
  shortage and miss rates are preferable. More completions and wider review
  coverage are preferable. Utilization alone cannot establish quality.

## Baseline results

Each cell below is the **percentage of hard deadlines missed**, mean ±
population SD across three seeds. The seven scenarios contain 84 policy runs.
Each linked CSV has the underlying per-seed measurements.

| Scenario | CARE | FIFO | Static | EDF |
| --- | ---: | ---: | ---: | ---: |
| [Normal](baseline/normal-1.csv) | 12.2 ± 4.1 | 31.9 ± 10.5 | 30.3 ± 6.0 | 28.1 ± 9.5 |
| [Surge](baseline/surge-2.csv) | 26.8 ± 4.8 | 43.6 ± 9.0 | 42.5 ± 3.5 | 34.1 ± 9.6 |
| [High arrivals](baseline/urgent-3.csv) | 27.9 ± 4.6 | 54.5 ± 7.5 | 48.6 ± 9.8 | 51.1 ± 10.4 |
| [Mixed](baseline/mixed-4.csv) | 20.1 ± 9.0 | 46.9 ± 1.4 | 49.7 ± 2.1 | 46.9 ± 4.4 |
| [Absence](baseline/absence-5.csv) | 19.7 ± 3.9 | 31.9 ± 10.5 | 31.1 ± 5.8 | 28.1 ± 9.5 |
| [Slow response](baseline/slow-6.csv) | 18.6 ± 5.2 | 28.3 ± 1.2 | 34.2 ± 0.2 | 28.5 ± 8.2 |
| [Overload](baseline/overload-7.csv) | 64.0 ± 2.2 | 95.9 ± 2.2 | 87.6 ± 2.0 | 98.2 ± 1.1 |

Under normal load, CARE missed 12.19% versus FIFO's 31.90%, a gap of about
19.7 percentage points. FIFO completed 181 tasks on average versus CARE's
173.33. CARE's mean information age was 6.50 days versus EDF's 4.31.
The surge produced a mean maximum review delay of 23.33 days for CARE,
17.33 for FIFO and 11.00 for EDF. Under overload CARE left 518.33 tasks
unfinished and reviewed 7.56% of cases, compared with 27.47% for EDF.
The deadline advantage came with real tradeoffs within the model.

### Controlled workload size

Three additional 14-day experiments used seeds 4200–4202, no arrivals,
two tasks per starting case and the normal staffing model. Values are
mean total ranking and allocation milliseconds per run. Work remaining
after each decision varies by policy.

| Initial cases / tasks | CARE | FIFO | Static | EDF |
| --- | ---: | ---: | ---: | ---: |
| [20 / 40](baseline/scale/normal-8.csv) | 0.373 | 0.091 | 0.114 | 0.124 |
| [60 / 120](baseline/scale/normal-9.csv) | 2.053 | 0.606 | 0.583 | 0.832 |
| [120 / 240](baseline/scale/normal-10.csv) | 5.048 | 1.488 | 1.779 | 1.842 |

## Limits and next experiments

Three paired seeds are illustrative. Their spread does not establish
significance. Scenarios differ in multiple dimensions. A daily decision
model ignores interruptions, service-time uncertainty, handoffs and partial
progress. Work can complete even when scheduled late in a day. Fixed
staff assignments make local bottlenecks persistent. Open cases never exit,
and recent arrivals have less opportunity to receive a review. Initial
overdue history affects ever-overdue measures. Baseline algorithms may
perform differently with different EDF semantics, reserved capacity or
service targets. No strategy guarantees fairness under impossible workloads.

Keep the original artifacts intact. Future comparisons could vary reservation
shares, test stronger update protection, add deadline-aware review capacity,
simulate uncertain completion times and evaluate results with more paired
seeds and longer horizons. Measure both workload and service quality before
making any production change.

## Verification

The 52-test Django suite passed, including database-free simulation tests.
Every non-timing field of all ten saved artifacts matched a fresh replay.
Headless Edge exercised Lab visibility, inputs, a paired run, switching
comparisons and seeds, playback, case inspection, downloads and result reload
with a single simulation POST. Disabled mode was checked through API tests.
Frontend lint, production build, migrations and direct/proxied access checks
passed. Cross-browser behavior, large concurrent jobs, assistive technology
and real-world effectiveness were not evaluated.
