# CARE v2 comparative evaluation

**Keep v1 in production. Advance C only for further synthetic testing.** C narrowly met all three prespecified mean thresholds. A was better on reviews and B on age and deadlines. None demonstrated acceptable recovery of missed work or broad low-priority coverage during overload.

## Evidence

See [initial findings and replay](care-v1-diagnostics.md), [frozen design](care-v2-design.md) and [all paired results](study/paired.md). The latter includes every policy and preset, absolute means, paired changes and population SD, including adverse effects. The five CSV files in [study](study/) retain all 1,911 policy-level metric rows including timing and allocation totals. Recreate individual traces with the preset, seed, shares and policy list in the administrator Lab. Original CARE appears as CARE in data. All workloads are fictional.

Seven presets × seven policies × (3 diagnostic + 10 development + 20 held-out + 6 sensitivity runs). No holdout tuning. Repeated seeds across presets are paired before computing aggregate variability. Results below are held-out means. Delay is the mean of run maxima beyond review target, in days. Timing is total dispatch per 28-day run, excluding shared recommendation and feasibility work. Synthetic runs shared the machine with verification processes. Small timing contrasts are noisy.

|Policy|Overload reviewed %|All reviewed %|Delay|Age days|Low reviewed %|Missed %|ms|Pending|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|CARE v1|8.66|53.98|21.86|7.73|44.64|26.82|6.21|142.45|
|FIFO|16.81|53.23|19.34|6.63|46.16|49.00|1.86|137.35|
|Static|17.38|52.97|27.61|6.98|26.38|44.34|2.26|150.02|
|EDF|26.83|62.12|13.40|5.35|52.70|44.68|2.39|163.41|
|A|39.33|65.11|12.95|8.21|52.77|6.85|7.37|149.63|
|B|19.81|57.80|19.24|5.39|46.58|6.18|7.12|146.59|
|C|28.70|61.36|17.09|5.65|46.50|6.88|7.18|150.81|

## C minus v1 by preset

Rate differences are percentage points. Positive pending means more unfinished manual tasks.

|Preset|Reviewed|Delay|Age|Low reviewed|Missed|Pending|
|---|---:|---:|---:|---:|---:|---:|
|Normal|−0.22|−1.05|−1.38|−0.42|−13.39|+3.30|
|Surge|+6.13|−4.80|−1.70|+1.43|−19.87|+9.50|
|Urgent|+7.78|−3.25|−2.76|+2.78|−26.40|+9.50|
|Mixed|+12.76|−9.05|−3.14|+6.81|−20.08|+11.15|
|Absence|+5.66|−5.45|−1.05|+3.12|−12.71|+5.70|
|Slow|−0.53|−0.90|−1.39|−1.23|−14.00|+2.40|
|Overload|+20.05|−8.85|−3.14|+0.52|−33.11|+16.95|

C's overload gain was 20.05 ± 1.60 points using unrounded pairs. Only 8/20 pairs reached 20 points. The three original seeds averaged 26.54% versus 7.56%, below target. Held-out equal-preset age fell 26.9% (−2.08 ± 0.26 days). Misses fell 19.94 ± 2.74 points overall and decreased in every preset. A missed the age target and B gained only 11.16 ± 0.85 points in overload coverage.

## Trade-offs and risks

The common change to serve recoverable hard work ahead of expired debt and ordinary work plausibly explains much of the miss reduction. Average minutes spent on expired hard work dropped from 648.64 to 15.00 for C. The experiment cannot isolate reserve effects from this shared change. Fewer misses coexist with worse recovery. Mean run-level lateness among misses (zero for no misses, unfinished measured through end) rose from 2.42 to 7.60 days, and mean maximum lateness from 4.97 to 10.69. Follow-ups fell from 22.13 to 21.01 per run. C increased unfinished work everywhere.

On the measured objectives A, B and C each offer a different Pareto trade-off. A maximized review coverage and reduced delay most, at the cost of staler information. B had the lowest miss rate and shortest experimental dispatch. C improved overload coverage over B and age over A. EDF was faster with slightly fresher information than B but many more misses. FIFO was fastest. C cost an additional 0.97 ± 0.42 ms over v1 per run. End-to-end production performance remains unmeasured.

In overload, C reviewed only 4.07% of low-priority cases versus 3.55% for v1, 19.00% for A and 14.45% for EDF. Longer service intervals reduce normalized urgency. Improving total coverage can leave this group largely untouched. On matched development seeds 4300–4302, C at 10/5, 20/10 and 30/15 yielded overload coverage of 23.30%, 28.09% and 38.43%, with misses of 31.04%, 32.13% and 41.17%. Aggregate age decreased from 6.20 to 5.50 to 4.73 days. Both shares moved together. Three seeds provide limited sensitivity evidence.

Next, isolate recoverable-first ordering with a zero-reserve control, test bounded recovery service for expired debt, and evaluate an absolute waiting-time safeguard for low priority. Predeclare recovery and subgroup thresholds and use fresh seeds. Model failed contacts, competing obligations across longer horizons, partial shifts and intraday due dates before considering deployment. The Lab assumes confirmed updates, constant action durations, fixed ownership and active cases throughout. No synthetic result establishes office effectiveness or guarantees service under permanent overload.

