"""External inputs only. No access to operational data or policy outcomes."""
from datetime import datetime, timedelta, timezone
from random import Random

from rest_framework import serializers as s

START = datetime(2030, 1, 7, 9, tzinfo=timezone.utc)
DAY = timedelta(days=1)
PRIORITIES = ("high", "medium", "low")
POLICIES = ("CARE", "FIFO", "Static", "EDF")
VARIANTS = ("v2A", "v2B", "v2C")
# label, default, minimum, interactive maximum
FIELDS = {
    "review_share": ("Experimental review (%)", 20, 0, 100),
    "update_share": ("Experimental update (%)", 10, 0, 100),
    "initial": ("Starting cases", 30, 1, 160),
    "staff": ("Staff count", 3, 1, 12),
    "part_time": ("Part-time staff (%)", 33, 0, 100),
    "days": ("Duration (days)", 28, 7, 90),
    "incoming": ("New cases per day", 3, 0, 20),
    "intensity": ("Tasks per case", 2, 1, 6),
    "high": ("High priority (%)", 25, 0, 100),
    "medium": ("Medium priority (%)", 50, 0, 100),
    "low": ("Low priority (%)", 25, 0, 100),
    "response": ("Mean response (days)", 9, 1, 90),
    "minutes": ("Mean task (min)", 30, 5, 120),
    "absence": ("Absence per shift (%)", 5, 0, 100),
    "seed": ("First seed", 4100, 0, 2147483647),
    "runs": ("Repeated runs", 3, 1, 10),
}
SCENARIOS = {
    "normal": ("Normal workload", "Routine intake with variable shifts and agency inquiries.", {}),
    "surge": ("Intake surge", "Four times normal intake during the middle fifth.", {}),
    "urgent": ("Continuous high-priority arrivals", "Every new arrival is high priority.", {"incoming": 6}),
    "mixed": ("Mixed staff schedules", "Part-time shifts vary by weekday. First worker gets extra assignments.",
              {"staff": 4, "part_time": 50}),
    "absence": ("Unexpected staff absence", "Worker 1 loses five weekdays from the midpoint.", {}),
    "slow": ("Slow agency responses", "Responses take longer and more cases need an inquiry.", {"response": 25}),
    "overload": ("Sustained overload", "Heavy intake with long tasks and limited capacity.",
                 {"initial": 48, "staff": 2, "incoming": 6, "intensity": 3, "minutes": 45}),
}


def defaults(scenario):
    return dict({k: v[1] for k, v in FIELDS.items()}, **SCENARIOS[scenario][2],
                designation="development", scenario=scenario, policies=list(POLICIES))


def validate(raw, cli=False):
    if not isinstance(raw, dict) or set(raw) - set(FIELDS) - {"scenario", "policies", "designation"}:
        raise s.ValidationError("Unknown configuration fields.")
    scenario = s.ChoiceField(choices=tuple(SCENARIOS)).run_validation(raw.get("scenario", "normal"))
    config = {**defaults(scenario), **raw}
    for k, (_, _, minimum, maximum) in FIELDS.items():
        if cli and k in ("initial", "days", "runs"):
            maximum *= 5
        config[k] = s.IntegerField(min_value=minimum, max_value=maximum).run_validation(config[k])
    if sum(config[k] for k in PRIORITIES) != 100:
        raise s.ValidationError("Priority percentages must total 100.")
    config["designation"] = s.ChoiceField(choices=("development", "held-out", "diagnostic", "sensitivity")).run_validation(config["designation"])
    if config["review_share"] + config["update_share"] > 100:
        raise s.ValidationError("Combined experimental reserves cannot exceed 100%.")
    names = s.ListField(child=s.ChoiceField(choices=POLICIES + VARIANTS), max_length=7).run_validation(config["policies"])
    if "CARE" not in names or len(set(names)) < 2:
        raise s.ValidationError("Choose CARE and at least one comparator.")
    config["policies"] = [p for p in POLICIES + VARIANTS if p in names]
    cases = config["initial"] + config["days"]*config["incoming"]*(2 if scenario == "surge" else 1)
    jobs = cases * config["intensity"]
    cost = config["days"]*config["runs"]*len(config["policies"])*(cases + jobs + jobs**2/600)
    if cost > (60_000_000 if cli else 550_000):
        raise s.ValidationError("Experiment too large. Reduce days, volume or runs, or use the CLI.")
    return config


def generate(config, seed):
    rng = Random(seed)
    n, days, scenario = config["staff"], config["days"], config["scenario"]
    partial = round(n*config["part_time"]/100)
    shifts = []
    for worker in range(n):
        planned, actual = [], []
        lost = 0
        for d in range(days+8):
            minutes = (120 if worker < partial else 240) if d % 7 < 5 else 0
            if worker < partial and d % 7 == 2:
                minutes = 0
            planned.append(minutes)
            absent = rng.randrange(100) < config["absence"]
            if scenario == "absence" and worker == 0 and d >= days//2 and minutes and lost < 5:
                absent = True
                lost += 1
            actual.append(0 if absent else minutes)
        shifts.append(dict(planned=planned, actual=actual))
    cases = []
    for d in range(days):
        incoming = config["incoming"]
        if scenario == "surge" and 2*days//5 <= d < 3*days//5:
            incoming *= 4
        initial = config["initial"] if d == 0 else 0
        for i in range(initial+incoming):
            priority = rng.choices(PRIORITIES, weights=[config[k] for k in PRIORITIES])[0]
            if scenario == "urgent" and i >= initial:
                priority = "high"
            worker = rng.randrange(n)
            if scenario == "mixed" and rng.random() < .4:
                worker = 0
            inquiry = rng.random() < (.85 if scenario == "slow" else .45)
            tasks = []
            for j in range(config["intensity"]):
                release = d + (0 if j == 0 else rng.randint(0, 2))
                due = release + rng.randint(1, 5)
                kind = rng.random()
                tasks.append(dict(release=release, due=due, hard=due+rng.randint(0, 2) if kind < .25 else None,
                                  promise=.25 <= kind < .55, inquiry=inquiry and j == 0,
                                  minutes=round(config["minutes"]*rng.choice((.5, 1, 1.5)))))
            cases.append(dict(id=len(cases)+1, day=d, opened=-rng.randint(1, 14) if i < initial else d,
                              priority=priority, worker=worker, tasks=tasks, monitored=rng.random()<.12,
                              response_lag=rng.randint(1, 2*config["response"]-1)))
    return dict(seed=seed, shifts=shifts, cases=cases)

