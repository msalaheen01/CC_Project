from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from . import models as m
from .services import _record


def require_staff(user):
    staff = getattr(user, "staffprofile", None)
    if not staff:
        raise ValidationError("A staff profile is required to record this action.")
    return staff


@transaction.atomic
def save_staff(*, actor, roles, profile=None, **fields):
    if profile:
        profile = m.StaffProfile.objects.select_for_update().get(pk=profile.pk)
        user = profile.user
        if user.is_superuser or user.is_staff:
            raise PermissionDenied("Manage Django Admin accounts in Django Admin.")
        if actor.pk == user.pk and ("role" in fields or "is_active" in fields):
            raise PermissionDenied("You cannot change your own role or activation.")
    else:
        user = get_user_model()(username=fields["username"])
        profile = m.StaffProfile()
    for key in ("first_name", "last_name", "is_active"):
        if key in fields:
            setattr(user, key, fields[key])
    if not user.pk:
        validate_password(fields["password"], user)
        user.set_password(fields["password"])
    _record(user)
    if "role" in fields:
        user.groups.remove(*Group.objects.filter(name__in=roles))
        user.groups.add(Group.objects.get(name=fields["role"]))
    profile.user = user
    for key in ("display_title", "timezone"):
        if key in fields:
            setattr(profile, key, fields[key])
    return _record(profile)


@transaction.atomic
def save_shift(shift=None, **values):
    if shift:
        shift = m.WorkShift.objects.select_for_update().get(pk=shift.pk)
        for key, value in values.items():
            setattr(shift, key, value)
    else:
        shift = m.WorkShift(**values)
    m.StaffProfile.objects.select_for_update().get(pk=shift.staff_id)
    try:
        with transaction.atomic():
            return _record(shift)
    except IntegrityError as exc:
        if str(exc) in {"Overlapping work shifts", "Invalid work shift capacity"}:
            raise ValidationError("Invalid or overlapping shift. Refresh the schedule.") from exc
        raise


@transaction.atomic
def add_record(model, *, case, **fields):
    case = m.Case.objects.select_for_update().get(pk=case.pk)
    if case.status == m.Status.CLOSED and model in (m.CaseTask, m.CaseDependency):
        raise ValidationError("Reopen the case before adding work.")
    if model == m.CaseTask and fields.get("dependency") and fields["dependency"].resolved_at:
        raise ValidationError("Choose an unresolved dependency.")
    if model == m.CaseDependency and fields.get("agency") and not case.agency_links.filter(
        agency=fields["agency"], ended_at=None
    ).exists():
        raise ValidationError("Choose an active agency link on this case.")
    return _record(model(case=case, **fields))


@transaction.atomic
def resolve_dependency(dependency, notes):
    item = m.CaseDependency.objects.select_for_update().get(pk=dependency.pk)
    if item.resolved_at:
        raise ValidationError("Dependency already resolved.")
    item.resolved_at = timezone.now()
    item.resolution_notes = notes.strip()
    return _record(item)


@transaction.atomic
def remove_flag(flag, staff, reason):
    item = m.CaseFlag.objects.select_for_update().get(pk=flag.pk)
    if item.removed_at:
        raise ValidationError("Flag already removed.")
    item.removed_at = timezone.now()
    item.removal_reason = reason.strip()
    item.removed_by = staff
    return _record(item)


@transaction.atomic
def change_task(task, operation, *, actor, reason="", revised_due=None, staff=None):
    task = m.CaseTask.objects.select_for_update().get(pk=task.pk)
    if task.status not in m.ACTIVE_TASKS:
        raise ValidationError("This task is already completed or cancelled.")
    now = timezone.now()
    if operation == "start":
        if task.status != m.TaskStatus.PENDING or now < task.actionable_at:
            raise ValidationError("Only actionable pending tasks can start.")
        task.status = m.TaskStatus.STARTED
    elif operation == "complete":
        if now < task.actionable_at:
            raise ValidationError("Task is not yet actionable.")
        task.status = m.TaskStatus.COMPLETED
        task.completed_by = require_staff(actor)
        task.completed_at = now
    elif operation == "cancel":
        task.status = m.TaskStatus.CANCELLED
        task.cancellation_reason = reason.strip()
    elif operation == "defer":
        if task.hard_deadline and revised_due > task.hard_deadline:
            raise ValidationError("Follow-up cannot pass the hard deadline.")
        _record(m.TaskDeferral(task=task, previous_due=task.due_at, revised_due=revised_due,
                               staff=require_staff(actor), reason=reason.strip()))
        task.due_at = revised_due
    elif operation == "reassign":
        task.staff = staff
    else:
        raise ValidationError("Unknown task operation.")
    return _record(task)
