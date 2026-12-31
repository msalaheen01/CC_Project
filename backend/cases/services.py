from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from .shifts import partition

from .models import ACTIVE_TASKS, Case, CaseOwnership, CaseStatusEvent, Status


def _record(instance):
    instance.full_clean()
    instance.save()
    return instance


@transaction.atomic
def create_case(case, *, created_by):
    """Accept an unsaved Case, including one built by an Admin form."""
    if case.pk is not None or case.status != Status.NEW:
        raise ValidationError("A new case must start in New status without an ID.")
    case.created_by = created_by
    _record(case)
    _record(CaseStatusEvent(
        case=case, to_status=Status.NEW, changed_by=created_by,
        changed_at=case.opened_at, reason="Case created",
    ))
    return case


@transaction.atomic
def change_status(case, *, to_status, changed_by, reason, outcome="", outcome_evidence_note=""):
    current = Case.objects.select_for_update().get(pk=case.pk)
    if to_status == Status.CLOSED and current.tasks.filter(status__in=ACTIVE_TASKS).exists():
        raise ValidationError("Complete or cancel each outstanding task before closing the case.")
    event = CaseStatusEvent(
        case=current, from_status=current.status, to_status=to_status,
        changed_by=changed_by, reason=(reason or "").strip(), outcome=outcome,
        outcome_evidence_note=outcome_evidence_note,
    )
    _record(event)
    current.status = to_status
    current.closed_at = event.changed_at if to_status == Status.CLOSED else None
    return _record(current)


@transaction.atomic
def assign_owner(case, *, staff, assigned_by, reason):
    current = Case.objects.select_for_update().get(pk=case.pk)
    now = timezone.now()
    previous = current.ownerships.filter(ended_at=None).first()
    current.ownerships.filter(ended_at=None).update(ended_at=now)
    # Only owner-bound document work follows the case. Preserve separately delegated tasks.
    documents = current.tasks.filter(status__in=ACTIVE_TASKS, responsereview__isnull=False)
    if previous:
        documents = documents.filter(staff_id=previous.staff_id)
    else:
        documents = documents.filter(staff__user_id=current.created_by_id)
    documents.update(staff=staff)
    shifts, _ = partition(staff.shifts.all())
    next_shift = next((s for s in shifts if s.available_minutes and s.ends_at > now), None)
    return _record(CaseOwnership(
        off_hours=not next_shift or next_shift.starts_at > now,
        expected_shift=next_shift.starts_at if next_shift else None,
        case=current, started_at=now, staff=staff, assigned_by=assigned_by,
        reason=(reason or "").strip(),
    ))
