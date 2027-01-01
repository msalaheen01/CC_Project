from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import resources as r
from . import workflow as w
from .session import Session
from .community import Community
from .analytics import Overview, Questions, Findings
from .letters import Letters
from .letter_writing import Writing
from .messaging import Messages
from evaluation.views import Experiments, Artifact

router = SimpleRouter()
for prefix, view in (
    ("constituents", r.People), ("contacts", r.Contacts), ("addresses", r.Addresses),
    ("cases", r.Cases), ("activities", r.Activities), ("agencies", r.Agencies),
    ("categories", r.Categories), ("staff", r.Staff), ("ownerships", r.Owners),
    ("status-events", r.Events), ("case-agencies", r.Links),
    ("team", w.Team), ("shifts", w.Shifts), ("tasks", w.Tasks),
    ("dependencies", w.Dependencies), ("reviews", w.Reviews), ("flags", w.Flags),
):
    router.register(prefix, view, basename=prefix)

urlpatterns = [
    path("community/", Community.as_view()),
    path("intelligence/", Overview.as_view()),
    path("intelligence/question/", Questions.as_view()),
    path("findings/", Findings.as_view()),
    path("findings/<int:pk>/", Findings.as_view()),
    path("findings/<int:pk>/export/", Findings.as_view(), {"export": True}),
    path("letters/<int:pk>/suggest/", Writing.as_view()),
    path("letters/", Letters.as_view()),
    path("letters/case/<int:case>/", Letters.as_view()),
    path("letters/<int:pk>/", Letters.as_view()),
    path("letters/<int:pk>/word/<int:version>/", Letters.as_view()),
    path("messages/", Messages.as_view()),
    path("messages/<str:op>/", Messages.as_view()),
    path("messages/<int:pk>/<str:op>/", Messages.as_view()),
    path("lab/", Experiments.as_view()),
    path("lab/<int:pk>/", Artifact.as_view()),
    path("mail/", include("correspondence.urls")),
    path("care/", include("care.urls")),
    path("session/", Session.as_view()),
    *router.urls,
]
