"""Retain each seed, including unsuccessful policies, without holding a cohort in RAM."""
import csv
from pathlib import Path

from .runner import experiment
from .scenarios import SCENARIOS, POLICIES, VARIANTS, validate

ROOT = Path(__file__).resolve().parents[2] / "docs" / "study"


def study(output=None):
    folder = Path(output) if output else ROOT
    folder.mkdir(exist_ok=True)
    for label, start, n, review, update in [
        ("diagnostic",4100,3,20,10), ("development",4300,10,20,10),
        ("sensitivity",4300,3,10,5), ("sensitivity",4300,3,30,15), ("held-out",5100,20,20,10)
    ]:
        with (folder / f"{label}-{review}.csv").open("x", newline="") as stream:
            writer = None
            for scenario in SCENARIOS:
                for seed in range(start, start+n):
                    config = validate(dict(scenario=scenario, policies=list(POLICIES+VARIANTS),
                                           seed=seed, runs=1, review_share=review, update_share=update,
                                           designation=label), cli=True)
                    data = experiment(config)
                    for name, run in data["runs"][0]["results"].items():
                        row = dict(scenario=scenario, seed=seed, policy=name, version=data["versions"][name],
                                   designation=label, review_share=review, update_share=update,
                                   low=run["priorities"]["low"]["reviewed_pct"], **run["metrics"])
                        if not writer:
                            writer = csv.DictWriter(stream, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)
                stream.flush()
                print(label, review, scenario, flush=True)



def report(folder=ROOT):
    from statistics import mean, pstdev

    keys = ("reviewed_pct","max_delay","age","low","missed_pct","scheduling_ms","outstanding")
    lines = ["# Paired results", "",
             "Cells give the mean and (policy minus CARE v1 ± population SD of paired differences). "
             "Coverage, low coverage and missed rates use percentages and percentage points. "
             "Delay and age use days. Timing uses milliseconds per simulated run. "
             "Outstanding counts pending manual tasks. All rows weight seeds equally.", ""]
    for file, n in [("held-out-20",20), ("development-20",10), ("diagnostic-20",3),
                    ("sensitivity-10",3), ("development-20",3), ("sensitivity-30",3)]:
        with (folder / (file+".csv")).open() as stream:
            rows = list(csv.DictReader(stream))
        seeds = sorted({r["seed"] for r in rows})[:n]
        assert len(seeds) == n
        lookup = {(r["policy"],r["seed"],r["scenario"]):r for r in rows}
        lines.extend([f"## {file} · {seeds[0]}–{seeds[-1]}", "",
                      "|Preset|Policy|Reviewed|Max delay|Age|Low coverage|Missed|Dispatch|Outstanding|",
                      "|---|---|---:|---:|---:|---:|---:|---:|---:|"])
        for scenario in ["All", *SCENARIOS]:
            presets = list(SCENARIOS) if scenario=="All" else [scenario]
            for name in POLICIES+VARIANTS:
                cells = [scenario,name]
                for key in keys:
                    def series(p):
                        return [mean(float(lookup[p,s,t][key]) for t in presets) for s in seeds]
                    values = series(name)
                    diff = [x-y for x,y in zip(values,series("CARE"))]
                    cell = f"{mean(values):.2f}"
                    if name != "CARE":
                        cell += f" ({mean(diff):+.2f} ± {pstdev(diff):.2f})"
                    cells.append(cell)
                lines.append("|"+"|".join(cells)+"|")
        lines.append("")
    (folder / "paired.md").write_text("\n".join(lines),encoding="utf8")

