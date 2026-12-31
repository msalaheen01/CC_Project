from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import mixins, serializers as s
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.response import Response

from cases import models as m, workflow as w
from .access import ROLES, role
from .resources import CaseDetail, Editable
from .serializers import CaseKey, RecordKey, Strict, Transition


class TeamSerializer(Strict, s.ModelSerializer):
    username = s.CharField(max_length=150, write_only=True)
    password = s.CharField(write_only=True, trim_whitespace=False)
    first_name = s.CharField(max_length=150)
    last_name = s.CharField(max_length=150)
    role = s.ChoiceField(choices=ROLES)
    is_active = s.BooleanField(default=True)

    class Meta:
        model = m.StaffProfile
        fields = ("id", "username", "password", "first_name", "last_name", "display_title",
                  "timezone", "role", "is_active")

    def to_representation(self, obj):
        u = obj.user
        names = set(u.groups.values_list("name", flat=True))
        current = "administrator" if u.is_superuser else next((r for r in ROLES if r in names), "")
        data = dict(id=obj.pk, first_name=u.first_name, last_name=u.last_name,
                    display_title=obj.display_title, timezone=obj.timezone, role=current,
                    is_active=u.is_active, assigned_cases=obj.assigned_cases,
                    outstanding_tasks=obj.outstanding_tasks, managed_in_admin=u.is_staff or u.is_superuser,
                    self_account=u.pk == self.context["request"].user.pk)
        if self.context["request"].role == "administrator":
            data["username"] = u.username
        return data

    def validate(self, attrs):
        if self.instance and ("username" in attrs or "password" in attrs):
            raise ValidationError("Account credentials cannot be edited here.")
        return attrs

    def update(self, instance, validated_data):
        profile = w.save_staff(actor=self.context["request"].user, roles=ROLES,
                               profile=instance, **validated_data)
        return team_rows().get(pk=profile.pk)

    def create(self, validated_data):
        return self.update(None, validated_data)


def team_rows():
    return m.StaffProfile.objects.select_related("user").annotate(
        assigned_cases=Count("ownerships", filter=Q(ownerships__ended_at=None), distinct=True),
        outstanding_tasks=Count("tasks", filter=Q(tasks__status__in=m.ACTIVE_TASKS), distinct=True),
    ).order_by("user__last_name", "pk")


class Managed(Editable):
    def check_permissions(self, request):
        super().check_permissions(request)
        if request.role == "liaison" or (
            request.method in ("POST", "PATCH") and request.role != "administrator"
        ):
            raise PermissionDenied()


class Team(Managed):
    serializer_class = TeamSerializer
    filter_backends = [SearchFilter]
    search_fields = ["user__first_name", "user__last_name", "display_title"]

    def get_queryset(self):
        return team_rows()


class ShiftSerializer(Strict, s.ModelSerializer):
    staff = RecordKey(queryset=m.StaffProfile.objects.all())

    class Meta:
        model = m.WorkShift
        fields = ("id", "staff", "starts_at", "ends_at", "available_minutes")

    def create(self, validated_data):
        return w.save_shift(**validated_data)

    def update(self, instance, validated_data):
        if "staff" in validated_data:
            raise ValidationError("Cannot move shifts between staff.")
        return w.save_shift(instance, **validated_data)


class Shifts(Managed):
    serializer_class = ShiftSerializer
    queryset = m.WorkShift.objects.order_by("starts_at", "pk")
    filters = {"staff": "staff_id"}


class WorkflowSerializer(Strict, s.ModelSerializer):
    case = CaseKey()

    def create(self, validated_data):
        model = self.Meta.model
        if model in (m.CaseReview, m.CaseFlag):
            actor = w.require_staff(self.context["request"].user)
            validated_data["reviewer" if model == m.CaseReview else "applied_by"] = actor
        return w.add_record(model, **validated_data)


class DependencySerializer(WorkflowSerializer):
    followup = s.SerializerMethodField()

    def get_followup(self, dependency):
        return dependency.windows.filter(ended_at=None).values_list("pk", flat=True).first()

    agency = RecordKey(queryset=m.Agency.objects.all(), required=False, allow_null=True)

    class Meta:
        model = m.CaseDependency
        fields = ("id", "case", "party", "agency", "description", "created_at",
                  "resolved_at", "resolution_notes", "followup")
        read_only_fields = ("created_at", "resolved_at", "resolution_notes")


class ReviewSerializer(WorkflowSerializer):
    class Meta:
        model = m.CaseReview
        fields = ("id", "case", "reviewer", "reviewed_at", "assessment", "next_action")
        read_only_fields = ("reviewer", "reviewed_at")


class FlagSerializer(WorkflowSerializer):
    class Meta:
        model = m.CaseFlag
        fields = ("id", "case", "flag_type", "reason", "applied_by", "applied_at",
                  "removed_by", "removed_at", "removal_reason")
        read_only_fields = ("applied_by", "applied_at", "removed_by", "removed_at", "removal_reason")
        validators = []


