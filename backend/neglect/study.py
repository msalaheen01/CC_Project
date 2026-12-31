"""Paired study. Writes new artifacts exclusively, never through the lab DB."""
import csv
import gzip
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from platform import python_version
from time import perf_counter_ns
from types import SimpleNamespace

from evaluation import adapters, scenarios
from evaluation.v3 import world, runner
from evaluation.v3.metrics import summarize, rate
from .model import NAMES, StudyCase, work

ROOT = Path(__file__).resolve().parents[2]/"docs"/"study-v3"
SEEDS = {"development":range(62100,62106), "held":range(74000,74020)}
SENS = dict(stress={"profile":"stress"}, weekly={}, fixed={"coverage":False},
            single={"bundle":False}, persistent={"lifecycle":False},
            successful={"success_pct":100,"superficial_pct":0}, shift={"timed":True})
PROTOCOL = "06ada3e53f0f8de83a29e73bf4b9950450a4ea44ddbdf6b09089dd91dd862378"


def config_for(scenario, seed, mode):
    raw = dict(engine="3.0", scenario=scenario, seed=seed, days=28, runs=1,
               designation="held-out" if seed in SEEDS["held"] else "development")
    return world.validate({**raw, **SENS.get(mode,{})})


def inputs(config, mode, intervals=(7,14)):
    events = world.generate(config,config["seed"])
    for case in events["cases"]:
        case["interval"] = 7 if mode=="weekly" else world.stream(config["seed"],"interval",case["id"]).choice(intervals)
    return events


def simulate(events, config, name):
    start = perf_counter_ns()
    policy = SimpleNamespace(pk=1, **adapters.parameters(), review_share=20,update_share=10)
    cases, ledger, log = [], [], []
    elapsed = 0
    for day in range(config["days"]):
        for spec in events["cases"]:
            if spec["day"] == day:
                cases.append(StudyCase(spec, policy, config, events["seed"]))
        active = {c.pk:c for c in cases if c.start(day)}
        rows, grants, ns = work(active, events, config, policy, name, day)
        elapsed += ns
        ledger.extend(rows)
        log.extend(grants)
        for case in active.values():
            case.measure(day, bool(events["shifts"][case.worker]["actual"][day]))
    result = summarize(cases, ledger, log, config)
    m = result["metrics"]
    for key in ("neglect","review","agency","update","unattended","strict","staffed",
                "review_due","agency_due","update_due","agency_business","neglect_spells","agency_spells"):
        m[key] = sum(c.counts[key] for c in cases)
        m[key+"_cases"] = sum(c.counts[key]>0 for c in cases)
        m[key+"_rate"] = rate(m[key], m["active_days"])
    for key in ("longest_review","neglect_max","agency_max"):
        m[key] = max(c.counts[key] for c in cases)
    low = [c for c in cases if c.priority=="low"]
    m.update(low_n=len(low),low_gaps=sum(bool(c.gaps) for c in low),
             repeat=sum(c.counts["neglect_spells"]>1 for c in cases),
             inquiries=sum(bool(c.dependencies) for c in cases),
             overdue=sum(m[k+"_unfinished"] for k in ("hard","promise","ordinary")),
             throughput=sum(t.finished is not None for c in cases for t in c.jobs.values()),
             resolved_pct=rate(m["resolved"],m["episodes"]),utilization=rate(m["used"],m["available"]),
             dispatch_ms=elapsed/1e6, total_ms=(perf_counter_ns()-start)/1e6)
    m["affected"] = rate(m["neglect_cases"],m["cases"])
    m["low_pct"] = rate(m["low_gaps"],m["low_n"])
    m["agency_cond"] = rate(m["agency_cases"],m["inquiries"])
    for key in ("neglect","agency"):
        m[key+"_duration"] = m[key]/m[key+"_spells"] if m[key+"_spells"] else None
    assert m["strict"] <= m["neglect"] <= m["active_days"]
    assert m["pending"] == m["overdue"]+m["future_released"]+m["unreleased"]
    assert m["hard_due"] == m["hard_on_time"]+m["hard_late"]+m["hard_unfinished"]
    trace = [[c.pk,c.gaps,[[h["day"],h["action"],h.get("task"),h.get("contact"),h.get("worker")]
                           for h in c.history]] for c in cases]
    return m, trace


def block(args):
    scenario,seed,mode = args
    cfg = config_for(scenario,seed,mode)
    events = inputs(cfg,mode)
    fingerprint = world.digest(events)
    traces, rows = {}, []
    for name in NAMES if mode=="main" else ("CARE11",):
        metrics, traces[name] = simulate(events,cfg,name)
        rows.append(dict(scenario=scenario,seed=seed,mode=mode,policy=name,**metrics))
    assert world.digest(events) == fingerprint
    return rows,dict(scenario=scenario,seed=seed,mode=mode,digest=fingerprint,traces=traces)


def manifest():
    here = Path(__file__).parent
    protocol = sha256((ROOT/"protocol.md").read_text(encoding="utf8").encode()).hexdigest()
    if protocol != PROTOCOL:
        raise ValueError("Preregistration changed")
    return dict(protocol=protocol,engine="3.1",metrics=["episodes-1","neglect-1"],schema="world-1/service-1",
                python=python_version(),base=runner.revision(),baseline="b82d63b",
                study=world.digest([(k,(here/k).read_text()) for k in ("model.py","study.py")]),
                policies={p:adapters.VERSIONS.get(p,"1.1" if p=="CARE11" else "ablation-1") for p in NAMES},
                intervals=[7,14],params=adapters.parameters(),sensitivity=SENS,
                presets={s:config_for(s,62100,"main") for s in scenarios.SCENARIOS})


def run(cohort, folder):
    settings = manifest()
    if cohort=="held":
        prior = json.loads((folder/"development.json").read_text())
        if any(prior[k]!=v for k,v in settings.items()):
            raise ValueError("Development protocol or code mismatch")
    jobs = [(s,i,"main") for i in SEEDS[cohort] for s in scenarios.SCENARIOS]
    if cohort=="development":
        jobs.extend((s,i,k) for i in SEEDS[cohort] for s in ("normal","overload") for k in SENS)
    folder.mkdir(exist_ok=True)
    with (folder/f"{cohort}.csv").open("x",newline="") as stream, \
            gzip.open(folder/f"{cohort}.jsonl.gz","xt",compresslevel=3) as log, \
            ProcessPoolExecutor(max_workers=5) as pool:
        writer = None
        for n,(rows,trace) in enumerate(pool.map(block,jobs),1):
            if writer is None:
                writer = csv.DictWriter(stream,fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            log.write(json.dumps(trace,separators=(",",":"))+"\n")
            if n%14==0:
                print(cohort,n,len(jobs),flush=True)
    with (folder/f"{cohort}.json").open("x") as out:
        json.dump(dict(settings,cohort=cohort,seeds=list(SEEDS[cohort]),groups=len(jobs)),out,indent=2)


if __name__=="__main__":
    run(sys.argv[1], Path(sys.argv[2]) if len(sys.argv)>2 else ROOT)

