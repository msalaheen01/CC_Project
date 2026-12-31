from datetime import datetime, time, timedelta
from math import floor
from zoneinfo import ZoneInfo

from cases.shifts import partition


def minutes(shifts, start, end):
    valid, _ = partition(shifts)
    return floor(_capacity(valid, start, end) + 1e-8)


def _capacity(shifts, start, end):
    """Prorate explicit capacity over the intersecting part of each shift."""
    total = 0
    for shift in shifts:
        overlap = min(shift.ends_at, end) - max(shift.starts_at, start)
        if overlap > timedelta():
            total += shift.available_minutes * (overlap / (shift.ends_at - shift.starts_at))
    return total


def day_end(now, zone):
    tz = ZoneInfo(zone)
    tomorrow = now.astimezone(tz).date() + timedelta(days=1)
    return datetime.combine(tomorrow, time.min, tz).astimezone(now.tzinfo)


def feasibility(tasks, shifts, now):
    """Minimum demand-window slack, not a constructive nonpreemptive schedule."""
    valid, _ = partition(shifts)
    releases = {t.pk: max(now, t.actionable_at) for t in tasks}
    # One execution satisfies both dates on a dual-dated task. Use the earlier
    # binding date. Keep already missed obligations visible outside live demand.
    binding = {}
    checks = {}
    for t in tasks:
        dates = [d for d in (t.hard_deadline, t.due_at if t.commitment else None)
                 if d is not None and d >= now]
        if dates:
            binding[t.pk] = min(dates)
        checks[t.pk] = {}
        for kind, due in (("hard", t.hard_deadline),
                          ("commitment" if t.commitment else "followup", t.due_at)):
            if due is None:
                continue
            available = floor(_capacity(valid, releases[t.pk], due) + 1e-8)
            slack = available - t.estimated_minutes
            checks[t.pk][kind] = dict(due=due, available=available, individual_slack=slack,
                                      overdue=due < now, slack=slack,
                                      window_start=releases[t.pk] if due >= now else None,
                                      window_end=due if due >= now else None)

    # At each release, accumulate demand in ascending deadline order. A reverse
    # minimum covers every enclosing right endpoint, including later deadlines.
    ends = sorted({c["due"] for group in checks.values() for c in group.values()
                   if c["due"] >= now})
    supply = {p: _capacity(valid, now, p) for p in set(ends) | set(releases.values())}
    for left in sorted(set(releases.values())):
        demand = dict.fromkeys(ends, 0)
        for t in tasks:
            if releases[t.pk] >= left and t.pk in binding:
                demand[binding[t.pk]] += t.estimated_minutes
        slack = {}
        total = 0
        for right in ends:
            total += demand[right]
            slack[right] = floor(supply[right] - supply[left] + 1e-8) - total
        minimum = {}
        best = None
        for right in reversed(ends):
            if best is None or slack[right] <= best[0]:
                best = (slack[right], right)
            minimum[right] = best
        for t in tasks:
            if releases[t.pk] < left:
                continue
            for check in checks[t.pk].values():
                due = check["due"]
                if due < left:
                    continue
                if t.pk in binding and binding[t.pk] <= due:
                    margin, right = minimum[due]
                else:
                    # Ordinary follow-ups test insertion at their own target only.
                    margin, right = slack[due] - t.estimated_minutes, due
                if margin < check["slack"]:
                    check.update(slack=margin, window_start=left, window_end=right)

    for group in checks.values():
        for check in group.values():
            check.update(individually_feasible=check["individual_slack"] >= 0,
                         workload_deficit=check["slack"] < 0, risk=check["slack"] <= 0)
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

