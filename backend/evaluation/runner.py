from statistics import mean, pstdev
from types import SimpleNamespace as Row

from . import adapters, metrics, diagnostics
from .scenarios import generate, PRIORITIES, DAY, START, SCENARIOS
from .state import Case

VERSION = "2.0"


def simulate(events, name, config, policy):
    workers = [dict(available=0, used=0, actions=0) for _ in events["shifts"]]
    groups = [[] for _ in workers]
    cases, timeline, allocation = [], [], []
    for day in range(config["days"]):
        now = START + DAY*day
        for spec in events["cases"]:
            if spec["day"] == day:
                c = Case(spec, policy)
                cases.append(c)
                groups[c.worker].append(c)
        for c in cases:
            c.begin(day)
        available = used = shortage = urgent = elapsed = 0
        for i, worker in enumerate(workers):
            rows, budget, ns, stats = adapters.schedule(groups[i], name, events["shifts"][i], day, policy)
            allocation.append(diagnostics.record(rows, budget, stats, day, i))
            worker["available"] += budget
            available += budget
            elapsed += ns
            shortage += max(0, sum(r["minutes"] for r in rows if not r["blocked"])-budget)
            for position, row in enumerate(rows, 1):
                case = cases[row["case"]-1]
                risk = row["risk"].get("hard")
                if risk and risk["risk"] and now < risk["due"]:
                    case.jobs[row["task"]].flagged = True
                if row["bucket"] != "selected":
                    urgent += row["tier"] <= 2
                    continue
                case.execute(row, day, events["cases"][case.pk-1]["response_lag"], name, position)
                worker["used"] += row["minutes"]
                used += row["minutes"]
                worker["actions"] += 1
        for c in cases:
            c.finish_day(day, policy)
        timeline.append(metrics.snapshot(cases, day+1, available, used, shortage, urgent, elapsed))
    days = config["days"]
    totals = metrics.summarize(cases, days, timeline, workers)
    totals.update(diagnostics.totals(allocation))
    return dict(metrics=totals, timeline=timeline,
                allocation=allocation, staff=workers, cases=[metrics.inspect(c, days) for c in cases],
                priorities={k:metrics.review_stats([c for c in cases if c.priority == k], days)
                            for k in PRIORITIES})


def aggregate(rows):
    output = {}
    for key in rows[0]:
        values = [row[key] for row in rows if row[key] is not None]
        output[key] = dict(mean=mean(values) if values else None,
                           sd=pstdev(values) if values else None, n=len(values))
    return output


def experiment(config):
    params = adapters.parameters()
    policy = Row(pk=1, review_share=config.get("review_share", 20),
                 update_share=config.get("update_share", 10), **params)
    runs = []
    for seed in range(config["seed"], config["seed"]+config["runs"]):
        events = generate(config, seed)
        results = {name:simulate(events, name, config, policy) for name in config["policies"]}
        runs.append(dict(events=events, results=results))
    for run in runs:
        base = run["results"]["CARE"]["metrics"]
        for data in run["results"].values():
            data["change"] = {k:v-base[k] if v is not None and base[k] is not None else None
                              for k,v in data["metrics"].items()}
    summary = {p:aggregate([run["results"][p]["metrics"] for run in runs]) for p in config["policies"]}
    return dict(synthetic=True, version=VERSION, start=START.date().isoformat(), config=config,
                scenario=SCENARIOS[config["scenario"]][1], versions=adapters.VERSIONS,
                parameters=params, summary=summary, runs=runs,
                limitations="Synthetic daily simulation. Cases remain active. Uniform execution assumptions. "
                            "Elapsed timings vary by machine. No real-office effectiveness claim.")

