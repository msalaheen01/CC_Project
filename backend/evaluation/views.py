import gzip
from threading import BoundedSemaphore

from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Experiment
from .scenarios import FIELDS, SCENARIOS, defaults
from .v3 import world
from .storage import save, spreadsheet, unpack

slot = BoundedSemaphore(1)


@method_decorator(never_cache, name="dispatch")
class Lab(APIView):
    def check_permissions(self, request):
        super().check_permissions(request)
        if not settings.CARE_LAB:
            raise Http404
        if request.role != "administrator":
            raise PermissionDenied()


class Experiments(Lab):
    def get(self, request):
        return Response(dict(
            fields=FIELDS, v3=dict(fields=world.FIELDS, switches=world.SWITCHES, profiles=world.PROFILES),
            presets={k:dict(label=v[0], description=v[1], config=defaults(k)) for k,v in SCENARIOS.items()},
            saved=list(Experiment.objects.order_by("-pk").values("id", "config", "created_at")),
        ))

    def post(self, request):
        config = world.validate(request.data)
        if not slot.acquire(blocking=False):
            return Response({"detail": "Another simulation is running. Try again shortly."}, status=429)
        try:
            record, result = save(config)
        finally:
            slot.release()
        return Response(dict(id=record.pk, **result), status=201)


class Artifact(Lab):
    def get(self, request, pk):
        record = get_object_or_404(Experiment, pk=pk)
        fmt = request.query_params.get("export")
        if fmt == "json":
            response = HttpResponse(gzip.decompress(record.artifact), content_type="application/json")
        elif fmt == "csv":
            response = HttpResponse(spreadsheet(unpack(record)), content_type="text/csv")
        else:
            return Response(dict(id=record.pk, **unpack(record)))
        response["Content-Disposition"] = f'attachment; filename="synthetic-{pk}.{fmt}"'
        return response

