"""Metrics for active episodes and right-censored obligations only."""
from collections import Counter
from statistics import mean

from ..scenarios import PRIORITIES, DAY, START


def rate(a, b):
    return 100*a/b if b else None


def average(values):
    return mean(values) if values else None


def fairness(cases):
    eligible = [c for c in cases if any(e["eligible"] for e in c.episodes)]
    reviewed = sum(bool(c.reviews) for c in cases)
    delays = sorted(c.max_delay for c in cases)
    return dict(cases=len(cases), reviewed=reviewed, never=len(cases)-reviewed,
                reviewed_pct=rate(reviewed,len(cases)), eligible=len(eligible),
                eligible_pct=rate(sum(any(e["due_reviewed"] for e in c.episodes)
                                      for c in eligible),len(eligible)),
                max_delay=max(delays,default=None),
                delay_p95=delays[(95*len(delays)-1)//100] if delays else None)


def obligations(tasks, end, config):
    data = []
    for task in tasks:
        date = task.hard_deadline or task.due_at
        due = (date-START)/DAY
        release = (task.actionable_at-START)/DAY
        done = task.finished
        kind = "hard" if task.hard_deadline else "promise" if task.commitment else "ordinary"
        cancelled = getattr(task, "cancelled", None)
        status = ("cancelled" if cancelled is not None else "future" if due >= end else "unfinished" if done is None else
                  "late" if done > due else "on_time")
        lag = 0 if cancelled is not None else max(0,(end if done is None else done)-due)
        data.append(dict(task=task.pk, kind=kind, due=due, release=release, finished=done,
                         cancelled=cancelled, reason=getattr(task, "reason", None),
                         status=status, minutes=task.estimated_minutes, lag=lag,
                         censored=status=="unfinished"))
    result = dict(cancelled=sum(r["status"]=="cancelled" for r in data),
                  pending=sum(r["finished"] is None and r["cancelled"] is None for r in data),
                  unreleased=sum(r["release"]>=end for r in data),
                  future_released=sum(r["status"]=="future" and r["release"]<end and
                                      r["finished"] is None for r in data))
    for kind in ("hard","promise","ordinary"):
        group = [r for r in data if r["kind"]==kind]
        due = [r for r in group if r["status"] not in ("future", "cancelled")]
        late = [r["lag"] for r in group if r["status"]=="late"]
        open_jobs = [r for r in group if r["censored"]]
        ages = [r["lag"] for r in open_jobs]
        missed = len(late)+len(ages)
        window = config["recovery_days"]
        observed = [r for r in due if r["lag"]>0 and r["due"]+window<end]
        values = dict(cancelled=sum(r["status"]=="cancelled" for r in group),
                      future=sum(r["status"]=="future" for r in group),
                      total=len(group), minutes=sum(r["minutes"] for r in group), due=len(due),
                      on_time=len(due)-missed, late=len(late), unfinished=len(ages),
                      missed_pct=rate(missed,len(due)), completed_late_days=average(late),
                      unfinished_days=average(ages), overdue_days=sum(late)+sum(ages),
                      remaining_minutes=sum(r["minutes"] for r in open_jobs),
                      age_1_7=sum(a<=7 for a in ages), age_over_7=sum(a>7 for a in ages),
                      recovery_n=len(observed),
                      recovery_pct=rate(sum(r["finished"] is not None and r["lag"]<=window
                                            for r in observed),len(observed)))
        result.update({kind+"_"+k:v for k,v in values.items()})
    return result, data


def summarize(cases, allocation, grants, config):
    episodes = [ep for c in cases for ep in c.episodes]
    closed = [e for e in episodes if e["closed"] is not None]
    exposure = sum(e["active_days"] for e in episodes)
    actions = [h for c in cases for h in c.history if "id" in h]
    counts = Counter(h.get("contact") for h in actions)
    coverage = Counter(g["status"] for g in grants)
    capacity = Counter()
    for row in allocation:
        for k in ("available","used","unused","expired_first","expired_residual"):
            capacity[k] += row[k]
    if (capacity["used"] != sum(a["minutes"] for a in actions)
            or capacity["available"] != capacity["used"] + capacity["unused"]):
        raise ValueError("Capacity ledger does not reconcile")
    summary, jobs = obligations([t for c in cases for t in c.jobs.values()], config["days"], config)
    summary.update(fairness(cases), **capacity, active_days=exposure, episodes=len(episodes),
                   active_at_end=sum(e["closed"] is None for e in episodes),
                   coverage_minutes=sum(h["minutes"] for c in cases for h in c.history
                                        if "id" in h and h["worker"] != c.worker),
                   bundle_minutes=sum(a["minutes"] for a in actions if a["action"]=="bundle"),
                   reopened=len(episodes)-len(cases), closed=len(closed),
                   resolved=sum(e["resolved"] is not None for e in episodes),
                   pending_closure=sum(e["resolved"] is not None and e["closed"] is None for e in episodes),
                   unresolved=sum(e["resolved"] is None for e in episodes),
                   closure_days=average([e["closed"]-e["resolved"] for e in closed]),
                   age=sum(c.area for c in cases)/exposure if exposure else None,
                   confirmed=counts["confirmed"], failed=counts["failed"],
                   non_substantive=counts["non_substantive"],
                   attempts=sum("contact" in a for a in actions),
                   bundles=sum(a["action"]=="bundle" for a in actions),
                   dual_credit=sum(a["action"]=="bundle" and a["contact"]=="confirmed" for a in actions),
                   covered=coverage["performed"], denied=coverage["denied"],
                   expired=coverage["expired"], uncovered=coverage["uncovered"],
                   coverage_requests=len(grants), actions=len(actions))
    priorities = {p:fairness([c for c in cases if c.priority==p]) for p in PRIORITIES}
    return dict(metrics=summary, priorities=priorities, obligations=jobs, allocation=allocation,
                coverage=grants, cases=[dict(id=c.pk, owner=c.worker, episodes=c.episodes,
                                           history=c.history) for c in cases])

