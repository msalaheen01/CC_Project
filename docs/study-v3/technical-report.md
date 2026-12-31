# Technical report · Phase 4G

**Recommendation — retain CARE 1.1.** No candidate cleared the [preregistered screen](protocol.md). Combining absolute waiting order with a protected review floor was the only candidate to meet both primary effect-size thresholds. It breached the unfinished-work limit in five scenarios. No ranking change is approved or deployed.

## Design and estimands

[Simulation 3.0](../simulation-v3.md) provided the lifecycle, shifts, grants, contact attempts and bundled actions. The standalone 3.1 research runner applied the same [service definitions](neglect-prevention.md) to every policy. Consequently CARE11 and CARE here mean their scheduling logic under shared research clocks. Neither is a direct measurement of an installed office. The official 1.1 and historical 1.0 modules and earlier artifacts were left unchanged.

Seven presets × six development and twenty held-out seeds × thirteen policies yielded 2,366 primary runs. Another 84 one-factor development sensitivities give 2,450 rows. Development was verified before held-out execution. The protocol, study code and upstream engine fingerprints match in both manifests. No parameters were selected by held-out performance. Each seed and scenario generated one input shared across policies. Work completion, closure, reopened episodes and future queues can diverge.

The primary ordinary setting is normal. Aggregate numbers average scenario means equally, with 20 held-out seed blocks. A percentage-point change is candidate minus CARE11. Counts are per 28-day run. We averaged within seed before resampling whole seeds 2,000 times using Random(417031). Intervals are the 50th and 1,950th ordered resampled means. Conditional means use jointly applicable comparisons, averaging applicable presets within a seed. The paired CSV contains sample sizes, population SD of paired differences and descriptive 95% intervals. No multiplicity adjustment or claim of generalization beyond this generator.

## All held-out policies

|Policy|Affected %|Gap days|Low affected %|Hard missed %|Overdue jobs|Resolution %|
|---|---:|---:|---:|---:|---:|---:|
|CARE11|51.41|574.05|42.58|10.13|121.65|46.04|
|Historical CARE|51.40|570.14|42.56|17.40|121.38|46.20|
|FIFO|58.73|690.01|45.17|41.38|92.64|57.88|
|Static|54.44|655.47|55.49|37.47|98.70|56.53|
|EDF|50.16|454.41|36.85|24.84|134.98|43.23|
|v2A|51.90|533.66|43.69|2.03|124.79|45.30|
|v2B|51.91|566.81|42.13|2.03|127.31|44.43|
|v2C|51.98|550.71|42.27|2.03|127.64|44.39|
|NoReserve|51.37|573.79|42.25|10.18|121.54|46.02|
|Protect|51.45|538.35|42.66|9.91|123.24|45.81|
|Wait|49.39|549.19|34.52|10.18|125.87|44.64|
|Both|49.18|505.09|33.90|9.96|127.23|44.57|
|Zero|51.94|573.47|43.56|1.89|123.64|45.33|

See [all scenarios](scenarios.md) and [paired estimates](paired.csv). EDF minimized gap days but raised external misses by 14.71 points [10.50, 19.25]. FIFO and Static completed more work while missing more deadlines and affecting more constituents. All three v2 packages substantially reduced deadline misses yet affected more cases than CARE11. The zero-reserve control also achieved low miss rates, so attributing that benefit to protected service minutes would be unjustified.

## Combined rule versus CARE11

|Outcome|CARE11|Both|Paired difference [95% interval]|
|---|---:|---:|---:|
|Affected cases %|51.41|49.18|−2.23 [−2.73, −1.75]|
|Gap days|574.05|505.09|−68.96 [−76.12, −62.16]|
|Gap days per 100 active days|25.03|21.88|−3.15 [−3.50, −2.80]|
|Low-priority affected %|42.58|33.90|−8.68 [−10.81, −6.96]|
|Mean spell length, days|3.61|3.26|−0.35 [−0.43, −0.28]|
|Longest spell, days|14.45|10.56|−3.89 [−4.38, −3.35]|
|Cases affected repeatedly|31.26|32.01|+0.75 [−0.06, +1.57]|
|Longest time without review, days|21.26|17.53|−3.74 [−4.10, −3.36]|
|Overdue agency days|38.82|12.77|−26.05 [−29.46, −22.84]|
|Unattempted communication days|333.51|239.70|−93.81 [−99.91, −87.58]|
|Hard deadline misses %|10.13|9.96|−0.17 [−0.55, +0.10]|
|Promise misses %|22.86|26.99|+4.13 [+3.45, +4.89]|
|Unfinished overdue jobs|121.65|127.23|+5.58 [+4.89, +6.24]|
|Episode resolution %|46.04|44.57|−1.47 [−1.71, −1.24]|

Differences use unrounded values. The 12.0% reduction in gap days met the 10% target. In development the combined reduction was 76.07 days but only 1.36 points of incidence, below the two-point target. Even the held-out interval includes incidence benefits smaller than two points. Overload accounted for 286.5 of the 482.75 days saved across the seven preset means. Only overload reduced total overdue review days. In normal runs they rose 5.25 days [1.80, 9.50]. Review protection did not eliminate displacement.

