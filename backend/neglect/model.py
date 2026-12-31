"""Simulation 3.1 service overlay. No production or historical modules are patched."""
from collections import Counter
from copy import copy
from math import ceil
from time import perf_counter_ns
from types import SimpleNamespace as Row

from care import capacity, clocks, recommendations
from evaluation import adapters, variants
from evaluation.scenarios import START, DAY, VARIANTS
from evaluation.v3 import schedule, world
from evaluation.v3.state import EpisodeCase

CONTROLS = ("NoReserve", "Protect", "Wait", "Both")
NAMES = (*world.NAMES, *CONTROLS, "Zero")


def business_due(anchor):
    count = 0
    while count < 5:
        anchor += DAY
        count += anchor.weekday() < 5
    return anchor


def adjust(info, case, now):
    # The agency deadline is anchored on actual outreach, never on a snooze.
    for agency in info["agencies"]:
        follow = agency["followup"]
        anchor = follow["source"] or follow["baseline"]
        due = business_due(anchor)
        follow.update(due=due, target_days=(due-anchor)/DAY, ratio=(now-anchor)/(due-anchor))
    update = info["constituent"]
    interval = case.spec["interval"]
    anchor = update["source"] or update["baseline"]
    update.update(due=anchor+interval*DAY, target_days=interval, ratio=(now-anchor)/(interval*DAY))


def control(rows, budget, name, policy, now):
    def order(r):
        if name in ("Wait", "Both") and not r["task"] and r["ratio"] >= 1:
            return (1.5, -r["clock"]["days"], r["due"], r["key"])
        return recommendations.rank(r)

    rows.sort(key=order)
    if name in ("NoReserve", "Wait"):
        return capacity.allocate(rows, budget, 0 if name == "NoReserve" else policy.aging_percent)

    remaining = budget
    reserved = budget*policy.aging_percent//100
    selected = set()
    for r in rows:
        if not r["blocked"] and r["tier"] == 1 and r["due"] >= now and r["minutes"] <= remaining:
            selected.add(r["key"])
            remaining -= r["minutes"]
    for r in rows:
        if (not r["blocked"] and r["action"] == "review" and r["ratio"] >= 1
                and r["minutes"] <= min(reserved, remaining)):
            selected.add(r["key"])
            remaining -= r["minutes"]
            reserved -= r["minutes"]
    for r in rows:
        if r["key"] in selected:
            r["bucket"] = "selected"
    return capacity.allocate([r for r in rows if r["key"] not in selected], remaining, policy.aging_percent)


class StudyCase(EpisodeCase):
    def __init__(self, *args):
        super().__init__(*args)
        self.counts = Counter()
        self.gaps = []
        self.previous = set()
        self.streak = Counter()
        self.conflict = False

    def resolve(self, day):
        # Deliberately no stochastic rate for contradictory evidence.
        if not self.conflict:
            super().resolve(day)

    def close(self, day):
        if self.conflict:
            return False
        return super().close(day)

    def start(self, day):
        active = super().start(day)
        if not active:
            self.previous.clear()
            self.streak.clear()
            return False
        self.attempted = False
        self.inquiry_due = None
        if any(not dep.resolved_at for dep in self.dependencies):
            self.inquiry_due = (business_due(START+self.last_contact*DAY)-START)/DAY
        self.counts["review_due"] += day-self.last_review >= self.review_days
        self.counts["update_due"] += day-self.last_update >= self.spec["interval"]
        self.counts["agency_due"] += self.inquiry_due is not None and day >= self.inquiry_due
        return True

    def perform(self, row, when, worker, action_id):
        super().perform(row, when, worker, action_id)
        event = self.history[-1]
        if "contact" in event:
            self.attempted = True
        if "assessment" in event and any(not d.resolved_at for d in self.dependencies):
            event.update(assessment="No further action possible until requested agency report arrives",
                         next_action="Check response at next outreach deadline")

    def measure(self, day, staffed):
        c = self.counts
        cutoff = day+1
        review_stop = self.last_review if self.last_review != self.review_start else cutoff
        c["longest_review"] = max(c["longest_review"], review_stop-self.review_start)
        flags = set()
        if day-self.last_review >= self.review_days:
            flags.add("review")
        if day-self.last_update >= self.spec["interval"]:
            flags.add("update")
            if not self.attempted:
                flags.add("unattended")
        if self.inquiry_due is not None and day >= self.inquiry_due and self.last_contact < day:
            flags.add("agency")
            c["agency_business"] += day%7 < 5
        if flags:
            flags.add("neglect")
            c["staffed"] += staffed
            c["strict"] += bool(flags & {"review","agency","unattended"})
            self.gaps.append([day, "".join(k for k,v in zip("RAUC",("review","agency","update","unattended")) if v in flags)])
        for key in flags:
            c[key] += 1
            if key not in self.previous:
                c[key+"_spells"] += 1
                self.streak[key] = 0
            self.streak[key] += 1
            c[key+"_max"] = max(c[key+"_max"],self.streak[key])
        self.previous = flags
        super().finish(day)



def select(group, worker, day, calendar, name, policy):
    now = START+day*DAY
    shifts = adapters.planned_shifts(calendar, day)
    budget = calendar["actual"][day]
    modern = name == world.REFERENCE or name in CONTROLS
    cap, clock, rec = ((capacity, clocks, recommendations) if modern else
                       (adapters.capacity, adapters.clocks, adapters.rec))
    risks = cap.feasibility([t for tasks in group.values() for t in tasks], shifts, now)
    rows = []
    for case, tasks in group.items():
        info = clock.calculate(case, policy, now)
        adjust(info, case, now)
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
    if name in CONTROLS:
        stats = control(rows, budget, name, policy, now)
    elif name == "Zero":
        stats = variants.allocate(rows, budget, "v2C", Row(review_share=0, update_share=0), now)
    elif modern:
        rows.sort(key=rec.rank)
        stats = cap.allocate(rows, budget, policy.aging_percent)
    elif name in VARIANTS:
        stats = variants.allocate(rows, budget, name, policy, now)
    else:
        stats = adapters.dispatch(rows, name, budget, policy.aging_percent)
    return rows, stats or {}, perf_counter_ns()-start


def work(cases, events, config, policy, name, day):
    budgets = [shift["actual"][day] for shift in events["shifts"]]
    groups, grants, log = schedule.route(list(cases.values()), budgets, day, config, events.get("staff"))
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
        for i, row in enumerate(schedule.interactions(rows, budget, config)):
            case, pk = cases[row["case"]], row["task"]
            if row["blocked"] or row["minutes"] > budget-used:
                raise ValueError("Unavailable action or capacity exceeded")
            event = grants.get(pk)
            if worker != case.worker:
                if not event or not schedule.authorized(event["grant"],case,case.jobs[pk],worker,day,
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

