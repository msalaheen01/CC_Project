"""Replay immutable archives and shadow the same CARE queues."""
import gzip
import json
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from . import adapters, runner
from .diagnostics import kind

ROOT = Path(__file__).resolve().parents[2] / "docs" / "baseline"


def audit():
    original = adapters.schedule
    for path in ROOT.rglob("*.json.gz"):
        with gzip.open(path) as f:
            old = json.load(f)
        counts = Counter()

        def shadow(cases, name, calendar, day, policy):
            rows, budget, ns, stats = original(cases, name, calendar, day, policy)
            assert len({r["key"] for r in rows}) == len(rows)
            if name == "CARE":
                for p in ("CARE", "FIFO", "Static", "EDF"):
                    pool = [dict(r) for r in rows]
                    if p != name:
                        adapters.dispatch(pool, p, budget, 0)
                    for r in pool:
                        if r["bucket"] == "selected" and kind(r) == "hard":
                            counts[p] += r["minutes"]
                if budget:
                    counts.update(days=1, zero=int(not stats["reserved"]), budget=budget,
                                  reserve=stats["reserved"], aging=stats["aging_used"])
            return rows, budget, ns, stats

        with patch.object(adapters, "schedule", shadow):
            new = runner.experiment(old["config"])
        for a, b in zip(old["runs"], new["runs"], strict=True):
            assert a["events"] == b["events"]
            events = a["events"]
            for p, historic in a["results"].items():
                result = b["results"][p]
                for x in (historic, result):
                    x["metrics"] = {k:v for k,v in x["metrics"].items() if k in historic["metrics"]}
                    x["metrics"].pop("scheduling_ms", None)
                    for t in x["timeline"]:
                        t.pop("scheduling_ms")
                assert all(result[k] == v for k,v in historic.items())
                due = missed = area = exposure = 0
                for c, spec in zip(result["cases"], events["cases"], strict=True):
                    end = old["config"]["days"]
                    done = {h.get("task"):h["day"] for h in c["history"]}
                    for j, task in enumerate(spec["tasks"]):
                        if task["hard"] is not None and task["hard"] < end:
                            due += 1
                            missed += done.get(c["id"]*10+j, end) > task["hard"]
                    last = spec["opened"]
                    start = spec["day"]
                    exposure += end-start
                    for stop in [h["day"] for h in c["history"] if h["action"]=="update"] + [end]:
                        area += ((stop-last)**2-(start-last)**2)/2
                        last = start = stop
                m = result["metrics"]
                assert (due, missed, area/exposure) == (m["hard_due"], m["missed"], m["age"])
                if p == "CARE" and path.name.startswith("overload"):
                    days = result["allocation"]
                    counts.update({k:sum(d[k] for d in days) for k in
                                   ("review","update","commitment","unused","late_used","other","followup")})
                    if events["seed"] == 4100:
                        for c in sorted(result["cases"],key=lambda c:-c["delay"])[:2]:
                            print(c["id"], c["delay"], Counter(d["skipped"][str(c["id"])]
                                  for d in days if str(c["id"]) in d["skipped"]))
        print(path.name, counts, flush=True)