class DeferralSerializer(s.ModelSerializer):
    class Meta:
        model = m.TaskDeferral
        fields = ("id", "task", "previous_due", "revised_due", "deferred_at", "staff", "reason")


def check_assignee(case, staff):
    access = role(staff.user)
    if access in ("supervisor", "administrator"):
        return
    owner = case.ownerships.filter(ended_at=None).first()
    if access != "liaison" or not (
        (owner and owner.staff_id == staff.pk) or (not owner and case.created_by_id == staff.user_id)
    ):
        raise ValidationError({"staff": "Choose active staff with access to this case."})


class TaskSerializer(WorkflowSerializer):
    staff = RecordKey(queryset=m.StaffProfile.objects.filter(user__is_active=True))
    dependency = s.IntegerField(min_value=1, max_value=2**63-1, allow_null=True,
                                required=False, write_only=True)
    dependency_id = s.IntegerField(read_only=True, allow_null=True)
    case_number = s.CharField(source="case.case_number", read_only=True)
    deferrals = DeferralSerializer(read_only=True, many=True)
    overdue = s.BooleanField(read_only=True)

    class Meta:
        model = m.CaseTask
        fields = ("id", "case", "case_number", "staff", "title", "instructions", "task_type",
                  "status", "created_at", "actionable_at", "due_at", "hard_deadline",
                  "estimated_minutes", "completed_at", "completed_by", "cancellation_reason",
                  "dependency", "dependency_id", "overdue", "deferrals", "commitment")
        read_only_fields = ("status", "created_at", "completed_at", "completed_by", "cancellation_reason")

    def validate(self, attrs):
        request = self.context["request"]
        if request.role == "liaison" and attrs["staff"].user_id != request.user.pk:
            raise PermissionDenied()
        check_assignee(attrs["case"], attrs["staff"])
        if attrs.get("dependency"):
            dep = attrs["case"].dependencies.filter(pk=attrs["dependency"]).first()
            if not dep:
                raise ValidationError({"dependency": "Select a dependency on this case."})
            attrs["dependency"] = dep
        return attrs


class Resolution(Strict, s.Serializer):
    resolution_notes = s.CharField()


class Deferral(Transition):
    revised_due = s.DateTimeField()


class Transfer(Strict, s.Serializer):
    staff = RecordKey(queryset=m.StaffProfile.objects.filter(user__is_active=True))


def inputs(request, serializer):
    data = serializer(data=request.data)
    data.is_valid(raise_exception=True)
    return data.validated_data


class CaseRecords(mixins.CreateModelMixin, CaseDetail):
    pass


class Reviews(CaseRecords):
    serializer_class = ReviewSerializer


class Flags(CaseRecords):
    serializer_class = FlagSerializer

    @action(detail=True, methods=["post"])
    def remove(self, request, pk=None):
        flag = w.remove_flag(self.get_object(), w.require_staff(request.user),
                             inputs(request, Transition)["reason"])
        return Response(self.get_serializer(flag).data)


class Dependencies(CaseRecords):
    serializer_class = DependencySerializer

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        item = self.get_object()
        if item.windows.filter(ended_at=None).exists():
            raise ValidationError("Use Follow-ups to record evidence or cancel this inquiry.")
        dep = w.resolve_dependency(item, inputs(request, Resolution)["resolution_notes"])
        return Response(self.get_serializer(dep).data)


class Tasks(CaseRecords):
    serializer_class = TaskSerializer
    filters = {"case": "case_id", "staff": "staff_id"}
    filter_backends = [SearchFilter]
    search_fields = ["case__case_number", "case__title", "title", "instructions"]

    def get_queryset(self):
        return super().get_queryset().select_related("case").prefetch_related(
            "deferrals").order_by("due_at", "pk")

    def filter_queryset(self, queryset):
        qs = super().filter_queryset(queryset)
        if self.action != "list":
            return qs
        params = self.request.query_params
        for key, choices in (("status", m.TaskStatus), ("task_type", m.TaskType)):
            if key in params:
                if key == "status" and params[key] == "active":
                    qs = qs.filter(status__in=m.ACTIVE_TASKS)
                    continue
                if params[key] not in choices.values:
                    raise ValidationError({key: choices.values})
                qs = qs.filter(**{key: params[key]})
        if "due" in params:
            qs = qs.filter(due_at__date=s.DateField().run_validation(params["due"]))
        if params.get("overdue") == "true":
            qs = qs.filter(status__in=m.ACTIVE_TASKS, due_at__lt=timezone.now())
        return qs

    @action(detail=True, methods=["post"], url_path="(?P<operation>start|complete|cancel|defer|reassign)")
    def change(self, request, pk=None, operation=None):
        task = self.get_object()
        if request.role == "liaison" and (
            task.staff.user_id != request.user.pk or operation == "reassign"
        ):
            raise PermissionDenied()
        serializers = {"defer": Deferral, "cancel": Transition, "reassign": Transfer}
        values = inputs(request, serializers[operation]) if operation in serializers else {}
        if operation == "reassign":
            check_assignee(task.case, values["staff"])
        task = w.change_task(task, operation, actor=request.user, **values)
        return Response(self.get_serializer(task).data)
