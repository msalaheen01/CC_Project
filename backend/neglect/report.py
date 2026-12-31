"""Block-paired estimates from the retained experiment rows."""
import csv
import sys
from functools import lru_cache
from pathlib import Path
from random import Random
from statistics import mean, pstdev
from .study import ROOT, NAMES, SEEDS, SENS, scenarios

KEYS = """affected neglect neglect_rate neglect_cases neglect_duration neglect_max repeat low_pct
review longest_review agency agency_rate agency_cond agency_duration agency_max agency_business
update update_rate unattended unattended_rate strict staffed hard_missed_pct hard_due hard_unfinished
hard_recovery_pct hard_overdue_days promise_missed_pct overdue resolved_pct active_days inquiries
throughput utilization dispatch_ms total_ms""".split()

CONTRASTS = {p:((1,p),(-1,"CARE11")) for p in NAMES}
CONTRASTS.update({
    "Both-Wait":((1,"Both"),(-1,"Wait")),
    "Both-Protect":((1,"Both"),(-1,"Protect")),
    "PW-interaction":((1,"Both"),(-1,"Wait"),(-1,"Protect"),(1,"CARE11")),
    "A-Zero":((1,"v2A"),(-1,"Zero")),
    "B-Zero":((1,"v2B"),(-1,"Zero")),
    "C-B":((1,"v2C"),(-1,"v2B")),
    "C-A":((1,"v2C"),(-1,"v2A")),
    "AB-interaction":((1,"v2C"),(-1,"v2A"),(-1,"v2B"),(1,"Zero")),
})


@lru_cache(None)
def resamples(n):
    rng = Random(417031)
    return [rng.choices(range(n),k=n) for _ in range(2000)]


def interval(values):
    if len(values)<2:
        return None,None
    if min(values)==max(values):
        return values[0],values[0]
    draws = sorted(sum(map(values.__getitem__,sample))/len(values) for sample in resamples(len(values)))
    return draws[49],draws[1949]


def estimates(folder, cohort):
    with (folder/(cohort+".csv")).open() as stream:
        data = {(r["scenario"],int(r["seed"]),r["policy"],r["mode"]):r for r in csv.DictReader(stream)}
    for scenario in ["All", *scenarios.SCENARIOS]:
        presets = list(scenarios.SCENARIOS) if scenario=="All" else [scenario]
        contrasts = dict(CONTRASTS)
        if cohort=="development" and scenario in ("normal","overload"):
            contrasts.update({k:((1,k),(-1,"CARE11")) for k in SENS})
        for label,terms in contrasts.items():
            for key in KEYS:
                pairs, levels = [], []
                for seed in SEEDS[cohort]:
                    deltas, primary = [], []
                    for preset in presets:
                        vals = [data[preset,seed,"CARE11" if p in SENS else p,
                                     p if p in SENS else "main"][key] for _,p in terms]
                        if all(vals):
                            deltas.append(sum(sign*float(v) for (sign,_),v in zip(terms,vals)))
                            primary.append(float(vals[0]))
                    if deltas:
                        pairs.append(sum(deltas)/len(deltas))
                        levels.append(sum(primary)/len(primary))
                lo,hi = interval(pairs)
                yield dict(cohort=cohort,scenario=scenario,contrast=label,metric=key,n=len(pairs),
                           first_mean=mean(levels) if levels else None,
                           delta=mean(pairs) if pairs else None,sd=pstdev(pairs) if pairs else None,
                           lower=lo,upper=hi)


def report(folder):
    path = folder/"paired.csv"
    with path.open("x",newline="") as stream:
        writer = None
        for cohort in SEEDS:
            for row in estimates(folder,cohort):
                if writer is None:
                    writer = csv.DictWriter(stream,fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
    with path.open() as stream:
        rows = {(r["scenario"],r["contrast"],r["metric"]):r for r in csv.DictReader(stream)
                if r["cohort"]=="held"}
    with (folder/"held.csv").open() as stream:
        raw = list(csv.DictReader(stream))
    lines = ["# Held-out comparisons by scenario","",
             "Each cell gives a policy mean and its paired change from CARE11. Rates use percentages and percentage points. "
             "Counts are per 28-day run. Resolution uses episodes. See paired.csv for sample counts, SD and 95% paired intervals on every contrast. "
             "Conditional results use applicable pairs only. All averages scenarios within seed first.",""]
    for scenario in ["All",*scenarios.SCENARIOS]:
        base = [r for r in raw if r["policy"]=="CARE11" and scenario in ("All",r["scenario"])]
        lines += ["## "+scenario,"",
                  f"{len(base)} reference runs, {sum(int(r['cases']) for r in base)} admissions, "
                  f"{sum(int(r['low_n']) for r in base)} low-priority cases, "
                  f"{sum(int(r['hard_due']) for r in base)} hard dates due across runs.","",
                  "|Policy|Cases affected %|Gap days|Low %|Longest review gap|Agency days|Unattempted days|Hard missed %|Overdue jobs|Resolution %|",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for p in NAMES:
            cells = [p]
            for key in ("affected","neglect","low_pct","longest_review","agency","unattended",
                        "hard_missed_pct","overdue","resolved_pct"):
                r = rows[scenario,p,key]
                cells.append((f"{float(r['first_mean']):.2f}" +
                              (f" ({float(r['delta']):+.2f})" if p!="CARE11" else "")) if r["n"]!="0" else "—")
            lines.append("|"+"|".join(cells)+"|")
        lines.append("")
    with (folder/"scenarios.md").open("x",encoding="utf8") as out:
        out.write("\n".join(lines))


if __name__=="__main__":
    report(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)

