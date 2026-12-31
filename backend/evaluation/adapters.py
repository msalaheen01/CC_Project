"""All policies get the same eligible opportunities, feasibility data and visible shifts."""
from datetime import timedelta
from math import ceil
from time import perf_counter_ns
from types import SimpleNamespace as Row

from .legacy_v1 import capacity, clocks, recommendations as rec
from . import variants
from .scenarios import DAY, START, POLICIES, VARIANTS

VERSIONS = {name: rec.VERSION if name == "CARE" else "1.0" for name in POLICIES}
VERSIONS.update({v: v[1:]+'.0' for v in VARIANTS})


def parameters():
    # Frozen e0a986d defaults. Future production model changes must not affect replay.
    return dict(high_days=3, medium_days=7, low_days=14, constituent_days=7,
                response_days=7, followup_days=7, aging_percent=20,
                review_minutes=10, update_minutes=5, followup_minutes=10)


def planned_shifts(calendar, day):
    return [Row(starts_at=START+i*DAY, ends_at=START+i*DAY+timedelta(hours=8),
                available_minutes=calendar["actual" if i == day else "planned"][i])
            for i in range(day, day+8)]


def order(row, name):
    fifo = (row["release"], row["case"], row["key"])
    if name == "Static":
        return (rec.PRIORITY[row["priority"]], *fifo)
    if name == "EDF":
        return (row["deadline"] is None, row["deadline"], *fifo)
    return fifo


def dispatch(rows, name, available, reserve):
    if name == "CARE":
        rows.sort(key=rec.rank)
        return capacity.allocate(rows, available, reserve)
    else:
        rows.sort(key=lambda r: order(r, name))
        for row in rows:
            if row["blocked"]:
                row["bucket"] = "blocked"
            elif row["minutes"] <= available:
                row["bucket"] = "selected"
                available -= row["minutes"]
            else:
                row["bucket"] = "overflow"


def schedule(cases, name, calendar, day, policy):
    now = START+day*DAY
    shifts = planned_shifts(calendar, day)
    available = capacity.minutes(shifts, now, capacity.day_end(now, "UTC"))
    pending = [t for c in cases for t in c.pending]
    risks = capacity.feasibility(pending, shifts, now)
    rows = []
    for case in cases:
        info = clocks.calculate(case, policy, now)
        generated = rec.generate(case, case.worker, True, case.pending, info, policy, now, risks)
        rec.eligibility(generated, case, True)
        for r in generated:
            if r["task"]:
                task = case.jobs[r["task"]]
                r["release"] = task.actionable_at
                r["deadline"] = task.due_at if task.commitment else task.hard_deadline
            else:
                target = r["clock"]["target_days"]
                advance = target-ceil(.8*target) if r["action"] == "review" else 0
                r["release"] = max(case.entry, r["due"]-advance*DAY)
                r["deadline"] = r["due"]
        rows.extend(generated)
    start = perf_counter_ns()
    stats = (variants.allocate(rows, available, name, policy, now) if name in VARIANTS
             else dispatch(rows, name, available, policy.aging_percent))
    elapsed = perf_counter_ns()-start
    return rows, available, elapsed, stats or {}

