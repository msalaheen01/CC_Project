from datetime import datetime, time, timedelta
from math import floor
from zoneinfo import ZoneInfo


def minutes(shifts, start, end):
    """Prorate explicit capacity over the intersecting part of each shift."""
    total = 0
    for shift in shifts:
        overlap = min(shift.ends_at, end) - max(shift.starts_at, start)
        if overlap > timedelta():
            total += shift.available_minutes * (overlap / (shift.ends_at - shift.starts_at))
    return floor(total + 1e-8)


def day_end(now, zone):
    tz = ZoneInfo(zone)
    tomorrow = now.astimezone(tz).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time.min, tz).astimezone(now.tzinfo)


def feasibility(tasks, shifts, now):
    """Cumulative demand on shared windows, including later release dates."""
    deadlines = [t for t in tasks if t.hard_deadline or t.commitment]
    checks = {}
    for task in tasks:
        checks[task.pk] = {}
        for kind, due in (("hard", task.hard_deadline), ("commitment" if task.commitment else "followup", task.due_at)):
            if due is None:
                continue
            start = max(now, task.actionable_at)
            contenders = [t for t in deadlines if t.pk != task.pk and
                          (t.hard_deadline and t.hard_deadline <= due or
                           kind != "hard" and t.commitment and t.due_at <= due)]
            available = minutes(shifts, start, due)
            # Bound slack both within the release window and across the whole backlog.
            slack = min(minutes(shifts, left, due) - task.estimated_minutes -
                        sum(t.estimated_minutes for t in contenders if max(now, t.actionable_at) >= left)
                        for left in {now, start})
            checks[task.pk][kind] = dict(due=due, available=available, slack=slack,
                                          overdue=due < now, risk=slack <= 0)
    return checks


def allocate(items, available, percent):
    # Keep the public ranked order intact while allocating indivisible jobs.
    selected = set()
    remaining = available

    def take(row):
        nonlocal remaining
        if row["key"] not in selected and row["minutes"] <= remaining:
            selected.add(row["key"])
            remaining -= row["minutes"]
            return True
        return False

    ready = [r for r in items if not r["blocked"]]
    for row in ready:
        if row["tier"] == 1 or row["reason"] in ("COMMITMENT_OVERDUE", "COMMITMENT_AT_RISK"):
            take(row)
    reserve = remaining * percent // 100
    used = 0
    for row in ready:
        if used < reserve and row["action"] == "review" and row["tier"] <= 3 and take(row):
            used += row["minutes"]
    for row in ready:
        take(row)
    for row in items:
        row["bucket"] = ("blocked" if row["blocked"] else
                         "selected" if row["key"] in selected else "overflow")
        if row["bucket"] == "overflow":
            row["factors"].append("CAPACITY_OVERFLOW")
        if row["bucket"] != "selected" and row["tier"] <= 2:
            row["coverage"] = True
        if row["coverage"] and "SUPERVISOR_COVERAGE" not in row["factors"]:
            row["factors"].append("SUPERVISOR_COVERAGE")
    return dict(available=available, remaining=remaining, reserved=reserve, aging_used=used,
                selected=available-remaining, workload=sum(r["minutes"] for r in ready),
                overflow=sum(r["minutes"] for r in ready if r["bucket"] == "overflow"),
                coverage=sum(r["coverage"] for r in items))

