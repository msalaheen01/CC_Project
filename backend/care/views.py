from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils.timezone import now as evaluation_time
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework import serializers as s
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from api.access import visible_cases
from api.resources import identifier
from api.serializers import Strict
from cases.models import StaffProfile
from .engine import evaluate
from .models import Acknowledgement, Preference, SchedulingPolicy


class PolicySerializer(Strict, s.ModelSerializer):
    class Meta:
        model = SchedulingPolicy
        exclude = ("author",)


class Display(Strict, s.Serializer):
    insights = s.BooleanField()


class Acknowledge(Strict, s.Serializer):
    key = s.CharField(max_length=200)


def validated(cls, request):
    serializer = cls(data=request.data)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


@method_decorator(never_cache, name="dispatch")
class Policy(APIView):
    def get(self, request):
        if request.role != "administrator":
            raise PermissionDenied()
        return Response(PolicySerializer(SchedulingPolicy.objects.last()).data)

    def post(self, request):
        if request.role != "administrator":
            raise PermissionDenied()
        fields = validated(PolicySerializer, request)
        if not fields:
            raise ValidationError("Supply at least one policy value.")
        previous = SchedulingPolicy.objects.last()
        previous.pk = None
        for field, value in fields.items():
            setattr(previous, field, value)
        previous.author = request.user
        previous.full_clean()
        previous.save(force_insert=True)
        return Response(PolicySerializer(previous).data, status=201)


def display(request):
    value = Preference.objects.filter(user=request.user).values_list("insights", flat=True).first()
    return dict(insights=settings.CARE_INSIGHTS and value is not False,
                allowed=settings.CARE_INSIGHTS)


class Preferences(APIView):
    def patch(self, request):
        Preference.objects.update_or_create(user=request.user, defaults=validated(Display, request))
        return Response(display(request))


def present(request, rows):
    acknowledged = set(Acknowledgement.objects.filter(user=request.user).values_list("key", flat=True))
    for row in rows:
        row["acknowledged"] = row["key"] in acknowledged
        if not settings.CARE_INSIGHTS and request.role != "administrator":
            for key in ("algorithm", "version", "policy", "clock", "ratio", "tier", "concept",
                        "response", "outreach", "service_clock"):
                row.pop(key, None)
    return rows


@method_decorator(never_cache, name="dispatch")
class Plan(APIView):
    mode = "daily"

    def get(self, request, pk=None):
        now = evaluation_time()
        policy = SchedulingPolicy.objects.last()
        scope = visible_cases(request)
        manager = request.role != "liaison"
        common = dict(evaluated_at=now, **display(request))
        if self.mode == "case":
            case = get_object_or_404(scope, pk=pk)
            queues, times = evaluate(scope, policy, now)
            rows = [r for q in queues.values() for r in q["items"] if r["case"] == case.pk]
            clocks = times.get(case.pk) if settings.CARE_INSIGHTS or request.role == "administrator" else None
            return Response(dict(**common, clocks=clocks, items=present(request, rows)))
        if self.mode == "workload":
            if not manager:
                raise PermissionDenied()
            queues, _ = evaluate(scope, policy, now)
            return Response(dict(**common, staff=[
                dict(staff=q["staff"], name=q["name"], totals=q["totals"],
                     urgent=present(request, [r for r in q["items"] if r["coverage"]]))
                for q in queues.values()
            ]))
        sid = getattr(getattr(request.user, "staffprofile", None), "pk", None)
        if "staff" in request.query_params:
            if not manager:
                raise PermissionDenied()
            sid = get_object_or_404(StaffProfile, pk=identifier(request.query_params["staff"])).pk
        if not sid:
            return Response(dict(**common, staff=None, items=[], totals=None))
        queues, _ = evaluate(scope, policy, now, [sid])
        queue = queues[sid]
        present(request, queue["items"])
        return Response(dict(**common, **queue))


class Ack(APIView):
    def post(self, request, pk):
        scope = visible_cases(request)
        case = get_object_or_404(scope, pk=pk)
        key = validated(Acknowledge, request)["key"]
        queues, _ = evaluate(scope, SchedulingPolicy.objects.last(), evaluation_time())
        if not any(r["case"] == case.pk and r["key"] == key
                   for q in queues.values() for r in q["items"]):
            raise ValidationError("Recommendation changed. Refresh the queue.")
        Acknowledgement.objects.get_or_create(user=request.user, case=case, key=key)
        return Response({"acknowledged": True})

