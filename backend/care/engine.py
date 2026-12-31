"""The ORM boundary and orchestration for a single on-demand evaluation."""
from collections import defaultdict

from django.db.models import Prefetch
from cases.models import ACTIVE_TASKS, CaseTask, StaffProfile, WorkShift
from cases.shifts import partition
from . import clocks, capacity, recommendations as rec


def load_cases(scope):
    tasks = CaseTask.objects.filter(status__in=ACTIVE_TASKS).prefetch_related("deferrals").order_by("pk")
    return list(scope.exclude(status="closed").select_related("primary_constituent").prefetch_related(
        "ownerships", "status_events", "reviews", "activities", "dependencies", "flags",
        "primary_constituent__contacts", Prefetch("tasks", queryset=tasks, to_attr="open_tasks")
    ).order_by("pk"))


def owner(case, creators):
    current = next((o.staff_id for o in case.ownerships.all() if not o.ended_at), None)
    return current or creators.get(case.created_by_id)


def evaluate(scope, policy, now, staff_ids=None):
    cases = load_cases(scope)
    people = {s.pk: s for s in StaffProfile.objects.select_related("user").prefetch_related(
        "user__groups").order_by("pk")}
    creators = {s.user_id: s.pk for s in people.values()}
    schedules = defaultdict(list)
    for shift in WorkShift.objects.all().order_by("starts_at", "pk"):
        schedules[shift.staff_id].append(shift)
    groups = defaultdict(list)
    times = {}
    for case in cases:
        times[case.pk] = clocks.calculate(case, policy, now)
        primary = owner(case, creators)
        for person in {primary, *(t.staff_id for t in case.open_tasks)}:
            groups[person].append((case, person == primary))

    queues = {}
    targets = staff_ids if staff_ids is not None else [*people, *([None] if None in groups else [])]
    for sid in targets:
        person = people.get(sid)
        user = person.user if person else None
        roles = {g.name for g in user.groups.all()} if user else set()
        manager = bool(user and (user.is_superuser or roles & {"administrator", "supervisor"}))
        active = bool(user and user.is_active and (manager or "liaison" in roles))
        valid, invalid = partition(schedules[sid])
        shifts = [s for s in valid if s.ends_at > now] if active else []
        end = capacity.day_end(now, person.timezone if person else "UTC")
        available = capacity.minutes(shifts, now, end)
        tasks = [t for case, _ in groups[sid] for t in case.open_tasks if t.staff_id == sid]
        risks = capacity.feasibility(tasks, shifts, now)
        rows = []
        for case, owned in groups[sid]:
            items = rec.generate(case, sid, owned, case.open_tasks, times[case.pk], policy, now, risks, available)
            rec.eligibility(items, case, active and (owned or manager))
            rows.extend(items)
        rows.sort(key=rec.rank)
        totals = capacity.allocate(rows, available, policy.aging_percent)
        totals.update(
            excluded_shifts=sum(s.ends_at > now for s in invalid),
            overdue_commitments=sum(t.commitment and t.due_at < now for t in tasks),
            reviews_due=sum(owned and times[c.pk]["review"]["ratio"] >= 1 for c, owned in groups[sid]),
            updates_due=sum(owned and times[c.pk]["constituent"]["ratio"] >= 1 for c, owned in groups[sid]),
            followups=sum(r["action"] == "followup" for r in rows),
        )
        queues[sid] = dict(staff=sid, name=str(person) if person else "No staff profile",
                           totals=totals, items=rows, until=end)
    return queues, times