Agency overdue duration fell by 1.45 days on applicable pairs [−1.74, −1.19]. Business-day agency exposure dropped 28.65 to 9.65 days. Inquiry initiation also fell from 44.79 to 43.53 cases. Conditioning on initiated inquiries still showed 8.51 points fewer cases overdue. This conditional contrast is affected by selection into inquiry. Unmet communication days including unsuccessful attempts fell 337.76 to 244.72. Excluding attempted-only gaps still cut overall gap days by 69.62. Agency and unattempted communication rates declined by 1.60 and 4.23 points per 100 active days.

## Safety screen and scenario variation

|Preset|Affected Δ points|Gap days Δ [95% interval]|Low Δ points|Hard misses Δ points|Overdue Δ / permitted|Resolution Δ points|
|---|---:|---:|---:|---:|---:|---:|
|Normal|−3.03|−29.60 [−35.80, −22.95]|−7.37|−0.31|+5.65 / 1.50|−2.59|
|Surge|−3.71|−36.15 [−46.50, −24.95]|−9.56|+0.36|+3.65 / 3.41|−1.38|
|Urgent|−0.40|−21.15 [−32.95, −9.00]|−17.89|−0.22|+8.65 / 5.98|−2.02|
|Mixed|−2.68|−22.05 [−32.60, −11.45]|−8.65|−0.31|+2.60 / 4.28|−0.79|
|Absence|−0.66|−0.85 [−8.00, +6.25]|−1.96|0.00|+2.50 / 2.00|−1.39|
|Slow|−3.73|−86.45 [−100.30, −74.05]|−9.87|−0.31|+7.65 / 1.74|−1.98|
|Overload|−1.39|−286.50 [−320.50, −251.80]|−5.48|−0.38|+8.35 / 23.68|−0.14|

The prespecified backlog ceiling was the larger of one job or 5% of baseline. Even the aggregate upper bound of +6.24 exceeds the 6.08-job margin. In normal workloads the additional backlog was ordinary follow-up work on average. In overload the count of repeated gaps rose from 51.35 to 70.90 cases. Mean resolution fell from an already very low 0.60% to 0.46%. The absence estimate allows both improvement and deterioration in total gap days.

Per policy, 20,580 admissions included 4,234 low-priority cases. Across workloads 11,345 cases and 80,367 days were affected for CARE11 versus 10,921 and 70,712 for Both. Pooled denominators differ from equal-preset weighting. Each policy faced 2,047 due hard obligations, at least 210 per preset with 20 paired rates. CARE11 had 139 completed late and 46 unfinished, Both 133 and 47. Both recovered all 133 of its misses with full seven-day observation and CARE11 all 139 of its own. This excludes recent misses. Most preset-level recovery samples fell below 30. Do not infer universal recovery. The longest observed review interval across any run fell from 42 to 27 days. Historical carry-in contributes to this maximum.

## Controlled contrasts

- NoReserve removes the 20% residual aging pass. It changed gap days by −0.26 [−1.31, +0.84]. Little evidence of a benefit or penalty in this workload.
- Protect first honors fitting live tier-one hard jobs, then spends up to 20% of original minutes on due reviews before running CARE11 on remaining capacity. It cut gap days by 35.70 [30.57, 40.78] but affected incidence changed +0.04 points [−0.08, +0.17]. The floor is a target subject to whole jobs and availability.
- Wait orders due review, update and outreach recommendations by absolute time since the last relevant service within the existing mandatory and residual passes. It moved affected incidence by −2.02 points [−2.50, −1.55] and low incidence by −8.06. It saved only 4.3% of gap days and added 30.84 overdue review days. The effect combines cross-service precedence with absolute ordering. It does not identify a universal safe wait threshold.
- Adding Protect to Wait saved another 44.10 days [38.55, 49.27]. Adding Wait to Protect saved 33.26 [28.26, 38.76]. The interaction Both − Wait − Protect + CARE11 was −8.40 [−11.53, −5.47] days. Shorter waits came with more overdue work.
- Zero keeps the v2 ordering, late-debt rules and emergency exception logic with both reserves disabled. A − Zero saved 39.81 days, B − Zero saved 6.66. C − B saved 16.09 but C − A **added** 17.05. The interaction was +23.71 days [19.32, 27.96]. This focused design does not separate every late-debt and emergency rule.

## Sensitivity and secondary measures

Six paired development seeds per setting. Entries are CARE11 gap-day changes from the provisional profile with one mechanism changed. These exploratory checks were not used for policy selection.

|Change|Normal|Overload|
|---|---:|---:|
|25/30 hard and promise mix|+55.67|+419.83|
|Universal weekly updates|+25.67|+131.33|
|No temporary coverage|+17.50|−216.33|
|No bundling|+115.33|+346.50|
|Persistent cases|+113.83|+18.33|
|Universal confirmed communication|−7.83|−10.00|
|Shift completion timing|−2.50|−75.50|

Under overload, removing coverage can free minutes for service while leaving urgent work untouched. Gap counts alone cannot justify that choice. CARE11 averaged 181.14 completed manual tasks, 75.46% utilization and 6.75 ms dispatch time versus 175.29, 74.67% and 7.86 ms for Both. Timing reflects parallel local execution and is descriptive.

These findings are conditional on the chosen task mix, daily timing, business calendar, independent synthetic communication targets, closure rules and uniformly documented reviews. No comparative evidence about premature closure, actual office emergency rates, repeat inbound calls or human adoption was obtained. [Verification and reproduction](README.md) · [Owner summary](owner-report.md).

