from django.db.models import Exists, OuterRef, Q
from rest_framework.permissions import BasePermission

from cases.models import Case, CaseOwnership, Constituent

ROLES = ("administrator", "supervisor", "liaison")


def role(user):
    if not user.is_authenticated or not user.is_active:
        return None
    if user.is_superuser:
        return "administrator"
    names = set(user.groups.values_list("name", flat=True))
    return next((name for name in ROLES if name in names), None)


class HasRole(BasePermission):
    def has_permission(self, request, view):
        request.role = role(request.user)
        return bool(request.role)


def visible_cases(request):
    if request.role in ROLES[:2]:
        return Case.objects.all()
    active = CaseOwnership.objects.filter(case_id=OuterRef("pk"), ended_at=None)
    return Case.objects.filter(
        Exists(active.filter(staff__user=request.user))
        | (~Exists(active) & Q(created_by=request.user))
    )


def visible_people(request):
    if request.role in ROLES[:2]:
        return Constituent.objects.all()
    return Constituent.objects.filter(
        Q(pk__in=visible_cases(request).values("primary_constituent_id"))
        | Q(created_by=request.user, cases__isnull=True)
    ).distinct()
