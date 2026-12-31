"""Selection uses only today's actual shifts and future planned availability."""
from copy import copy
from math import ceil
from time import perf_counter_ns

from care import capacity, clocks, recommendations
from .. import adapters, variants
from ..scenarios import START, DAY, VARIANTS
from .world import REFERENCE


def authorized(grant, case, task, worker, day, budgets):
    return (grant is not None and grant["approved_by"] == "supervisor"
            and grant["active"] and grant["role"] == "liaison"
            and grant["case"] == case.pk and grant["task"] == task.pk
            and grant["worker"] == worker and worker != case.worker and grant["action"] == "task"
            and grant["start"] <= day < grant["end"] and task in case.pending
            and task.actionable_at <= START+day*DAY and budgets[worker] >= task.estimated_minutes)


def route(cases, budgets, day, config, staff=None):
    groups = [{} for _ in budgets]
    grants, log = {}, []
    for case in cases:
        groups[case.worker][case] = []
        for task in case.pending:
            worker = case.worker
            deadline = task.hard_deadline or (task.due_at if task.commitment else None)
            if not budgets[worker] and deadline and deadline < START+(day+1)*DAY and task.actionable_at <= START+day*DAY:
                event = dict(day=day, case=case.pk, task=task.pk, owner=worker,
                             status="denied" if not config["coverage"] else "uncovered")
                log.append(event)
                if config["coverage"]:
                    for candidate in sorted(range(len(budgets)), key=lambda i: (-budgets[i], i)):
                        person = staff[candidate] if staff else dict(role="liaison", active=True)
                        grant = dict(case=case.pk, task=task.pk, worker=candidate, role=person["role"],
                                     start=day, end=day+1, approved_by="supervisor", active=person["active"], action="task")
                        if authorized(grant, case, task, candidate, day, budgets):
                            worker = candidate
                            event.update(status="granted", grant=grant)
                            grants[task.pk] = event
                            break
            routed = copy(task)
            routed.staff_id = worker
            groups[worker].setdefault(case, []).append(routed)
    return groups, grants, log


def select(group, worker, day, calendar, name, policy):
    now = START+day*DAY
    shifts = adapters.planned_shifts(calendar, day)
    budget = calendar["actual"][day]
    modern = name == REFERENCE
    cap, clock, rec = ((capacity, clocks, recommendations) if modern else
                       (adapters.capacity, adapters.clocks, adapters.rec))
    risks = cap.feasibility([t for tasks in group.values() for t in tasks], shifts, now)
    rows = []
    for case, tasks in group.items():
        info = clock.calculate(case, policy, now)
        args = (case, worker, worker == case.worker, tasks, info, policy, now, risks)
        generated = rec.generate(*args, budget) if modern else rec.generate(*args)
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
            rows.append(r)
    start = perf_counter_ns()
    if modern:
        rows.sort(key=rec.rank)
        stats = cap.allocate(rows, budget, policy.aging_percent)
    elif name in VARIANTS:
        stats = variants.allocate(rows, budget, name, policy, now)
    else:
        stats = adapters.dispatch(rows, name, budget, policy.aging_percent)
    return rows, stats or {}, perf_counter_ns()-start


def interactions(rows, budget, config):
    """Coalesce compatible service only after policy selection. No second allocation pass."""
    selected = [r for r in rows if r["bucket"] == "selected"]
    if not config["bundle"]:
        return selected
    spare = budget - sum(r["minutes"] for r in selected)
    eligible = {(r["case"],r["action"]):r for r in rows if not r["blocked"] and not r["task"]
                and r["action"] in ("review","update") and r["ratio"] >= 1}
    merged, output = set(), []
    for row in selected:
        case, action = row["case"], row["action"]
        if (case, action) in eligible:
            if case in merged:
                continue
            other = eligible.get((case, "update" if action == "review" else "review"))
            if other:
                cost = config["bundle_minutes"]
                extra = cost-row["minutes"]-(other["minutes"] if other["bucket"]=="selected" else 0)
                if extra <= spare:
                    spare -= extra
                    merged.add(case)
                    row = dict(row, action="bundle", minutes=cost)
        output.append(row)
    return output


def work(cases, events, config, policy, name, day):
    budgets = [shift["actual"][day] for shift in events["shifts"]]
    groups, grants, log = route(list(cases.values()), budgets, day, config, events.get("staff"))
    allocation, claimed = [], set()
    elapsed = 0
    # Freeze every worker's plan before any case is changed by delegated work.
    plans = [select(group, worker, day, events["shifts"][worker], name, policy)
             for worker, group in enumerate(groups)]
    for worker, (rows, stats, ns) in enumerate(plans):
        budget = budgets[worker]
        elapsed += ns
        used = first = residual = 0
        actions = []
        for i, row in enumerate(interactions(rows, budget, config)):
            case, pk = cases[row["case"]], row["task"]
            if row["blocked"] or row["minutes"] > budget-used:
                raise ValueError("Unavailable action or capacity exceeded")
            event = grants.get(pk)
            if worker != case.worker:
                if not event or not authorized(event["grant"],case,case.jobs[pk],worker,day,
                                               {worker:budget-used}):
                    raise ValueError("Unauthorized coverage")
                event["status"] = "performed"
            obligations = ("review","update") if row["action"]=="bundle" else (row["action"],)
            for action in obligations:
                key = (case.pk, pk, action)
                if key in claimed:
                    raise ValueError("Duplicate obligation")
                claimed.add(key)
            used += row["minutes"]
            if pk and row["deadline"] and row["deadline"] < START+day*DAY and name in VARIANTS:
                if first+row["minutes"] <= budget//5:
                    first += row["minutes"]
                else:
                    residual += row["minutes"]
            when = day + used/(3*budget) if config["timed"] else day
            uid = f"{day}.{worker}.{i}"
            case.perform(row, when, worker, uid)
            actions.append(uid)
        allocation.append(dict(day=day, worker=worker, available=budget, used=used, unused=budget-used,
                               actions=actions, expired_first=first, expired_residual=residual,
                               exceptions=stats.get("exceptions", [])))
    for event in log:
        if event["status"] == "granted":
            event["status"] = "expired"
    return allocation, log, elapsed

