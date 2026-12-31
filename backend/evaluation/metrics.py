from math import ceil
from statistics import mean, median

from .scenarios import DAY, START, PRIORITIES


def percent(n, total):
    return 100*n/total if total else None


def deadline_lags(cases, end):
    # Deadline at day k is inclusive of the day-k scheduling decision.
    return [max(0, (t.finished if t.finished is not None else end)-deadline)
            for c in cases for t in c.jobs.values() if t.hard_deadline
            and (deadline := (t.hard_deadline-START).days) < end]


def snapshot(cases, end, available, used, shortage, urgent, elapsed):
    boundary = START+DAY*end
    overdue = dict.fromkeys(PRIORITIES, 0)
    outstanding = 0
    for c in cases:
        outstanding += len(c.pending)
        overdue[c.priority] += sum(t.due_at < boundary for t in c.pending)
    return dict(day=end, cases=len(cases), tasks=sum(len(c.jobs) for c in cases),
                reviews_over=sum(end-c.last_review>c.review_days for c in cases),
                age=mean(end-c.last_update for c in cases), outstanding=outstanding,
                missed=sum(lag>0 for lag in deadline_lags(cases, end)), available=available, used=used,
                shortage=shortage, urgent=urgent, scheduling_ms=elapsed/1e6,
                **{"overdue_"+k:v for k,v in overdue.items()})


def review_stats(cases, end):
    intervals = sorted(gap for c in cases for gap in [*c.intervals, end-c.last_review])
    count = len(cases)
    over = sum(c.max_delay>0 for c in cases)
    return dict(cases=count, review_mean=mean(intervals) if count else None,
                review_median=median(intervals) if count else None,
                review_p95=intervals[ceil(len(intervals)*.95)-1] if count else None,
                max_delay=max((c.max_delay for c in cases), default=None), exceeded=over,
                exceeded_pct=percent(over, count),
                reviewed_pct=percent(sum(bool(c.reviews) for c in cases), count))


def summarize(cases, days, timeline, workers):
    jobs = [t for c in cases for t in c.jobs.values()]
    lags = deadline_lags(cases, days)
    missed = [lag for lag in lags if lag]
    contacts = [gap for c in cases for gap in c.followups]
    exposure = sum(t["cases"] for t in timeline)
    used = sum(w["used"] for w in workers)
    available = sum(w["available"] for w in workers)
    late_days = sum(c.overdue_days for c in cases)
    return dict(
        **review_stats(cases, days), hard_due=len(lags), missed=len(missed),
        missed_pct=percent(len(missed), len(lags)), mean_late=mean(missed) if missed else 0,
        max_late=max(missed, default=0), early_risks=sum(t.flagged for t in jobs),
        age=sum(c.area for c in cases)/exposure, max_age=max(c.peak_age for c in cases),
        overdue_updates=late_days, update_frequency=percent(late_days, exposure),
        agency_interval=mean(contacts) if contacts else None, followups=len(contacts),
        waiting=sum(any(not d.resolved_at for d in c.dependencies) for c in cases),
        completed=sum(t.finished is not None for t in jobs), actions=sum(w["actions"] for w in workers),
        outstanding=timeline[-1]["outstanding"], overdue=sum(timeline[-1]["overdue_"+k] for k in PRIORITIES),
        available=available, used=used, utilization=percent(used, available),
        shortage=sum(t["shortage"] for t in timeline), urgent=timeline[-1]["urgent"],
        scheduling_ms=sum(t["scheduling_ms"] for t in timeline),
    )


def inspect(c, end):
    return dict(id=c.pk, history=c.history, delay=c.max_delay, current_gap=end-c.last_review,
                pending=[t.pk for t in c.pending], missed=sum(n>0 for n in deadline_lags([c], end)),
                agency_waiting=any(not d.resolved_at for d in c.dependencies))

