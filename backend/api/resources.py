from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from cases import models as m
from cases.services import assign_owner, change_status
from . import serializers as s
from .access import visible_cases, visible_people, role


def identifier(value):
    if not value.isascii() or not value.isdigit() or len(value) > 19 or not 0 < int(value) < 2**63:
        raise ValidationError({"id": "Expected a positive integer."})
    return int(value)


@method_decorator(never_cache, name="dispatch")
class Resource(viewsets.ReadOnlyModelViewSet):
    lookup_value_regex = "[0-9]{1,18}"
    metadata_class = None
    http_method_names = ["get", "post", "patch", "head", "options"]
    filters = {}

    @transaction.atomic
    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        if response.status_code >= 400:
            transaction.set_rollback(True)
        return response

    def filter_queryset(self, queryset):
        if self.action == "list":
            for param, field in self.filters.items():
                if param in self.request.query_params:
                    queryset = queryset.filter(**{field: identifier(self.request.query_params[param])})
            return super().filter_queryset(queryset)
        return queryset


class Editable(mixins.CreateModelMixin, mixins.UpdateModelMixin, Resource):
    pass


class People(Editable):
    serializer_class = s.Person
    filter_backends = [SearchFilter]
    search_fields = ["first_name", "last_name", "preferred_name", "contacts__value"]

    def get_queryset(self):
        return visible_people(self.request).order_by("last_name", "first_name", "pk")


class PersonDetail(Editable):
    filters = {"constituent": "constituent_id"}

    def get_queryset(self):
        return self.serializer_class.Meta.model.objects.filter(
            constituent__in=visible_people(self.request)
        ).order_by("pk")


class Contacts(PersonDetail):
    serializer_class = s.Contact


class Addresses(PersonDetail):
    serializer_class = s.Address


class Reference(Editable):
    def check_permissions(self, request):
        super().check_permissions(request)
        if request.method in ("POST", "PATCH") and request.role != "administrator":
            raise PermissionDenied()


class Agencies(Reference):
    serializer_class = s.Agency
    queryset = m.Agency.objects.order_by("name", "pk")


class Categories(Reference):
    serializer_class = s.Category
    queryset = m.CaseCategory.objects.order_by("name", "pk")


class Staff(Resource):
    serializer_class = s.Staff
    queryset = (m.StaffProfile.objects.select_related("user").prefetch_related("user__groups")
                .filter(user__is_active=True).order_by("pk"))


class Cases(Editable):
    serializer_class = s.Case
    filter_backends = [SearchFilter]
    search_fields = ["case_number", "title"]
    filters = {"category": "category_id", "constituent": "primary_constituent_id"}

    def get_queryset(self):
        return visible_cases(self.request).prefetch_related(
            "ownerships", "agency_links"
        ).order_by("-opened_at", "-pk")

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        if self.action != "list":
            return qs
        params = self.request.query_params
        for field, choices in (("status", m.Status), ("priority", m.Priority)):
            if field in params:
                if params[field] not in choices.values:
                    raise ValidationError({field: choices.values})
                qs = qs.filter(**{field: params[field]})
        if "agency" in params:
            qs = qs.filter(agency_links__agency_id=identifier(params["agency"]),
                           agency_links__ended_at=None)
        if "staff" in params:
            qs = qs.filter(ownerships__staff_id=identifier(params["staff"]),
                           ownerships__ended_at=None)
        ordering = params.get("ordering", "-opened_at")
        if ordering.removeprefix("-") not in ("opened_at", "case_number", "title", "updated_at"):
            raise ValidationError({"ordering": "Unsupported sort field."})
        return qs.order_by(ordering, "-pk")

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        case = self.get_object()
        if request.role == "liaison":
            # Recheck access after any concurrent transfer releases the case lock.
            m.Case.objects.select_for_update().get(pk=case.pk)
            if not visible_cases(request).filter(pk=case.pk).exists():
                raise PermissionDenied()
        data = s.Assignment(data=request.data, context=self.get_serializer_context())
        data.is_valid(raise_exception=True)
        ownership = assign_owner(case, assigned_by=request.user, **data.validated_data)
        return Response(s.Ownership(ownership).data, status=201)

    def transition(self, request, status):
        case = self.get_object()
        serializer = s.Close if status == m.Status.CLOSED else s.Transition
        data = serializer(data=request.data)
        data.is_valid(raise_exception=True)
        if self.action == "reopen" and case.status != m.Status.CLOSED:
            raise ValidationError({"status": "Only closed cases can reopen."})
        if self.action == "open" and case.status != m.Status.NEW:
            raise ValidationError({"status": "Only new cases can open."})
        updated = change_status(case, to_status=status, changed_by=request.user,
                                **data.validated_data)
        return Response(self.get_serializer(updated).data)

    @action(detail=True, methods=["post"])
    def open(self, request, pk=None):
        return self.transition(request, m.Status.OPEN)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        return self.transition(request, m.Status.CLOSED)

    @action(detail=True)
    def outstanding(self, request, pk=None):
        case = self.get_object()
        return Response(dict(
            tasks=list(case.tasks.filter(status__in=m.ACTIVE_TASKS).values_list("title", flat=True)),
            agencies=list(case.dependencies.filter(party="agency", resolved_at=None)
                          .values_list("description", flat=True))))

    @action(detail=True, methods=["post"])
    def reopen(self, request, pk=None):
        return self.transition(request, m.Status.OPEN)

    @action(detail=True)
    def history(self, request, pk=None):
        case = self.get_object()
        streams = {
            "status": (case.status_events, s.Event, "-changed_at"),
            "ownership": (case.ownerships, s.Ownership, "-started_at"),
            "activities": (case.activities, s.Activity, "-occurred_at"),
            "agencies": (case.agency_links, s.Link, "-added_at"),
        }
        kind = request.query_params.get("type", "status")
        if kind not in streams:
            raise ValidationError({"type": list(streams)})
        rows, serializer, sort = streams[kind]
        if kind == "activities":
            rows = rows.select_related("message__thread__mailbox")
        page = self.paginate_queryset(rows.order_by(sort, "-pk"))
        return self.get_paginated_response(serializer(page, many=True, context={"request": request}).data)


class CaseDetail(Resource):
    filters = {"case": "case_id"}

    def get_queryset(self):
        return self.serializer_class.Meta.model.objects.filter(
            case__in=visible_cases(self.request)
        ).order_by("-pk")


class Activities(mixins.CreateModelMixin, CaseDetail):
    serializer_class = s.Activity


class Links(mixins.CreateModelMixin, CaseDetail):
    serializer_class = s.Link

    @action(detail=True, methods=["post"])
    def end(self, request, pk=None):
        link = self.get_object()
        if link.ended_at:
            raise ValidationError({"ended_at": "Association already ended."})
        link.ended_at = timezone.now()
        link.full_clean()
        link.save(update_fields=["ended_at"])
        return Response(self.get_serializer(link).data)


class Owners(CaseDetail):
    serializer_class = s.Ownership


class Events(CaseDetail):
    serializer_class = s.Event
