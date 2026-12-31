from django.urls import path
from rest_framework.routers import SimpleRouter

from . import resources as r
from .session import Session

router = SimpleRouter()
for prefix, view in (
    ("constituents", r.People), ("contacts", r.Contacts), ("addresses", r.Addresses),
    ("cases", r.Cases), ("activities", r.Activities), ("agencies", r.Agencies),
    ("categories", r.Categories), ("staff", r.Staff), ("ownerships", r.Owners),
    ("status-events", r.Events), ("case-agencies", r.Links),
):
    router.register(prefix, view, basename=prefix)

urlpatterns = [path("session/", Session.as_view()), *router.urls]
