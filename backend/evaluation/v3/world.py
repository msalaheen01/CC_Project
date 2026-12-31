"""Versioned synthetic exogenous inputs. No live staff or case queries."""
import hashlib
import json
from random import Random

from rest_framework import serializers as s

from .. import scenarios as old

ENGINE = "3.0"
SCHEMA = "world-1"
METRICS = "episodes-1"
REFERENCE = "CARE11"
NAMES = (REFERENCE, *old.POLICIES, *old.VARIANTS)
FIELDS = {
    "hard_pct": ("Hard deadlines (%)", 5, 0, 100),
    "promise_pct": ("Commitments (%)", 15, 0, 100),
    "success_pct": ("Substantive contact (%)", 95, 0, 100),
    "superficial_pct": ("Reached without update (%)", 2, 0, 100),
    "closure_lag": ("Closure lag (days)", 1, 0, 90),
    "withdraw_pct": ("Withdraw at release (%)", 0, 0, 100),
    "reopen_pct": ("Reopen once (%)", 10, 0, 100),
    "bundle_minutes": ("Combined action (min)", 10, 1, 15),
    "recovery_days": ("Recovery window (days)", 7, 1, 90),
}
SWITCHES = {"coverage": True, "bundle": True, "lifecycle": True, "timed": False}
PROFILES = {
    "provisional": {},
    "stress": {"hard_pct": 25, "promise_pct": 30},
    "no-deadlines": {"hard_pct": 0},
    "parity": dict(hard_pct=25, promise_pct=30, success_pct=100, superficial_pct=0,
                   withdraw_pct=0, lifecycle=False, bundle=False, coverage=False, timed=False, reopen_pct=0),
}


def validate(raw, cli=False):
    if isinstance(raw, dict) and raw.get("engine") == "2.0":
        return old.validate({k:v for k,v in raw.items() if k!="engine"}, cli)
    if not isinstance(raw, dict) or raw.get("engine") != ENGINE:
        return old.validate(raw, cli)
    profile = s.ChoiceField(choices=tuple(PROFILES)).run_validation(raw.get("profile", "provisional"))
    names = s.ListField(child=s.ChoiceField(choices=NAMES), max_length=len(NAMES)).run_validation(
        raw.get("policies", [REFERENCE, "CARE", "EDF"]))
    if len(set(names)) != len(names) or len(names) < 2:
        raise s.ValidationError("Choose two or more distinct policies.")
    extra = {*FIELDS, *SWITCHES, "profile", "engine", "policies"}
    base = {k:v for k,v in raw.items() if k not in extra}
    # Reuse legacy field bounds, but charge for every selected v3 policy below.
    config = old.validate(dict(base, policies=["CARE", "EDF"]), cli)
    config.update(engine=ENGINE, profile=profile, policies=[p for p in NAMES if p in names])
    values = {**PROFILES[profile], **raw}
    for k, (_, default, lo, hi) in FIELDS.items():
        config[k] = s.IntegerField(min_value=lo, max_value=hi).run_validation(values.get(k, default))
    for k, default in SWITCHES.items():
        config[k] = s.BooleanField().run_validation(values.get(k, default))
    if profile == "parity" and any(config[k] != v for k,v in PROFILES[profile].items()):
        raise s.ValidationError("Use the fixed parity settings or choose a different profile.")
    if config["hard_pct"] + config["promise_pct"] > 100 or config["success_pct"] + config["superficial_pct"] > 100:
        raise s.ValidationError("Task shares and contact shares must each total at most 100%.")
    count = config["initial"] + config["days"] * config["incoming"] * (2 if config["scenario"] == "surge" else 1)
    jobs = count * (1 + config["intensity"])
    cost = config["days"] * config["runs"] * len(names) * (jobs + jobs**2/500)
    if cost > (3_000_000 if cli else 550_000):
        raise s.ValidationError("Reduce volume, days, policies or repetitions.")
    return config


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def stream(seed, *key):
    return Random(digest([SCHEMA, seed, *key]))


def outcome(config, seed, case, episode, attempt):
    draw = stream(seed, "contact", case, episode, attempt).randrange(100)
    if draw < config["success_pct"]:
        return "confirmed"
    return "non_substantive" if draw < config["success_pct"] + config["superficial_pct"] else "failed"


def generate(c, seed):
    if c["profile"] == "parity":
        return old.generate(c, seed)
    n, days, scenario = c["staff"], c["days"], c["scenario"]
    shifts, cases = [], []
    for worker in range(n):
        partial = worker < round(n*c["part_time"]/100)
        planned, actual = [], []
        lost = 0
        for day in range(days+8):
            minutes = (120 if partial else 240) if day % 7 < 5 else 0
            if partial and day % 7 == 2:
                minutes = 0
            planned.append(minutes)
            absent = stream(seed, "absence", worker, day).randrange(100) < c["absence"]
            if scenario == "absence" and worker == 0 and day >= days//2 and minutes and lost < 5:
                absent = True
                lost += 1
            actual.append(0 if absent else minutes)
        shifts.append(dict(planned=planned, actual=actual))
    for day in range(days):
        surge = scenario == "surge" and 2*days//5 <= day < 3*days//5
        initial = c["initial"] if day == 0 else 0
        for i in range(initial+c["incoming"]*(4 if surge else 1)):
            def rng(*key):
                return stream(seed, "case", day, i, *key)

            priority = rng("priority").choices(old.PRIORITIES, [c[p] for p in old.PRIORITIES])[0]
            worker = rng("owner").randrange(n)
            if scenario == "mixed" and rng("skew").random() < .4:
                worker = 0
            tasks = []
            for j in range(c["intensity"]):
                release = day + (rng(j,"release").randint(0,2) if j else 0)
                due = release + rng(j,"due").randint(1,5)
                kind = rng(j,"class").randrange(100)
                tasks.append(dict(release=release, due=due,
                                  withdraw=rng(j,'withdraw').randrange(100)<c['withdraw_pct'],
                                  hard=due+rng(j,"extension").randint(0,2) if kind<c["hard_pct"] else None,
                                  promise=c["hard_pct"] <= kind < c["hard_pct"]+c["promise_pct"],
                                  inquiry=j==0 and rng("inquiry").random() < (.85 if scenario=="slow" else .45),
                                  minutes=round(c["minutes"]*rng(j,"size").choice((.5,1,1.5)))))
            cases.append(dict(id=len(cases)+1, day=day, worker=worker, tasks=tasks,
                              opened=-rng("age").randint(1,14) if i<initial else day,
                              priority="high" if scenario=="urgent" and i>=initial else priority,
                              monitored=rng("monitor").random()<.12,
                              response_lag=rng("response").randint(1,2*c["response"]-1),
                              resolution_ready=day+rng("resolution").randint(1,5),
                              reopen=rng("reopen").randrange(100)<c["reopen_pct"]))
    return dict(seed=seed, shifts=shifts, cases=cases,
                staff=[dict(id=i, role="liaison", active=True) for i in range(n)])

